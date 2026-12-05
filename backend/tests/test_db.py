"""Cached results are reused only when produced by the current rules."""

from pathlib import Path

from app.core.version import scanner_version
from app.db import ScanDB
from app.models import AppInfo, ScanResult


def _done(db: ScanDB, sha: str, version: str) -> str:
    scan_id = db.create(sha)
    result = ScanResult(app=AppInfo(sha256=sha, file_name="a.apk"), scanner_version=version)
    db.update(scan_id, status="done", step="done", result=result)
    return scan_id


def test_cache_ignores_results_from_old_rules(tmp_path: Path) -> None:
    db = ScanDB(tmp_path / "t.db")
    _done(db, "abc", "old-rules")
    assert db.find_done_by_sha("abc", scanner_version()) is None
    assert db.find_done_by_sha("abc") is not None  # without a version: any finished scan


def test_cache_reuses_matching_version(tmp_path: Path) -> None:
    db = ScanDB(tmp_path / "t.db")
    scan_id = _done(db, "abc", scanner_version())
    cached = db.find_done_by_sha("abc", scanner_version())
    assert cached is not None and cached.id == scan_id


def test_scanner_version_is_stable() -> None:
    assert scanner_version() == scanner_version()
    assert len(scanner_version()) == 12
