import { describe, expect, it } from "vitest";
import type { DealDecision } from "../deals/detect.js";
import { normalizeFare } from "../domain/normalize.js";
import type { NormalizedFare } from "../domain/types.js";
import { formatBrokenMessage, formatDealMessage, formatRecoveredMessage } from "./format.js";

const fare = mustFare();

describe("Telegram messages", () => {
  it("names the route, the discount, the airline, and the link", () => {
    const text = formatDealMessage(
      "Google Flights",
      [{ fare, decision: belowAverage(0.4, 100_000) }],
      0,
    );
    expect(text).toContain("Deal · Google Flights");
    expect(text).toContain("GRU → REC");
    expect(text).toContain("40% below the average");
    expect(text).toContain("Nonstop");
    expect(text).toContain("Azul");
    expect(text).toContain(fare.url);
    expect(text).not.toContain("other dates");
  });

  it("counts dates that did not fit in the message and mentions a price cap", () => {
    const capped = formatDealMessage(
      "LATAM",
      [
        {
          fare,
          decision: {
            ...belowAverage(null, null),
            reason: "below_target",
            isDeal: true,
            targetCents: 70_000,
          },
        },
      ],
      2,
    );
    expect(capped).toContain("under the cap");
    expect(capped).toContain("2 other dates on this route are also on sale.");
  });

  it("returns no deal text when there is nothing to send", () => {
    expect(formatDealMessage("GOL", [], 0)).toBe("");
  });

  it("tells the admin a source broke and when it recovers", () => {
    const broken = formatBrokenMessage({
      displayName: "Azul",
      outcome: "blocked",
      detail: "HTTP 403",
      consecutiveFailures: 3,
      incidentId: "incident-1",
    });
    expect(broken).toContain("Broken source: Azul");
    expect(broken).toContain("HTTP 403");
    expect(broken).toContain("incident-1");
    expect(broken).toContain("Merging stays manual");
    expect(formatRecoveredMessage("Azul")).toContain("Source recovered: Azul");
  });
});

function belowAverage(percentBelow: number | null, averageCents: number | null): DealDecision {
  return {
    isDeal: true,
    reason: "below_average",
    averageCents,
    sampleCount: 10,
    spanDays: 20,
    percentBelow,
    targetCents: null,
  };
}

function mustFare(): NormalizedFare {
  const parsed = normalizeFare({
    source: "google-flights",
    origin: "GRU",
    destination: "REC",
    departDate: "2027-03-16",
    returnDate: null,
    priceCents: 60_000,
    currency: "BRL",
    stops: 0,
    airlines: ["Azul"],
    url: "https://www.google.com/travel/flights/search?tfs=example",
    displayedPrice: "R$ 600",
    observedAt: "2026-12-02T12:00:00.000Z",
  });
  if (!parsed) throw new Error("invalid fixture");
  return parsed;
}
