import { addDays, isoDateInTimeZone, nextFocusDate } from "../domain/dates.js";
import { buildRoutePairs } from "../domain/routes.js";
import { coefficientOfVariation } from "../deals/detect.js";
import type { BrowserPool } from "../browser/pool.js";
import type { Settings } from "../config/types.js";
import type { RouteConfig } from "../config/types.js";
import type { Store } from "../db/database.js";
import { readRepairConfig, recordBreakage } from "../health/repair.js";
import {
  jitteredMs,
  pickNextSearch,
  soonestFutureIso,
  type DueCandidate,
} from "../schedule/pick.js";
import type { Scraper } from "../scrapers/registry.js";
import { readTelegramConfig, sendTelegram } from "../alerts/telegram.js";
import { log } from "../log.js";
import { handleScrape } from "./handle-scrape.js";
import type { SearchRequest } from "../domain/types.js";

export async function runMonitor(input: {
  settings: Settings;
  routes: RouteConfig;
  scrapers: readonly Scraper[];
  store: Store;
  browser: BrowserPool;
  env: NodeJS.ProcessEnv;
  isStopped: () => boolean;
}): Promise<void> {
  const telegram = readTelegramConfig(input.env);
  const repair = readRepairConfig(input.env);
  let lastScraperId: string | null = null;
  log("info", "Monitor started.", {
    scrapers: input.scrapers.map((scraper) => scraper.id).join(","),
    routes: buildRoutePairs(input.routes.origins, input.routes.destinations).length,
  });

  while (!input.isStopped()) {
    const now = new Date();
    const candidates = buildCandidates(input, now);
    const blockedUntil = new Map(
      input.scrapers.map((scraper) => [
        scraper.id,
        input.store.getBackoff(scraper.id).nextAllowedAt,
      ]),
    );
    const picked = pickNextSearch({ candidates, now, lastScraperId, blockedUntil });
    if (!picked) {
      const waitMs = waitForNext(candidates, blockedUntil, now);
      await sleep(waitMs, input.isStopped);
      continue;
    }

    const scraper = input.scrapers.find((item) => item.id === picked.scraperId);
    if (!scraper) continue;
    const request = searchRequest(input.settings, picked, now);
    log("info", `Searching ${scraper.displayName} ${request.origin}→${request.destination}`, {
      date: request.focusDate,
    });
    const result = await input.browser
      .withPage(scraper.id, (page) => scraper.search(request, page))
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : String(error);
        return { status: "error" as const, fares: [], detail: message, htmlSnapshot: null };
      });

    const summary = await handleScrape({
      store: input.store,
      settings: input.settings,
      targets: input.routes.targets,
      scraperId: scraper.id,
      displayName: scraper.displayName,
      origin: request.origin,
      destination: request.destination,
      result,
      now: new Date(),
      notifyDeals: (text) => sendTelegram(telegram, telegram.chatId, text).then(() => undefined),
      notifyAdmin: (text) =>
        sendTelegram(telegram, telegram.adminChatId, text).then(() => undefined),
      onBroken: (report) => recordBreakage(repair, report),
    });
    log(
      "info",
      `${scraper.displayName} ${request.origin}→${request.destination}: ${summary.outcome}`,
      {
        detail: summary.detail,
        stored: summary.stored,
        deals: summary.deals,
      },
    );

    const finished = new Date();
    rememberHeat(input, request, summary.deals > 0, finished);
    rememberProgress(input, scraper, request, summary.outcome, finished);
    rememberBackoff(input, scraper.id, summary.outcome, finished);
    lastScraperId = scraper.id;
    await sleep(
      jitteredMs(randomDelay(input.settings), input.settings.schedule.jitterRatio, Math.random),
      input.isStopped,
    );
  }
}

function buildCandidates(
  input: { settings: Settings; routes: RouteConfig; scrapers: readonly Scraper[]; store: Store },
  now: Date,
): DueCandidate[] {
  const pairs = buildRoutePairs(input.routes.origins, input.routes.destinations);
  const candidates: DueCandidate[] = [];
  for (const scraper of input.scrapers) {
    for (const pair of pairs) {
      const progress = input.store.getProgress(scraper.id, pair.origin.code, pair.destination.code);
      const heat = input.store.getHeat(pair.origin.code, pair.destination.code);
      candidates.push({
        scraperId: scraper.id,
        origin: pair.origin.code,
        destination: pair.destination.code,
        nextDueAt: progress?.nextDueAt ?? null,
        focusDate: progress?.focusDate ?? null,
        hot: Boolean(heat?.hotUntil && heat.hotUntil > now.toISOString()),
      });
    }
  }
  return candidates;
}

function focusInWindow(stored: string | null, windowStart: string, windowEnd: string): string {
  if (stored && stored >= windowStart && stored <= windowEnd) return stored;
  return windowStart;
}

function strideFor(scraper: Scraper, settings: Settings): number {
  return scraper.coversFlexibleDates
    ? settings.schedule.calendarStrideDays
    : settings.schedule.dateStrideDays;
}

function searchRequest(settings: Settings, candidate: DueCandidate, now: Date): SearchRequest {
  const today = isoDateInTimeZone(now, settings.schedule.timeZone);
  const windowStart = addDays(today, 1);
  const windowEnd = addDays(today, settings.schedule.dateHorizonDays);
  const focusDate = focusInWindow(candidate.focusDate, windowStart, windowEnd);
  return {
    origin: candidate.origin,
    destination: candidate.destination,
    windowStart,
    windowEnd,
    focusDate,
    cabin: "economy",
    adults: settings.adults,
    currency: "BRL",
    locale: settings.locale,
  };
}

function rememberProgress(
  input: { settings: Settings; store: Store },
  scraper: Scraper,
  request: SearchRequest,
  outcome: string,
  now: Date,
): void {
  const heat = input.store.getHeat(request.origin, request.destination);
  const hot = Boolean(heat?.hotUntil && heat.hotUntil > now.toISOString());
  const intervalMin = hot
    ? input.settings.schedule.hotIntervalMinutes
    : input.settings.schedule.normalIntervalMinutes;
  const readable = outcome === "ok" || outcome === "no_availability";
  const focusDate = readable
    ? nextFocusDate(
        request.focusDate,
        request.windowStart,
        request.windowEnd,
        strideFor(scraper, input.settings),
      )
    : request.focusDate;
  input.store.saveProgress({
    scraperId: scraper.id,
    origin: request.origin,
    destination: request.destination,
    nextDueAt: new Date(
      now.getTime() +
        jitteredMs(intervalMin * 60_000, input.settings.schedule.jitterRatio, Math.random),
    ).toISOString(),
    focusDate,
    lastCheckedAt: now.toISOString(),
    lastStatus: outcome,
  });
}

function rememberHeat(
  input: { settings: Settings; store: Store },
  request: SearchRequest,
  foundDeal: boolean,
  now: Date,
): void {
  const prices = input.store.recentDailyPrices(request.origin, request.destination, "BRL", 6);
  const volatile = (coefficientOfVariation(prices) ?? 0) >= input.settings.deal.volatilityThreshold;
  if (!foundDeal && !volatile) return;
  const until = new Date(
    now.getTime() + input.settings.schedule.hotDurationHours * 3_600_000,
  ).toISOString();
  const current = input.store.getHeat(request.origin, request.destination);
  if (current?.hotUntil && current.hotUntil > until) return;
  input.store.saveHeat({
    origin: request.origin,
    destination: request.destination,
    hotUntil: until,
  });
}

function rememberBackoff(
  input: { settings: Settings; store: Store },
  scraperId: string,
  outcome: string,
  now: Date,
): void {
  const current = input.store.getBackoff(scraperId);
  if (outcome === "blocked" || outcome === "error") {
    const streak = current.blockedStreak + 1;
    const raw = Math.min(
      input.settings.schedule.backoffMaxMs,
      input.settings.schedule.backoffBaseMs * 2 ** (streak - 1),
    );
    input.store.saveBackoff({
      scraperId,
      blockedStreak: streak,
      nextAllowedAt: new Date(
        now.getTime() + jitteredMs(raw, input.settings.schedule.jitterRatio, Math.random),
      ).toISOString(),
    });
    return;
  }
  input.store.saveBackoff({ scraperId, blockedStreak: 0, nextAllowedAt: null });
}

function randomDelay(settings: Settings): number {
  const span = Math.max(0, settings.schedule.maxDelayMs - settings.schedule.minDelayMs);
  return settings.schedule.minDelayMs + Math.floor(Math.random() * (span + 1));
}

function waitForNext(
  candidates: readonly DueCandidate[],
  blockedUntil: ReadonlyMap<string, string | null>,
  now: Date,
): number {
  const nowIso = now.toISOString();
  const nextDue = soonestFutureIso(
    candidates.map((candidate) => candidate.nextDueAt),
    nowIso,
  );
  const nextAllowed = soonestFutureIso([...blockedUntil.values()], nowIso);
  const target = [nextDue, nextAllowed]
    .filter((value): value is string => value !== null)
    .sort()[0];
  if (!target) return 30_000;
  return Math.min(Math.max(1_000, Date.parse(target) - now.getTime()), 60_000);
}

async function sleep(ms: number, isStopped: () => boolean): Promise<void> {
  const step = 500;
  let left = ms;
  while (left > 0 && !isStopped()) {
    await new Promise((resolve) => setTimeout(resolve, Math.min(step, left)));
    left -= step;
  }
}
