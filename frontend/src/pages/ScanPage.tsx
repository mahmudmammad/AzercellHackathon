import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { ScanResult, ScanStatus } from "../api/types";
import { ProgressPage } from "./ProgressPage";
import { ReportPage } from "./ReportPage";

/** Polls the scan every second until it finishes, then shows the report. */
export function ScanPage({ scanId, onReport }: { scanId: string; onReport: (r: ScanResult | null) => void }) {
  const [scan, setScan] = useState<ScanStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: number | undefined;
    let cancelled = false;
    const poll = async () => {
      try {
        const s = await api.getScan(scanId);
        if (cancelled) return;
        setScan(s);
        setError(null);
        if (s.status === "queued" || s.status === "running") timer = window.setTimeout(poll, 1000);
        else if (s.result?.ai_status === "pending") timer = window.setTimeout(poll, 2000);
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "Couldn't load this scan.");
        timer = window.setTimeout(poll, 2000);
      }
    };
    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [scanId]);

  const result = scan?.status === "done" ? scan.result : null;
  useEffect(() => {
    onReport(result);
  }, [result, onReport]);

  if (scan?.status === "done" && scan.result) return <ReportPage scanId={scanId} result={scan.result} />;
  return <ProgressPage scan={scan} error={error} />;
}
