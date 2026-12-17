/** Score thresholds -> semantic tone, and tone -> design-token classes. */

export type ScoreTone = "good" | "fair" | "poor" | "none";

export function scoreTone(score: number | null | undefined): ScoreTone {
  if (score == null) return "none";
  if (score >= 80) return "good";
  if (score >= 60) return "fair";
  return "poor";
}

const TONE_CLASS: Record<ScoreTone, string> = {
  good: "bg-success-subtle text-success-text",
  fair: "bg-warning-subtle text-warning-text",
  poor: "bg-danger-subtle text-danger-text",
  none: "bg-surface-raised text-fg-muted",
};

export function scoreBadgeClass(score: number | null | undefined): string {
  return TONE_CLASS[scoreTone(score)];
}

const SEVERITY_CLASS: Record<string, string> = {
  critical: "bg-danger-subtle text-danger-text",
  high: "bg-warning-subtle text-warning-text",
  medium: "bg-info-subtle text-info-text",
  low: "bg-surface-raised text-fg-muted",
};

export function severityBadgeClass(severity: string | undefined): string {
  return SEVERITY_CLASS[severity ?? "low"] ?? SEVERITY_CLASS.low;
}
