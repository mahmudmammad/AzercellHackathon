import { useMemo, useState } from "react";
import type { ScanResult, Severity } from "../api/types";
import { SEVERITIES } from "../api/types";
import { FindingCard } from "../components/FindingCard";
import { CategoryIcon, ExportIcon, InfoIcon, SparkleIcon } from "../components/Icons";
import { CATEGORY_NAME, categoryOf, GRADE_COLOR, SEVERITY_COLOR, SEVERITY_LABEL } from "../components/labels";
import { RadarChart } from "../components/RadarChart";
import { ScoreRing } from "../components/ScoreRing";
import { SegmentedControl } from "../components/SegmentedControl";

type Filter = "all" | Severity;

const VERDICT: Record<string, string> = {
  A: "Few issues found. Keep it that way with a scan on every build.",
  B: "Mostly solid, with a few issues worth fixing before release.",
  C: "Several issues put user data at risk. Fix the critical and high ones first.",
  D: "Serious issues put user data at risk. Fix the critical and high ones first.",
  F: "Critical issues expose user data. This build shouldn't ship as is.",
};

function AiStatus({ result }: { result: ScanResult }) {
  if (result.ai_status === "disabled") return null;
  const fps = result.findings.filter((f) => f.ai_false_positive).length;
  const content = {
    pending: {
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" className="spinner shrink-0" aria-hidden>
          <circle cx="12" cy="12" r="9.5" fill="none" stroke="rgba(235,235,245,0.18)" strokeWidth="3" />
          <path d="M12 2.5a9.5 9.5 0 019.5 9.5" fill="none" stroke="#BF5AF2" strokeWidth="3" strokeLinecap="round" />
        </svg>
      ),
      text: "Claude is reviewing the findings. Plain-language explanations and tailored Kotlin fixes will appear here in about a minute.",
    },
    done: {
      icon: <SparkleIcon size={18} className="shrink-0 text-[#BF5AF2]" />,
      text: `Reviewed by Claude: ${result.ai_reviewed} of ${result.findings.length} findings explained${
        fps ? `, ${fps} marked as likely false ${fps === 1 ? "positive" : "positives"}` : ""
      }. Open a finding and choose “Show Claude's explanation” to read it.`,
    },
    unavailable: {
      icon: <InfoIcon size={18} className="shrink-0 text-sev-high" />,
      text: "AI unavailable. Showing the scanner's own explanations and fixes.",
    },
  }[result.ai_status];
  return (
    <div role="status" className="mt-6 flex items-center gap-3 rounded-group bg-group px-4 py-3 text-callout text-secondary">
      {content.icon}
      <span>{content.text}</span>
    </div>
  );
}

export function ReportPage({ scanId, result }: { scanId: string; result: ScanResult }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [expandAll, setExpandAll] = useState(false);
  const { app, findings } = result;

  const counts = useMemo(() => {
    const c: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0, info: 0 };
    findings.forEach((f) => c[f.severity]++);
    return c;
  }, [findings]);

  const groups = useMemo(() => {
    const visible = filter === "all" ? findings : findings.filter((f) => f.severity === filter);
    const order = result.scores.map((s) => s.category);
    const map = new Map<string, typeof findings>();
    visible.forEach((f) => {
      const cat = categoryOf(f.masvs);
      map.set(cat, [...(map.get(cat) ?? []), f]);
    });
    // Likely false positives go last within each category; otherwise keep severity order
    map.forEach((items, cat) =>
      map.set(cat, [...items].sort((a, b) => Number(!!a.ai_false_positive) - Number(!!b.ai_false_positive))),
    );
    return [...map.entries()].sort(([a], [b]) => order.indexOf(a) - order.indexOf(b));
  }, [findings, filter, result.scores]);

  const filterOptions = [
    { value: "all" as Filter, label: `All ${findings.length}` },
    ...SEVERITIES.filter((s) => counts[s] > 0).map((s) => ({
      value: s as Filter,
      label: `${SEVERITY_LABEL[s]} ${counts[s]}`,
    })),
  ];

  return (
    <div className="pt-8 lg:pt-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-large-title sm:text-[44px] sm:leading-[52px]">{app.app_name ?? app.file_name}</h1>
          <p className="mt-1 truncate text-body text-secondary">{app.package ?? "Unknown package"}</p>
        </div>
        <a href={`#/export/${scanId}`}
          className="flex items-center gap-2 rounded-full bg-fill px-5 py-2 text-subhead font-medium text-tint hover:bg-elevated">
          <ExportIcon size={18} />
          Export
        </a>
      </div>

      <AiStatus result={result} />

      <section id="overview" className="mt-8 scroll-mt-20 grid gap-6 rounded-sheet bg-group p-6 sm:p-8 md:grid-cols-[auto_1fr] md:items-center">
        <div className="flex flex-col items-center gap-4 md:items-start">
          <ScoreRing score={result.overall_score} grade={result.grade} />
          <div className="max-w-[30ch] text-center md:text-left">
            {result.cap_reason && (
              <p className="text-callout font-semibold" style={{ color: GRADE_COLOR[result.grade] }}>{result.cap_reason}</p>
            )}
            <p className="mt-0.5 text-callout text-secondary">{VERDICT[result.grade]}</p>
          </div>
          <dl className="grid w-full max-w-[300px] grid-cols-3 gap-2">
            {(["critical", "high", "medium"] as Severity[]).map((s) => (
              <div key={s} className="rounded-group bg-elevated px-3 py-2.5 text-center md:text-left">
                <dd className="text-title-2" style={{ color: counts[s] ? SEVERITY_COLOR[s] : undefined }}>{counts[s]}</dd>
                <dt className="text-footnote text-secondary">{SEVERITY_LABEL[s]}</dt>
              </div>
            ))}
          </dl>
        </div>
        <RadarChart scores={result.scores} />
      </section>

      <section className="mt-10">
        <h2 className="sr-only">Filter by severity</h2>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SegmentedControl label="Filter by severity" options={filterOptions} value={filter} onChange={setFilter} />
          <button type="button" onClick={() => setExpandAll((v) => !v)} aria-pressed={expandAll}
            className="rounded-full bg-fill px-4 py-1.5 text-subhead font-medium text-tint hover:bg-elevated">
            {expandAll ? "Collapse all" : "Expand all"}
          </button>
        </div>
      </section>

      {groups.length === 0 && (
        <p className="mt-10 text-body text-secondary">No findings at this severity.</p>
      )}

      {groups.map(([cat, items]) => {
        const score = result.scores.find((s) => s.category === cat)?.score;
        return (
          <section key={cat} id={cat} className="mt-10 scroll-mt-20">
            <div className="flex items-baseline justify-between px-5">
              <h2 className="flex items-center gap-3 text-title-2">
                <CategoryIcon category={cat} size={30} />
                {CATEGORY_NAME[cat] ?? cat}
              </h2>
              {score !== undefined && <span className="text-callout text-secondary">{score} of 100</span>}
            </div>
            <ul className="mt-3 overflow-hidden rounded-group bg-group">
              {items.map((f) => <FindingCard key={`${f.id}-${expandAll}`} finding={f} defaultOpen={expandAll} />)}
            </ul>
          </section>
        );
      })}

      <section id="about" className="mt-14 scroll-mt-20">
        <h2 className="px-5 text-title-2">About this build</h2>
        <dl className="mt-3 overflow-hidden rounded-group bg-group">
          {[
            ["File", app.file_name],
            ["Version", [app.version_name, app.version_code && `(${app.version_code})`].filter(Boolean).join(" ") || "Unknown"],
            ["Minimum Android SDK", app.min_sdk?.toString() ?? "Unknown"],
            ["Target SDK", app.target_sdk?.toString() ?? "Unknown"],
            ["SHA-256", app.sha256],
          ].map(([k, v]) => (
            <div key={k} className="flex flex-wrap justify-between gap-x-6 gap-y-1 border-b border-separator px-5 py-3.5 last:border-b-0">
              <dt className="text-body">{k}</dt>
              <dd className={`min-w-0 break-all text-body text-secondary ${k === "SHA-256" ? "font-mono text-subhead" : ""}`}>{v}</dd>
            </div>
          ))}
        </dl>
        {result.warnings.length > 0 && (
          <p className="mt-3 px-5 text-footnote text-sev-high">Partial scan: {result.warnings.join(" ")}</p>
        )}
      </section>
    </div>
  );
}
