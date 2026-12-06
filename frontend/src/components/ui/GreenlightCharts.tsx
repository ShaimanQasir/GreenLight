import { useId, useMemo, useState, type ReactNode } from "react";
import { TrendingUp } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Label,
  LabelList,
  Legend,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  RadialBar,
  RadialBarChart,
  ResponsiveContainer,
  Sector,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { PieSectorDataItem } from "recharts/types/polar/Pie";
import { ObsidianSelect, type ObsidianSelectOption } from "./ObsidianSelect";

const TOOLTIP_STYLE = {
  backgroundColor: "#090c1a",
  border: "1px solid rgba(96, 165, 250, 0.45)",
  borderRadius: "12px",
  fontSize: "12px",
  color: "#f4f6ff",
  boxShadow: "0 14px 32px -12px rgba(0,0,0,0.9), 0 0 16px -4px rgba(59,130,246,0.35)",
};

interface ChartCardProps {
  title: string;
  description?: string;
  badge?: ReactNode;
  footerTitle?: string;
  footerSubtitle?: string;
  className?: string;
  children: ReactNode;
}

function ChartCardShell({
  title,
  description,
  badge,
  footerTitle,
  footerSubtitle,
  className = "",
  children,
}: ChartCardProps) {
  return (
    <div className={`obsidian-card rounded-3xl p-5 flex flex-col justify-between gap-3 ${className}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-sm font-extrabold text-white truncate">{title}</h3>
          {description && <p className="text-[11px] text-[#8f96b8] mt-0.5 truncate">{description}</p>}
        </div>
        {badge && <div className="shrink-0">{badge}</div>}
      </div>

      {children}

      {(footerTitle || footerSubtitle) && (
        <div className="pt-2 border-t border-[var(--border)] flex flex-col gap-0.5 text-xs">
          {footerTitle && (
            <div className="font-semibold text-white inline-flex items-center gap-1.5">
              <span>{footerTitle}</span>
              <TrendingUp className="w-3.5 h-3.5 text-[#34d399]" aria-hidden="true" />
            </div>
          )}
          {footerSubtitle && <div className="text-[11px] text-[#8f96b8]">{footerSubtitle}</div>}
        </div>
      )}
    </div>
  );
}

/* 1. Area Chart - Axes (natural curves + horizontal CartesianGrid + stacked area series) */
export interface AreaAxesPoint {
  label: string;
  primary: number;
  secondary: number;
}

export function GreenlightAreaAxesChart({
  title,
  description,
  badge,
  data,
  primaryLabel = "Demand",
  secondaryLabel = "Baseline",
  primaryColor = "#3b82f6",
  secondaryColor = "#34d399",
  footerTitle,
  footerSubtitle,
  heightClass = "h-44",
  className = "",
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  data: AreaAxesPoint[];
  primaryLabel?: string;
  secondaryLabel?: string;
  primaryColor?: string;
  secondaryColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  const gradPrimary = useId();
  const gradSecondary = useId();

  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={badge}
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full`}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ left: 0, right: 10, top: 8, bottom: 0 }}>
            <defs>
              <linearGradient id={gradPrimary} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={primaryColor} stopOpacity={0.44} />
                <stop offset="100%" stopColor={primaryColor} stopOpacity={0.04} />
              </linearGradient>
              <linearGradient id={gradSecondary} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={secondaryColor} stopOpacity={0.36} />
                <stop offset="100%" stopColor={secondaryColor} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="rgba(96,165,250,0.12)" strokeDasharray="3 3" />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={false}
              tickMargin={8}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={36}
              tickMargin={6}
              tickCount={4}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ stroke: "rgba(96,165,250,0.35)" }} />
            <Area
              name={secondaryLabel}
              dataKey="secondary"
              type="natural"
              fill={`url(#${gradSecondary})`}
              stroke={secondaryColor}
              strokeWidth={2}
              stackId="a"
            />
            <Area
              name={primaryLabel}
              dataKey="primary"
              type="natural"
              fill={`url(#${gradPrimary})`}
              stroke={primaryColor}
              strokeWidth={2.4}
              stackId="a"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 2. Radial Chart - Shape (PolarGrid cutout + RadialBar + centered Label) */
export function GreenlightRadialShapeChart({
  title,
  description,
  value,
  maxValue = 100,
  valueDisplay,
  unitLabel,
  fillColor = "#3b82f6",
  footerTitle,
  footerSubtitle,
  heightClass = "h-48",
  className = "",
}: {
  title: string;
  description?: string;
  value: number;
  maxValue?: number;
  valueDisplay: string;
  unitLabel: string;
  fillColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  const ratio = Math.max(0.05, Math.min(1, value / Math.max(1, maxValue)));
  const endAngle = Math.round(90 - ratio * 360);
  const chartData = [{ metric: unitLabel, value, fill: fillColor }];

  return (
    <ChartCardShell
      title={title}
      description={description}
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full relative flex items-center justify-center`}>
        <ResponsiveContainer width="100%" height="100%">
          <RadialBarChart
            data={chartData}
            startAngle={90}
            endAngle={endAngle}
            innerRadius={62}
            outerRadius={92}
          >
            <PolarGrid
              gridType="circle"
              radialLines={false}
              stroke="none"
              polarRadius={[84, 70]}
              fill="rgba(37, 99, 235, 0.14)"
            />
            <RadialBar dataKey="value" background={{ fill: "rgba(21, 24, 46, 0.72)" }} cornerRadius={10} />
            <PolarRadiusAxis tick={false} tickLine={false} axisLine={false}>
              <Label
                content={({ viewBox }) => {
                  if (viewBox && "cx" in viewBox && "cy" in viewBox) {
                    return (
                      <text x={viewBox.cx} y={viewBox.cy} textAnchor="middle" dominantBaseline="middle">
                        <tspan x={viewBox.cx} y={viewBox.cy} fill="#f4f6ff" fontSize={26} fontWeight={800}>
                          {valueDisplay}
                        </tspan>
                        <tspan x={viewBox.cx} y={(viewBox.cy || 0) + 22} fill="#8f96b8" fontSize={11}>
                          {unitLabel}
                        </tspan>
                      </text>
                    );
                  }
                  return null;
                }}
              />
            </PolarRadiusAxis>
          </RadialBarChart>
        </ResponsiveContainer>
        {/* Accessible fallback readout visible in headless tests where width(0) skips SVG mount */}
        <span className="sr-only">
          {valueDisplay} {unitLabel}
        </span>
      </div>
    </ChartCardShell>
  );
}

/* 3. Radar Chart - Multiple (dual overlapping translucent layers + PolarAngleAxis + PolarGrid) */
export interface RadarMultiplePoint {
  dimension: string;
  primary: number;
  secondary?: number;
}

export function GreenlightRadarMultipleChart({
  title,
  description,
  badge,
  data,
  primaryName,
  secondaryName,
  primaryColor = "#3b82f6",
  secondaryColor = "#34d399",
  footerTitle,
  footerSubtitle,
  heightClass = "h-56",
  className = "",
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  data: RadarMultiplePoint[];
  primaryName: string;
  secondaryName?: string;
  primaryColor?: string;
  secondaryColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={
        badge ?? (
          <div className="flex items-center gap-3 text-[11px] font-bold">
            <span style={{ color: primaryColor }}>{primaryName}</span>
            {secondaryName && <span style={{ color: secondaryColor }}>{secondaryName}</span>}
          </div>
        )
      }
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full`}>
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={data}>
            <PolarGrid stroke="rgba(96,165,250,0.22)" />
            <PolarAngleAxis dataKey="dimension" tick={{ fill: "#cbd0ee", fontSize: 11 }} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Radar
              name={primaryName}
              dataKey="primary"
              stroke={primaryColor}
              fill={primaryColor}
              fillOpacity={0.48}
            />
            {secondaryName && (
              <Radar
                name={secondaryName}
                dataKey="secondary"
                stroke={secondaryColor}
                fill={secondaryColor}
                fillOpacity={0.34}
              />
            )}
          </RadarChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 4. Pie Chart - Interactive (Donut + Concentric outer halo Sector + styled ObsidianSelect switcher) */
export interface PieInteractiveSlice {
  key: string;
  label: string;
  value: number;
  fill: string;
}

function renderInteractiveSector(rawProps: unknown) {
  const props = rawProps as PieSectorDataItem & { outerRadius?: number };
  const outerRadius = props.outerRadius ?? 72;
  return (
    <g>
      <Sector {...props} outerRadius={outerRadius + 7} />
      <Sector
        {...props}
        outerRadius={outerRadius + 16}
        innerRadius={outerRadius + 10}
      />
    </g>
  );
}

export function GreenlightPieInteractiveChart({
  title,
  description,
  slices,
  unitLabel = "Signals",
  selectAriaLabel = "Select category slice",
  heightClass = "h-48",
  className = "",
}: {
  title: string;
  description?: string;
  slices: PieInteractiveSlice[];
  unitLabel?: string;
  selectAriaLabel?: string;
  heightClass?: string;
  className?: string;
}) {
  const [selectedKey, setSelectedKey] = useState(() => slices[0]?.key ?? "");

  const resolvedKey = useMemo(() => {
    if (slices.some((s) => s.key === selectedKey)) return selectedKey;
    return slices[0]?.key ?? "";
  }, [slices, selectedKey]);

  const activeIndex = useMemo(
    () => Math.max(0, slices.findIndex((s) => s.key === resolvedKey)),
    [slices, resolvedKey],
  );
  const activeSlice = slices[activeIndex] ?? { key: "", label: unitLabel, value: 0, fill: "#3b82f6" };

  const selectOptions: ObsidianSelectOption[] = slices.map((s) => ({
    value: s.key,
    label: s.label,
    dotColor: s.fill,
  }));

  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={
        <ObsidianSelect
          ariaLabel={selectAriaLabel}
          value={resolvedKey}
          onChange={setSelectedKey}
          options={selectOptions}
          size="sm"
          className="w-[126px]"
        />
      }
      footerTitle={`${activeSlice.label}: ${activeSlice.value.toLocaleString()} ${unitLabel}`}
      footerSubtitle="Click slice or filter to inspect sector share"
      className={className}
    >
      <div className={`${heightClass} w-full relative flex items-center justify-center`}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Pie
              data={slices}
              dataKey="value"
              nameKey="label"
              innerRadius={48}
              outerRadius={68}
              stroke="#080a16"
              strokeWidth={3}
              activeIndex={activeIndex}
              activeShape={renderInteractiveSector}
              onClick={(_data, idx) => {
                if (slices[idx]) setSelectedKey(slices[idx].key);
              }}
            >
              {slices.map((slice) => (
                <Cell key={slice.key} fill={slice.fill} className="cursor-pointer outline-none" />
              ))}
              <Label
                content={({ viewBox }) => {
                  if (viewBox && "cx" in viewBox && "cy" in viewBox) {
                    return (
                      <text x={viewBox.cx} y={viewBox.cy} textAnchor="middle" dominantBaseline="middle">
                        <tspan x={viewBox.cx} y={viewBox.cy} fill="#f4f6ff" fontSize={22} fontWeight={800}>
                          {activeSlice.value.toLocaleString()}
                        </tspan>
                        <tspan x={viewBox.cx} y={(viewBox.cy || 0) + 19} fill="#8f96b8" fontSize={10}>
                          {unitLabel}
                        </tspan>
                      </text>
                    );
                  }
                  return null;
                }}
              />
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 5. Bar Chart - Multiple (grouped rounded top bars + CartesianGrid) */
export interface BarMultiplePoint {
  name: string;
  primary: number;
  secondary: number;
}

export function GreenlightBarMultipleChart({
  title,
  description,
  badge,
  data,
  primaryLabel = "Fine-Tuned",
  secondaryLabel = "Coverage",
  primaryColor = "#2563eb",
  secondaryColor = "#34d399",
  footerTitle,
  footerSubtitle,
  heightClass = "h-60",
  className = "",
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  data: BarMultiplePoint[];
  primaryLabel?: string;
  secondaryLabel?: string;
  primaryColor?: string;
  secondaryColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={badge}
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="rgba(96,165,250,0.12)" strokeDasharray="3 3" />
            <XAxis
              dataKey="name"
              tickLine={false}
              tickMargin={8}
              axisLine={false}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={36}
              tickMargin={6}
              domain={[0, 100]}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(59,130,246,0.08)" }} />
            <Legend wrapperStyle={{ fontSize: "11px", color: "#cbd0ee", paddingTop: "6px" }} />
            <Bar name={primaryLabel} dataKey="primary" fill={primaryColor} radius={4} isAnimationActive={false} />
            <Bar name={secondaryLabel} dataKey="secondary" fill={secondaryColor} radius={4} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 6. Bar Chart - Negative (positive vs negative Cell fills + LabelList) */
export interface BarNegativePoint {
  label: string;
  value: number;
}

export function GreenlightBarNegativeChart({
  title,
  description,
  badge,
  data,
  valueLabel = "Delta",
  positiveColor = "#34d399",
  negativeColor = "#fb7185",
  footerTitle,
  footerSubtitle,
  heightClass = "h-44",
  className = "",
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  data: BarNegativePoint[];
  valueLabel?: string;
  positiveColor?: string;
  negativeColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={badge}
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, bottom: 16, left: 4, right: 4 }}>
            <CartesianGrid vertical={false} stroke="rgba(96,165,250,0.12)" strokeDasharray="3 3" />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={false}
              tickMargin={14}
              tick={{ fill: "#8f96b8", fontSize: 10 }}
            />
            <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(59,130,246,0.08)" }} />
            <Bar name={valueLabel} dataKey="value" radius={4} isAnimationActive={false}>
              <LabelList
                position="top"
                dataKey="value"
                fill="#e2e8f0"
                fontSize={10}
                formatter={(v: unknown) => {
                  const n = Number(v);
                  return n > 0 ? `+${n}` : String(n);
                }}
              />
              {data.map((item) => (
                <Cell
                  key={item.label}
                  fill={item.value >= 0 ? positiveColor : negativeColor}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 7. Bar Chart - Stacked + Legend */
export interface BarStackedPoint {
  name: string;
  primary: number;
  secondary: number;
}

export function GreenlightBarStackedChart({
  title,
  description,
  badge,
  data,
  primaryLabel = "GO Ready",
  secondaryLabel = "Scoped / Pivot",
  primaryColor = "#2563eb",
  secondaryColor = "#34d399",
  footerTitle,
  footerSubtitle,
  heightClass = "h-48",
  className = "",
}: {
  title: string;
  description?: string;
  badge?: ReactNode;
  data: BarStackedPoint[];
  primaryLabel?: string;
  secondaryLabel?: string;
  primaryColor?: string;
  secondaryColor?: string;
  footerTitle?: string;
  footerSubtitle?: string;
  heightClass?: string;
  className?: string;
}) {
  return (
    <ChartCardShell
      title={title}
      description={description}
      badge={badge}
      footerTitle={footerTitle}
      footerSubtitle={footerSubtitle}
      className={className}
    >
      <div className={`${heightClass} w-full`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="rgba(96,165,250,0.12)" strokeDasharray="3 3" />
            <XAxis
              dataKey="name"
              tickLine={false}
              tickMargin={8}
              axisLine={false}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={34}
              tickMargin={6}
              tick={{ fill: "#8f96b8", fontSize: 11 }}
            />
            <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(59,130,246,0.08)" }} />
            <Legend wrapperStyle={{ fontSize: "11px", color: "#cbd0ee", paddingTop: "4px" }} />
            <Bar
              name={primaryLabel}
              dataKey="primary"
              stackId="a"
              fill={primaryColor}
              radius={[0, 0, 4, 4]}
              isAnimationActive={false}
            />
            <Bar
              name={secondaryLabel}
              dataKey="secondary"
              stackId="a"
              fill={secondaryColor}
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCardShell>
  );
}

/* 8. Compact Inner Radar Chart for Weight / Calibration Panels (no double card shell) */
export function GreenlightCalibrationRadar({
  data,
  heightClass = "h-44",
  accentColor = "#3b82f6",
  seriesLabel = "Track Weight %",
}: {
  data: Array<{ dimension: string; pct: number }>;
  heightClass?: string;
  accentColor?: string;
  seriesLabel?: string;
}) {
  return (
    <div className={`${heightClass} w-full rounded-2xl bg-[#070811] border border-[var(--border)] p-2`}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} cx="50%" cy="50%" outerRadius="68%">
          <PolarGrid stroke="rgba(96,165,250,0.22)" />
          <PolarAngleAxis dataKey="dimension" tick={{ fill: "#cbd0ee", fontSize: 10 }} />
          <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v: unknown) => [`${Number(v)}%`, seriesLabel]} />
          <Radar
            name={seriesLabel}
            dataKey="pct"
            stroke={accentColor}
            strokeWidth={2}
            fill={accentColor}
            fillOpacity={0.42}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
