"""AI layer tests. Never call the real API: every test uses a fake client."""

from types import SimpleNamespace
from typing import Any

import pytest

from app.ai import triage
from app.ai.triage import AIBatchReview, AIFindingReview, enrich_findings, mask_for_llm
from app.models import AppInfo, Finding
from app.scoring.masvs import compute_scores

APP = AppInfo(sha256="abc", file_name="a.apk", package="com.example")


def finding(i: int, sev: str = "high", **kw: Any) -> Finding:
    base: dict[str, Any] = dict(
        id=f"f{i}",
        rule_id="R",
        title="t",
        severity=sev,
        masvs="MASVS-STORAGE-1",
        description="d",
        recommendation="r",
        snippet=f"   {i}| code",
        file="A.java",
        line=i,
    )
    base.update(kw)
    return Finding.model_validate(base)


class FakeClient:
    """Mimics client.beta.messages.parse and records every request."""

    def __init__(self, respond: Any) -> None:
        self.calls: list[dict[str, Any]] = []
        self.respond = respond
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return self.respond(kwargs)


def reviews_for_all(kwargs: Any, **overrides: Any) -> Any:
    import json

    msg = kwargs["messages"][0]["content"]
    ids = [f["id"] for f in json.loads(msg[msg.index("{") :])["findings"]]
    items = [
        AIFindingReview(
            id=i,
            explanation=f"Explained {i}",
            false_positive=False,
            confidence="high",
            fix_kotlin="val x = 1",
            **overrides,
        )
        for i in ids
    ]
    return SimpleNamespace(stop_reason="end_turn", parsed_output=AIBatchReview(reviews=items))


def test_disabled_without_credentials() -> None:
    findings = [finding(1)]
    assert enrich_findings(APP, findings, client_factory=lambda: None) == "disabled"
    assert findings[0].ai_explanation is None


def test_enriches_and_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    fake = FakeClient(reviews_for_all)
    findings = [finding(i) for i in range(32)]
    assert enrich_findings(APP, findings, client_factory=lambda: fake) == "done"
    assert len(fake.calls) == 3  # 15 + 15 + 2
    assert all(f.ai_explanation == f"Explained {f.id}" for f in findings)
    assert all(f.fix_kotlin == "val x = 1" for f in findings)
    call = fake.calls[0]
    assert call["model"] == triage.DEFAULT_MODEL
    assert call["fallbacks"] == "default" and triage.FALLBACK_BETA in call["betas"]


def test_api_failure_is_unavailable_and_report_intact() -> None:
    def boom(_: Any) -> Any:
        raise ConnectionError("down")

    findings = [finding(1)]
    assert enrich_findings(APP, findings, client_factory=lambda: FakeClient(boom)) == "unavailable"
    assert findings[0].ai_explanation is None and findings[0].description == "d"


def test_partial_failure_keeps_good_batches() -> None:
    state = {"n": 0}

    def flaky(kwargs: Any) -> Any:
        state["n"] += 1
        if state["n"] == 1:
            raise TimeoutError("slow")
        return reviews_for_all(kwargs)

    findings = [finding(i) for i in range(20)]
    fake = FakeClient(flaky)
    triage.MAX_PARALLEL_REQUESTS, old = 1, triage.MAX_PARALLEL_REQUESTS
    try:
        assert enrich_findings(APP, findings, client_factory=lambda: fake) == "done"
    finally:
        triage.MAX_PARALLEL_REQUESTS = old
    assert sum(f.ai_explanation is not None for f in findings) == 5


def test_unknown_ids_and_malformed_items_dropped() -> None:
    good = AIFindingReview(id="f1", explanation="ok", false_positive=False, confidence="high")
    invented = AIFindingReview(id="nope", explanation="x", false_positive=True, confidence="high")
    findings = [finding(1)]
    assert triage.apply_reviews(findings, [good, invented]) == 1
    assert triage._validate_reviews([{"id": "f1"}, good.model_dump()]) == [good]


def test_refusal_returns_no_reviews() -> None:
    fake = FakeClient(lambda _: SimpleNamespace(stop_reason="refusal", parsed_output=None))
    findings = [finding(1)]
    assert enrich_findings(APP, findings, client_factory=lambda: fake) == "done"
    assert findings[0].ai_explanation is None


def test_high_confidence_false_positive_stops_deducting() -> None:
    fake = FakeClient(
        lambda kw: (
            reviews_for_all(kw)
            if False
            else SimpleNamespace(
                stop_reason="end_turn",
                parsed_output=AIBatchReview(
                    reviews=[
                        AIFindingReview(
                            id="f1",
                            explanation="Just a label",
                            false_positive=True,
                            confidence="high",
                        )
                    ]
                ),
            )
        )
    )
    findings = [finding(1, sev="critical", confidence="medium")]
    enrich_findings(APP, findings, client_factory=lambda: fake)
    _, overall, _, cap = compute_scores(findings)
    assert findings[0].ai_false_positive is True and overall == 100 and cap is None


def test_secrets_masked_before_sending() -> None:
    aws = "AKIAIOSFODNN7EXAMPLE"
    snippet = f'   1| String k = "{aws}";\n   2| String password = "Dinesh@123$";\n   3| String u = "abcdEFGH1234ijklMNOP5678";'
    fake = FakeClient(reviews_for_all)
    enrich_findings(APP, [finding(1, snippet=snippet, evidence=aws)], client_factory=lambda: fake)
    sent = fake.calls[0]["messages"][0]["content"]
    for secret in (aws, "Dinesh@123$", "abcdEFGH1234ijklMNOP5678"):
        assert secret not in sent
    assert "AKIA" in sent  # first 4 chars kept for context


def test_mask_keeps_ordinary_strings() -> None:
    text = 'Log.d("tag", "clicked"); String cls = "com.example.app.MainActivity";'
    assert mask_for_llm(text) == text
