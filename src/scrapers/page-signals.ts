export type PageSignal = "blocked" | "no_availability";

// Phrases the pt-BR pages actually show, plus the English copies some edges return.

const BLOCKED = [
  /unusual traffic/i,
  /tráfego incomum/i,
  /our systems have detected/i,
  /access denied/i,
  /acesso negado/i,
  /pardon our interruption/i,
  /are you a person or a robot/i,
  /verify you are human/i,
  /confirme que você é humano/i,
  /não pudimos permitir/i,
  /não é possível permitir seu acesso/i,
  /no pudimos permitir tu acceso/i,
  /px-captcha/i,
  /cf-challenge/i,
  /errors\.edgesuite\.net/i,
  /reference\s*#/i,
];

const NO_AVAILABILITY = [
  /não há voos/i,
  /nenhum voo/i,
  /nenhum resultado/i,
  /não encontramos voos/i,
  /não encontramos resultados/i,
  /sem resultados/i,
  /não há disponibilidade/i,
  /trecho não disponível/i,
  /no flights found/i,
  /no results found/i,
];

export function classifyPage(input: {
  httpStatus: number | null;
  title: string;
  text: string;
}): PageSignal | null {
  const blob = `${input.title}\n${input.text}`;
  if (input.httpStatus === 401 || input.httpStatus === 403 || input.httpStatus === 429)
    return "blocked";
  if (BLOCKED.some((pattern) => pattern.test(blob))) return "blocked";
  if (NO_AVAILABILITY.some((pattern) => pattern.test(blob))) return "no_availability";
  return null;
}

export function pageShowsCurrencyBrl(text: string): boolean {
  return /R\$|moeda\s+brl|\bbrl\b/i.test(text.replaceAll("\u00a0", " "));
}

export function pageShowsAirports(text: string, origin: string, destination: string): boolean {
  const upper = text.toUpperCase();
  return upper.includes(origin) && upper.includes(destination);
}

export function clipHtml(html: string): string {
  const limit = 400_000;
  return html.length > limit ? html.slice(0, limit) : html;
}
