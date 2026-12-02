import type { NormalizedFare } from "../domain/types.js";

export interface PriorAlert {
  priceCents: number;
  alertedAt: string;
}

export function dealFingerprint(
  fare: Pick<
    NormalizedFare,
    "source" | "origin" | "destination" | "departDate" | "returnDate" | "currency"
  >,
): string {
  return [
    fare.source,
    fare.origin,
    fare.destination,
    fare.departDate,
    fare.returnDate ?? "",
    fare.currency,
  ].join("|");
}

/**
 * The same route/date/source is not sent again unless the price improved by
 * `realertDropRatio` and at least `minRealertMinutes` have passed.
 */
export function isNewAlert(
  previous: PriorAlert | null,
  priceCents: number,
  now: Date,
  realertDropRatio: number,
  minRealertMinutes: number,
): boolean {
  if (!previous) return true;
  const improved = priceCents <= Math.floor(previous.priceCents * (1 - realertDropRatio));
  if (!improved) return false;
  const elapsedMs = now.getTime() - Date.parse(previous.alertedAt);
  return elapsedMs >= minRealertMinutes * 60_000;
}
