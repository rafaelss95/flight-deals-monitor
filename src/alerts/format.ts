import { formatTripDate } from "../domain/dates.js";
import { formatBrl } from "../domain/money.js";
import type { NormalizedFare } from "../domain/types.js";
import type { DealDecision } from "../deals/detect.js";

export interface DealLine {
  fare: NormalizedFare;
  decision: DealDecision;
}

export function formatDealMessage(
  sourceName: string,
  deals: readonly DealLine[],
  hiddenCount: number,
): string {
  const first = deals[0];
  if (!first) return "";
  const lines = [`✈️ Deal · ${sourceName}`, `${first.fare.origin} → ${first.fare.destination}`, ""];
  for (const deal of deals) {
    lines.push(formatOne(deal));
    lines.push("");
  }
  if (hiddenCount > 0) {
    lines.push(`${hiddenCount} other dates on this route are also on sale.`);
  }
  return lines.join("\n").trim();
}

function formatOne(deal: DealLine): string {
  const price = formatBrl(deal.fare.priceCents);
  const comparison = describeComparison(deal.decision, deal.fare.priceCents);
  const stops = describeStops(deal.fare.stops);
  const airlines =
    deal.fare.airlines.length > 0
      ? deal.fare.airlines.join(", ")
      : "airline not shown on the calendar";
  return [
    `• ${formatTripDate(deal.fare.departDate)} — ${price}${comparison}`,
    `  ${stops} · ${airlines}`,
    `  ${deal.fare.url}`,
  ].join("\n");
}

function describeComparison(decision: DealDecision, priceCents: number): string {
  const parts: string[] = [];
  if (decision.percentBelow !== null && decision.averageCents !== null) {
    const percent = Math.round(decision.percentBelow * 100);
    parts.push(`${percent}% below the average of ${formatBrl(decision.averageCents)}`);
  }
  if (decision.targetCents !== null && priceCents <= decision.targetCents) {
    parts.push(`under the cap of ${formatBrl(decision.targetCents)}`);
  }
  return parts.length > 0 ? ` (${parts.join("; ")})` : "";
}

function describeStops(stops: number | null): string {
  if (stops === null) return "Stops not shown";
  if (stops === 0) return "Nonstop";
  if (stops === 1) return "1 stop";
  return `${stops} stops`;
}

export function formatBrokenMessage(input: {
  displayName: string;
  outcome: string;
  detail: string;
  consecutiveFailures: number;
  incidentId: string;
}): string {
  return [
    `⚠️ Broken source: ${input.displayName}`,
    `Consecutive failures: ${input.consecutiveFailures}`,
    `Status: ${input.outcome}`,
    `Detail: ${input.detail}`,
    `Incident: ${input.incidentId}`,
    "No price was invented. If GitHub is configured, an issue was opened for a coding agent. Merging stays manual.",
  ].join("\n");
}

export function formatRecoveredMessage(displayName: string): string {
  return `✅ Source recovered: ${displayName}\nThe latest search returned a readable page again.`;
}
