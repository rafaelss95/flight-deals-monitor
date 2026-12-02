import { describe, expect, it } from "vitest";
import { dealFingerprint, isNewAlert } from "./dedupe.js";

describe("dedupe", () => {
  const fare = {
    source: "google-flights",
    origin: "GRU",
    destination: "LIS",
    departDate: "2027-06-01",
    returnDate: null,
    currency: "BRL",
  };

  it("builds the same key for the same offer", () => {
    expect(dealFingerprint(fare)).toBe("google-flights|GRU|LIS|2027-06-01||BRL");
  });

  it("does not resend the same price", () => {
    const now = new Date("2026-12-02T18:00:00.000Z");
    const previous = { priceCents: 200_000, alertedAt: "2026-12-01T18:00:00.000Z" };
    expect(isNewAlert(null, 200_000, now, 0.05, 180)).toBe(true);
    expect(isNewAlert(previous, 200_000, now, 0.05, 180)).toBe(false);
    expect(isNewAlert(previous, 195_000, now, 0.05, 180)).toBe(false);
  });

  it("uses a different key when the departure date changes", () => {
    expect(dealFingerprint({ ...fare, departDate: "2027-06-02" })).not.toBe(dealFingerprint(fare));
  });

  it("resends at the drop boundary once the wait has passed, and not a real above it", () => {
    const previous = { priceCents: 200_000, alertedAt: "2026-12-02T12:00:00.000Z" };
    const later = new Date("2026-12-02T16:00:00.000Z");
    expect(isNewAlert(previous, 190_000, later, 0.05, 180)).toBe(true);
    expect(isNewAlert(previous, 190_001, later, 0.05, 180)).toBe(false);
  });

  it("resends when the price drops enough and the minimum gap has passed", () => {
    const previous = { priceCents: 200_000, alertedAt: "2026-12-02T12:00:00.000Z" };
    const tooSoon = new Date("2026-12-02T14:00:00.000Z");
    expect(isNewAlert(previous, 180_000, tooSoon, 0.05, 180)).toBe(false);
    const later = new Date("2026-12-02T16:00:00.000Z");
    expect(isNewAlert(previous, 180_000, later, 0.05, 180)).toBe(true);
  });
});
