from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from app.core.config import settings

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    from app.main import app

    with TestClient(app) as c:
        yield c  # type: ignore[misc]


def test_checks_cover_every_category(client: TestClient) -> None:
    checks = client.get("/api/checks").json()
    assert len(checks) == 6
    assert all(c["checks"] > 0 for c in checks)


def test_recent_scans_empty(client: TestClient) -> None:
    assert client.get("/api/scans").json() == []


def test_unknown_scan_404(client: TestClient) -> None:
    assert client.get("/api/scans/nope").status_code == 404
