"""FastAPI entrypoint: `uvicorn app.main:app --reload`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.scans import router as scans_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.db import ScanDB


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    settings.ensure_dirs()
    app.state.db = ScanDB(settings.db_path)
    yield


app = FastAPI(title="Panopticon", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(scans_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
