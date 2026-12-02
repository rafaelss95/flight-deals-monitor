// Month names as printed by Google Flights when opened with hl=pt-BR.
const SITE_MONTH_NAMES = [
  "",
  "janeiro",
  "fevereiro",
  "março",
  "abril",
  "maio",
  "junho",
  "julho",
  "agosto",
  "setembro",
  "outubro",
  "novembro",
  "dezembro",
] as const;

const SITE_MONTH_SHORT = [
  "",
  "jan",
  "fev",
  "mar",
  "abr",
  "mai",
  "jun",
  "jul",
  "ago",
  "set",
  "out",
  "nov",
  "dez",
] as const;

const MONTH_INDEX = new Map<string, number>(
  SITE_MONTH_NAMES.slice(1).map((name, index) => [name, index + 1]),
);
MONTH_INDEX.set("marco", 3);

export function isIsoDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) return false;
  const utc = new Date(Date.UTC(year, month - 1, day));
  return (
    utc.getUTCFullYear() === year && utc.getUTCMonth() === month - 1 && utc.getUTCDate() === day
  );
}

export function addDays(isoDate: string, days: number): string {
  if (!isIsoDate(isoDate)) throw new Error(`Invalid date: ${isoDate}`);
  const [year, month, day] = isoDate.split("-").map(Number);
  const utc = new Date(Date.UTC(year ?? 0, (month ?? 1) - 1, day ?? 1));
  utc.setUTCDate(utc.getUTCDate() + days);
  return utc.toISOString().slice(0, 10);
}

export function isoDateInTimeZone(now: Date, timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const year = parts.find((part) => part.type === "year")?.value;
  const month = parts.find((part) => part.type === "month")?.value;
  const day = parts.find((part) => part.type === "day")?.value;
  if (!year || !month || !day) throw new Error(`Could not read the date in ${timeZone}`);
  return `${year}-${month}-${day}`;
}

export function formatTripDate(isoDate: string): string {
  if (!isIsoDate(isoDate)) return isoDate;
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year ?? 0, (month ?? 1) - 1, day ?? 1)));
}

export function spanDays(earliestIso: string, latestIso: string): number {
  const start = Date.parse(earliestIso);
  const end = Date.parse(latestIso);
  if (Number.isNaN(start) || Number.isNaN(end)) return 0;
  return (end - start) / 86_400_000;
}

export function parseCalendarLabelDate(label: string): string | null {
  const match = /(\d{1,2}) de ([a-zçã]+) de (\d{4})/iu.exec(label);
  if (!match?.[1] || !match[2] || !match[3]) return null;
  const month = MONTH_INDEX.get(match[2].toLowerCase());
  if (!month) return null;
  const iso = `${match[3]}-${String(month).padStart(2, "0")}-${match[1].padStart(2, "0")}`;
  return isIsoDate(iso) ? iso : null;
}

export function pageConfirmsDate(text: string, isoDate: string): boolean {
  if (!isIsoDate(isoDate)) return false;
  if (text.includes(isoDate)) return true;
  const [year, month, day] = isoDate.split("-");
  const monthNumber = Number(month);
  const dayNumber = String(Number(day));
  const monthName = SITE_MONTH_NAMES[monthNumber] ?? "";
  const shortName = SITE_MONTH_SHORT[monthNumber] ?? "";
  const normalized = text.toLowerCase().replaceAll("\u00a0", " ");
  if (monthName && normalized.includes(`${dayNumber} de ${monthName} de ${year}`)) return true;
  if (shortName && normalized.includes(`${dayNumber} de ${shortName}`)) return true;
  const slash = `${dayNumber.padStart(2, "0")}/${month}/${year}`;
  return normalized.includes(slash);
}

export function nextFocusDate(
  current: string | null,
  windowStart: string,
  windowEnd: string,
  strideDays: number,
): string {
  if (!current || current < windowStart || current > windowEnd) return windowStart;
  const candidate = addDays(current, strideDays);
  return candidate > windowEnd ? windowStart : candidate;
}
