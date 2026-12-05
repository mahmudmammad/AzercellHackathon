"""Pipeline helpers that don't need the decompilers."""

from pathlib import Path

from app.pipeline import framework_warnings
from tests.test_targets import make_ctx


def test_framework_warnings(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    assert ctx.apktool_dir
    assert framework_warnings(ctx.apktool_dir)[0].startswith("Flutter app")
    assert framework_warnings(None) == []
    (ctx.apktool_dir / "lib" / "arm64-v8a" / "libflutter.so").unlink()
    assert framework_warnings(ctx.apktool_dir) == []
