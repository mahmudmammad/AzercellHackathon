"""Detection benchmark: scan known-vulnerable apps and compare with hand-verified ground truth.

    python -m benchmark.run [--samples DIR] [--app NAME] [--json OUT] [--min-recall 0.9]

Needs apktool + jadx, so normally run inside Docker via ./scripts/benchmark.sh.
"""

import argparse
import hashlib
import json
import logging
import sys
import tempfile
import time
from pathlib import Path

import yaml
from pydantic import BaseModel

EXPECTED_FILE = Path(__file__).with_name("expected.yaml")
DEFAULT_SAMPLES = Path(__file__).resolve().parents[2] / "samples"


class BenchApp(BaseModel):
    file: str
    source: str
    expected: dict[str, str]  # rule_id -> where the bug is (documentation only)
    absent: dict[str, str] = {}


class AppResult(BaseModel):
    file: str
    status: str  # "ok" | "missing" | "error"
    seconds: float = 0
    caught: list[str] = []
    missed: list[str] = []
    false_alarms: list[str] = []  # rule IDs listed under `absent` that fired anyway
    extra: list[str] = []  # fired but not in ground truth (not necessarily wrong)
    error: str | None = None


def load_expected(path: Path = EXPECTED_FILE) -> list[BenchApp]:
    data = yaml.safe_load(path.read_text())
    return [BenchApp.model_validate(a) for a in data["apps"]]


def score_app(app: BenchApp, found: set[str]) -> AppResult:
    """Pure comparison, unit-tested without running any decompiler."""
    expected = set(app.expected)
    return AppResult(
        file=app.file,
        status="ok",
        caught=sorted(expected & found),
        missed=sorted(expected - found),
        false_alarms=sorted(set(app.absent) & found),
        extra=sorted(found - expected - set(app.absent)),
    )


def run_app(app: BenchApp, samples: Path) -> AppResult:
    from app.pipeline import analyze  # imported here: scoring helpers above don't need it

    apk = samples / app.file
    if not apk.is_file():
        return AppResult(file=app.file, status="missing")
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="bench-") as work:
            sha = hashlib.sha256(apk.read_bytes()).hexdigest()
            result = analyze(apk, Path(work), sha, app.file)
    except Exception as e:  # report and continue with the next app
        return AppResult(file=app.file, status="error", error=str(e))
    res = score_app(app, {f.rule_id for f in result.findings})
    res.seconds = round(time.monotonic() - start, 1)
    return res


def print_report(results: list[AppResult], apps: list[BenchApp]) -> tuple[int, int]:
    total_exp = total_caught = 0
    by_file = {a.file: a for a in apps}
    for r in results:
        if r.status != "ok":
            print(f"\n■ {r.file}: {r.status.upper()} {r.error or ''}")
            continue
        n = len(by_file[r.file].expected)
        total_exp += n
        total_caught += len(r.caught)
        print(f"\n■ {r.file}  {len(r.caught)}/{n} caught  ({r.seconds}s)")
        for rule in r.missed:
            print(f"   ✗ MISSED  {rule:38} {by_file[r.file].expected[rule]}")
        for rule in r.false_alarms:
            print(f"   ! FALSE   {rule:38} {by_file[r.file].absent[rule]}")
        if r.extra:
            print(f"   + also reported: {', '.join(r.extra)}")
    false_alarms = sum(len(r.false_alarms) for r in results)
    recall = total_caught / total_exp if total_exp else 0.0
    print(f"\nRecall: {total_caught}/{total_exp} = {recall:.0%}   False alarms: {false_alarms}")
    return total_caught, total_exp


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    p.add_argument("--app", help="only run apps whose file name contains this text")
    p.add_argument("--json", type=Path, help="write results as JSON")
    p.add_argument("--min-recall", type=float, default=0.0, help="exit 1 below this (0..1)")
    args = p.parse_args()
    logging.basicConfig(level=logging.WARNING)

    apps = [a for a in load_expected() if not args.app or args.app.lower() in a.file.lower()]
    results = [run_app(a, args.samples) for a in apps]
    caught, total = print_report(results, apps)
    if args.json:
        args.json.write_text(json.dumps([r.model_dump() for r in results], indent=2))

    if any(r.status == "missing" for r in results):
        print("Some APKs are missing: run ./scripts/fetch_samples.sh")
    recall = caught / total if total else 0.0
    false_alarms = sum(len(r.false_alarms) for r in results)
    return 1 if recall < args.min_recall or false_alarms else 0


if __name__ == "__main__":
    sys.exit(main())
