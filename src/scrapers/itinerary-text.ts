import { pageConfirmsDate } from "../domain/dates.js";
import { parseDisplayedBrl } from "../domain/money.js";
import { normalizeFare } from "../domain/normalize.js";
import type { NormalizedFare } from "../domain/types.js";
import { pageShowsAirports } from "./page-signals.js";

// "Sem escalas" / "paradas" are the stop labels on the pt-BR result cards.
const FLIGHT_SOURCE = String.raw`(\d{1,2}:\d{2})\s*[–—-]\s*\d{1,2}:\d{2}(?:\+\d)?\s+(.+?)\s+(\d+h(?:\s*\d+\s*min)?|\d+\s*min)\s+([A-Z]{3})\s*[–—-]\s*([A-Z]{3})\s+(Sem escalas|\d+\s+paradas?)\b[\s\S]*?R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?`;

export function parseItineraryFares(input: {
  text: string;
  source: string;
  origin: string;
  destination: string;
  departDate: string;
  url: string;
  observedAt: string;
}): NormalizedFare[] {
  const normalized = input.text.replaceAll("\u00a0", " ").replaceAll(/[ \t]+/g, " ");
  if (!pageConfirmsDate(normalized, input.departDate)) return [];
  if (!pageShowsAirports(normalized, input.origin, input.destination)) return [];

  const fares: NormalizedFare[] = [];
  for (const match of normalized.matchAll(new RegExp(FLIGHT_SOURCE, "giu"))) {
    const airlineRaw = match[2];
    const shownOrigin = match[4];
    const shownDestination = match[5];
    const stopsLabel = match[6];
    const reais = match[7];
    const fraction = match[8];
    if (!airlineRaw || !shownOrigin || !shownDestination || !stopsLabel || !reais) continue;
    if (shownOrigin !== input.origin || shownDestination !== input.destination) continue;
    const displayedPrice = fraction ? `R$ ${reais},${fraction}` : `R$ ${reais}`;
    const parsed = parseDisplayedBrl(displayedPrice);
    if (!parsed) continue;
    const fare = normalizeFare({
      source: input.source,
      origin: shownOrigin,
      destination: shownDestination,
      departDate: input.departDate,
      returnDate: null,
      priceCents: parsed.cents,
      currency: "BRL",
      stops: parseStops(stopsLabel),
      airlines: [cleanAirline(airlineRaw)],
      url: input.url,
      displayedPrice,
      observedAt: input.observedAt,
    });
    if (fare) fares.push(fare);
  }
  return fares;
}

export function textHasBrlPrice(text: string): boolean {
  return parseDisplayedBrl(text.replaceAll("\u00a0", " ")) !== null;
}

function parseStops(label: string): number | null {
  if (/sem escalas/i.test(label)) return 0;
  const match = /(\d+)\s+paradas?/i.exec(label);
  if (!match?.[1]) return null;
  return Number(match[1]);
}

function cleanAirline(raw: string): string {
  const [first] = raw.split(/operado por/i);
  return (first ?? raw).replaceAll(/\s+/g, " ").trim().slice(0, 80);
}
