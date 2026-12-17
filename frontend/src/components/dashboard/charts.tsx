"use client";

import { useMemo, useState, type ReactNode } from "react";
import { useChartCursor, useElementWidth } from "@/hooks/useUi";
import { barPercent, lineGeometry, maxValue, tooltipLeft } from "@/lib/charts/scales";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BarChart3, Table2 } from "lucide-react";

/* Chart marks use the validated --chart-1 hue (indigo-400: passes lightness, chroma
   and 3:1 contrast on both dark surfaces). Text always uses text tokens. */

/** Card with a title and a chart <-> table toggle (the table view is the accessible fallback). */
export function ChartCard({
  title,
  description,
  chart,
  table,
  empty,
}: {
  title: string;
  description?: string;
  chart: ReactNode;
  table: { columns: string[]; rows: (string | number)[][] };
  empty?: boolean;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Card className="border-line bg-surface-card/60">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription className="text-fg-muted">{description}</CardDescription>}
        </div>
        {!empty && (
          <button
            type="button"
            onClick={() => setAsTable((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-caption text-fg-muted hover:bg-surface-raised hover:text-fg-default"
            aria-pressed={asTable}
          >
            {asTable ? <BarChart3 className="h-3.5 w-3.5" /> : <Table2 className="h-3.5 w-3.5" />}
            {asTable ? "Chart" : "Table"}
          </button>
        )}
      </CardHeader>
      <CardContent>
        {empty ? (
          <p className="py-8 text-center text-body-sm text-fg-subtle">No data for these filters.</p>
        ) : asTable ? (
          <div className="max-h-64 overflow-auto">
            <table className="w-full text-body-sm">
              <thead>
                <tr className="border-b border-line text-left text-fg-muted">
                  {table.columns.map((c) => (
                    <th key={c} className="py-1.5 pr-4 font-medium">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {table.rows.map((row, i) => (
                  <tr key={i} className="border-b border-line/50">
                    {row.map((cell, j) => (
                      <td key={j} className={`py-1.5 pr-4 ${j > 0 ? "tabular-nums" : ""}`}>{cell}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          chart
        )}
      </CardContent>
    </Card>
  );
}

/* ---------------------------------------------------------------------------
   Line chart: one series over time, crosshair + tooltip that snaps to nearest X
   --------------------------------------------------------------------------- */

export interface LinePoint {
  label: string;      // x label (e.g. 2026-12-17)
  value: number;      // y value
  detail?: string;    // extra tooltip line
}

const PAD = { top: 12, right: 16, bottom: 24, left: 32 };

export function LineChart({
  points,
  yMax = 100,
  valueLabel,
  height = 200,
}: {
  points: LinePoint[];
  yMax?: number;
  valueLabel: string;
  height?: number;
}) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const geo = useMemo(() => lineGeometry(points, width, height, PAD, yMax), [points, width, height, yMax]);
  const cursor = useChartCursor(geo.xs);
  const { active } = cursor;
  const last = points.length - 1;
  const tip = active != null ? points[active] : null;

  return (
    <div ref={ref} className="relative">
      {width > 0 && (
        <svg
          width={width}
          height={height}
          role="img"
          aria-label={`${valueLabel} over time; use left and right arrow keys to read values`}
          tabIndex={0}
          onPointerMove={cursor.onPointerMove}
          onPointerLeave={cursor.onPointerLeave}
          onFocus={cursor.onFocus}
          onBlur={cursor.onBlur}
          onKeyDown={cursor.onKeyDown}
          className="outline-none focus-visible:ring-2 focus-visible:ring-ring/50 rounded-md"
        >
          {geo.yTicks.map((t) => (
            <g key={t.value}>
              <line x1={geo.plot.left} x2={geo.plot.right} y1={t.y} y2={t.y} className="stroke-line" strokeWidth={1} />
              <text x={geo.plot.left - 6} y={t.y} dy="0.32em" textAnchor="end" className="fill-fg-subtle text-[11px] tabular-nums">
                {t.value}
              </text>
            </g>
          ))}
          {geo.xLabelIndexes.map((i) => (
            <text
              key={i}
              x={geo.xs[i]}
              y={height - 6}
              textAnchor={points.length === 1 ? "middle" : i === 0 ? "start" : i === last ? "end" : "middle"}
              className="fill-fg-subtle text-[11px]"
            >
              {points[i]?.label}
            </text>
          ))}
          {geo.areaPath && <path d={geo.areaPath} className="fill-chart-1" fillOpacity={0.1} />}
          {points.length > 1 && (
            <path d={geo.linePath} fill="none" className="stroke-chart-1" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          )}
          {tip && active != null && (
            <line x1={geo.xs[active]} x2={geo.xs[active]} y1={geo.plot.top} y2={geo.plot.bottom} className="stroke-fg-subtle" strokeWidth={1} />
          )}
          {/* end marker (and the active point): >= 8px with a 2px surface ring */}
          {[last, ...(active != null && active !== last ? [active] : [])].map((i) =>
            points[i] ? (
              <circle key={i} cx={geo.xs[i]} cy={geo.ys[i]} r={4.5} className="fill-chart-1 stroke-surface-card" strokeWidth={2} />
            ) : null
          )}
          {points[last] && (
            <text x={geo.xs[last]} y={geo.ys[last] - 10} textAnchor="end" className="fill-fg-default text-[11px] font-medium tabular-nums">
              {points[last].value}
            </text>
          )}
        </svg>
      )}
      {tip && active != null && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 rounded-md border border-line bg-surface-raised px-2.5 py-1.5 text-caption shadow-lg"
          style={{ left: tooltipLeft(geo.xs[active], width), top: 0 }}
        >
          <div className="text-body-sm font-semibold text-fg-strong tabular-nums">{tip.value}</div>
          <div className="flex items-center gap-1.5 text-fg-muted">
            <span className="inline-block h-0.5 w-3 rounded bg-chart-1" />
            {valueLabel} · {tip.label}
          </div>
          {tip.detail && <div className="text-fg-subtle">{tip.detail}</div>}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------------------
   Horizontal bar list: ranked magnitudes, one hue, value at the bar tip
   --------------------------------------------------------------------------- */

export interface BarDatum {
  label: string;
  value: number;
  onClick?: () => void;
}

export function BarList({ data, unit }: { data: BarDatum[]; unit: string }) {
  const max = maxValue(data.map((d) => d.value));
  const [hover, setHover] = useState<number | null>(null);
  return (
    <ul className="space-y-2" role="list">
      {data.map((d, i) => {
        const Row = d.onClick ? "button" : "div";
        return (
          <li key={d.label}>
            <Row
              type={d.onClick ? "button" : undefined}
              onClick={d.onClick}
              onPointerEnter={() => setHover(i)}
              onPointerLeave={() => setHover(null)}
              onFocus={() => setHover(i)}
              onBlur={() => setHover(null)}
              className={`group grid w-full grid-cols-[minmax(6rem,9rem)_1fr] items-center gap-3 rounded-md px-1 py-0.5 text-left ${
                d.onClick ? "hover:bg-surface-raised/50 focus-visible:outline-2 focus-visible:outline-ring" : ""
              }`}
              title={`${d.label}: ${d.value} ${unit}`}
            >
              <span className="truncate text-body-sm text-fg-secondary">{d.label}</span>
              <span className="flex items-center gap-2">
                {/* <= 24px thick; rounded data-end, square at the baseline */}
                <span
                  className="h-3 rounded-r bg-chart-1 transition-[filter]"
                  style={{ width: `${barPercent(d.value, max)}%`, filter: hover === i ? "brightness(1.2)" : undefined }}
                />
                <span className="text-caption tabular-nums text-fg-default">{d.value}</span>
              </span>
            </Row>
          </li>
        );
      })}
    </ul>
  );
}
