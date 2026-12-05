"""AI review: plain-language explanations, false-positive triage and Kotlin fixes.

Design rules (see CLAUDE.md -> AI layer):
- Findings are sent in batches (~15 per request), only the snippet around each finding.
- Secrets are masked before anything leaves the machine (first 4 + last 4 chars kept).
- The LLM reply is validated with Pydantic; unknown ids and malformed items are dropped.
- Any failure leaves the report usable: findings keep their rule-based text.
"""

import json
import logging
import os
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from app.analyzers.base import mask_secret, shannon_entropy
from app.models import AppInfo, Finding

log = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-5"
BATCH_SIZE = 15
MAX_PARALLEL_REQUESTS = 3
REQUEST_TIMEOUT_S = 90.0
FALLBACK_BETA = "server-side-fallback-2026-07-01"

AIStatus = Literal["done", "unavailable", "disabled"]


# ---------- LLM output schema ----------


class AIFindingReview(BaseModel):
    id: str
    explanation: str = Field(description="2-4 plain-language sentences for an Android developer")
    false_positive: bool
    confidence: Literal["high", "medium", "low"]
    fix_kotlin: str | None = Field(
        default=None, description="Idiomatic Kotlin fix for this exact code, or null"
    )


class AIBatchReview(BaseModel):
    reviews: list[AIFindingReview]


# ---------- Secret masking for prompts ----------

# Known token shapes, plus key=value style assignments.
_SECRET_PATTERNS = [
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,72}"),
    re.compile(r"(?:sk|rk|pk)_(?:live|test)_[0-9A-Za-z]{20,}"),
    re.compile(r"gh[pousr]_[0-9A-Za-z]{36}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]
_ASSIGNED_SECRET = re.compile(
    r'((?:password|passwd|pwd|secret|api_?key|token|key|pin)\w*\s*[=:]\s*")([^"]{4,})(")',
    re.IGNORECASE,
)
_QUOTED = re.compile(r'"([^"\s]{16,})"')


def mask_for_llm(text: str | None) -> str | None:
    """Mask anything that looks like a secret. Applied to every string sent to the LLM."""
    if not text:
        return text
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda m: mask_secret(m.group(0)), text)
    text = _ASSIGNED_SECRET.sub(lambda m: m.group(1) + mask_secret(m.group(2)) + m.group(3), text)

    def _maybe_mask(m: re.Match[str]) -> str:
        value = m.group(1)
        looks_like_path = "/" in value or value.count(".") >= 2
        if not looks_like_path and shannon_entropy(value) >= 4.0:
            return f'"{mask_secret(value)}"'
        return m.group(0)

    return _QUOTED.sub(_maybe_mask, text)


# ---------- Prompt ----------

SYSTEM_PROMPT = """You review findings from a static security scanner for Android apps (APK files).
The person reading your output is an Android developer who is not a security expert.

For every finding you receive, return one review with the same id:
- explanation: 2-4 sentences in plain language. Say what the problem is in THIS code, what an
  attacker could realistically do with it, and how serious it is. No jargon without a short
  explanation, no generic filler.
- false_positive: true only if the snippet shows the finding does not apply (for example the
  "password" is a UI label or a preference key name rather than a credential, the code is
  test or library code, or the value is clearly not secret).
- confidence: how sure you are about the false_positive decision (high, medium, low).
- fix_kotlin: a short, idiomatic Kotlin fix tailored to this code (Android Keystore,
  EncryptedSharedPreferences or DataStore, OkHttp CertificatePinner, parameterized queries,
  android:exported="false", FLAG_SECURE, ...). Use null if no code change makes sense.

Scanned code is decompiled from an APK, so names may be obfuscated. Secret values are
masked with asterisks on purpose; never ask for or guess the real values."""


def _finding_payload(f: Finding) -> dict[str, Any]:
    return {
        "id": f.id,
        "rule": f.rule_id,
        "title": f.title,
        "severity": f.severity,
        "masvs": f.masvs,
        "location": f"{f.file}:{f.line}" if f.file else "whole app",
        "snippet": mask_for_llm(f.snippet),
        "evidence": mask_for_llm(f.evidence),
        "scanner_description": f.description,
    }


def build_user_message(app: AppInfo, batch: list[Finding]) -> str:
    context = {
        "app": {"package": app.package, "min_sdk": app.min_sdk, "target_sdk": app.target_sdk},
        "findings": [_finding_payload(f) for f in batch],
    }
    return "Review these findings and return one review per id.\n\n" + json.dumps(
        context, indent=1, ensure_ascii=False
    )


# ---------- Client ----------


# anthropic.Anthropic in production, a fake with .beta.messages.parse in tests
MessagesClient = Any


def make_client() -> MessagesClient | None:
    """Build a client from env, or None when no credentials are configured."""
    api_key = os.getenv("ANTHROPIC_API_KEY") or None
    auth_token = os.getenv("ANTHROPIC_AUTH_TOKEN") or None
    if not api_key and not auth_token:
        return None
    import anthropic  # imported lazily so the scanner runs without the package

    return anthropic.Anthropic(
        api_key=api_key,
        auth_token=auth_token,
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
        timeout=REQUEST_TIMEOUT_S,
        max_retries=2,
    )


def _review_batch(
    client: MessagesClient, model: str, app: AppInfo, batch: list[Finding]
) -> list[AIFindingReview]:
    response = client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_user_message(app, batch)}],
        output_format=AIBatchReview,
        output_config={"effort": "medium"},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        log.warning("AI review refused for a batch of %d findings", len(batch))
        return []
    if response.stop_reason == "max_tokens":
        log.warning("AI review hit max_tokens for a batch of %d findings", len(batch))
        return []
    parsed = response.parsed_output
    if parsed is None:
        return []
    return list(parsed.reviews)


def _validate_reviews(raw: list[Any]) -> list[AIFindingReview]:
    """Keep well-formed reviews, drop the rest (defensive: the SDK already validates)."""
    out: list[AIFindingReview] = []
    for item in raw:
        try:
            out.append(
                item if isinstance(item, AIFindingReview) else AIFindingReview.model_validate(item)
            )
        except ValidationError:
            log.warning("Dropping malformed AI review item")
    return out


def apply_reviews(findings: list[Finding], reviews: list[AIFindingReview]) -> int:
    """Merge reviews into findings in place. Returns how many findings were enriched."""
    by_id = {f.id: f for f in findings}
    applied = 0
    for r in reviews:
        f = by_id.get(r.id)
        if f is None:  # the model invented or mangled an id
            continue
        f.ai_explanation = r.explanation.strip() or None
        f.ai_false_positive = r.false_positive
        if r.false_positive:
            # Scoring skips false positives only when the AI is highly confident
            f.confidence = r.confidence
        if r.fix_kotlin and r.fix_kotlin.strip():
            f.fix_kotlin = r.fix_kotlin.strip()
        applied += 1
    return applied


def enrich_findings(
    app: AppInfo,
    findings: list[Finding],
    client_factory: Callable[[], MessagesClient | None] = make_client,
) -> AIStatus:
    """Enrich findings in place. Never raises."""
    if not findings:
        return "done"
    try:
        client = client_factory()
    except Exception:
        log.exception("Could not create AI client")
        return "unavailable"
    if client is None:
        return "disabled"

    model = os.getenv("ANTHROPIC_MODEL") or DEFAULT_MODEL
    batches = [findings[i : i + BATCH_SIZE] for i in range(0, len(findings), BATCH_SIZE)]

    def run(batch: list[Finding]) -> list[AIFindingReview] | None:
        try:
            return _validate_reviews(_review_batch(client, model, app, batch))
        except Exception as e:  # API down, timeout, auth, bad JSON: report still works
            log.warning("AI review batch failed: %s: %s", type(e).__name__, str(e)[:200])
            return None

    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_REQUESTS) as pool:
        results = list(pool.map(run, batches))

    succeeded = [r for r in results if r is not None]
    if not succeeded:
        return "unavailable"
    applied = apply_reviews(findings, [r for batch in succeeded for r in batch])
    log.info(
        "AI reviewed %d/%d findings (%d/%d batches ok)",
        applied,
        len(findings),
        len(succeeded),
        len(batches),
    )
    return "done"
