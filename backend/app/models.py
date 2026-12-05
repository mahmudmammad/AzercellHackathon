"""Pydantic models shared across modules (mirrored in frontend/src/api/types.ts)."""

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "high", "medium", "low", "info"]
Confidence = Literal["high", "medium", "low"]
ScanState = Literal["queued", "running", "done", "failed"]
ScanStep = Literal["queued", "decompiling", "analyzing", "scoring", "ai_review", "done"]


class Finding(BaseModel):
    id: str
    rule_id: str
    title: str
    severity: Severity
    masvs: str
    mastg_ref: str | None = None
    file: str | None = None
    line: int | None = None
    snippet: str | None = None
    evidence: str | None = None
    description: str
    recommendation: str
    fix_kotlin: str | None = None
    ai_explanation: str | None = None
    ai_false_positive: bool | None = None
    confidence: Confidence = "medium"


class AppInfo(BaseModel):
    package: str | None = None
    app_name: str | None = None
    version_name: str | None = None
    version_code: str | None = None
    min_sdk: int | None = None
    target_sdk: int | None = None
    sha256: str
    file_name: str


class MasvsScore(BaseModel):
    category: str  # e.g. "MASVS-STORAGE"
    score: int
    findings: int


class ScanResult(BaseModel):
    app: AppInfo
    findings: list[Finding] = Field(default_factory=list)
    scores: list[MasvsScore] = Field(default_factory=list)
    overall_score: int = 100
    grade: str = "A"
    cap_reason: str | None = None  # why the overall score was limited, if it was
    warnings: list[str] = Field(default_factory=list)
    ai_status: Literal["pending", "done", "unavailable", "disabled"] = "disabled"
    ai_reviewed: int = 0  # findings that got an AI explanation
    scanner_version: str = ""  # rules/analyzers fingerprint; cache is reused only on a match


class ScanSummary(BaseModel):
    id: str
    status: ScanState
    created_at: str
    file_name: str | None = None
    app_name: str | None = None
    package: str | None = None
    grade: str | None = None
    overall_score: int | None = None
    findings: int = 0
    critical: int = 0
    high: int = 0


class CheckCategory(BaseModel):
    category: str
    checks: int


class ScanStatus(BaseModel):
    id: str
    sha256: str
    status: ScanState
    step: ScanStep
    error: str | None = None
    result: ScanResult | None = None
    cached: bool = False
