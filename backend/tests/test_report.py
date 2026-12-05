"""HTML/PDF report export."""

import pytest

from app.models import AppInfo, Finding, MasvsScore, ScanResult
from app.report.render import (
    PdfUnavailableError,
    radar_svg,
    render_html,
    render_pdf,
    report_filename,
    snippet_lines,
)


def make_result() -> ScanResult:
    findings = [
        Finding(
            id="1",
            rule_id="SECRET_AWS_KEY",
            title="Hardcoded AWS access key",
            severity="critical",
            masvs="MASVS-STORAGE-1",
            mastg_ref="MASTG-TEST-0012",
            file="jadx/a/B.java",
            line=12,
            snippet='   11| class B {\n   12|   String k = "AKIA************MPLE";\n   13| }',
            evidence="AKIA************MPLE",
            description="Key <b>embedded</b>.",
            recommendation="Revoke it.",
            fix_kotlin="val creds = api.temp()",
            ai_explanation="Anyone can use this key.",
            confidence="high",
        ),
        Finding(
            id="2",
            rule_id="CODE_WEBVIEW_JS_ENABLED",
            title="WebView JavaScript enabled",
            severity="low",
            masvs="MASVS-PLATFORM-2",
            file="jadx/a/W.java",
            line=3,
            description="JS on.",
            recommendation="Disable.",
            ai_false_positive=True,
            confidence="high",
        ),
    ]
    return ScanResult(
        app=AppInfo(
            package="com.example.bank", app_name="Bank", sha256="ab" * 32, file_name="bank.apk"
        ),
        findings=findings,
        scores=[
            MasvsScore(category="MASVS-STORAGE", score=60, findings=1),
            MasvsScore(category="MASVS-PLATFORM", score=100, findings=1),
        ],
        overall_score=39,
        grade="F",
        cap_reason="Capped at F: 1 critical-severity finding",
        warnings=["Flutter app: only strings scanned."],
        ai_status="done",
        ai_reviewed=1,
        scanner_version="abc123",
    )


def test_html_contains_report_parts() -> None:
    html = render_html(make_result())
    for text in [
        "Bank",
        "com.example.bank",
        "Capped at F",
        "Hardcoded AWS access key",
        "MASVS-STORAGE-1",
        "MASTG-TEST-0012",
        "Anyone can use this key.",
        "val creds = api.temp()",
        "Likely false positive",
        "Partial scan",
        "1 marked as likely false positives",
        "<svg",
    ]:
        assert text in html, text


def test_html_escapes_finding_text() -> None:
    html = render_html(make_result())
    assert "Key &lt;b&gt;embedded&lt;/b&gt;." in html
    assert "<b>embedded</b>" not in html


def test_html_keeps_secrets_masked() -> None:
    assert "AKIA************MPLE" in render_html(make_result())


def test_html_is_self_contained() -> None:
    html = render_html(make_result())
    assert "<script" not in html and "http://" not in html.replace("http://www.w3.org", "")


def test_snippet_highlights_finding_line() -> None:
    lines = snippet_lines("   11| a\n   12| b\n   13| c", 12)
    assert [(ln.number, ln.hit) for ln in lines] == [(11, False), (12, True), (13, False)]
    assert snippet_lines(None, 1) == []


def test_radar_has_all_categories() -> None:
    svg = radar_svg({"MASVS-STORAGE": 60})
    for name in ["Storage 60", "Cryptography 100", "Resilience 100"]:
        assert name in svg


def test_report_filename_is_safe() -> None:
    r = make_result()
    r.app.package = 'evil"/../name'
    assert report_filename(r, "pdf") == "panopticon-evil__.._name.pdf"


def test_pdf_renders() -> None:
    try:
        pdf = render_pdf(render_html(make_result()))
    except PdfUnavailableError:
        pytest.skip("WeasyPrint system libraries not installed")
    assert pdf.startswith(b"%PDF")
