import { parseCalendarLabelDate } from "../../domain/dates.js";
import { parseDisplayedBrl, parseWholeBrlAmount } from "../../domain/money.js";
import { cheapestPerDate, normalizeFare } from "../../domain/normalize.js";
import type { NormalizedFare, SearchRequest } from "../../domain/types.js";
import { parseItineraryFares } from "../itinerary-text.js";
import { pageShowsAirports, pageShowsCurrencyBrl } from "../page-signals.js";
import { googleFlightsUrl } from "./encode.js";

export interface CalendarCell {
  ariaLabel: string;
  lines: string[];
}

export function collectGoogleFares(input: {
  bodyText: string;
  cells: readonly CalendarCell[];
  request: SearchRequest;
  observedAt: string;
}): NormalizedFare[] {
  if (!pageShowsCurrencyBrl(input.bodyText)) return [];
  if (!pageShowsAirports(input.bodyText, input.request.origin, input.request.destination))
    return [];

  const fromList = parseItineraryFares({
    text: input.bodyText,
    source: "google-flights",
    origin: input.request.origin,
    destination: input.request.destination,
    departDate: input.request.focusDate,
    url: googleFlightsUrl(
      input.request.origin,
      input.request.destination,
      input.request.focusDate,
      input.request.adults,
    ),
    observedAt: input.observedAt,
  });
  const fromCalendar = calendarFares(input);
  return cheapestPerDate([...fromList, ...fromCalendar]).filter(
    (fare) =>
      fare.departDate >= input.request.windowStart && fare.departDate <= input.request.windowEnd,
  );
}

function calendarFares(input: {
  cells: readonly CalendarCell[];
  request: SearchRequest;
  observedAt: string;
}): NormalizedFare[] {
  const fares: NormalizedFare[] = [];
  for (const cell of input.cells) {
    const departDate = parseCalendarLabelDate(cell.ariaLabel);
    if (!departDate) continue;
    const dayToken = String(Number(departDate.slice(8, 10)));
    const priceLine = cell.lines.find(
      (line) => line !== dayToken && (parseWholeBrlAmount(line) || parseDisplayedBrl(line)),
    );
    if (!priceLine) continue;
    const parsed = parseDisplayedBrl(priceLine) ?? parseWholeBrlAmount(priceLine);
    if (!parsed) continue;
    const fare = normalizeFare({
      source: "google-flights",
      origin: input.request.origin,
      destination: input.request.destination,
      departDate,
      returnDate: null,
      priceCents: parsed.cents,
      currency: "BRL",
      stops: null,
      airlines: [],
      url: googleFlightsUrl(
        input.request.origin,
        input.request.destination,
        departDate,
        input.request.adults,
      ),
      displayedPrice: parsed.displayed,
      observedAt: input.observedAt,
    });
    if (fare) fares.push(fare);
  }
  return fares;
}
