import { useEffect, useState } from "react";
import { GRADE_COLOR } from "./labels";

/** Activity-style ring. Fills once on mount — the report's single orchestrated moment. */
export function ScoreRing({ score, grade, size = 220 }: { score: number; grade: string; size?: number }) {
  const stroke = 22;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const color = GRADE_COLOR[grade] ?? "#8E8E93";
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    // Start after first paint so the stroke animates from empty to the score
    const id = window.setTimeout(() => setProgress(score / 100), 80);
    return () => window.clearTimeout(id);
  }, [score]);

  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={`${color}33`} strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - progress)}
          className="ring-fill"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[88px] font-bold leading-none tracking-tight" style={{ color }}>
          {grade}
        </span>
        <span className="mt-1 text-headline text-secondary">{score} of 100</span>
      </div>
    </div>
  );
}
