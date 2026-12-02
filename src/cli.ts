import { addDays, isoDateInTimeZone } from "./domain/dates.js";
import type { SearchRequest } from "./domain/types.js";
import { BrowserPool } from "./browser/pool.js";
import { loadSettings } from "./config/load.js";
import { formatBrl } from "./domain/money.js";
import { Store } from "./db/database.js";
import { findScraper } from "./scrapers/registry.js";
import { allScrapers } from "./scrapers/registry.js";

const [command, ...args] = process.argv.slice(2);
const configDir = process.env.CONFIG_DIR?.trim() || "config";
const settings = loadSettings(configDir);

if (command === "smoke") {
  const id = args[0] ?? "google-flights";
  const scrapers = id === "all" ? [...allScrapers] : [requireScraper(id)];
  let failed = 0;
  const browser = new BrowserPool(settings.browser);
  try {
    for (const scraper of scrapers) {
      const request = smokeRequest(settings);
      const result = await browser.withPage(scraper.id, (page) => scraper.search(request, page));
      const cheapest = [...result.fares].sort((a, b) => a.priceCents - b.priceCents)[0];
      console.log(
        JSON.stringify(
          {
            scraper: scraper.id,
            status: result.status,
            detail: result.detail,
            fares: result.fares.length,
            cheapest: cheapest
              ? {
                  date: cheapest.departDate,
                  price: formatBrl(cheapest.priceCents),
                  url: cheapest.url,
                }
              : null,
          },
          null,
          2,
        ),
      );
      if (result.status !== "ok" || result.fares.length === 0) failed += 1;
    }
  } finally {
    await browser.close();
  }
  process.exit(failed === 0 ? 0 : 1);
}

if (command === "once") {
  const options = readFlags(args);
  const scraper = requireScraper(options.scraper ?? "google-flights");
  const today = isoDateInTimeZone(new Date(), settings.schedule.timeZone);
  const focusDate = options.date ?? addDays(today, settings.smoke.daysAhead);
  const request: SearchRequest = {
    origin: options.origin ?? settings.smoke.origin,
    destination: options.destination ?? settings.smoke.destination,
    windowStart: addDays(today, 1),
    windowEnd: addDays(today, settings.schedule.dateHorizonDays),
    focusDate,
    cabin: "economy",
    adults: settings.adults,
    currency: "BRL",
    locale: settings.locale,
  };
  const browser = new BrowserPool(settings.browser);
  let exitCode = 1;
  try {
    const result = await browser.withPage(scraper.id, (page) => scraper.search(request, page));
    console.log(
      JSON.stringify(
        {
          status: result.status,
          detail: result.detail,
          fares: result.fares.map((fare) => ({
            date: fare.departDate,
            priceCents: fare.priceCents,
            price: formatBrl(fare.priceCents),
            displayedPrice: fare.displayedPrice,
            stops: fare.stops,
            airlines: fare.airlines,
            url: fare.url,
          })),
        },
        null,
        2,
      ),
    );
    exitCode = result.status === "ok" && result.fares.length > 0 ? 0 : 1;
  } finally {
    await browser.close();
  }
  process.exit(exitCode);
}

if (command === "health") {
  const databasePath = process.env.DATABASE_PATH?.trim() || "data/flight-deals.sqlite";
  const store = Store.open(databasePath);
  try {
    const rows = store.listHealth();
    if (rows.length === 0) {
      console.log("No searches recorded yet.");
      process.exit(0);
    }
    for (const row of rows) {
      console.log(
        `${row.scraperId}\t${row.status}\tfailures=${row.consecutiveFailures}\t${row.lastOutcome ?? "-"}\t${row.lastDetail ?? ""}`,
      );
    }
    process.exit(0);
  } finally {
    store.close();
  }
}

console.log(`Usage:
  npm run smoke -- google-flights
  npm run smoke -- all
  npm run once -- --scraper google-flights --origin GRU --destination REC --date 2027-03-16
  npm run health`);
process.exit(command ? 1 : 0);

function requireScraper(id: string) {
  const scraper = findScraper(id);
  if (!scraper) {
    console.error(
      `Unknown scraper: ${id}. Use ${allScrapers.map((item) => item.id).join(", ")} or all.`,
    );
    process.exit(1);
  }
  return scraper;
}

function smokeRequest(current: typeof settings): SearchRequest {
  const today = isoDateInTimeZone(new Date(), current.schedule.timeZone);
  const focusDate = addDays(today, current.smoke.daysAhead);
  return {
    origin: current.smoke.origin,
    destination: current.smoke.destination,
    windowStart: addDays(today, 1),
    windowEnd: addDays(today, current.schedule.dateHorizonDays),
    focusDate,
    cabin: "economy",
    adults: current.adults,
    currency: "BRL",
    locale: current.locale,
  };
}

function readFlags(argv: string[]): Record<string, string> {
  const flags: Record<string, string> = {};
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (!token?.startsWith("--")) continue;
    const key = token.slice(2);
    const value = argv[index + 1];
    if (!value || value.startsWith("--")) continue;
    flags[key] = value;
    index += 1;
  }
  return flags;
}
