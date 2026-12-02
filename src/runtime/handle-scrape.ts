import { cheapestPerDate, splitAbsurd } from "../domain/normalize.js";
import type { ScrapeResult, ScrapeStatus } from "../domain/types.js";
import type { Settings } from "../config/types.js";
import type { TargetPrice } from "../domain/types.js";
import { findTarget } from "../domain/routes.js";
import { evaluateDeal, type DealDecision } from "../deals/detect.js";
import { dealFingerprint, isNewAlert } from "../deals/dedupe.js";
import {
  formatBrokenMessage,
  formatDealMessage,
  formatRecoveredMessage,
  type DealLine,
} from "../alerts/format.js";
import type { Store } from "../db/database.js";
import { applyOutcome } from "../health/tracker.js";
import type { IncidentReport } from "../health/issue.js";
import { log } from "../log.js";

export interface HandleSummary {
  outcome: ScrapeStatus;
  detail: string;
  stored: number;
  deals: number;
  becameBroken: boolean;
  recovered: boolean;
}

export async function handleScrape(input: {
  store: Store;
  settings: Settings;
  targets: readonly TargetPrice[];
  scraperId: string;
  displayName: string;
  origin: string;
  destination: string;
  result: ScrapeResult;
  now: Date;
  notifyDeals: (text: string) => Promise<void>;
  notifyAdmin: (text: string) => Promise<void>;
  onBroken: (report: IncidentReport) => Promise<void>;
}): Promise<HandleSummary> {
  const assessed = assess(input.result, input.settings);
  const previous = input.store.getHealth(input.scraperId);
  const update = applyOutcome(
    previous,
    assessed.outcome,
    assessed.detail,
    input.now,
    input.settings.schedule.failureThreshold,
  );
  input.store.saveHealth(update.state);

  if (update.becameBroken || (update.state.status === "broken" && !update.state.alertedBroken)) {
    const report: IncidentReport = {
      scraperId: input.scraperId,
      displayName: input.displayName,
      outcome: assessed.outcome,
      detail: assessed.detail,
      consecutiveFailures: update.state.consecutiveFailures,
      observedAt: input.now.toISOString(),
      htmlSnapshot: input.result.htmlSnapshot,
      incidentId: `${input.now.toISOString().replaceAll(":", "-")}-${input.scraperId}`,
    };
    try {
      await input.onBroken(report);
      await input.notifyAdmin(
        formatBrokenMessage({
          displayName: input.displayName,
          outcome: assessed.outcome,
          detail: assessed.detail,
          consecutiveFailures: update.state.consecutiveFailures,
          incidentId: report.incidentId,
        }),
      );
      input.store.saveHealth({ ...update.state, alertedBroken: true });
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      log("error", "Could not report that the source broke. Will try again on the next search.", {
        message,
      });
    }
  } else if (update.recovered) {
    try {
      await input.notifyAdmin(formatRecoveredMessage(input.displayName));
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      log("error", "Could not report that the source recovered.", { message });
    }
  }

  let deals = 0;
  if (assessed.outcome === "ok") {
    deals = await alertDeals(input, assessed.fares);
  }

  return {
    outcome: assessed.outcome,
    detail: assessed.detail,
    stored: assessed.outcome === "ok" ? assessed.fares.length : 0,
    deals,
    becameBroken: update.becameBroken,
    recovered: update.recovered,
  };
}

async function alertDeals(
  input: {
    store: Store;
    settings: Settings;
    targets: readonly TargetPrice[];
    scraperId: string;
    displayName: string;
    origin: string;
    destination: string;
    now: Date;
    notifyDeals: (text: string) => Promise<void>;
  },
  fares: ScrapeResult["fares"],
): Promise<number> {
  const since = new Date(
    input.now.getTime() - input.settings.deal.historyWindowDays * 86_400_000,
  ).toISOString();
  const history = input.store.routeStats(
    input.origin,
    input.destination,
    "BRL",
    since,
    input.now.toISOString(),
  );
  const target = findTarget(input.targets, input.origin, input.destination);
  const fresh: DealLine[] = [];
  for (const fare of fares) {
    const decision: DealDecision = evaluateDeal({
      priceCents: fare.priceCents,
      history,
      threshold: input.settings.deal.percentBelowAverage,
      minSamples: input.settings.deal.minSamples,
      minHistorySpanDays: input.settings.deal.minHistorySpanDays,
      targetCents: target?.targetCents ?? null,
    });
    input.store.insertObservation(fare);
    if (!decision.isDeal) continue;
    const fingerprint = dealFingerprint(fare);
    const previous = input.store.getAlert(fingerprint);
    if (
      !isNewAlert(
        previous,
        fare.priceCents,
        input.now,
        input.settings.deal.realertDropRatio,
        input.settings.deal.minRealertMinutes,
      )
    ) {
      continue;
    }
    fresh.push({ fare, decision });
  }

  if (fresh.length === 0) return 0;
  fresh.sort((a, b) => score(b) - score(a) || a.fare.priceCents - b.fare.priceCents);
  const shown = fresh.slice(0, input.settings.deal.maxAlertsPerRun);
  const hidden = fresh.length - shown.length;
  try {
    await input.notifyDeals(formatDealMessage(input.displayName, shown, hidden));
    for (const deal of fresh) {
      input.store.saveAlert(
        dealFingerprint(deal.fare),
        deal.fare.priceCents,
        input.now.toISOString(),
      );
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    log(
      "error",
      "Failed to send the deal alert. The price was stored and the alert will be retried.",
      { message },
    );
  }
  return fresh.length;
}

function assess(
  result: ScrapeResult,
  settings: Settings,
): { outcome: ScrapeStatus; detail: string; fares: ScrapeResult["fares"] } {
  if (result.status !== "ok") return { outcome: result.status, detail: result.detail, fares: [] };
  const collapsed = cheapestPerDate(result.fares);
  const split = splitAbsurd(collapsed, settings.deal.absurdMinCents, settings.deal.absurdMaxCents);
  if (split.sane.length === 0) {
    return {
      outcome: split.absurdCount > 0 ? "absurd" : "empty",
      detail:
        split.absurdCount > 0
          ? `${split.absurdCount} prices were outside the accepted range. None were stored.`
          : result.detail,
      fares: [],
    };
  }
  const detail =
    split.absurdCount > 0
      ? `${result.detail} ${split.absurdCount} absurd prices were ignored.`
      : result.detail;
  return { outcome: "ok", detail, fares: split.sane };
}

function score(deal: DealLine): number {
  if (deal.decision.percentBelow !== null) return deal.decision.percentBelow;
  if (deal.decision.targetCents && deal.decision.targetCents > 0) {
    return (deal.decision.targetCents - deal.fare.priceCents) / deal.decision.targetCents;
  }
  return 0;
}
