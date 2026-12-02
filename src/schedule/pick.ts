export interface DueCandidate {
  scraperId: string;
  origin: string;
  destination: string;
  nextDueAt: string | null;
  hot: boolean;
  focusDate: string | null;
}

export function jitteredMs(baseMs: number, ratio: number, random: () => number): number {
  const swing = (random() * 2 - 1) * ratio;
  return Math.max(0, Math.round(baseMs * (1 + swing)));
}

export function pickNextSearch(input: {
  candidates: readonly DueCandidate[];
  now: Date;
  lastScraperId: string | null;
  blockedUntil: ReadonlyMap<string, string | null>;
}): DueCandidate | null {
  const nowIso = input.now.toISOString();
  const due = input.candidates.filter((candidate) => {
    const blocked = input.blockedUntil.get(candidate.scraperId);
    if (blocked && blocked > nowIso) return false;
    return candidate.nextDueAt === null || candidate.nextDueAt <= nowIso;
  });
  if (due.length === 0) return null;

  const others = input.lastScraperId
    ? due.filter((candidate) => candidate.scraperId !== input.lastScraperId)
    : due;
  const pool = others.length > 0 ? others : due;
  return [...pool].sort(compareCandidates)[0] ?? null;
}

function compareCandidates(a: DueCandidate, b: DueCandidate): number {
  if (a.hot !== b.hot) return a.hot ? -1 : 1;
  const aDue = a.nextDueAt ?? "";
  const bDue = b.nextDueAt ?? "";
  if (aDue !== bDue) return aDue.localeCompare(bDue);
  const route = `${a.origin}${a.destination}`.localeCompare(`${b.origin}${b.destination}`);
  if (route !== 0) return route;
  return a.scraperId.localeCompare(b.scraperId);
}

export function soonestFutureIso(
  values: readonly (string | null)[],
  nowIso: string,
): string | null {
  const future = values.filter((value): value is string => value !== null && value > nowIso);
  future.sort();
  return future[0] ?? null;
}
