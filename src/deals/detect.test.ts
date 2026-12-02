import { describe, expect, it } from "vitest";
import { coefficientOfVariation, evaluateDeal, type HistorySummary } from "./detect.js";

const history: HistorySummary = {
  oldestObservedAt: "2026-11-01T00:00:00.000Z",
  newestObservedAt: "2026-11-20T00:00:00.000Z",
  points: Array.from({ length: 10 }, (_, index) => ({
    departDate: `2027-03-${String(index + 1).padStart(2, "0")}`,
    priceCents: 100_000,
  })),
};

describe("evaluateDeal", () => {
  it("flags a price about 30% below the average", () => {
    const exact = evaluateDeal({
      priceCents: 70_000,
      history,
      threshold: 0.3,
      minSamples: 8,
      minHistorySpanDays: 7,
      targetCents: null,
    });
    expect(exact.isDeal).toBe(true);
    expect(exact.reason).toBe("below_average");
    expect(exact.percentBelow).toBeCloseTo(0.3);

    const almost = evaluateDeal({
      priceCents: 70_100,
      history,
      threshold: 0.3,
      minSamples: 8,
      minHistorySpanDays: 7,
      targetCents: null,
    });
    expect(almost.isDeal).toBe(false);
    expect(almost.reason).toBe("above_threshold");
  });

  it("does not use the percentage rule without a spread-out history", () => {
    const thin = evaluateDeal({
      priceCents: 10_000,
      history: {
        ...history,
        newestObservedAt: "2026-11-02T00:00:00.000Z",
        points: history.points.slice(0, 3),
      },
      threshold: 0.3,
      minSamples: 8,
      minHistorySpanDays: 7,
      targetCents: null,
    });
    expect(thin.isDeal).toBe(false);
    expect(thin.reason).toBe("insufficient_history");
  });

  it("accepts an absolute cap even with no history", () => {
    const decision = evaluateDeal({
      priceCents: 50_000,
      history: { points: [], oldestObservedAt: null, newestObservedAt: null },
      threshold: 0.3,
      minSamples: 8,
      minHistorySpanDays: 7,
      targetCents: 60_000,
    });
    expect(decision.isDeal).toBe(true);
    expect(decision.reason).toBe("below_target");
  });
});

describe("coefficientOfVariation", () => {
  it("measures volatility", () => {
    expect(coefficientOfVariation([100, 100, 100])).toBe(0);
    expect(coefficientOfVariation([100, 200])).toBeGreaterThan(0.15);
    expect(coefficientOfVariation([100])).toBeNull();
  });
});
