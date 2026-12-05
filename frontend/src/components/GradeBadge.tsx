import { GRADE_COLOR } from "./labels";

/** Compact grade disc used in lists and the sidebar. */
export function GradeBadge({ grade, size = 28 }: { grade: string | null; size?: number }) {
  const color = grade ? GRADE_COLOR[grade] ?? "#8E8E93" : "#8E8E93";
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center rounded-full font-bold"
      style={{ width: size, height: size, fontSize: size * 0.5, color, backgroundColor: `${color}2E` }}
      aria-label={grade ? `Grade ${grade}` : "Scanning"}
    >
      {grade ?? "…"}
    </span>
  );
}
