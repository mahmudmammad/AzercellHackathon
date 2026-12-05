"""Benchmark ground truth stays consistent with the scanner (no decompilers needed)."""

from app.analyzers import get_analyzers
from benchmark.run import BenchApp, load_expected, score_app


def test_expected_rule_ids_exist() -> None:
    known = {rule for a in get_analyzers() for rule in a.checks}
    for app in load_expected():
        unknown = (set(app.expected) | set(app.absent)) - known
        assert not unknown, f"{app.file}: unknown rule IDs {unknown}"


def test_expected_and_absent_do_not_overlap() -> None:
    for app in load_expected():
        assert not set(app.expected) & set(app.absent), app.file


def test_score_app() -> None:
    app = BenchApp(file="x.apk", source="", expected={"A": "", "B": ""}, absent={"C": ""})
    r = score_app(app, {"A", "C", "D"})
    assert (r.caught, r.missed, r.false_alarms, r.extra) == (["A"], ["B"], ["C"], ["D"])
