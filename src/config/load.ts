import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Airport, TargetPrice } from "../domain/types.js";
import type { RouteConfig, Settings } from "./types.js";

const IATA = /^[A-Z]{3}$/;

export function loadSettings(configDir: string): Settings {
  const raw = readJson(resolve(configDir, "settings.json"));
  return parseSettings(raw);
}

export function loadRoutes(configDir: string): RouteConfig {
  const raw = readJson(resolve(configDir, "routes.json"));
  return parseRoutes(raw);
}

function readJson(path: string): unknown {
  let text: string;
  try {
    text = readFileSync(path, "utf8");
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    throw new Error(`Could not read ${path}: ${message}`);
  }
  try {
    return JSON.parse(text) as unknown;
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    throw new Error(`Invalid JSON in ${path}: ${message}`);
  }
}

export function parseSettings(raw: unknown): Settings {
  const record = asRecord(raw, "settings");
  const deal = asRecord(record.deal, "deal");
  const schedule = asRecord(record.schedule, "schedule");
  const browser = asRecord(record.browser, "browser");
  const scrapersRaw = asRecord(record.scrapers, "scrapers");
  const smoke = asRecord(record.smoke, "smoke");
  if (record.currency !== "BRL")
    throw new Error("currency must be BRL. Currency conversion is not performed.");
  if (record.cabin !== "economy") throw new Error("cabin must be economy in this version.");

  const scrapers: Settings["scrapers"] = {};
  for (const [id, value] of Object.entries(scrapersRaw)) {
    const toggle = asRecord(value, `scrapers.${id}`);
    scrapers[id] = { enabled: asBoolean(toggle.enabled, `scrapers.${id}.enabled`) };
  }

  return {
    currency: "BRL",
    locale: asString(record.locale, "locale"),
    cabin: "economy",
    adults: asInt(record.adults, "adults", 1, 9),
    deal: {
      percentBelowAverage: asRatio(deal.percentBelowAverage, "deal.percentBelowAverage"),
      minSamples: asInt(deal.minSamples, "deal.minSamples", 1, 500),
      minHistorySpanDays: asInt(deal.minHistorySpanDays, "deal.minHistorySpanDays", 0, 3650),
      historyWindowDays: asInt(deal.historyWindowDays, "deal.historyWindowDays", 1, 3650),
      absurdMinCents: asInt(deal.absurdMinCents, "deal.absurdMinCents", 1, 100_000_000),
      absurdMaxCents: asInt(deal.absurdMaxCents, "deal.absurdMaxCents", 1, 100_000_000),
      realertDropRatio: asRatio(deal.realertDropRatio, "deal.realertDropRatio"),
      minRealertMinutes: asInt(deal.minRealertMinutes, "deal.minRealertMinutes", 0, 100_000),
      maxAlertsPerRun: asInt(deal.maxAlertsPerRun, "deal.maxAlertsPerRun", 1, 20),
      volatilityThreshold: asRatio(deal.volatilityThreshold, "deal.volatilityThreshold"),
    },
    schedule: {
      normalIntervalMinutes: asInt(
        schedule.normalIntervalMinutes,
        "schedule.normalIntervalMinutes",
        1,
        10_000,
      ),
      hotIntervalMinutes: asInt(
        schedule.hotIntervalMinutes,
        "schedule.hotIntervalMinutes",
        1,
        10_000,
      ),
      hotDurationHours: asInt(schedule.hotDurationHours, "schedule.hotDurationHours", 1, 24 * 30),
      jitterRatio: asUnit(schedule.jitterRatio, "schedule.jitterRatio"),
      minDelayMs: asInt(schedule.minDelayMs, "schedule.minDelayMs", 0, 3_600_000),
      maxDelayMs: asInt(schedule.maxDelayMs, "schedule.maxDelayMs", 0, 3_600_000),
      backoffBaseMs: asInt(schedule.backoffBaseMs, "schedule.backoffBaseMs", 1_000, 86_400_000),
      backoffMaxMs: asInt(schedule.backoffMaxMs, "schedule.backoffMaxMs", 1_000, 86_400_000),
      failureThreshold: asInt(schedule.failureThreshold, "schedule.failureThreshold", 1, 100),
      dateHorizonDays: asInt(schedule.dateHorizonDays, "schedule.dateHorizonDays", 1, 400),
      dateStrideDays: asInt(schedule.dateStrideDays, "schedule.dateStrideDays", 1, 60),
      calendarStrideDays: asInt(schedule.calendarStrideDays, "schedule.calendarStrideDays", 1, 120),
      timeZone: asString(schedule.timeZone, "schedule.timeZone"),
    },
    browser: {
      headless: asBoolean(browser.headless, "browser.headless"),
      navigationTimeoutMs: asInt(
        browser.navigationTimeoutMs,
        "browser.navigationTimeoutMs",
        5_000,
        180_000,
      ),
    },
    scrapers,
    smoke: {
      origin: asIata(smoke.origin, "smoke.origin"),
      destination: asIata(smoke.destination, "smoke.destination"),
      daysAhead: asInt(smoke.daysAhead, "smoke.daysAhead", 1, 365),
    },
  };
}

export function parseRoutes(raw: unknown): RouteConfig {
  const record = asRecord(raw, "routes");
  const origins = asAirports(record.origins, "origins");
  const destinations = asAirports(record.destinations, "destinations");
  const targets = asTargets(record.targets);
  const forbidden = [...origins, ...destinations].filter((airport) => airport.code === "MCZ");
  if (forbidden.length > 0) throw new Error("Maceio (MCZ) is out of scope.");
  if (origins.length === 0 || destinations.length === 0)
    throw new Error("Provide origins and destinations.");
  return { origins, destinations, targets };
}

function asAirports(value: unknown, label: string): Airport[] {
  if (!Array.isArray(value)) throw new Error(`${label} must be a list.`);
  return value.map((item, index) => {
    const record = asRecord(item, `${label}[${index}]`);
    return {
      code: asIata(record.code, `${label}[${index}].code`),
      city: asString(record.city, `${label}[${index}].city`),
      metro: asString(record.metro, `${label}[${index}].metro`),
      country: asString(record.country, `${label}[${index}].country`),
    };
  });
}

function asTargets(value: unknown): TargetPrice[] {
  if (!Array.isArray(value)) throw new Error("targets must be a list.");
  return value.map((item, index) => {
    const record = asRecord(item, `targets[${index}]`);
    return {
      origin: asIata(record.origin, `targets[${index}].origin`),
      destination: asIata(record.destination, `targets[${index}].destination`),
      targetCents: asInt(record.targetCents, `targets[${index}].targetCents`, 1, 100_000_000),
    };
  });
}

function asRecord(value: unknown, label: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`${label} must be an object.`);
  }
  return value as Record<string, unknown>;
}

function asString(value: unknown, label: string): string {
  if (typeof value !== "string" || value.trim() === "")
    throw new Error(`${label} must be a non-empty string.`);
  return value;
}

function asBoolean(value: unknown, label: string): boolean {
  if (typeof value !== "boolean") throw new Error(`${label} must be true or false.`);
  return value;
}

function asInt(value: unknown, label: string, min: number, max: number): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) {
    throw new Error(`${label} must be an integer between ${min} and ${max}.`);
  }
  return value;
}

function asRatio(value: unknown, label: string): number {
  if (typeof value !== "number" || value <= 0 || value >= 1) {
    throw new Error(`${label} must be a number between 0 and 1.`);
  }
  return value;
}

function asUnit(value: unknown, label: string): number {
  if (typeof value !== "number" || value < 0 || value > 1) {
    throw new Error(`${label} must be a number from 0 to 1.`);
  }
  return value;
}

function asIata(value: unknown, label: string): string {
  const text = asString(value, label);
  if (!IATA.test(text)) throw new Error(`${label} must be a 3-letter IATA code.`);
  return text;
}
