// Mirrors backend/app/models.py — keep in sync.
export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type Confidence = "high" | "medium" | "low";
export type ScanState = "queued" | "running" | "done" | "failed";
export type ScanStep = "queued" | "decompiling" | "analyzing" | "scoring" | "ai_review" | "done";

export interface Finding {
  id: string;
  rule_id: string;
  title: string;
  severity: Severity;
  masvs: string;
  mastg_ref: string | null;
  file: string | null;
  line: number | null;
  snippet: string | null;
  evidence: string | null;
  description: string;
  recommendation: string;
  fix_kotlin: string | null;
  ai_explanation: string | null;
  ai_false_positive: boolean | null;
  confidence: Confidence;
}

export interface AppInfo {
  package: string | null;
  app_name: string | null;
  version_name: string | null;
  version_code: string | null;
  min_sdk: number | null;
  target_sdk: number | null;
  sha256: string;
  file_name: string;
}

export interface MasvsScore {
  category: string;
  score: number;
  findings: number;
}

export interface ScanResult {
  app: AppInfo;
  findings: Finding[];
  scores: MasvsScore[];
  overall_score: number;
  grade: string;
  cap_reason: string | null;
  warnings: string[];
  ai_status: "pending" | "done" | "unavailable" | "disabled";
  ai_reviewed: number;
  scanner_version: string;
}

export interface ScanStatus {
  id: string;
  sha256: string;
  status: ScanState;
  step: ScanStep;
  error: string | null;
  result: ScanResult | null;
  cached: boolean;
}

export const SEVERITIES: Severity[] = ["critical", "high", "medium", "low", "info"];

export interface ScanSummary {
  id: string;
  status: ScanState;
  created_at: string;
  file_name: string | null;
  app_name: string | null;
  package: string | null;
  grade: string | null;
  overall_score: number | null;
  findings: number;
  critical: number;
  high: number;
}

export interface CheckCategory {
  category: string;
  checks: number;
}
