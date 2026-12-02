import { describe, expect, it } from "vitest";
import { jitteredMs, pickNextSearch, soonestFutureIso, type DueCandidate } from "./pick.js";

const now = new Date("2026-12-02T15:00:00.000Z");

function candidate(overrides: Partial<DueCandidate>): DueCandidate {
  return {
    scraperId: "google-flights",
    origin: "AJU",
    destination: "REC",
    nextDueAt: null,
    hot: false,
    focusDate: null,
    ...overrides,
  };
}

describe("pickNextSearch", () => {
  it("rotates the site and prefers a hot route", () => {
    const candidates = [
      candidate({ scraperId: "google-flights", origin: "GRU", destination: "REC" }),
      candidate({ scraperId: "latam", origin: "GRU", destination: "REC", hot: true }),
      candidate({ scraperId: "gol", origin: "AJU", destination: "SSA" }),
    ];
    const first = pickNextSearch({ candidates, now, lastScraperId: null, blockedUntil: new Map() });
    expect(first?.scraperId).toBe("latam");
    const second = pickNextSearch({
      candidates,
      now,
      lastScraperId: "latam",
      blockedUntil: new Map(),
    });
    expect(second?.scraperId).not.toBe("latam");
  });

  it("skips a source that is backing off", () => {
    const candidates = [
      candidate({ scraperId: "skyscanner" }),
      candidate({ scraperId: "google-flights" }),
    ];
    const blockedUntil = new Map([["skyscanner", "2026-12-02T16:00:00.000Z"]]);
    const picked = pickNextSearch({ candidates, now, lastScraperId: null, blockedUntil });
    expect(picked?.scraperId).toBe("google-flights");
  });

  it("does not pick a route that is not due yet", () => {
    const picked = pickNextSearch({
      candidates: [candidate({ nextDueAt: "2026-12-02T16:00:00.000Z" })],
      now,
      lastScraperId: null,
      blockedUntil: new Map(),
    });
    expect(picked).toBeNull();
  });
});

describe("jitteredMs", () => {
  it("swings around the interval and stays put when there is no jitter", () => {
    expect(jitteredMs(60_000, 0.25, () => 0)).toBe(45_000);
    expect(jitteredMs(60_000, 0.25, () => 1)).toBe(75_000);
    expect(jitteredMs(60_000, 0, () => 0.4)).toBe(60_000);
  });
});

describe("pickNextSearch priority", () => {
  it("prefers a hot route over an older cold one and still runs the only due scraper", () => {
    const hot = candidate({
      scraperId: "google-flights",
      origin: "BSB",
      destination: "LIS",
      hot: true,
      nextDueAt: "2026-12-02T14:59:00.000Z",
    });
    const cold = candidate({
      scraperId: "latam",
      origin: "AJU",
      destination: "REC",
      nextDueAt: "2026-12-02T12:00:00.000Z",
    });
    expect(
      pickNextSearch({ candidates: [cold, hot], now, lastScraperId: null, blockedUntil: new Map() })
        ?.scraperId,
    ).toBe("google-flights");

    const only = pickNextSearch({
      candidates: [candidate({ scraperId: "gol", nextDueAt: "2026-12-02T14:00:00.000Z" })],
      now,
      lastScraperId: "gol",
      blockedUntil: new Map(),
    });
    expect(only?.scraperId).toBe("gol");
  });

  it("reads the soonest future instant and ignores the past", () => {
    expect(
      soonestFutureIso(
        ["2026-12-02T14:00:00.000Z", null, "2026-12-02T16:00:00.000Z"],
        "2026-12-02T15:00:00.000Z",
      ),
    ).toBe("2026-12-02T16:00:00.000Z");
  });
});
