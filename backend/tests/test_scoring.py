from app.models import Finding
from app.scoring.masvs import compute_scores, dedupe_and_sort, grade_for


def f(sev: str, masvs: str = "MASVS-STORAGE-1", **kw: object) -> Finding:
    base = dict(
        id="x",
        rule_id="R",
        title="t",
        severity=sev,
        masvs=masvs,
        description="d",
        recommendation="r",
    )
    base.update(kw)
    return Finding.model_validate(base)


def test_no_findings_is_perfect() -> None:
    scores, overall, grade, cap = compute_scores([])
    assert overall == 100 and grade == "A" and cap is None
    assert all(s.score == 100 for s in scores)


def test_deductions_and_floor() -> None:
    scores, overall, _, _ = compute_scores([f("medium")] * 12)
    storage = next(s for s in scores if s.category == "MASVS-STORAGE")
    assert storage.score == 0
    assert overall == round((0 + 100 * 5) / 6)


def test_weights() -> None:
    scores, _, _, _ = compute_scores(
        [
            f("high", "MASVS-CRYPTO-1"),
            f("medium", "MASVS-CRYPTO-2"),
            f("low", "MASVS-CRYPTO-1"),
            f("info", "MASVS-CRYPTO-1"),
        ]
    )
    assert next(s for s in scores if s.category == "MASVS-CRYPTO").score == 100 - 20 - 10 - 3


def test_ai_false_positive_high_confidence_does_not_deduct() -> None:
    fp = f("critical", ai_false_positive=True, confidence="high")
    fp_low = f("critical", ai_false_positive=True, confidence="low")
    scores, _, _, _ = compute_scores([fp])
    assert next(s for s in scores if s.category == "MASVS-STORAGE").score == 100
    scores, _, _, _ = compute_scores([fp_low])
    assert next(s for s in scores if s.category == "MASVS-STORAGE").score == 60


def test_grades() -> None:
    assert [grade_for(s) for s in (95, 90, 80, 60, 45, 10)] == ["A", "A", "B", "C", "D", "F"]


def test_dedupe_and_sort() -> None:
    a = f("low", file="A.java", line=1)
    b = f("critical", file="B.java", line=2)
    out = dedupe_and_sort([a, a, b])
    assert [x.severity for x in out] == ["critical", "low"]


def test_high_finding_caps_at_d() -> None:
    _, overall, grade, cap = compute_scores([f("high")])
    assert (overall, grade) == (59, "D")
    assert cap == "Capped at D: 1 high-severity finding"


def test_critical_finding_caps_at_f() -> None:
    _, overall, grade, cap = compute_scores([f("critical"), f("high"), f("high")])
    assert (overall, grade) == (39, "F")
    assert cap == "Capped at F: 1 critical-severity finding"


def test_cap_does_not_raise_low_scores() -> None:
    cats = ("STORAGE", "CRYPTO", "NETWORK", "PLATFORM", "CODE", "RESILIENCE")
    findings = [f("high", f"MASVS-{c}-1") for c in cats] * 3
    _, overall, _, cap = compute_scores(findings)
    assert overall == 40 and cap is None


def test_medium_only_is_not_capped() -> None:
    _, overall, grade, cap = compute_scores([f("medium")])
    assert cap is None and grade == "A" and overall == 98


def test_ai_false_positive_does_not_trigger_cap() -> None:
    _, overall, _, cap = compute_scores([f("critical", ai_false_positive=True, confidence="high")])
    assert overall == 100 and cap is None
