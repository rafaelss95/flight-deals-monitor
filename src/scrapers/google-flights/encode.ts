/**
 * Builds the Google Flights `tfs` query parameter.
 * Field numbers follow the public protobuf layout documented by fast-flights
 * (MIT, AWeirdDev/flights and decocms/fast-flights-ts). The encoder itself is local.
 */

const SEAT_ECONOMY = 1;
const TRIP_ONE_WAY = 2;
const PASSENGER_ADULT = 1;

export function encodeTfs(input: {
  date: string;
  origin: string;
  destination: string;
  adults: number;
}): string {
  const bytes: number[] = [];
  writeSubmessage(bytes, 3, flightData(input.date, input.origin, input.destination));
  writePackedVarints(
    bytes,
    8,
    Array.from({ length: input.adults }, () => PASSENGER_ADULT),
  );
  writeVarintField(bytes, 9, SEAT_ECONOMY);
  writeVarintField(bytes, 19, TRIP_ONE_WAY);
  return Buffer.from(bytes).toString("base64");
}

export function googleFlightsUrl(
  origin: string,
  destination: string,
  date: string,
  adults: number,
): string {
  const tfs = encodeTfs({ date, origin, destination, adults });
  const params = new URLSearchParams({ tfs, hl: "pt-BR", curr: "BRL", gl: "br" });
  return `https://www.google.com/travel/flights/search?${params.toString()}`;
}

function flightData(date: string, origin: string, destination: string): number[] {
  const bytes: number[] = [];
  writeString(bytes, 2, date);
  writeSubmessage(bytes, 13, airport(origin));
  writeSubmessage(bytes, 14, airport(destination));
  return bytes;
}

function airport(code: string): number[] {
  const bytes: number[] = [];
  writeString(bytes, 2, code);
  return bytes;
}

function writeString(bytes: number[], field: number, value: string): void {
  const encoded = Buffer.from(value);
  writeTag(bytes, field, 2);
  writeVarint(bytes, encoded.length);
  for (const byte of encoded) bytes.push(byte);
}

function writeSubmessage(bytes: number[], field: number, payload: number[]): void {
  writeTag(bytes, field, 2);
  writeVarint(bytes, payload.length);
  bytes.push(...payload);
}

function writeVarintField(bytes: number[], field: number, value: number): void {
  writeTag(bytes, field, 0);
  writeVarint(bytes, value);
}

function writePackedVarints(bytes: number[], field: number, values: number[]): void {
  const packed: number[] = [];
  for (const value of values) writeVarint(packed, value);
  writeTag(bytes, field, 2);
  writeVarint(bytes, packed.length);
  bytes.push(...packed);
}

function writeTag(bytes: number[], field: number, wire: number): void {
  writeVarint(bytes, (field << 3) | wire);
}

function writeVarint(bytes: number[], value: number): void {
  let rest = value;
  while (rest > 0x7f) {
    bytes.push((rest & 0x7f) | 0x80);
    rest >>>= 7;
  }
  bytes.push(rest);
}
