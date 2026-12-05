import zipfile
from pathlib import Path

import pytest

from app.decompile.runner import UnsafeApkError, check_apk_safe


def make_zip(path: Path, names: list[str]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for n in names:
            zf.writestr(n, "x")
    return path


def test_rejects_non_zip(tmp_path: Path) -> None:
    p = tmp_path / "a.apk"
    p.write_text("not a zip")
    with pytest.raises(UnsafeApkError):
        check_apk_safe(p)


def test_rejects_traversal(tmp_path: Path) -> None:
    p = make_zip(tmp_path / "a.apk", ["AndroidManifest.xml", "../../evil.sh"])
    with pytest.raises(UnsafeApkError):
        check_apk_safe(p)


def test_accepts_normal(tmp_path: Path) -> None:
    check_apk_safe(make_zip(tmp_path / "a.apk", ["AndroidManifest.xml", "classes.dex"]))
