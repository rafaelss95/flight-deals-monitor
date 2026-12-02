import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { buildRoutePairs } from "../domain/routes.js";
import { loadRoutes, loadSettings, parseRoutes, parseSettings } from "./load.js";

describe("config", () => {
  it("loads the network without Maceio and without the same metro", () => {
    const settings = loadSettings("config");
    const routes = loadRoutes("config");
    expect(settings.deal.percentBelowAverage).toBe(0.3);
    expect(settings.schedule.hotIntervalMinutes).toBe(15);
    const codes = [...routes.origins, ...routes.destinations].map((airport) => airport.code);
    expect(codes).not.toContain("MCZ");
    expect(routes.origins.map((airport) => airport.code)).toEqual([
      "AJU",
      "GRU",
      "CGH",
      "VCP",
      "BSB",
      "GIG",
      "SDU",
    ]);
    expect(routes.destinations.map((airport) => airport.code)).toEqual(
      expect.arrayContaining(["WAW", "VIE", "LIS", "MIA", "EZE", "SSA"]),
    );
    const pairs = buildRoutePairs(routes.origins, routes.destinations);
    expect(
      pairs.some((pair) => pair.origin.code === "GRU" && pair.destination.code === "CGH"),
    ).toBe(false);
    expect(
      pairs.some((pair) => pair.origin.code === "GIG" && pair.destination.code === "SDU"),
    ).toBe(false);
    expect(
      pairs.some((pair) => pair.origin.code === "AJU" && pair.destination.code === "GRU"),
    ).toBe(true);
    expect(pairs.some((pair) => pair.origin.code === pair.destination.code)).toBe(false);
  });

  it("rejects Maceio", () => {
    expect(() =>
      parseRoutes({
        origins: [{ code: "MCZ", city: "Maceio", metro: "MCZ", country: "BR" }],
        destinations: [{ code: "GRU", city: "Sao Paulo", metro: "SAO", country: "BR" }],
        targets: [],
      }),
    ).toThrow(/MCZ/);
  });

  it("rejects a currency other than BRL and a threshold that is not a fraction", () => {
    const usd = shippedSettings();
    usd.currency = "USD";
    expect(() => parseSettings(usd)).toThrow(/BRL/);

    const threshold = shippedSettings();
    const deal = threshold.deal as { percentBelowAverage: number };
    deal.percentBelowAverage = 1;
    expect(() => parseSettings(threshold)).toThrow(/percentBelowAverage/);

    const adults = shippedSettings();
    adults.adults = 0;
    expect(() => parseSettings(adults)).toThrow(/adults/);
  });
});

function shippedSettings(): Record<string, unknown> {
  return JSON.parse(readFileSync("config/settings.json", "utf8")) as Record<string, unknown>;
}
