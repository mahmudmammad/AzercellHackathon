"""Render a ScanResult as a self-contained HTML report, and as PDF via WeasyPrint.

The HTML has no external assets or JavaScript (inline CSS + SVG), so the same document
works as a downloaded file, in a CI artifact and as WeasyPrint input.
"""

import logging
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.models import Finding, ScanResult
from app.scoring.masvs import CATEGORIES, category_of

log = logging.getLogger(__name__)
TEMPLATES = Path(__file__).parent / "templates"

CATEGORY_NAME = {
    "MASVS-STORAGE": "Storage",
    "MASVS-CRYPTO": "Cryptography",
    "MASVS-NETWORK": "Network",
    "MASVS-PLATFORM": "Platform",
    "MASVS-CODE": "Code quality",
    "MASVS-RESILIENCE": "Resilience",
}
SEVERITIES = ["critical", "high", "medium", "low", "info"]
SNIPPET_LINE = re.compile(r"^\s*(\d+)\| ?(.*)$")


class PdfUnavailableError(RuntimeError):
    """WeasyPrint or its system libraries (Pango) are not installed."""


@dataclass
class SnippetLine:
    number: int | None
    text: str
    hit: bool


@dataclass
class CategoryGroup:
    category: str
    name: str
    score: int
    findings: list[Finding]


def snippet_lines(snippet: str | None, line: int | None) -> list[SnippetLine]:
    """Split our '   12| code' snippet format so the template can highlight the finding line."""
    out: list[SnippetLine] = []
    for raw in (snippet or "").splitlines():
        m = SNIPPET_LINE.match(raw)
        if m:
            n = int(m.group(1))
            out.append(SnippetLine(n, m.group(2), n == line))
        else:
            out.append(SnippetLine(None, raw, False))
    return out


def radar_svg(scores: dict[str, int], size: int = 230, label_room: int = 92) -> str:
    """Six-axis MASVS radar chart as an SVG string (labels outside, score polygon inside).

    `label_room` is extra horizontal space on each side so labels such as
    "Cryptography 20" are never clipped.
    """
    width = size + 2 * label_room
    cx, cy = width / 2, size / 2
    r = size / 2 - 30
    n = len(CATEGORIES)

    def point(i: int, frac: float) -> tuple[float, float]:
        angle = -math.pi / 2 + 2 * math.pi * i / n
        return cx + r * frac * math.cos(angle), cy + r * frac * math.sin(angle)

    def poly(fracs: list[float]) -> str:
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(i, f) for i, f in enumerate(fracs)))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {size}" '
        f'width="{width}" height="{size}" role="img" aria-label="MASVS scores">'
    ]
    for ring in (0.25, 0.5, 0.75, 1.0):
        parts.append(
            f'<polygon points="{poly([ring] * n)}" fill="none" stroke="#d0d4dc" stroke-width="1"/>'
        )
    for i in range(n):
        x, y = point(i, 1.0)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="#d0d4dc"/>')
    values = [max(0, min(100, scores.get(cat, 100))) / 100 for cat in CATEGORIES]
    parts.append(
        f'<polygon points="{poly(values)}" fill="rgba(10,132,255,0.22)" '
        'stroke="#0a84ff" stroke-width="2"/>'
    )
    for i, cat in enumerate(CATEGORIES):
        x, y = point(i, 1.12)
        y += -6 if y < cy - r * 0.9 else (14 if y > cy + r * 0.9 else 4)
        anchor = "middle" if abs(x - cx) < 5 else ("start" if x > cx else "end")
        parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="11" '
            f'fill="#3c4150">{CATEGORY_NAME[cat]} {scores.get(cat, 100)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def group_findings(result: ScanResult) -> list[CategoryGroup]:
    """Findings per MASVS category, in the scoring order; AI false positives last."""
    score_of = {s.category: s.score for s in result.scores}
    groups: list[CategoryGroup] = []
    for cat in CATEGORIES:
        items = [f for f in result.findings if category_of(f.masvs) == cat]
        if not items:
            continue
        items.sort(key=lambda f: (bool(f.ai_false_positive), SEVERITIES.index(f.severity)))
        groups.append(CategoryGroup(cat, CATEGORY_NAME[cat], score_of.get(cat, 100), items))
    return groups


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_html(result: ScanResult, generated_at: datetime | None = None) -> str:
    counts = {s: sum(f.severity == s for f in result.findings) for s in SEVERITIES}
    scores = {s.category: s.score for s in result.scores}
    return (
        _env()
        .get_template("report.html.j2")
        .render(
            r=result,
            app=result.app,
            counts=counts,
            severities=SEVERITIES,
            groups=group_findings(result),
            radar=radar_svg(scores),
            snippet_lines=snippet_lines,
            false_positives=sum(bool(f.ai_false_positive) for f in result.findings),
            generated=(generated_at or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC"),
        )
    )


def render_pdf(html: str) -> bytes:
    try:
        from weasyprint import HTML  # heavy import; needs Pango system libraries
    except (ImportError, OSError) as e:
        log.warning("PDF export unavailable: %s", e)
        raise PdfUnavailableError("PDF export is not available on this server.") from e
    pdf: bytes = HTML(string=html).write_pdf()
    return pdf


def report_filename(result: ScanResult, ext: str) -> str:
    base = result.app.package or result.app.sha256[:12]
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return f"panopticon-{safe}.{ext}"
