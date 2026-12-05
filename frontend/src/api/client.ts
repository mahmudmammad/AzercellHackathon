import type { CheckCategory, ScanStatus, ScanSummary } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch {
    throw new Error("Can't reach the scanner. Check that the backend is running on port 8000.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed with status ${res.status}.`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  uploadApk(file: File): Promise<ScanStatus> {
    const form = new FormData();
    form.append("file", file);
    return request("/api/scans", { method: "POST", body: form });
  },
  scanSample(name: string): Promise<ScanStatus> {
    return request(`/api/samples/${encodeURIComponent(name)}/scan`, { method: "POST" });
  },
  listSamples(): Promise<string[]> {
    return request("/api/samples");
  },
  listScans(limit = 20): Promise<ScanSummary[]> {
    return request(`/api/scans?limit=${limit}`);
  },
  listChecks(): Promise<CheckCategory[]> {
    return request("/api/checks");
  },
  health(): Promise<{ status: string }> {
    return request("/api/health");
  },
  getScan(id: string): Promise<ScanStatus> {
    return request(`/api/scans/${encodeURIComponent(id)}`);
  },
  /** Download URL for the server-rendered report (served as an attachment). */
  reportUrl(id: string, format: "pdf" | "html"): string {
    const base = `/api/scans/${encodeURIComponent(id)}/report.${format}`;
    return format === "html" ? `${base}?download=1` : base;
  },
};
