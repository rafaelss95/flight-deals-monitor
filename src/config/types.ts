import type { Airport, TargetPrice } from "../domain/types.js";

export interface DealSettings {
  percentBelowAverage: number;
  minSamples: number;
  minHistorySpanDays: number;
  historyWindowDays: number;
  absurdMinCents: number;
  absurdMaxCents: number;
  realertDropRatio: number;
  minRealertMinutes: number;
  maxAlertsPerRun: number;
  volatilityThreshold: number;
}

export interface ScheduleSettings {
  normalIntervalMinutes: number;
  hotIntervalMinutes: number;
  hotDurationHours: number;
  jitterRatio: number;
  minDelayMs: number;
  maxDelayMs: number;
  backoffBaseMs: number;
  backoffMaxMs: number;
  failureThreshold: number;
  dateHorizonDays: number;
  dateStrideDays: number;
  calendarStrideDays: number;
  timeZone: string;
}

export interface BrowserSettings {
  headless: boolean;
  navigationTimeoutMs: number;
}

export interface ScraperToggle {
  enabled: boolean;
}

export interface SmokeSettings {
  origin: string;
  destination: string;
  daysAhead: number;
}

export interface Settings {
  currency: "BRL";
  locale: string;
  cabin: "economy";
  adults: number;
  deal: DealSettings;
  schedule: ScheduleSettings;
  browser: BrowserSettings;
  scrapers: Record<string, ScraperToggle>;
  smoke: SmokeSettings;
}

export interface RouteConfig {
  origins: Airport[];
  destinations: Airport[];
  targets: TargetPrice[];
}
