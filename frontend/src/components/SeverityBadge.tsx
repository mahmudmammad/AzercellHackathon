import type { Severity } from "../api/types";
import { SEVERITY_COLOR, SEVERITY_LABEL } from "./labels";

export function SeverityBadge({ severity }: { severity: Severity }) {
  const color = SEVERITY_COLOR[severity];
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-footnote font-semibold"
      style={{ color, backgroundColor: `${color}26` }}
    >
      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} aria-hidden />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
