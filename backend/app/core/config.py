"""Runtime configuration: paths and safety limits."""

import os
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    data_dir: Path = Path(os.getenv("PANOPTICON_DATA", "data")).resolve()
    max_upload_bytes: int = 150 * 1024 * 1024
    tool_timeout_s: int = 120
    max_files_scanned: int = 20_000
    max_file_bytes: int = 1_000_000
    apktool_bin: str = os.getenv("APKTOOL_BIN", "apktool")
    jadx_bin: str = os.getenv("JADX_BIN", "jadx")
    anthropic_model: str | None = os.getenv("ANTHROPIC_MODEL")

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    # Decompiled output: keep on fast local disk (not a bind mount) — set via env in Docker
    work_root: Path | None = (
        Path(os.environ["PANOPTICON_WORK"]) if os.getenv("PANOPTICON_WORK") else None
    )

    @property
    def work_dir(self) -> Path:
        return self.work_root or self.data_dir / "work"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "panopticon.db"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.uploads_dir, self.work_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
