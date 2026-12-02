import { describe, expect, it } from "vitest";
import { parseItineraryFares } from "./itinerary-text.js";

const page = `
17 resultados encontrados.
Acompanhe os preços de São Paulo a Recife no dia 2027-03-16
14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas 158 kg CO2e 21% menos emissões R$ 588
22:35 – 01:35+1 Azul 3h GRU–REC Sem escalas 158 kg CO2e R$ 588
17:35 – 20:40 LATAMOperado por Latam Airlines Brasil 3h 5 min GRU–REC Sem escalas R$ 601
16:30 – 23:25 Gol 6h 55 min GRU–REC 2 paradas CNF, BSB R$ 860
10:05 – 16:05 Gol 6h GRU–REC 1 parada 2h 20 min SSA R$ 973
07:05 – 10:10 LATAM 3h 5 min GRU–REC Sem escalas R$ 1.530
`;

describe("parseItineraryFares", () => {
  it("returns only a price tied to the date and route the page shows", () => {
    const fares = parseItineraryFares({
      text: page,
      source: "google-flights",
      origin: "GRU",
      destination: "REC",
      departDate: "2027-03-16",
      url: "https://www.google.com/travel/flights/search?tfs=abc",
      observedAt: "2026-12-02T12:00:00.000Z",
    });
    expect(fares.map((fare) => fare.priceCents)).toEqual([
      58_800, 58_800, 60_100, 86_000, 97_300, 153_000,
    ]);
    expect(fares[0]).toMatchObject({ airlines: ["Azul"], stops: 0, displayedPrice: "R$ 588" });
    expect(fares[2]?.airlines).toEqual(["LATAM"]);
    expect(fares[3]?.stops).toBe(2);
    expect(fares[4]?.stops).toBe(1);
  });

  it("ignores a card for a different airport pair", () => {
    const fares = parseItineraryFares({
      text: `${page}\n09:00 – 12:00 Gol 3h GIG–SSA Sem escalas R$ 400`,
      source: "google-flights",
      origin: "GRU",
      destination: "REC",
      departDate: "2027-03-16",
      url: "https://example.test/gru-rec",
      observedAt: "2026-12-02T12:00:00.000Z",
    });
    expect(fares.every((fare) => fare.origin === "GRU" && fare.destination === "REC")).toBe(true);
    expect(fares.some((fare) => fare.priceCents === 40_000)).toBe(false);
  });

  it("does not attach a price when the page date is different", () => {
    const fares = parseItineraryFares({
      text: page,
      source: "latam",
      origin: "GRU",
      destination: "REC",
      departDate: "2027-04-01",
      url: "https://www.latamairlines.com/exemplo",
      observedAt: "2026-12-02T12:00:00.000Z",
    });
    expect(fares).toEqual([]);
  });
});
