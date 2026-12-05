"""Minimal SQLite storage for scan jobs."""

import sqlite3
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from app.models import ScanResult, ScanStatus, ScanSummary

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    status TEXT NOT NULL,
    step TEXT NOT NULL,
    error TEXT,
    result_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scans_sha ON scans(sha256);
"""


class ScanDB:
    def __init__(self, path: Path) -> None:
        self.path = path
        with closing(self._conn()) as c, c:
            c.executescript(SCHEMA)
            # Scans interrupted by a restart will never finish; don't leave them spinning
            c.execute(
                "UPDATE scans SET status = 'failed', step = 'done', "
                "error = 'Scan was interrupted by a server restart. Start it again.' "
                "WHERE status IN ('queued', 'running')"
            )

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def create(self, sha256: str) -> str:
        scan_id = uuid.uuid4().hex[:12]
        with closing(self._conn()) as c, c:
            c.execute(
                "INSERT INTO scans (id, sha256, status, step, created_at) VALUES (?,?,?,?,?)",
                (scan_id, sha256, "queued", "queued", datetime.now(UTC).isoformat()),
            )
        return scan_id

    def update(
        self,
        scan_id: str,
        *,
        status: str | None = None,
        step: str | None = None,
        error: str | None = None,
        result: ScanResult | None = None,
    ) -> None:
        fields: dict[str, str] = {}
        if status:
            fields["status"] = status
        if step:
            fields["step"] = step
        if error is not None:
            fields["error"] = error
        if result is not None:
            fields["result_json"] = result.model_dump_json()
        if not fields:
            return
        sets = ", ".join(f"{k} = ?" for k in fields)
        with closing(self._conn()) as c, c:
            c.execute(f"UPDATE scans SET {sets} WHERE id = ?", (*fields.values(), scan_id))

    def get(self, scan_id: str) -> ScanStatus | None:
        with closing(self._conn()) as c:
            row = c.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
        return self._row(row) if row else None

    def find_done_by_sha(
        self, sha256: str, scanner_version: str | None = None
    ) -> ScanStatus | None:
        """Latest finished scan of this APK; with scanner_version, only one made by those rules."""
        with closing(self._conn()) as c:
            rows = c.execute(
                "SELECT * FROM scans WHERE sha256 = ? AND status = 'done' "
                "ORDER BY created_at DESC LIMIT 20",
                (sha256,),
            ).fetchall()
        for row in rows:
            status = self._row(row)
            if scanner_version is None or (
                status.result and status.result.scanner_version == scanner_version
            ):
                return status
        return None

    def list_recent(self, limit: int = 20) -> list[ScanSummary]:
        with closing(self._conn()) as c:
            rows = c.execute(
                "SELECT * FROM scans WHERE status != 'failed' ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out: list[ScanSummary] = []
        seen: set[str] = set()
        for row in rows:
            if row["sha256"] in seen:  # one entry per APK
                continue
            seen.add(row["sha256"])
            s = self._row(row)
            summary = ScanSummary(id=s.id, status=s.status, created_at=row["created_at"])
            if s.result:
                r = s.result
                summary.file_name = r.app.file_name
                summary.app_name = r.app.app_name
                summary.package = r.app.package
                summary.grade = r.grade
                summary.overall_score = r.overall_score
                summary.findings = len(r.findings)
                summary.critical = sum(f.severity == "critical" for f in r.findings)
                summary.high = sum(f.severity == "high" for f in r.findings)
            out.append(summary)
        return out

    @staticmethod
    def _row(row: sqlite3.Row) -> ScanStatus:
        result = ScanResult.model_validate_json(row["result_json"]) if row["result_json"] else None
        return ScanStatus(
            id=row["id"],
            sha256=row["sha256"],
            status=row["status"],
            step=row["step"],
            error=row["error"],
            result=result,
        )
