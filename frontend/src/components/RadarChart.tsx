import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart as RChart, ResponsiveContainer } from "recharts";
import type { MasvsScore } from "../api/types";
import { CATEGORY_NAME } from "./labels";

export function RadarChart({ scores }: { scores: MasvsScore[] }) {
  const data = scores.map((s) => ({ name: CATEGORY_NAME[s.category] ?? s.category, score: s.score }));
  return (
    <div className="h-[340px] w-full" role="img" aria-label={`MASVS scores: ${data.map((d) => `${d.name} ${d.score}`).join(", ")}`}>
      <ResponsiveContainer>
        <RChart data={data} outerRadius="72%">
          <PolarGrid stroke="rgba(84,84,88,0.6)" />
          <PolarAngleAxis dataKey="name" tick={{ fill: "rgba(235,235,245,0.75)", fontSize: 15 }} />
          <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
          <Radar dataKey="score" stroke="#0A84FF" strokeWidth={2.5} fill="#0A84FF" fillOpacity={0.28} isAnimationActive={false} />
        </RChart>
      </ResponsiveContainer>
    </div>
  );
}
