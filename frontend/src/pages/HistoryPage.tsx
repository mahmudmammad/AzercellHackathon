import type { ScanSummary } from "../api/types";
import { GradeBadge } from "../components/GradeBadge";
import { ChevronRight } from "../components/Icons";
import { timeAgo } from "../components/time";

export function HistoryPage({ scans }: { scans: ScanSummary[] }) {
  return (
    <div className="pt-8 lg:pt-12">
      <h1 className="text-large-title sm:text-[44px] sm:leading-[52px]">History</h1>
      <p className="mt-2 text-body text-secondary">
        Your past scans. Scanning the same APK again opens its saved report.
      </p>

      {scans.length === 0 ? (
        <div className="mt-10 rounded-sheet bg-group px-6 py-14 text-center">
          <p className="text-title-2">No scans yet</p>
          <p className="mt-2 text-body text-secondary">Upload an APK or try a sample app to see its report here.</p>
          <a href="#/" className="mt-6 inline-block rounded-full bg-tint px-6 py-2.5 text-headline text-white hover:bg-[#409CFF]">
            Start a scan
          </a>
        </div>
      ) : (
        <ul className="mt-8 overflow-hidden rounded-group bg-group">
          {scans.map((s) => (
            <li key={s.id} className="border-b border-separator last:border-b-0">
              <a href={`#/scan/${s.id}`} className="flex items-center gap-4 px-5 py-4 hover:bg-elevated/50">
                <GradeBadge grade={s.grade} size={44} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-headline">{s.app_name ?? s.file_name ?? "Scanning…"}</p>
                  <p className="truncate text-subhead text-secondary">{s.package ?? s.file_name}</p>
                </div>
                <div className="hidden text-right sm:block">
                  <p className="text-callout">
                    {s.findings} findings
                  </p>
                  <p className="text-footnote text-secondary">
                    {s.critical > 0 && <span className="text-sev-critical">{s.critical} critical</span>}
                    {s.critical > 0 && s.high > 0 && ", "}
                    {s.high > 0 && <span className="text-sev-high">{s.high} high</span>}
                    {s.critical + s.high === 0 && "No critical or high"}
                  </p>
                </div>
                <span className="hidden w-24 text-right text-footnote text-secondary md:block">{timeAgo(s.created_at)}</span>
                <ChevronRight size={18} className="shrink-0 text-tertiary" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
