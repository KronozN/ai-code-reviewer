/** Display formatting. Pure functions: no React, no I/O. */

export function formatDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleDateString();
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleString();
}

export function formatScore(score: number | null | undefined, suffix = ""): string {
  return score == null ? "—" : `${score}${suffix}`;
}

export function formatPercent(fraction: number): string {
  return `${Math.round(fraction * 100)}%`;
}

export function plural(n: number, word: string, pluralWord = `${word}s`): string {
  return `${n} ${n === 1 ? word : pluralWord}`;
}

/** Code split into numbered lines for display. */
export function numberedLines(code: string): { n: number; text: string }[] {
  return code.split("\n").map((text, i) => ({ n: i + 1, text }));
}
