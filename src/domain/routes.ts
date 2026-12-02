import type { Airport, RoutePair, TargetPrice } from "./types.js";

export function buildRoutePairs(
  origins: readonly Airport[],
  destinations: readonly Airport[],
): RoutePair[] {
  const pairs: RoutePair[] = [];
  for (const origin of origins) {
    for (const destination of destinations) {
      if (origin.code === destination.code) continue;
      if (origin.metro === destination.metro) continue;
      pairs.push({ origin, destination });
    }
  }
  return pairs;
}

export function findTarget(
  targets: readonly TargetPrice[],
  origin: string,
  destination: string,
): TargetPrice | null {
  return (
    targets.find((target) => target.origin === origin && target.destination === destination) ?? null
  );
}
