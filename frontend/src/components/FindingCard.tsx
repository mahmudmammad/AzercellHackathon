import { useState } from "react";
import type { Finding } from "../api/types";
import { CodeSnippet, parseSnippet } from "./CodeSnippet";
import { CopyButton } from "./CopyButton";
import { SparkleIcon } from "./Icons";
import { SeverityBadge } from "./SeverityBadge";

/** The single flagged line, shown in the collapsed row so the code comes first. */
function FlaggedLine({ finding }: { finding: Finding }) {
  if (finding.snippet) {
    const hit = parseSnippet(finding.snippet).find((r) => r.no !== null && r.no === finding.line);
    if (hit) {
      return (
        <div className="mt-2.5 flex overflow-hidden rounded-lg bg-bg font-mono text-[14px] leading-[22px]">
          <span className="w-12 shrink-0 select-none bg-sev-critical/15 pr-3 text-right text-sev-critical">{hit.no}</span>
          <code className="min-w-0 flex-1 truncate bg-sev-critical/10 pl-3 pr-4 text-label">{hit.code.trim() || " "}</code>
        </div>
      );
    }
  }
  if (finding.evidence) {
    return (
      <div className="mt-2.5 truncate rounded-lg bg-bg px-3 font-mono text-[14px] leading-[22px] text-label">
        {finding.evidence}
      </div>
    );
  }
  return null;
}

/** One row in a grouped list: code first, explanation on request, then the fix. */
export function FindingCard({ finding, defaultOpen = false }: { finding: Finding; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const [explained, setExplained] = useState(false);
  const likelyFp = finding.ai_false_positive === true;
  const byClaude = Boolean(finding.ai_explanation);
  const location = finding.file ? `${finding.file}${finding.line ? `:${finding.line}` : ""}` : "Whole app";

  return (
    <li className={`border-b border-separator last:border-b-0 ${likelyFp ? "opacity-60" : ""}`}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-elevated/50"
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <SeverityBadge severity={finding.severity} />
            {likelyFp && (
              <span className="rounded-full bg-fill px-2.5 py-0.5 text-footnote font-semibold text-secondary">
                Likely false positive
              </span>
            )}
            <span className="text-headline text-label">{finding.title}</span>
          </div>
          <p className="mt-1 truncate font-mono text-footnote text-secondary">{location}</p>
          {!open && <FlaggedLine finding={finding} />}
        </div>
        <svg
          width="12" height="20" viewBox="0 0 12 20" aria-hidden
          className={`shrink-0 text-tertiary transition-transform duration-200 ${open ? "rotate-90" : ""}`}
        >
          <path d="M2 2l8 8-8 8" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {open && (
        <div className="space-y-5 px-5 pb-6">
          {/* 1. The code */}
          {finding.snippet && <CodeSnippet snippet={finding.snippet} line={finding.line} />}
          {finding.evidence && !finding.snippet && (
            <p className="rounded-group bg-bg px-4 py-3 font-mono text-subhead text-label">{finding.evidence}</p>
          )}

          {/* 2. The explanation, shown on request */}
          <div>
            <button
              type="button"
              onClick={() => setExplained((v) => !v)}
              aria-expanded={explained}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-subhead font-semibold transition-colors ${
                explained ? "bg-[#BF5AF2] text-white" : "bg-[#BF5AF2]/15 text-[#D59CF5] hover:bg-[#BF5AF2]/25"
              }`}
            >
              {byClaude ? <SparkleIcon size={16} /> : null}
              {explained ? "Hide explanation" : byClaude ? "Show Claude's explanation" : "Show explanation"}
            </button>
            {explained && (
              <div className="mt-3 rounded-group border border-[#BF5AF2]/30 bg-[#BF5AF2]/[0.07] px-4 py-3.5">
                <p className="max-w-[70ch] text-body text-label/90">{finding.ai_explanation ?? finding.description}</p>
                {byClaude && (
                  <p className="mt-2 text-footnote text-tertiary">
                    Explained by Claude. Scanner note: {finding.description}
                  </p>
                )}
              </div>
            )}
          </div>

          {/* 3. The fix */}
          <div>
            <h4 className="text-headline text-label">How to fix it</h4>
            <p className="mt-1 max-w-[70ch] text-body text-secondary">{finding.recommendation}</p>
          </div>

          {finding.fix_kotlin && (
            <div className="rounded-group bg-elevated">
              <div className="flex items-center justify-between border-b border-separator px-4 py-2">
                <span className="text-subhead text-secondary">Kotlin</span>
                <CopyButton text={finding.fix_kotlin} />
              </div>
              <pre className="overflow-x-auto px-4 py-3 font-mono text-[14px] leading-[22px] text-label">
                {finding.fix_kotlin}
              </pre>
            </div>
          )}

          <p className="text-footnote text-tertiary">
            {finding.masvs}
            {finding.mastg_ref ? `, ${finding.mastg_ref}` : ""}
            {`, rule ${finding.rule_id}, ${finding.confidence} confidence`}
          </p>
        </div>
      )}
    </li>
  );
}
