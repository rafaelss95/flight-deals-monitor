import { describe, expect, it } from "vitest";
import { cheapestPerDate, normalizeFare, splitAbsurd } from "./normalize.js";
import type { NormalizedFare } from "./types.js";

const draft = {
  source: "google-flights",
  origin: "GRU",
  destination: "REC",
  departDate: "2027-03-16",
  returnDate: null,
  priceCents: 58_800,
  currency: "BRL",
  stops: 0,
  airlines: ["Azul"],
  url: "https://example.test/fare",
  displayedPrice: "R$ 588",
  observedAt: "2026-12-02T12:00:00.000Z",
};

describe("normalizeFare", () => {
  it("accepts a fare whose text matches the cents", () => {
    const fare = normalizeFare(draft);
    expect(fare?.priceCents).toBe(58_800);
    expect(fare?.displayedPrice).toBe("R$ 588");
  });

  it("rejects cents that are not in the text", () => {
    expect(normalizeFare({ ...draft, priceCents: 99_900 })).toBeNull();
    expect(normalizeFare({ ...draft, displayedPrice: "588 reais" })).toBeNull();
    expect(normalizeFare({ ...draft, currency: "USD" })).toBeNull();
    expect(normalizeFare({ ...draft, departDate: "16/03/2027" })).toBeNull();
    expect(normalizeFare({ ...draft, origin: "GRU1" })).toBeNull();
  });
});

describe("cheapestPerDate", () => {
  it("keeps the cheapest fare and, on a tie, the one with an airline", () => {
    const bare = fare({ priceCents: 58_800, displayedPrice: "588", airlines: [], stops: null });
    const detailed = fare({
      priceCents: 58_800,
      displayedPrice: "R$ 588",
      airlines: ["Azul"],
      stops: 0,
    });
    const expensive = fare({
      priceCents: 80_000,
      displayedPrice: "R$ 800",
      airlines: ["GOL"],
      stops: 1,
    });
    const picked = cheapestPerDate(
      [bare, expensive, detailed].filter((item): item is NormalizedFare => item !== null),
    );
    expect(picked).toHaveLength(1);
    expect(picked[0]?.airlines).toEqual(["Azul"]);
  });
});

describe("splitAbsurd", () => {
  it("splits off a price outside the range", () => {
    const sane = fare({ priceCents: 58_800, displayedPrice: "R$ 588" });
    const absurd = fare({ priceCents: 100, displayedPrice: "R$ 1", departDate: "2027-03-17" });
    const split = splitAbsurd(
      [sane, absurd].filter((item): item is NormalizedFare => item !== null),
      2_000,
      8_000_000,
    );
    expect(split.sane).toHaveLength(1);
    expect(split.absurdCount).toBe(1);
  });
});

function fare(
  overrides: Partial<NormalizedFare> & { priceCents: number; displayedPrice: string },
): NormalizedFare | null {
  return normalizeFare({ ...draft, ...overrides });
}
