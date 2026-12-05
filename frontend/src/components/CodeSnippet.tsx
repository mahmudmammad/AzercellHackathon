/** Splits a backend snippet ("  123| code") into numbered rows. */
export function parseSnippet(snippet: string): { no: number | null; code: string }[] {
  return snippet.split("\n").map((raw) => {
    const m = raw.match(/^\s*(\d+)\| ?(.*)$/);
    return m ? { no: Number(m[1]), code: m[2] } : { no: null, code: raw };
  });
}

/** Renders a backend snippet and highlights the finding's line. */
export function CodeSnippet({ snippet, line }: { snippet: string; line: number | null }) {
  const rows = parseSnippet(snippet);
  return (
    <pre className="overflow-x-auto rounded-group bg-bg py-3 font-mono text-[14px] leading-[22px]">
      {rows.map((r, i) => {
        const hit = r.no !== null && r.no === line;
        return (
          <div key={i} className={`flex px-4 ${hit ? "bg-sev-critical/15" : ""}`}>
            <span className={`w-12 shrink-0 select-none pr-4 text-right ${hit ? "text-sev-critical" : "text-tertiary"}`}>
              {r.no ?? ""}
            </span>
            <code className={hit ? "text-label" : "text-secondary"}>{r.code || " "}</code>
          </div>
        );
      })}
    </pre>
  );
}
