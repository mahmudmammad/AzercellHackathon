"""Analyzer interface and the per-scan context passed to every analyzer."""

import hashlib
import math
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
from xml.etree import ElementTree as ET

from app.core.config import settings
from app.models import Finding

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

# Library code we never report on
LIBRARY_PREFIXES = (
    "androidx/",
    "android/support/",
    "com/google/android/",
    "com/google/firebase/",
    "com/google/gson/",
    "kotlin/",
    "kotlinx/",
    "okhttp3/",
    "okio/",
    "retrofit2/",
    "com/squareup/",
    "io/reactivex/",
    "org/intellij/",
    "org/jetbrains/",
    "com/facebook/",
    "io/flutter/",
    "com/bumptech/",
    "io/sentry/",
    "com/airbnb/",
    "org/apache/",
)


@dataclass
class ScanContext:
    apk_path: Path
    apktool_dir: Path | None
    jadx_dir: Path | None
    manifest: ET.Element | None = None
    _file_cache: dict[str, list[tuple[str, Path]]] = field(default_factory=dict)
    _text_cache: dict[Path, str] = field(default_factory=dict)

    def text(self, path: Path) -> str:
        """Read a file once per scan; every analyzer shares the cache.

        Native libraries (.so) are binary: we read their printable strings, one per line.
        """
        if path not in self._text_cache:
            self._text_cache[path] = (
                native_strings(path) if path.suffix == ".so" else read_text(path)
            )
        return self._text_cache[path]

    @property
    def java_root(self) -> Path | None:
        if self.jadx_dir and (self.jadx_dir / "sources").is_dir():
            return self.jadx_dir / "sources"
        return self.jadx_dir

    def files(self, target: str) -> list[tuple[str, Path]]:
        """Return (relative_path, absolute_path) for a target.

        java   = jadx sources; xml = apktool manifest/resources/config files;
        assets = other text files under assets/ (JS bundles, HTML, .env, config);
        native = .so libraries under lib/ (one ABI only, scanned as extracted strings).
        """
        if target in self._file_cache:
            return self._file_cache[target]
        out: list[tuple[str, Path]] = []
        if target == "java" and self.java_root:
            out = list(_walk(self.java_root, (".java", ".kt"), prefix="jadx/"))
        elif target == "xml" and self.apktool_dir:
            out = list(_walk(self.apktool_dir, (".xml", ".json", ".properties"), prefix=""))
        elif target == "assets" and self.apktool_dir and (self.apktool_dir / "assets").is_dir():
            out = list(_walk(self.apktool_dir / "assets", ASSET_EXTS, prefix="assets/"))
        elif target == "native" and self.apktool_dir:
            out = _native_libs(self.apktool_dir / "lib")
        self._file_cache[target] = out
        return out


# Top-level dirs of apktool/jadx output that never contain app code we scan
SKIP_TOP_DIRS = {"original", "kotlin", "META-INF", "unknown", "lib", "build"}


# Text files in assets/ worth scanning for secrets (xml/json are already in the "xml" target)
ASSET_EXTS = (
    ".js",
    ".bundle",
    ".html",
    ".htm",
    ".txt",
    ".env",
    ".cfg",
    ".conf",
    ".ini",
    ".yml",
    ".yaml",
    ".plist",
    ".config",
)
# Preferred ABI order: scanning one ABI avoids reporting the same secret 3-4 times
ABI_ORDER = ("arm64-v8a", "armeabi-v7a", "x86_64", "x86", "armeabi")
# Large third-party engines that never contain the app's own secrets
NATIVE_SKIP = {
    "libflutter.so",
    "libc++_shared.so",
    "libhermes.so",
    "libjsc.so",
    "libreactnativejni.so",
    "libmonosgen-2.0.so",
    "libunity.so",
    "libil2cpp.so",
}
MAX_NATIVE_BYTES = 30_000_000
NATIVE_STRING = re.compile(rb"[\x20-\x7e]{6,}")


def native_strings(path: Path) -> str:
    """Printable ASCII strings in a binary (like `strings -n 6`), one per line."""
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    return "\n".join(m.decode("ascii") for m in NATIVE_STRING.findall(data))


def _native_libs(lib_dir: Path) -> list[tuple[str, Path]]:
    if not lib_dir.is_dir():
        return []
    abis = {d.name: d for d in lib_dir.iterdir() if d.is_dir() and not d.is_symlink()}
    abi = next((a for a in ABI_ORDER if a in abis), next(iter(sorted(abis)), None))
    if abi is None:
        return []
    out: list[tuple[str, Path]] = []
    for p in sorted(abis[abi].glob("*.so")):
        if p.name in NATIVE_SKIP or p.is_symlink():
            continue
        try:
            if p.stat().st_size > MAX_NATIVE_BYTES:
                continue
        except OSError:
            continue
        out.append((f"lib/{abi}/{p.name}", p))
    return out


def _walk(root: Path, exts: tuple[str, ...], prefix: str) -> Iterator[tuple[str, Path]]:
    """Walk decompiled output, pruning smali/library dirs early (big speed win)."""
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = sorted(
            d
            for d in dirnames
            if not (rel_dir == "" and (d.startswith("smali") or d in SKIP_TOP_DIRS))
            and not f"{rel_dir}{d}/".startswith(LIBRARY_PREFIXES)
        )
        for name in sorted(filenames):
            if not name.endswith(exts):
                continue
            p = Path(dirpath) / name
            if p.is_symlink():
                continue
            try:
                if p.stat().st_size > settings.max_file_bytes:
                    continue
            except OSError:
                continue
            count += 1
            if count > settings.max_files_scanned:
                return
            yield prefix + rel_dir + name, p


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def make_snippet(lines: list[str], line_no: int, context: int = 4) -> str:
    start = max(0, line_no - 1 - context)
    end = min(len(lines), line_no + context)
    return "\n".join(f"{i + 1:>5}| {lines[i]}" for i in range(start, end))


def mask_secret(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}{'*' * min(len(value) - 8, 24)}{value[-4:]}"


def shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    freq = {c: s.count(c) for c in set(s)}
    return -sum((n / len(s)) * math.log2(n / len(s)) for n in freq.values())


def finding_id(rule_id: str, file: str | None, line: int | None) -> str:
    return hashlib.sha1(f"{rule_id}|{file}|{line}".encode()).hexdigest()[:12]


def find_line(text: str, pattern: str) -> int | None:
    m = re.search(pattern, text)
    return text.count("\n", 0, m.start()) + 1 if m else None


class Analyzer(Protocol):
    name: str
    checks: dict[str, str]  # rule_id -> MASVS control this analyzer can report

    def run(self, ctx: ScanContext) -> list[Finding]: ...
