"""apktool + jadx wrappers. Never raise on tool failure: return partial output + warnings."""

import logging
import shutil
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import settings

log = logging.getLogger(__name__)


class UnsafeApkError(Exception):
    pass


@dataclass
class DecompileOutput:
    apktool_dir: Path | None
    jadx_dir: Path | None
    warnings: list[str] = field(default_factory=list)


def check_apk_safe(apk: Path) -> None:
    """Reject non-zip files and zip entries with path traversal / absolute paths."""
    if not zipfile.is_zipfile(apk):
        raise UnsafeApkError("File is not a valid APK (zip) archive")
    with zipfile.ZipFile(apk) as zf:
        names = zf.namelist()
        if "AndroidManifest.xml" not in names:
            raise UnsafeApkError("APK has no AndroidManifest.xml")
        for name in names:
            norm = name.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/") or ":" in norm.split("/")[0]:
                raise UnsafeApkError(f"Unsafe zip entry: {name!r}")


def _run(name: str, args: list[str], out_dir: Path) -> tuple[Path | None, str | None]:
    if shutil.which(args[0]) is None:
        return None, f"{name} not installed; skipped"
    try:
        proc = subprocess.run(
            args, capture_output=True, text=True, timeout=settings.tool_timeout_s, check=False
        )
    except subprocess.TimeoutExpired:
        log.warning("%s timed out", name)
        return (out_dir if out_dir.exists() else None), f"{name} timed out; using partial output"
    except OSError as e:
        log.exception("%s failed to start", name)
        return None, f"{name} failed to start: {e}"
    if proc.returncode != 0:
        # jadx often returns non-zero with "errors count" but still writes most sources
        log.warning("%s exited %s: %s", name, proc.returncode, proc.stderr[-500:])
        if out_dir.exists():
            return out_dir, f"{name} reported errors; using partial output"
        return None, f"{name} failed (exit {proc.returncode})"
    return out_dir, None


def decompile(apk: Path, work: Path) -> DecompileOutput:
    work.mkdir(parents=True, exist_ok=True)
    apktool_out = work / "apktool"
    jadx_out = work / "jadx"
    jobs = {
        "apktool": [settings.apktool_bin, "d", "-f", "-o", str(apktool_out), str(apk)],
        "jadx": [settings.jadx_bin, "-d", str(jadx_out), "--no-res", "--show-bad-code", str(apk)],
    }
    outs = {"apktool": apktool_out, "jadx": jadx_out}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {n: pool.submit(_run, n, a, outs[n]) for n, a in jobs.items()}
        results = {n: f.result() for n, f in futures.items()}
    warnings = [w for _, w in results.values() if w]
    return DecompileOutput(
        apktool_dir=results["apktool"][0], jadx_dir=results["jadx"][0], warnings=warnings
    )
