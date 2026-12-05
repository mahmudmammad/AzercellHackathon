"""Upload, status and sample endpoints."""

import hashlib
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response

from app.analyzers import get_analyzers
from app.core.config import settings
from app.core.version import scanner_version
from app.db import ScanDB
from app.models import CheckCategory, ScanResult, ScanStatus, ScanSummary
from app.pipeline import run_scan
from app.report.render import PdfUnavailableError, render_html, render_pdf, report_filename
from app.scoring.masvs import CATEGORIES, category_of

router = APIRouter(prefix="/api")
SAMPLES_DIR = Path(__file__).resolve().parents[3] / "samples"
CHUNK = 1024 * 1024


def _db(request: Request) -> ScanDB:
    db: ScanDB = request.app.state.db
    return db


def _start_or_cache(
    db: ScanDB, bg: BackgroundTasks, apk: Path, sha256: str, file_name: str
) -> ScanStatus:
    cached = db.find_done_by_sha(sha256, scanner_version())
    if cached:
        cached.cached = True
        return cached
    scan_id = db.create(sha256)
    bg.add_task(run_scan, db, scan_id, apk, sha256, file_name)
    status = db.get(scan_id)
    assert status is not None
    return status


@router.post("/scans", response_model=ScanStatus)
async def upload_scan(request: Request, file: UploadFile, bg: BackgroundTasks) -> ScanStatus:
    settings.ensure_dirs()
    sha = hashlib.sha256()
    size = 0
    with tempfile.NamedTemporaryFile(dir=settings.uploads_dir, delete=False) as tmp:
        tmp_path = Path(tmp.name)
        while chunk := await file.read(CHUNK):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                tmp.close()
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(413, "APK larger than 150 MB")
            sha.update(chunk)
            tmp.write(chunk)
    if size == 0:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(400, "Empty upload")
    digest = sha.hexdigest()
    dest = settings.uploads_dir / f"{digest}.apk"
    shutil.move(tmp_path, dest)
    name = Path(file.filename or "upload.apk").name
    return _start_or_cache(_db(request), bg, dest, digest, name)


@router.get("/scans", response_model=list[ScanSummary])
def list_scans(request: Request, limit: int = 20) -> list[ScanSummary]:
    return _db(request).list_recent(min(max(limit, 1), 100))


@router.get("/checks", response_model=list[CheckCategory])
def list_checks() -> list[CheckCategory]:
    counts = dict.fromkeys(CATEGORIES, 0)
    for analyzer in get_analyzers():
        for masvs in analyzer.checks.values():
            cat = category_of(masvs)
            if cat in counts:
                counts[cat] += 1
    return [CheckCategory(category=c, checks=n) for c, n in counts.items()]


@router.get("/scans/{scan_id}", response_model=ScanStatus)
def get_scan(scan_id: str, request: Request) -> ScanStatus:
    status = _db(request).get(scan_id)
    if not status:
        raise HTTPException(404, "Scan not found")
    return status


def _finished_result(request: Request, scan_id: str) -> ScanResult:
    status = _db(request).get(scan_id)
    if not status:
        raise HTTPException(404, "Scan not found")
    if status.status != "done" or status.result is None:
        raise HTTPException(409, "The scan has not finished yet")
    return status.result


def _attachment(filename: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{filename}"'}


@router.get("/scans/{scan_id}/report.html", response_class=HTMLResponse)
def report_html(scan_id: str, request: Request, download: bool = False) -> HTMLResponse:
    result = _finished_result(request, scan_id)
    headers = _attachment(report_filename(result, "html")) if download else {}
    return HTMLResponse(render_html(result), headers=headers)


@router.get("/scans/{scan_id}/report.pdf")
def report_pdf(scan_id: str, request: Request) -> Response:
    result = _finished_result(request, scan_id)
    try:
        pdf = render_pdf(render_html(result))
    except PdfUnavailableError as e:
        raise HTTPException(503, str(e)) from e
    return Response(
        pdf, media_type="application/pdf", headers=_attachment(report_filename(result, "pdf"))
    )


@router.get("/samples")
def list_samples() -> list[str]:
    if not SAMPLES_DIR.is_dir():
        return []
    return sorted(p.name for p in SAMPLES_DIR.glob("*.apk"))


@router.post("/samples/{name}/scan", response_model=ScanStatus)
def scan_sample(name: str, request: Request, bg: BackgroundTasks) -> ScanStatus:
    if name not in list_samples():
        raise HTTPException(404, "Unknown sample")
    path = SAMPLES_DIR / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return _start_or_cache(_db(request), bg, path, digest, name)
