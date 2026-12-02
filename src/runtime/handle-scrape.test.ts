import { describe, expect, it } from "vitest";
import type { Settings } from "../config/types.js";
import { Store } from "../db/database.js";
import { normalizeFare } from "../domain/normalize.js";
import type { NormalizedFare, ScrapeResult } from "../domain/types.js";
import { loadSettings } from "../config/load.js";
import { handleScrape } from "./handle-scrape.js";

const settings: Settings = loadSettings("config");

describe("handleScrape", () => {
  it("stores the observation, alerts once, and does not repeat the same offer", async () => {
    const store = Store.open(":memory:");
    const sent: string[] = [];
    seedHistory(store);
    const fare = mustFare("2027-04-02", 60_000, "R$ 600");
    const result: ScrapeResult = {
      status: "ok",
      fares: [fare],
      detail: "1 fare",
      htmlSnapshot: null,
    };

    const first = await handleScrape(deps(store, sent, result));
    expect(first.outcome).toBe("ok");
    expect(first.deals).toBe(1);
    expect(sent).toHaveLength(1);
    expect(sent[0]).toContain("GRU → REC");
    expect(sent[0]).toContain("40%");
    expect(sent[0]).toContain(fare.url);

    const second = await handleScrape(
      deps(store, sent, result, new Date("2026-12-10T15:00:00.000Z")),
    );
    expect(second.deals).toBe(0);
    expect(sent).toHaveLength(1);
    store.close();
  });

  it("three blocks in a row fire the hook once", async () => {
    const store = Store.open(":memory:");
    const admin: string[] = [];
    const incidents: string[] = [];
    const blocked: ScrapeResult = {
      status: "blocked",
      fares: [],
      detail: "HTTP 403",
      htmlSnapshot: "<html>Access Denied</html>",
    };
    for (let attempt = 0; attempt < 3; attempt += 1) {
      await handleScrape({
        ...deps(store, [], blocked, new Date(`2026-12-02T12:0${attempt}:00.000Z`)),
        notifyAdmin: async (text) => {
          admin.push(text);
        },
        onBroken: async (report) => {
          incidents.push(report.scraperId);
        },
      });
    }
    expect(incidents).toEqual(["google-flights"]);
    expect(admin.some((text) => text.includes("Broken source"))).toBe(true);
    expect(store.getHealth("google-flights").status).toBe("broken");
    store.close();
  });
});

function deps(
  store: Store,
  sent: string[],
  result: ScrapeResult,
  now = new Date("2026-12-09T15:00:00.000Z"),
) {
  return {
    store,
    settings,
    targets: [{ origin: "GRU", destination: "REC", targetCents: 9_000_000 }],
    scraperId: "google-flights",
    displayName: "Google Flights",
    origin: "GRU",
    destination: "REC",
    result,
    now,
    notifyDeals: async (text: string) => {
      sent.push(text);
    },
    notifyAdmin: async () => undefined,
    onBroken: async () => undefined,
  };
}

function seedHistory(store: Store): void {
  for (let index = 0; index < 8; index += 1) {
    const observed = new Date(Date.UTC(2026, 10, 20 + index, 12, 0, 0)).toISOString();
    const fare = mustFare(
      `2027-05-${String(index + 1).padStart(2, "0")}`,
      100_000,
      "R$ 1.000",
      observed,
    );
    store.insertObservation(fare);
  }
}

function mustFare(
  departDate: string,
  priceCents: number,
  displayedPrice: string,
  observedAt = "2026-12-09T15:00:00.000Z",
): NormalizedFare {
  const fare = normalizeFare({
    source: "google-flights",
    origin: "GRU",
    destination: "REC",
    departDate,
    returnDate: null,
    priceCents,
    currency: "BRL",
    stops: 0,
    airlines: ["Azul"],
    url: `https://www.google.com/travel/flights/search?date=${departDate}`,
    displayedPrice,
    observedAt,
  });
  if (!fare) throw new Error("invalid fixture");
  return fare;
}
