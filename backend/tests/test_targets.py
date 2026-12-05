"""The 'assets' and 'native' scan targets (secrets outside Java code)."""

from pathlib import Path

from app.analyzers.base import ScanContext
from app.rules.loader import YamlRulesAnalyzer, load_rules

FAKE_KEY = "AIza" + "S" * 35


def make_ctx(tmp_path: Path) -> ScanContext:
    apktool = tmp_path / "apktool"
    (apktool / "assets" / "www").mkdir(parents=True)
    (apktool / "assets" / "www" / "config.js").write_text(f'const KEY = "{FAKE_KEY}";\n')
    (apktool / "assets" / "logo.png").write_bytes(b"\x89PNG" + FAKE_KEY.encode())
    for abi in ("arm64-v8a", "x86"):
        (apktool / "lib" / abi).mkdir(parents=True)
        (apktool / "lib" / abi / "libapp.so").write_bytes(
            b"\x7fELF\x00\x01\x02" + FAKE_KEY.encode() + b"\x00\xff\x00short\x00"
        )
    (apktool / "lib" / "arm64-v8a" / "libflutter.so").write_bytes(FAKE_KEY.encode())
    return ScanContext(apk_path=tmp_path / "a.apk", apktool_dir=apktool, jadx_dir=None)


def test_assets_target_reads_text_files_only(tmp_path: Path) -> None:
    rels = [rel for rel, _ in make_ctx(tmp_path).files("assets")]
    assert rels == ["assets/www/config.js"]


def test_native_target_one_abi_and_skips_engines(tmp_path: Path) -> None:
    rels = [rel for rel, _ in make_ctx(tmp_path).files("native")]
    assert rels == ["lib/arm64-v8a/libapp.so"]


def test_native_strings_extracted(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    _, path = ctx.files("native")[0]
    text = ctx.text(path)
    assert FAKE_KEY in text.splitlines()
    assert "short" not in text  # below the 6-character minimum


def test_google_key_found_in_assets_and_native(tmp_path: Path) -> None:
    rule = [r for r in load_rules() if r.id == "SECRET_GOOGLE_API_KEY"]
    findings = YamlRulesAnalyzer(rule).run(make_ctx(tmp_path))
    assert {f.file for f in findings} == {"assets/www/config.js", "lib/arm64-v8a/libapp.so"}
    assert all(FAKE_KEY not in (f.snippet or "") for f in findings)
