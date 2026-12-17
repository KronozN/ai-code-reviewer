"use client";
/** Small UI hooks: element width, clipboard, chart cursor. */
import { useCallback, useEffect, useRef, useState } from "react";
import { nearestIndex, stepIndex } from "@/lib/charts/scales";

export function useElementWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

export function useCopyToClipboard(resetMs = 1500) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), resetMs);
    return () => clearTimeout(t);
  }, [copied, resetMs]);
  const copy = useCallback(async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false); // clipboard blocked: nothing to do
    }
  }, []);
  return { copied, copy };
}

/** Crosshair state for a line chart: pointer snaps to the nearest x, arrows step through points. */
export function useChartCursor(xs: number[]) {
  const [active, setActive] = useState<number | null>(null);
  const count = xs.length;

  const onPointerMove = useCallback(
    (e: React.PointerEvent<SVGSVGElement>) => {
      const rect = e.currentTarget.getBoundingClientRect();
      setActive(nearestIndex(xs, e.clientX - rect.left));
    },
    [xs]
  );
  const onKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      const next = stepIndex(active, e.key, count);
      if (next == null) return;
      e.preventDefault();
      setActive(next);
    },
    [active, count]
  );
  const onFocus = useCallback(() => setActive((a) => a ?? count - 1), [count]);
  const clear = useCallback(() => setActive(null), []);

  return { active, onPointerMove, onKeyDown, onFocus, onPointerLeave: clear, onBlur: clear };
}
