import { azulUrl, golUrl, latamUrl, skyscannerUrl } from "./airline-urls.js";
import { googleFlightsScraper } from "./google-flights/scraper.js";
import { createSingleDateScraper } from "./single-date.js";

export const skyscannerScraper = createSingleDateScraper({
  id: "skyscanner",
  displayName: "Skyscanner",
  url: skyscannerUrl,
});

export const latamScraper = createSingleDateScraper({
  id: "latam",
  displayName: "LATAM",
  url: latamUrl,
});

export const golScraper = createSingleDateScraper({
  id: "gol",
  displayName: "GOL",
  url: golUrl,
});

export const azulScraper = createSingleDateScraper({
  id: "azul",
  displayName: "Azul",
  url: azulUrl,
});

export const allScrapers = [
  googleFlightsScraper,
  skyscannerScraper,
  latamScraper,
  golScraper,
  azulScraper,
] as const;

export type Scraper = (typeof allScrapers)[number];

export function enabledScrapers(flags: Readonly<Record<string, { enabled: boolean }>>): Scraper[] {
  return allScrapers.filter((scraper) => flags[scraper.id]?.enabled !== false);
}

export function findScraper(id: string): Scraper | null {
  return allScrapers.find((scraper) => scraper.id === id) ?? null;
}
