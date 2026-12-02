const THOUSANDS_OR_PLAIN = String.raw`(\d{1,3}(?:\.\d{3})+|\d+)`;
const DISPLAYED_BRL = new RegExp(String.raw`R\$\s*${THOUSANDS_OR_PLAIN}(?:,(\d{2}))?`, "u");
const WHOLE_BRL = new RegExp(String.raw`^${THOUSANDS_OR_PLAIN}(?:,(\d{2}))?$`, "u");

export interface ParsedAmount {
  cents: number;
  displayed: string;
}

function toCents(reais: string, fraction: string | undefined): number | null {
  const digits = reais.replaceAll(".", "");
  if (!/^\d+$/.test(digits)) return null;
  if (fraction !== undefined && !/^\d{2}$/.test(fraction)) return null;
  const whole = Number(digits);
  const frac = fraction === undefined ? 0 : Number(fraction);
  if (!Number.isSafeInteger(whole) || whole < 0) return null;
  return whole * 100 + frac;
}

/** Reads a BRL amount only when the text actually shows the R$ sign. */
export function parseDisplayedBrl(text: string): ParsedAmount | null {
  const match = DISPLAYED_BRL.exec(text.replaceAll("\u00a0", " "));
  if (!match?.[1]) return null;
  const cents = toCents(match[1], match[2]);
  if (cents === null || cents <= 0) return null;
  return { cents, displayed: match[0].replaceAll(/\s+/g, " ").trim() };
}

/**
 * Reads a price that is the entire string, such as a calendar cell "1.530".
 * Refuses strings with any extra words so a day number or duration cannot be scanned out of a sentence.
 */
export function parseWholeBrlAmount(text: string): ParsedAmount | null {
  const trimmed = text.replaceAll("\u00a0", " ").trim();
  const match = WHOLE_BRL.exec(trimmed);
  if (!match?.[1]) return null;
  const cents = toCents(match[1], match[2]);
  if (cents === null || cents <= 0) return null;
  return { cents, displayed: trimmed };
}

export function formatBrl(cents: number): string {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "BRL" });
}

export function isAbsurdPrice(cents: number, minCents: number, maxCents: number): boolean {
  return cents < minCents || cents > maxCents;
}
