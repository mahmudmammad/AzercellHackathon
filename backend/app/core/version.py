"""Scanner version: a fingerprint of everything that decides what a scan reports.

Cached results are only reused when they were produced by the same rules and analyzers,
so adding or changing a check automatically invalidates old cached reports.
"""

import hashlib
from functools import lru_cache
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
FINGERPRINT_GLOBS = (
    "rules/*.yaml",
    "rules/*.py",
    "analyzers/*.py",
    "scoring/*.py",
    "decompile/*.py",
    "pipeline.py",
)


@lru_cache(maxsize=1)
def scanner_version() -> str:
    h = hashlib.sha256()
    for pattern in FINGERPRINT_GLOBS:
        for path in sorted(APP_DIR.glob(pattern)):
            h.update(path.relative_to(APP_DIR).as_posix().encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:12]
