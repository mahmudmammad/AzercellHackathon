import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { ScanResult, ScanSummary } from "../api/types";
import { downloadJson, EXPORT_FORMATS } from "../components/exportReport";
import { GradeBadge } from "../components/GradeBadge";
import { goTo } from "../router";

/** Export a finished scan as PDF, HTML or JSON. `scanId` comes from "#/export/<id>". */
export function ExportPage({ scanId, scans }: { scanId: string | null; scans: ScanSummary[] }) {
  const finished = scans.filter((s) => s.status === "done");
  const selectedId = scanId ?? finished[0]?.id ?? null;
  const [loaded, setLoaded] = useState<{ id: string; result: ScanResult } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    api.getScan(selectedId)
      .then((s) => {
        if (cancelled) return;
        if (s.status === "done" && s.result) {
          setLoaded({ id: selectedId, result: s.result });
          setError(null);
        } else {
          setError("This scan hasn't finished yet.");
        }
      })
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : "Couldn't load this scan."));
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const result = loaded?.id === selectedId ? loaded.result : null;
  const options = finished.some((s) => s.id === selectedId) || !selectedId
    ? finished
    : [{ id: selectedId, app_name: result?.app.app_name ?? "Selected scan" } as ScanSummary, ...finished];

  return (
    <div className="pt-8 lg:pt-12">
      <h1 className="text-large-title sm:text-[44px] sm:leading-[52px]">Export</h1>
      <p className="mt-2 text-body text-secondary">
        Download a report to share outside Panopticon. Secret values stay masked in every format.
      </p>

      {!selectedId ? (
        <div className="mt-10 rounded-sheet bg-group px-6 py-14 text-center">
          <p className="text-title-2">Nothing to export yet</p>
          <p className="mt-2 text-body text-secondary">Finish a scan first, then export its report here.</p>
          <a href="#/" className="mt-6 inline-block rounded-full bg-tint px-6 py-2.5 text-headline text-white hover:bg-[#409CFF]">
            Start a scan
          </a>
        </div>
      ) : (
        <>
          <section className="mt-8 flex flex-wrap items-center gap-4 rounded-group bg-group px-5 py-4" aria-label="Report to export">
            <GradeBadge grade={result?.grade ?? null} size={44} />
            <div className="min-w-0 flex-1 basis-56">
              <p className="truncate text-headline">{result ? result.app.app_name ?? result.app.file_name : "Loading…"}</p>
              <p className="truncate text-subhead text-secondary">
                {result ? `${result.app.package ?? "Unknown package"} · ${result.findings.length} findings` : " "}
              </p>
            </div>
            <label className="flex items-center gap-2 text-subhead text-secondary">
              Report
              <select value={selectedId} onChange={(e) => goTo(`/export/${e.target.value}`)}
                className="max-w-[260px] rounded-lg bg-fill px-3 py-1.5 text-callout text-label">
                {options.map((s) => (
                  <option key={s.id} value={s.id}>{s.app_name ?? s.file_name ?? s.id}</option>
                ))}
              </select>
            </label>
          </section>

          {error && <p className="mt-3 px-5 text-footnote text-sev-critical">{error}</p>}
          {result?.ai_status === "pending" && (
            <p className="mt-3 px-5 text-footnote text-sev-medium">
              Claude is still reviewing this scan. Export after it finishes to include its explanations.
            </p>
          )}

          <ul className="mt-6 overflow-hidden rounded-group bg-group">
            {EXPORT_FORMATS.map((fmt) => {
              const disabled = !result;
              const cls = `shrink-0 rounded-full px-5 py-2 text-subhead font-medium ${
                fmt.primary ? "bg-tint text-white hover:opacity-90" : "bg-fill text-tint hover:bg-elevated"
              } ${disabled ? "pointer-events-none opacity-40" : ""}`;
              const action = `Download ${fmt.label}`;
              return (
                <li key={fmt.format} className="flex flex-wrap items-center gap-4 border-b border-separator px-5 py-5 last:border-b-0">
                  <span aria-hidden className="flex h-12 w-12 shrink-0 items-center justify-center rounded-[12px] text-footnote font-bold text-white"
                    style={{ background: fmt.color }}>
                    {fmt.label}
                  </span>
                  <div className="min-w-0 flex-1 basis-56">
                    <h2 className="text-headline">{fmt.title}</h2>
                    <p className="text-subhead text-secondary">{fmt.description}</p>
                  </div>
                  {fmt.format === "json" ? (
                    <button type="button" disabled={disabled} onClick={() => result && downloadJson(result)} className={cls}>
                      {action}
                    </button>
                  ) : (
                    <a href={api.reportUrl(selectedId, fmt.format)} download aria-disabled={disabled} className={cls}>
                      {action}
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}
