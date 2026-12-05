import type { Severity } from "../api/types";

export const SEVERITY_LABEL: Record<Severity, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
  info: "Info",
};

export const SEVERITY_COLOR: Record<Severity, string> = {
  critical: "#FF453A",
  high: "#FF9F0A",
  medium: "#FFD60A",
  low: "#64D2FF",
  info: "#8E8E93",
};

/** "MASVS-STORAGE-1" -> "MASVS-STORAGE" */
export const categoryOf = (masvs: string) => masvs.split("-").slice(0, 2).join("-");

export const CATEGORY_NAME: Record<string, string> = {
  "MASVS-STORAGE": "Storage",
  "MASVS-CRYPTO": "Cryptography",
  "MASVS-NETWORK": "Network",
  "MASVS-PLATFORM": "Platform",
  "MASVS-CODE": "Code quality",
  "MASVS-RESILIENCE": "Resilience",
};

export const GRADE_COLOR: Record<string, string> = {
  A: "#30D158",
  B: "#63E6E2",
  C: "#FFD60A",
  D: "#FF9F0A",
  F: "#FF453A",
};
