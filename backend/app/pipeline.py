"""End-to-end scan: decompile -> analyze -> dedupe -> score. Never raises."""

import logging
import os
import shutil
from collections.abc import Callable
from pathlib import Path

from app.ai.triage import AIStatus, enrich_findings
from app.analyzers import get_analyzers
from app.analyzers.base import ScanContext
from app.analyzers.manifest import extract_app_info, parse_manifest
from app.core.config import settings
from app.core.version import scanner_version
from app.db import ScanDB
from app.decompile.runner import UnsafeApkError, check_apk_safe, decompile
from app.models import Finding, ScanResult
from app.scoring.masvs import compute_scores, dedupe_and_sort

log = logging.getLogger(__name__)


def framework_warnings(apktool_dir: Path | None) -> list[str]:
    """Cross-platform apps keep most logic outside Java/Kotlin, out of reach of our code rules."""
    if apktool_dir is None:
        return []
    assets, lib = apktool_dir / "assets", apktool_dir / "lib"
    if (assets / "flutter_assets").is_dir() or any(lib.glob("*/libflutter.so")):
        return [
            "Flutter app: its Dart code is compiled into libapp.so, so only text strings "
            "(such as keys) are scanned there, not its logic."
        ]
    if (assets / "index.android.bundle").is_file() or any(lib.glob("*/libreactnativejni.so")):
        return [
            "React Native app: JavaScript logic in index.android.bundle is only searched "
            "for secrets, not analyzed like Java code."
        ]
    return []


def analyze(
    apk: Path,
    work: Path,
    sha256: str,
    file_name: str,
    on_step: Callable[[str], None] = lambda _step: None,
) -> ScanResult:
    """Pure scan (no DB) — also used by the CLI. `on_step` reports progress."""
    check_apk_safe(apk)
    on_step("decompiling")
    out = decompile(apk, work)
    on_step("analyzing")
    ctx = ScanContext(apk_path=apk, apktool_dir=out.apktool_dir, jadx_dir=out.jadx_dir)
    ctx.manifest = parse_manifest(ctx)
    warnings = list(out.warnings) + framework_warnings(out.apktool_dir)
    findings: list[Finding] = []
    for analyzer in get_analyzers():
        try:
            findings.extend(analyzer.run(ctx))
        except Exception as e:  # one broken analyzer must not kill the scan
            log.exception("Analyzer %s failed", analyzer.name)
            warnings.append(f"Analyzer {analyzer.name} failed: {e}")
    on_step("scoring")
    findings = dedupe_and_sort(findings)
    scores, overall, grade, cap_reason = compute_scores(findings)
    return ScanResult(
        app=extract_app_info(ctx, sha256, file_name),
        findings=findings,
        scores=scores,
        overall_score=overall,
        grade=grade,
        cap_reason=cap_reason,
        warnings=warnings,
        scanner_version=scanner_version(),
    )


def ai_configured() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def run_ai_review(result: ScanResult) -> AIStatus:
    """Enrich findings with AI and rescore (high-confidence false positives stop deducting)."""
    status = enrich_findings(result.app, result.findings)
    result.ai_status = status
    result.ai_reviewed = sum(f.ai_explanation is not None for f in result.findings)
    scores, overall, grade, cap_reason = compute_scores(result.findings)
    result.scores, result.overall_score, result.grade, result.cap_reason = (
        scores,
        overall,
        grade,
        cap_reason,
    )
    return status


def run_scan(db: ScanDB, scan_id: str, apk: Path, sha256: str, file_name: str) -> None:
    work = settings.work_dir / scan_id
    try:
        db.update(scan_id, status="running", step="decompiling")
        result = analyze(
            apk, work, sha256, file_name, on_step=lambda step: db.update(scan_id, step=step)
        )
        # The report is usable now; the AI review fills in afterwards
        if ai_configured():
            result.ai_status = "pending"
        db.update(scan_id, status="done", step="done", result=result)
        if result.ai_status == "pending":
            run_ai_review(result)
            db.update(scan_id, result=result)
        log.info("Scan %s done: %d findings, grade %s", scan_id, len(result.findings), result.grade)
    except UnsafeApkError as e:
        db.update(scan_id, status="failed", step="done", error=str(e))
    except Exception as e:
        log.exception("Scan %s failed", scan_id)
        db.update(scan_id, status="failed", step="done", error=f"Internal error: {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
