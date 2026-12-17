/**
 * Geometry for the dashboard's SVG charts. Pure functions, so the chart
 * components only map the results to SVG elements.
 */

export interface Padding {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface LinePointInput {
  label: string;
  value: number;
}

export interface LineGeometry {
  xs: number[];
  ys: number[];
  linePath: string;
  areaPath: string;
  yTicks: { value: number; y: number }[];
  plot: { left: number; right: number; top: number; bottom: number };
  /** Indexes of points whose x label is drawn (first and last). */
  xLabelIndexes: number[];
}

const Y_TICKS = [0, 25, 50, 75, 100];

/**
 * Lay out a single-series line chart. Labels that parse as dates are placed on a
 * true time scale (gaps between days stay visible); otherwise points are evenly spaced.
 */
export function lineGeometry(
  points: LinePointInput[],
  width: number,
  height: number,
  pad: Padding,
  yMax = 100
): LineGeometry {
  const w = Math.max(width - pad.left - pad.right, 10);
  const h = height - pad.top - pad.bottom;
  const n = points.length;
  const times = points.map((p) => Date.parse(p.label));
  const timeScale = n > 1 && times.every((t) => !Number.isNaN(t)) && times[n - 1] > times[0];

  const xs = points.map((_, i) => {
    if (n === 1) return pad.left + w / 2;
    const f = timeScale ? (times[i] - times[0]) / (times[n - 1] - times[0]) : i / (n - 1);
    return pad.left + f * w;
  });
  const y = (v: number) => pad.top + h - (Math.min(Math.max(v, 0), yMax) / yMax) * h;
  const ys = points.map((p) => y(p.value));

  const linePath = xs.map((x, i) => `${i ? "L" : "M"}${x},${ys[i]}`).join("");
  const areaPath = n > 1 ? `${linePath}L${xs[n - 1]},${y(0)}L${xs[0]},${y(0)}Z` : "";

  return {
    xs,
    ys,
    linePath,
    areaPath,
    yTicks: Y_TICKS.filter((t) => t <= yMax).map((value) => ({ value, y: y(value) })),
    plot: { left: pad.left, right: pad.left + w, top: pad.top, bottom: pad.top + h },
    xLabelIndexes: n <= 1 ? [0] : [0, n - 1],
  };
}

/** Index of the x position nearest to `px` (the crosshair snaps to it). */
export function nearestIndex(xs: number[], px: number): number {
  let best = 0;
  for (let i = 1; i < xs.length; i++) {
    if (Math.abs(xs[i] - px) < Math.abs(xs[best] - px)) best = i;
  }
  return best;
}

/** Arrow-key navigation over points: returns the new active index. */
export function stepIndex(current: number | null, key: string, count: number): number | null {
  const last = count - 1;
  if (key === "ArrowRight") return Math.min((current ?? -1) + 1, last);
  if (key === "ArrowLeft") return Math.max((current ?? last + 1) - 1, 0);
  return null;
}

/** Largest value in a bar series (0 for an empty or all-negative series). */
export function maxValue(values: readonly number[]): number {
  return values.reduce((m, v) => (v > m ? v : m), 0);
}

/** Bar length as a % of the largest value; non-zero bars stay visible. */
export function barPercent(value: number, max: number): number {
  const pct = (value / Math.max(max, 1)) * 100;
  return value > 0 ? Math.max(pct, 1.5) : 0;
}

/** Keep a tooltip of `tipWidth` inside a container of `width`. */
export function tooltipLeft(anchorX: number, width: number, tipWidth = 140): number {
  return Math.min(Math.max(anchorX - tipWidth / 2, 0), Math.max(width - tipWidth, 0));
}
