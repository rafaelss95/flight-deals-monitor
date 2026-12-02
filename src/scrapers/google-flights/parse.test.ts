import { describe, expect, it } from "vitest";
import type { SearchRequest } from "../../domain/types.js";
import { encodeTfs, googleFlightsUrl } from "./encode.js";
import { collectGoogleFares } from "./parse.js";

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

describe("encodeTfs", () => {
  it("builds the parameter Google Flights opens", () => {
    const tfs = encodeTfs({ date: "2027-03-16", origin: "GRU", destination: "REC", adults: 1 });
    expect(tfs).toBe("GhoSCjIwMjctMDMtMTZqBRIDR1JVcgUSA1JFQ0IBAUgBmAEC");
    expect(Buffer.from(tfs, "base64").toString("utf8")).toContain("2027-03-16");
    const url = googleFlightsUrl("GRU", "REC", "2027-03-16", 1);
    expect(url).toContain("curr=BRL");
    expect(url).toContain("hl=pt-BR");
    expect(url).toContain(tfs);
  });
});

describe("collectGoogleFares", () => {
  it("merges the day list with calendar prices without inventing a date", () => {
    const fares = collectGoogleFares({
      bodyText:
        "Moeda BRL. GRU–REC. 17 resultados encontrados. no dia 2027-03-16. 14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas R$ 588",
      cells: [
        { ariaLabel: "terça-feira, 16 de março de 2027", lines: ["16", "588"] },
        { ariaLabel: "quarta-feira, 17 de março de 2027", lines: ["17", "1.530"] },
        { ariaLabel: "segunda-feira, 1 de dezembro de 2026", lines: ["1"] },
      ],
      request,
      observedAt: "2026-12-02T12:00:00.000Z",
    });
    const byDate = new Map(fares.map((fare) => [fare.departDate, fare]));
    expect(byDate.get("2027-03-16")).toMatchObject({
      priceCents: 58_800,
      airlines: ["Azul"],
      stops: 0,
    });
    expect(byDate.get("2027-03-17")).toMatchObject({
      priceCents: 153_000,
      stops: null,
      airlines: [],
    });
    expect(byDate.has("2026-12-01")).toBe(false);
  });

  it("returns no fare when the page currency is not BRL", () => {
    const fares = collectGoogleFares({
      bodyText: "GRU REC 14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas $588 no dia 2027-03-16",
      cells: [{ ariaLabel: "terça-feira, 16 de março de 2027", lines: ["16", "588"] }],
      request,
      observedAt: "2026-12-02T12:00:00.000Z",
    });
    expect(fares).toEqual([]);
  });
});
