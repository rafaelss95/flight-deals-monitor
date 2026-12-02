import type { ScrapeStatus } from "../domain/types.js";

export interface HealthState {
  scraperId: string;
  consecutiveFailures: number;
  status: "ok" | "broken";
  lastOutcome: ScrapeStatus | null;
  lastDetail: string | null;
  lastRunAt: string | null;
  brokenSince: string | null;
  alertedBroken: boolean;
}

export interface HealthUpdate {
  state: HealthState;
  becameBroken: boolean;
  recovered: boolean;
}

export function freshHealth(scraperId: string): HealthState {
  return {
    scraperId,
    consecutiveFailures: 0,
    status: "ok",
    lastOutcome: null,
    lastDetail: null,
    lastRunAt: null,
    brokenSince: null,
    alertedBroken: false,
  };
}

export function isFailureStatus(status: ScrapeStatus): boolean {
  return status !== "ok" && status !== "no_availability";
}

export function applyOutcome(
  previous: HealthState,
  outcome: ScrapeStatus,
  detail: string,
  now: Date,
  failureThreshold: number,
): HealthUpdate {
  const lastRunAt = now.toISOString();
  if (!isFailureStatus(outcome)) {
    const recovered = previous.status === "broken";
    return {
      becameBroken: false,
      recovered,
      state: {
        ...previous,
        consecutiveFailures: 0,
        status: "ok",
        lastOutcome: outcome,
        lastDetail: detail,
        lastRunAt,
        brokenSince: null,
        alertedBroken: recovered ? false : previous.alertedBroken,
      },
    };
  }

  const consecutiveFailures = previous.consecutiveFailures + 1;
  const broken = consecutiveFailures >= failureThreshold;
  const becameBroken = broken && previous.status !== "broken";
  return {
    becameBroken,
    recovered: false,
    state: {
      ...previous,
      consecutiveFailures,
      status: broken ? "broken" : "ok",
      lastOutcome: outcome,
      lastDetail: detail,
      lastRunAt,
      brokenSince: broken ? (previous.brokenSince ?? lastRunAt) : null,
      alertedBroken: becameBroken ? false : previous.alertedBroken,
    },
  };
}
