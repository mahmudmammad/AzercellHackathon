import type { ScanResult } from "../api/types";

/** Save the scan result as a JSON file (built in the browser; the server isn't needed). */
export function downloadJson(result: ScanResult) {
  const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `panopticon-${result.app.package ?? result.app.sha256.slice(0, 12)}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

export const EXPORT_FORMATS = [
  {
    format: "pdf", label: "PDF", title: "PDF report", color: "#FF453A", primary: true,
    description: "Print-ready A4 document with the grade, scores and every finding with its fix. For managers, auditors and judges.",
  },
  {
    format: "html", label: "HTML", title: "HTML report", color: "#0A84FF", primary: false,
    description: "The same report as one self-contained web page. Opens offline, and works as a CI build artifact.",
  },
  {
    format: "json", label: "JSON", title: "JSON data", color: "#8E8E93", primary: false,
    description: "The raw scan result with every field, for scripts, dashboards and other tools.",
  },
] as const;
