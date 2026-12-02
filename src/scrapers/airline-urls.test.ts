import { describe, expect, it } from "vitest";
import type { SearchRequest } from "../domain/types.js";
import { azulUrl, golUrl, latamUrl, skyscannerUrl } from "./airline-urls.js";

const request: SearchRequest = {
  origin: "GRU",
  destination: "REC",
  windowStart: "2026-12-03",
  windowEnd: "2027-12-02",
  focusDate: "2027-03-16",
  cabin: "economy",
  adults: 1,
  currency: "BRL",
  locale: "pt-BR",
};

describe("urls das companhias", () => {
  it("points at the requested date in BRL", () => {
    expect(skyscannerUrl(request)).toContain("/gru/rec/270316/");
    expect(skyscannerUrl(request)).toContain("currency=BRL");
    expect(latamUrl(request)).toContain("origin=GRU");
    expect(latamUrl(request)).toContain("outbound=2027-03-16");
    expect(latamUrl(request)).toContain("redemption=false");
    expect(golUrl(request)).toContain("departureDate=2027-03-16");
    expect(azulUrl(request)).toContain("cc=BRL");
    expect(azulUrl(request)).toContain("03%2F16%2F2027");
  });
});
