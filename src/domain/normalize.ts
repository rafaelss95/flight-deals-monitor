import { isIsoDate } from "./dates.js";
import { parseDisplayedBrl, parseWholeBrlAmount } from "./money.js";
import type { NormalizedFare } from "./types.js";

const IATA = /^[A-Z]{3}$/;

export interface FareDraft {
  source: string;
  origin: string;
  destination: string;
  departDate: string;
  returnDate: string | null;
  priceCents: number;
  currency: string;
  stops: number | null;
  airlines: string[];
  url: string;
  displayedPrice: string;
  observedAt: string;
}

/**
 * Accepts a fare only when the cents match a price string the caller took from the page.
 * There is no default price.
 */
export function normalizeFare(draft: FareDraft): NormalizedFare | null {
  if (!IATA.test(draft.origin) || !IATA.test(draft.destination)) return null;
  if (draft.origin === draft.destination) return null;
  if (!isIsoDate(draft.departDate)) return null;
  if (draft.returnDate !== null && !isIsoDate(draft.returnDate)) return null;
  if (draft.currency !== "BRL") return null;
  if (!draft.source || !draft.url || !draft.displayedPrice || !draft.observedAt) return null;
  if (!Number.isInteger(draft.priceCents) || draft.priceCents <= 0) return null;
  if (
    draft.stops !== null &&
    (!Number.isInteger(draft.stops) || draft.stops < 0 || draft.stops > 6)
  )
    return null;

  const parsed =
    parseDisplayedBrl(draft.displayedPrice) ?? parseWholeBrlAmount(draft.displayedPrice);
  if (!parsed || parsed.cents !== draft.priceCents) return null;

  return {
    source: draft.source,
    origin: draft.origin,
    destination: draft.destination,
    departDate: draft.departDate,
    returnDate: draft.returnDate,
    priceCents: draft.priceCents,
    currency: "BRL",
    stops: draft.stops,
    airlines: draft.airlines
      .map((airline) => airline.trim())
      .filter((airline) => airline.length > 0),
    cabin: "economy",
    url: draft.url,
    displayedPrice: parsed.displayed,
    observedAt: draft.observedAt,
  };
}

export function cheapestPerDate(fares: readonly NormalizedFare[]): NormalizedFare[] {
  const byDate = new Map<string, NormalizedFare>();
  for (const fare of fares) {
    const current = byDate.get(fare.departDate);
    if (!current || preferFare(fare, current)) byDate.set(fare.departDate, fare);
  }
  return [...byDate.values()].sort((a, b) => a.departDate.localeCompare(b.departDate));
}

function preferFare(candidate: NormalizedFare, current: NormalizedFare): boolean {
  if (candidate.priceCents !== current.priceCents) return candidate.priceCents < current.priceCents;
  const candidateDetail =
    (candidate.airlines.length > 0 ? 1 : 0) + (candidate.stops !== null ? 1 : 0);
  const currentDetail = (current.airlines.length > 0 ? 1 : 0) + (current.stops !== null ? 1 : 0);
  return candidateDetail > currentDetail;
}

export function splitAbsurd(
  fares: readonly NormalizedFare[],
  minCents: number,
  maxCents: number,
): { sane: NormalizedFare[]; absurdCount: number } {
  const sane: NormalizedFare[] = [];
  let absurdCount = 0;
  for (const fare of fares) {
    if (fare.priceCents < minCents || fare.priceCents > maxCents) absurdCount += 1;
    else sane.push(fare);
  }
  return { sane, absurdCount };
}
