import { describe, expect, it } from "vitest";
import { formatBrl, isAbsurdPrice, parseDisplayedBrl, parseWholeBrlAmount } from "./money.js";

describe("parseDisplayedBrl", () => {
  it("reads the amount when the text shows R$", () => {
    expect(parseDisplayedBrl("from R$ 1.530")).toEqual({ cents: 153_000, displayed: "R$ 1.530" });
    expect(parseDisplayedBrl("R$\u00a0588")).toEqual({ cents: 58_800, displayed: "R$ 588" });
    expect(parseDisplayedBrl("total R$ 1.234,56")).toEqual({
      cents: 123_456,
      displayed: "R$ 1.234,56",
    });
  });

  it("does not invent a price from a bare number", () => {
    expect(parseDisplayedBrl("3h 5 min")).toBeNull();
    expect(parseDisplayedBrl("588")).toBeNull();
    expect(parseDisplayedBrl("US$ 200")).toBeNull();
  });
});

describe("parseWholeBrlAmount", () => {
  it("accepts only a whole-cell amount", () => {
    expect(parseWholeBrlAmount("588")).toEqual({ cents: 58_800, displayed: "588" });
    expect(parseWholeBrlAmount("1.530")).toEqual({ cents: 153_000, displayed: "1.530" });
    expect(parseWholeBrlAmount("day 588")).toBeNull();
    expect(parseWholeBrlAmount("1.234,5")).toBeNull();
  });
});

describe("formatBrl", () => {
  it("formats BRL", () => {
    expect(formatBrl(58_800)).toMatch(/588/);
    expect(isAbsurdPrice(1_000, 2_000, 8_000_000)).toBe(true);
    expect(isAbsurdPrice(58_800, 2_000, 8_000_000)).toBe(false);
  });
});
