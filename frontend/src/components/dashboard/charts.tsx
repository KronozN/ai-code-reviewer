"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BarChart3, Table2 } from "lucide-react";

/* Chart marks use the validated --chart-1 hue (indigo-400: passes lightness, chroma
   and 3:1 contrast on both dark surfaces). Text always uses text tokens. */

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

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
  const [ref, width] = useWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const pad = { top: 12, right: 16, bottom: 24, left: 32 };
  const w = Math.max(width - pad.left - pad.right, 10);
  const h = height - pad.top - pad.bottom;
  // Dates are placed on a true time scale, so gaps between review days stay visible
  const times = points.map((p) => Date.parse(p.label));
  const timeScale = points.length > 1 && times.every((t) => !Number.isNaN(t)) && times[times.length - 1] > times[0];
  const x = (i: number) => {
    if (points.length === 1) return pad.left + w / 2;
    const f = timeScale
      ? (times[i] - times[0]) / (times[times.length - 1] - times[0])
      : i / (points.length - 1);
    return pad.left + f * w;
  };
  const y = (v: number) => pad.top + h - (v / yMax) * h;
  const ticks = [0, 25, 50, 75, 100].filter((t) => t <= yMax);
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.value)}`).join("");
  const area = points.length > 1
    ? `${path}L${x(points.length - 1)},${y(0)}L${x(0)},${y(0)}Z`
    : "";
  const last = points.length - 1;

  function onPointer(e: React.PointerEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left;
    let best = 0;
    points.forEach((_, i) => {
      if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i;
    });
    setActive(best);
  }

  function onKey(e: React.KeyboardEvent) {
    if (e.key === "ArrowRight") setActive((a) => Math.min((a ?? -1) + 1, last));
    else if (e.key === "ArrowLeft") setActive((a) => Math.max((a ?? last + 1) - 1, 0));
    else return;
    e.preventDefault();
  }

  const tip = active != null ? points[active] : null;
  // x-axis: first, last, and a middle label when there's room
  // first and last only: a middle label would sit at an arbitrary point on a time axis
  const xLabels = points.length <= 1 ? [0] : [0, last];

  return (
    <div ref={ref} className="relative">
      {width > 0 && (
        <svg
          width={width}
          height={height}
          role="img"
          aria-label={`${valueLabel} over time; use left and right arrow keys to read values`}
          tabIndex={0}
          onPointerMove={onPointer}
          onPointerLeave={() => setActive(null)}
          onFocus={() => setActive((a) => a ?? last)}
          onBlur={() => setActive(null)}
          onKeyDown={onKey}
          className="outline-none focus-visible:ring-2 focus-visible:ring-ring/50 rounded-md"
        >
          {ticks.map((t) => (
            <g key={t}>
              <line x1={pad.left} x2={pad.left + w} y1={y(t)} y2={y(t)} className="stroke-line" strokeWidth={1} />
              <text x={pad.left - 6} y={y(t)} dy="0.32em" textAnchor="end" className="fill-fg-subtle text-[11px] tabular-nums">
                {t}
              </text>
            </g>
          ))}
          {xLabels.map((i) => (
            <text
              key={i}
              x={x(i)}
              y={height - 6}
              textAnchor={points.length === 1 ? "middle" : i === 0 ? "start" : i === last ? "end" : "middle"}
              className="fill-fg-subtle text-[11px]"
            >
              {points[i]?.label}
            </text>
          ))}
          {area && <path d={area} className="fill-chart-1" fillOpacity={0.1} />}
          {points.length > 1 && (
            <path d={path} fill="none" className="stroke-chart-1" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          )}
          {tip && active != null && (
            <line x1={x(active)} x2={x(active)} y1={pad.top} y2={pad.top + h} className="stroke-fg-subtle" strokeWidth={1} />
          )}
          {/* end marker (and the active point): >= 8px with a 2px surface ring */}
          {[last, ...(active != null && active !== last ? [active] : [])].map((i) =>
            points[i] ? (
              <circle key={i} cx={x(i)} cy={y(points[i].value)} r={4.5} className="fill-chart-1 stroke-surface-card" strokeWidth={2} />
            ) : null
          )}
          {points[last] && (
            <text x={x(last)} y={y(points[last].value) - 10} textAnchor="end" className="fill-fg-default text-[11px] font-medium tabular-nums">
              {points[last].value}
            </text>
          )}
        </svg>
      )}
      {tip && active != null && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 rounded-md border border-line bg-surface-raised px-2.5 py-1.5 text-caption shadow-lg"
          style={{ left: Math.min(Math.max(x(active) - 60, 0), Math.max(width - 140, 0)), top: 0 }}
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
  const max = Math.max(...data.map((d) => d.value), 1);
  const [hover, setHover] = useState<number | null>(null);
  return (
    <ul className="space-y-2" role="list">
      {data.map((d, i) => {
        const pct = (d.value / max) * 100;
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
                  style={{ width: `${Math.max(pct, d.value > 0 ? 1.5 : 0)}%`, filter: hover === i ? "brightness(1.2)" : undefined }}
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
