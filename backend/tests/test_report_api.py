"""Report download endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.test_report import make_result


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from app.core.config import settings

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    from app.main import app

    with TestClient(app) as c:
        yield c  # type: ignore[misc]


def _seed(client: TestClient, done: bool = True) -> str:
    db = client.app.state.db  # type: ignore[attr-defined]
    scan_id: str = db.create("ab" * 32)
    if done:
        db.update(scan_id, status="done", step="done", result=make_result())
    return scan_id


def test_report_html_endpoint(client: TestClient) -> None:
    scan_id = _seed(client)
    r = client.get(f"/api/scans/{scan_id}/report.html")
    assert r.status_code == 200 and "Hardcoded AWS access key" in r.text
    assert "attachment" not in r.headers.get("content-disposition", "")
    d = client.get(f"/api/scans/{scan_id}/report.html?download=1")
    assert 'filename="panopticon-com.example.bank.html"' in d.headers["content-disposition"]


def test_report_pdf_endpoint(client: TestClient) -> None:
    scan_id = _seed(client)
    r = client.get(f"/api/scans/{scan_id}/report.pdf")
    if r.status_code == 503:
        pytest.skip("WeasyPrint system libraries not installed")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf"


def test_report_unfinished_and_unknown(client: TestClient) -> None:
    assert client.get("/api/scans/nope/report.html").status_code == 404
    pending = _seed(client, done=False)
    assert client.get(f"/api/scans/{pending}/report.pdf").status_code == 409
