"""Deterministic MASVS scoring. The only place scoring logic lives."""

from app.models import Finding, MasvsScore

CATEGORIES = [
    "MASVS-STORAGE",
    "MASVS-CRYPTO",
    "MASVS-NETWORK",
    "MASVS-PLATFORM",
    "MASVS-CODE",
    "MASVS-RESILIENCE",
]
DEDUCTIONS = {"critical": 40, "high": 20, "medium": 10, "low": 3, "info": 0}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
# A single serious issue limits the overall score, however clean other categories are
SEVERITY_CAPS = {"critical": 39, "high": 59}  # 39 -> F, 59 -> D


def category_of(masvs: str) -> str:
    """'MASVS-STORAGE-1' -> 'MASVS-STORAGE'."""
    parts = masvs.split("-")
    return "-".join(parts[:2]) if len(parts) >= 2 else masvs


def counts_against_score(f: Finding) -> bool:
    return not (f.ai_false_positive and f.confidence == "high")


def grade_for(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 60:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def compute_scores(findings: list[Finding]) -> tuple[list[MasvsScore], int, str, str | None]:
    """Return (category scores, overall, grade, cap reason or None)."""
    totals = {c: 100 for c in CATEGORIES}
    counts = {c: 0 for c in CATEGORIES}
    for f in findings:
        cat = category_of(f.masvs)
        if cat not in totals:
            continue
        counts[cat] += 1
        if counts_against_score(f):
            totals[cat] -= DEDUCTIONS[f.severity]
    scores = [
        MasvsScore(category=c, score=max(0, totals[c]), findings=counts[c]) for c in CATEGORIES
    ]
    overall = round(sum(s.score for s in scores) / len(scores))
    cap_reason = None
    for sev, cap in SEVERITY_CAPS.items():
        n = sum(f.severity == sev and counts_against_score(f) for f in findings)
        if n and overall > cap:
            overall = cap
            noun = "finding" if n == 1 else "findings"
            cap_reason = f"Capped at {grade_for(cap)}: {n} {sev}-severity {noun}"
            break
    return scores, overall, grade_for(overall), cap_reason


def dedupe_and_sort(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, str | None, int | None, str | None]] = set()
    out: list[Finding] = []
    for f in findings:
        key = (f.rule_id, f.file, f.line, f.evidence if f.line is None else None)
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return sorted(out, key=lambda f: (SEVERITY_ORDER[f.severity], f.masvs, f.file or ""))
