import { mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { DatabaseSync, type SQLOutputValue } from "node:sqlite";
import type { NormalizedFare } from "../domain/types.js";
import type { HistorySummary } from "../deals/detect.js";
import type { PriorAlert } from "../deals/dedupe.js";
import { freshHealth, type HealthState } from "../health/tracker.js";

export interface ProgressRow {
  scraperId: string;
  origin: string;
  destination: string;
  nextDueAt: string | null;
  focusDate: string | null;
  lastCheckedAt: string | null;
  lastStatus: string | null;
}

export interface HeatRow {
  origin: string;
  destination: string;
  hotUntil: string | null;
}

export interface BackoffRow {
  scraperId: string;
  blockedStreak: number;
  nextAllowedAt: string | null;
}

export class Store {
  private constructor(private readonly db: DatabaseSync) {}

  static open(path: string): Store {
    if (path !== ":memory:") mkdirSync(dirname(path), { recursive: true });
    const db = new DatabaseSync(path);
    db.exec("PRAGMA journal_mode = WAL");
    db.exec("PRAGMA busy_timeout = 5000");
    db.exec(`
      CREATE TABLE IF NOT EXISTS observations (
        id INTEGER PRIMARY KEY,
        source TEXT NOT NULL,
        origin TEXT NOT NULL,
        destination TEXT NOT NULL,
        depart_date TEXT NOT NULL,
        return_date TEXT,
        price_cents INTEGER NOT NULL,
        currency TEXT NOT NULL,
        stops INTEGER,
        airlines TEXT NOT NULL,
        url TEXT NOT NULL,
        displayed_price TEXT NOT NULL,
        observed_at TEXT NOT NULL
      );
      CREATE INDEX IF NOT EXISTS idx_observations_route
        ON observations(origin, destination, currency, observed_at);
      CREATE TABLE IF NOT EXISTS alerts (
        fingerprint TEXT PRIMARY KEY,
        price_cents INTEGER NOT NULL,
        alerted_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS scraper_health (
        scraper_id TEXT PRIMARY KEY,
        consecutive_failures INTEGER NOT NULL,
        status TEXT NOT NULL,
        last_outcome TEXT,
        last_detail TEXT,
        last_run_at TEXT,
        broken_since TEXT,
        alerted_broken INTEGER NOT NULL
      );
      CREATE TABLE IF NOT EXISTS route_progress (
        scraper_id TEXT NOT NULL,
        origin TEXT NOT NULL,
        destination TEXT NOT NULL,
        next_due_at TEXT,
        focus_date TEXT,
        last_checked_at TEXT,
        last_status TEXT,
        PRIMARY KEY (scraper_id, origin, destination)
      );
      CREATE TABLE IF NOT EXISTS route_heat (
        origin TEXT NOT NULL,
        destination TEXT NOT NULL,
        hot_until TEXT,
        PRIMARY KEY (origin, destination)
      );
      CREATE TABLE IF NOT EXISTS scraper_backoff (
        scraper_id TEXT PRIMARY KEY,
        blocked_streak INTEGER NOT NULL,
        next_allowed_at TEXT
      );
    `);
    return new Store(db);
  }

  close(): void {
    this.db.close();
  }

  insertObservation(fare: NormalizedFare): void {
    this.db
      .prepare(
        `INSERT INTO observations (
          source, origin, destination, depart_date, return_date, price_cents, currency,
          stops, airlines, url, displayed_price, observed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        fare.source,
        fare.origin,
        fare.destination,
        fare.departDate,
        fare.returnDate,
        fare.priceCents,
        fare.currency,
        fare.stops,
        JSON.stringify(fare.airlines),
        fare.url,
        fare.displayedPrice,
        fare.observedAt,
      );
  }

  routeStats(
    origin: string,
    destination: string,
    currency: string,
    sinceIso: string,
    beforeIso: string,
  ): HistorySummary {
    const bounds = this.db
      .prepare(
        `SELECT MIN(observed_at) AS oldest, MAX(observed_at) AS newest
         FROM observations
         WHERE origin = ? AND destination = ? AND currency = ? AND observed_at >= ? AND observed_at < ?`,
      )
      .get(origin, destination, currency, sinceIso, beforeIso);
    const rows = this.db
      .prepare(
        `SELECT depart_date, MIN(price_cents) AS price_cents
         FROM observations
         WHERE origin = ? AND destination = ? AND currency = ? AND observed_at >= ? AND observed_at < ?
         GROUP BY depart_date`,
      )
      .all(origin, destination, currency, sinceIso, beforeIso);
    return {
      oldestObservedAt: text(bounds?.oldest),
      newestObservedAt: text(bounds?.newest),
      points: rows.flatMap((row) => {
        const departDate = text(row.depart_date);
        const priceCents = integer(row.price_cents);
        if (!departDate || priceCents === null) return [];
        return [{ departDate, priceCents }];
      }),
    };
  }

  recentDailyPrices(
    origin: string,
    destination: string,
    currency: string,
    limit: number,
  ): number[] {
    const rows = this.db
      .prepare(
        `SELECT MIN(price_cents) AS price_cents
         FROM observations
         WHERE origin = ? AND destination = ? AND currency = ?
         GROUP BY depart_date
         ORDER BY MAX(observed_at) DESC
         LIMIT ?`,
      )
      .all(origin, destination, currency, limit);
    return rows.flatMap((row) => {
      const price = integer(row.price_cents);
      return price === null ? [] : [price];
    });
  }

  getAlert(fingerprint: string): PriorAlert | null {
    const row = this.db
      .prepare("SELECT price_cents, alerted_at FROM alerts WHERE fingerprint = ?")
      .get(fingerprint);
    const priceCents = integer(row?.price_cents);
    const alertedAt = text(row?.alerted_at);
    if (priceCents === null || !alertedAt) return null;
    return { priceCents, alertedAt };
  }

  saveAlert(fingerprint: string, priceCents: number, alertedAt: string): void {
    this.db
      .prepare(
        `INSERT INTO alerts (fingerprint, price_cents, alerted_at) VALUES (?, ?, ?)
         ON CONFLICT(fingerprint) DO UPDATE SET price_cents = excluded.price_cents, alerted_at = excluded.alerted_at`,
      )
      .run(fingerprint, priceCents, alertedAt);
  }

  getHealth(scraperId: string): HealthState {
    const row = this.db.prepare("SELECT * FROM scraper_health WHERE scraper_id = ?").get(scraperId);
    if (!row) return freshHealth(scraperId);
    const status = text(row.status);
    return {
      scraperId,
      consecutiveFailures: integer(row.consecutive_failures) ?? 0,
      status: status === "broken" ? "broken" : "ok",
      lastOutcome: text(row.last_outcome) as HealthState["lastOutcome"],
      lastDetail: text(row.last_detail),
      lastRunAt: text(row.last_run_at),
      brokenSince: text(row.broken_since),
      alertedBroken: integer(row.alerted_broken) === 1,
    };
  }

  saveHealth(state: HealthState): void {
    this.db
      .prepare(
        `INSERT INTO scraper_health (
          scraper_id, consecutive_failures, status, last_outcome, last_detail, last_run_at, broken_since, alerted_broken
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(scraper_id) DO UPDATE SET
          consecutive_failures = excluded.consecutive_failures,
          status = excluded.status,
          last_outcome = excluded.last_outcome,
          last_detail = excluded.last_detail,
          last_run_at = excluded.last_run_at,
          broken_since = excluded.broken_since,
          alerted_broken = excluded.alerted_broken`,
      )
      .run(
        state.scraperId,
        state.consecutiveFailures,
        state.status,
        state.lastOutcome,
        state.lastDetail,
        state.lastRunAt,
        state.brokenSince,
        state.alertedBroken ? 1 : 0,
      );
  }

  listHealth(): HealthState[] {
    return this.db
      .prepare("SELECT scraper_id FROM scraper_health ORDER BY scraper_id")
      .all()
      .flatMap((row) => {
        const id = text(row.scraper_id);
        return id ? [this.getHealth(id)] : [];
      });
  }

  getProgress(scraperId: string, origin: string, destination: string): ProgressRow | null {
    const row = this.db
      .prepare(
        "SELECT * FROM route_progress WHERE scraper_id = ? AND origin = ? AND destination = ?",
      )
      .get(scraperId, origin, destination);
    if (!row) return null;
    return progressFromRow(row);
  }

  saveProgress(row: ProgressRow): void {
    this.db
      .prepare(
        `INSERT INTO route_progress (
          scraper_id, origin, destination, next_due_at, focus_date, last_checked_at, last_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(scraper_id, origin, destination) DO UPDATE SET
          next_due_at = excluded.next_due_at,
          focus_date = excluded.focus_date,
          last_checked_at = excluded.last_checked_at,
          last_status = excluded.last_status`,
      )
      .run(
        row.scraperId,
        row.origin,
        row.destination,
        row.nextDueAt,
        row.focusDate,
        row.lastCheckedAt,
        row.lastStatus,
      );
  }

  getHeat(origin: string, destination: string): HeatRow | null {
    const row = this.db
      .prepare("SELECT hot_until FROM route_heat WHERE origin = ? AND destination = ?")
      .get(origin, destination);
    if (!row) return null;
    return { origin, destination, hotUntil: text(row.hot_until) };
  }

  saveHeat(row: HeatRow): void {
    this.db
      .prepare(
        `INSERT INTO route_heat (origin, destination, hot_until) VALUES (?, ?, ?)
         ON CONFLICT(origin, destination) DO UPDATE SET hot_until = excluded.hot_until`,
      )
      .run(row.origin, row.destination, row.hotUntil);
  }

  getBackoff(scraperId: string): BackoffRow {
    const row = this.db
      .prepare("SELECT * FROM scraper_backoff WHERE scraper_id = ?")
      .get(scraperId);
    if (!row) return { scraperId, blockedStreak: 0, nextAllowedAt: null };
    return {
      scraperId,
      blockedStreak: integer(row.blocked_streak) ?? 0,
      nextAllowedAt: text(row.next_allowed_at),
    };
  }

  saveBackoff(row: BackoffRow): void {
    this.db
      .prepare(
        `INSERT INTO scraper_backoff (scraper_id, blocked_streak, next_allowed_at) VALUES (?, ?, ?)
         ON CONFLICT(scraper_id) DO UPDATE SET
           blocked_streak = excluded.blocked_streak,
           next_allowed_at = excluded.next_allowed_at`,
      )
      .run(row.scraperId, row.blockedStreak, row.nextAllowedAt);
  }
}

function progressFromRow(row: Record<string, SQLOutputValue>): ProgressRow {
  return {
    scraperId: text(row.scraper_id) ?? "",
    origin: text(row.origin) ?? "",
    destination: text(row.destination) ?? "",
    nextDueAt: text(row.next_due_at),
    focusDate: text(row.focus_date),
    lastCheckedAt: text(row.last_checked_at),
    lastStatus: text(row.last_status),
  };
}

function text(value: SQLOutputValue | undefined): string | null {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "bigint") return String(value);
  return null;
}

function integer(value: SQLOutputValue | undefined): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "bigint") return Number(value);
  return null;
}
