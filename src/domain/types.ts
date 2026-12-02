export type ScrapeStatus =
  "ok" | "no_availability" | "empty" | "malformed" | "absurd" | "blocked" | "error";

export interface NormalizedFare {
  source: string;
  origin: string;
  destination: string;
  departDate: string;
  returnDate: string | null;
  priceCents: number;
  currency: string;
  stops: number | null;
  airlines: string[];
  cabin: "economy";
  url: string;
  displayedPrice: string;
  observedAt: string;
}

export interface ScrapeResult {
  status: ScrapeStatus;
  fares: NormalizedFare[];
  detail: string;
  htmlSnapshot: string | null;
}

export interface SearchRequest {
  origin: string;
  destination: string;
  windowStart: string;
  windowEnd: string;
  focusDate: string;
  cabin: "economy";
  adults: number;
  currency: string;
  locale: string;
}

export interface Airport {
  code: string;
  city: string;
  metro: string;
  country: string;
}

export interface TargetPrice {
  origin: string;
  destination: string;
  targetCents: number;
}

export interface RoutePair {
  origin: Airport;
  destination: Airport;
}
