import type { SearchRequest } from "../domain/types.js";

export function skyscannerUrl(request: SearchRequest): string {
  const [year, month, day] = request.focusDate.split("-");
  const stamp = `${year?.slice(2) ?? ""}${month ?? ""}${day ?? ""}`;
  const origin = request.origin.toLowerCase();
  const destination = request.destination.toLowerCase();
  return `https://www.skyscanner.com.br/transporte/passagens-aereas/${origin}/${destination}/${stamp}/?adultsv2=${request.adults}&cabinclass=economy&rtn=0&currency=BRL&locale=pt-BR`;
}

export function latamUrl(request: SearchRequest): string {
  const params = new URLSearchParams({
    origin: request.origin,
    outbound: `${request.focusDate}T00:00:00.000Z`,
    destination: request.destination,
    adt: String(request.adults),
    chd: "0",
    inf: "0",
    trip: "OW",
    cabin: "Economy",
    redemption: "false",
    sort: "PRICE",
  });
  return `https://www.latamairlines.com/br/pt/oferta-voos?${params.toString()}`;
}

export function golUrl(request: SearchRequest): string {
  const params = new URLSearchParams({
    from: request.origin,
    to: request.destination,
    departureDate: request.focusDate,
    numAdults: String(request.adults),
    numChildren: "0",
    numInfants: "0",
  });
  return `https://www.voegol.com.br/itineraries?${params.toString()}`;
}

export function azulUrl(request: SearchRequest): string {
  const [year, month, day] = request.focusDate.split("-");
  const params = new URLSearchParams({
    "c[0].ds": request.origin,
    "c[0].std": `${month}/${day}/${year}`,
    "c[0].as": request.destination,
    "p[0].t": "ADT",
    "p[0].c": String(request.adults),
    "p[0].cp": "false",
    "f.dl": "3",
    "f.dr": "3",
    cc: "BRL",
  });
  return `https://www.voeazul.com.br/br/pt/home/selecao-voo?${params.toString()}`;
}
