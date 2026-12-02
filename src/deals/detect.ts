import { spanDays } from "../domain/dates.js";

export interface HistoryPoint {
  departDate: string;
  priceCents: number;
}

export interface HistorySummary {
  points: HistoryPoint[];
  oldestObservedAt: string | null;
  newestObservedAt: string | null;
}

export type DealReason =
  | "below_average"
  | "below_target"
  | "below_average_and_target"
  | "insufficient_history"
  | "above_threshold";

export interface DealDecision {
  isDeal: boolean;
  reason: DealReason;
  averageCents: number | null;
  sampleCount: number;
  spanDays: number | null;
  percentBelow: number | null;
  targetCents: number | null;
}

export function evaluateDeal(input: {
  priceCents: number;
  history: HistorySummary;
  threshold: number;
  minSamples: number;
  minHistorySpanDays: number;
  targetCents: number | null;
}): DealDecision {
  const sampleCount = input.history.points.length;
  const averageCents =
    sampleCount === 0
      ? null
      : Math.round(mean(input.history.points.map((point) => point.priceCents)));
  const span =
    input.history.oldestObservedAt && input.history.newestObservedAt
      ? spanDays(input.history.oldestObservedAt, input.history.newestObservedAt)
      : null;
  const mature =
    sampleCount >= input.minSamples && span !== null && span >= input.minHistorySpanDays;
  const percentBelow =
    mature && averageCents !== null && averageCents > 0
      ? (averageCents - input.priceCents) / averageCents
      : null;
  const belowAverage = percentBelow !== null && percentBelow >= input.threshold;
  const belowTarget = input.targetCents !== null && input.priceCents <= input.targetCents;

  let reason: DealReason;
  if (belowAverage && belowTarget) reason = "below_average_and_target";
  else if (belowAverage) reason = "below_average";
  else if (belowTarget) reason = "below_target";
  else if (!mature) reason = "insufficient_history";
  else reason = "above_threshold";

  return {
    isDeal: belowAverage || belowTarget,
    reason,
    averageCents,
    sampleCount,
    spanDays: span,
    percentBelow,
    targetCents: input.targetCents,
  };
}

function mean(values: number[]): number {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

export function coefficientOfVariation(values: readonly number[]): number | null {
  if (values.length < 2) return null;
  const avg = mean([...values]);
  if (avg <= 0) return null;
  const variance = values.reduce((sum, value) => sum + (value - avg) ** 2, 0) / values.length;
  return Math.sqrt(variance) / avg;
}
