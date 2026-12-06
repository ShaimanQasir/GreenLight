import {
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import type { DimensionScore } from "../../types/domain";

interface Props {
  titleA: string;
  scoresA: DimensionScore[];
  titleB?: string;
  scoresB?: DimensionScore[];
}

export function RadarComparison({ titleA, scoresA, titleB, scoresB }: Props) {
  const data = scoresA.map((s) => {
    const matchB = scoresB?.find((b) => b.dimension === s.dimension);
    return {
      dimension: s.dimension.replace("_", " "),
      A: s.score,
      B: matchB?.score ?? 0,
    };
  });

  return (
    <div className="obsidian-card rounded-3xl p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-extrabold text-white">Six-Factor Radar Comparison</h3>
          <p className="text-[11px] text-[#8f96b8] mt-0.5">
            Multi-series dimension overlay across demand, differentiation, and execution fit.
          </p>
        </div>
        <div className="flex gap-3 text-xs">
          <span className="inline-flex items-center gap-1.5 font-semibold text-[#60a5fa]">
            <span className="w-2 h-2 rounded-full bg-[#3b82f6]" aria-hidden="true" />
            {titleA}
          </span>
          {titleB && (
            <span className="inline-flex items-center gap-1.5 font-semibold text-[#34d399]">
              <span className="w-2 h-2 rounded-full bg-[#34d399]" aria-hidden="true" />
              {titleB}
            </span>
          )}
        </div>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={data}>
            <PolarGrid stroke="rgba(96,165,250,0.22)" />
            <PolarAngleAxis dataKey="dimension" tick={{ fill: "#cbd0ee", fontSize: 11 }} />
            <Radar
              name={titleA}
              dataKey="A"
              stroke="#3b82f6"
              fill="#3b82f6"
              fillOpacity={0.5}
            />
            {titleB && (
              <Radar
                name={titleB}
                dataKey="B"
                stroke="#34d399"
                fill="#34d399"
                fillOpacity={0.34}
              />
            )}
            <Tooltip
              cursor={false}
              contentStyle={{
                backgroundColor: "#090c1a",
                border: "1px solid rgba(96,165,250,0.45)",
                borderRadius: "12px",
                fontSize: "12px",
                color: "#fff",
              }}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      {/* Keyboard-Accessible Table Fallback */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead>
            <tr className="border-b border-[var(--border)] text-[#8f96b8]">
              <th className="py-1.5">Dimension</th>
              <th className="py-1.5">{titleA}</th>
              {titleB && <th className="py-1.5">{titleB}</th>}
            </tr>
          </thead>
          <tbody className="font-mono text-[#e0e4ff]">
            {data.map((row) => (
              <tr key={row.dimension} className="border-b border-[var(--border)]/50">
                <td className="py-1.5 font-sans capitalize">{row.dimension}</td>
                <td className="py-1.5 font-bold">{row.A.toFixed(1)}</td>
                {titleB && <td className="py-1.5 font-bold">{row.B.toFixed(1)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
