"""SQLite observation repository. Construct one and pass it in."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from flight_deals.configuration.watch import WatchPreferences
from flight_deals.deals.dedupe import PriorAlert
from flight_deals.deals.detect import HistoryPoint, HistorySummary
from flight_deals.domain.enums import Currency, HealthStatus, ScrapeStatus, TripKind, parse_trip
from flight_deals.domain.types import NormalizedFare
from flight_deals.health.tracker import HealthState, fresh_health

_SCHEMA = """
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
CREATE INDEX IF NOT EXISTS observations_route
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
CREATE TABLE IF NOT EXISTS watch_preference (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    anywhere INTEGER NOT NULL,
    fare_kinds TEXT NOT NULL,
    trip TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS watch_origin (
    code TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS watch_destination (
    code TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS watch_month (
    month TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS watch_date (
    depart_date TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS watch_source (
    source TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS telegram_cursor (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    update_offset INTEGER NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class ProgressRow:
    """When a route should be searched again."""

    destination: str
    focus_date: str | None
    last_checked_at: str | None
    last_status: str | None
    next_due_at: str | None
    origin: str
    scraper_id: str


@dataclass(frozen=True, slots=True)
class HeatRow:
    """How long a route stays on the short interval."""

    destination: str
    hot_until: str | None
    origin: str


@dataclass(frozen=True, slots=True)
class BackoffRow:
    """How long a source stays paused after a block."""

    blocked_streak: int
    next_allowed_at: str | None
    scraper_id: str


class ObservationRepository:
    """Reads and writes the SQLite file for one monitor process."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """Wrap an open connection. Prefer :meth:`open`."""
        self._connection = connection

    @classmethod
    def open(cls, path: str) -> ObservationRepository:
        """Open or create the database at ``path`` (``:memory:`` is allowed)."""
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.executescript(_SCHEMA)
        _ensure_fare_kinds_column(connection)
        return cls(connection)

    def close(self) -> None:
        """Close the connection."""
        self._connection.close()

    def insert_observation(self, fare: NormalizedFare) -> None:
        """Store one accepted fare."""
        self._connection.execute(
            """
            INSERT INTO observations (
                source, origin, destination, depart_date, return_date, price_cents, currency,
                stops, airlines, url, displayed_price, observed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fare.source.value,
                fare.origin,
                fare.destination,
                fare.depart_date,
                fare.return_date,
                fare.price_cents,
                fare.currency.value,
                fare.stops,
                json.dumps(list(fare.airlines)),
                fare.url,
                fare.displayed_price,
                fare.observed_at,
            ),
        )
        self._connection.commit()

    def route_stats(
        self,
        origin: str,
        destination: str,
        currency: Currency,
        since_iso: str,
        before_iso: str,
    ) -> HistorySummary:
        """Return the per-date minimums observed in the window."""
        bounds = self._connection.execute(
            """
            SELECT MIN(observed_at) AS oldest, MAX(observed_at) AS newest
            FROM observations
            WHERE origin = ? AND destination = ? AND currency = ?
              AND observed_at >= ? AND observed_at < ?
            """,
            (origin, destination, currency.value, since_iso, before_iso),
        ).fetchone()
        rows = self._connection.execute(
            """
            SELECT depart_date, MIN(price_cents) AS price_cents
            FROM observations
            WHERE origin = ? AND destination = ? AND currency = ?
              AND observed_at >= ? AND observed_at < ?
            GROUP BY depart_date
            """,
            (origin, destination, currency.value, since_iso, before_iso),
        ).fetchall()
        points = tuple(
            HistoryPoint(depart_date=str(row["depart_date"]), price_cents=int(row["price_cents"]))
            for row in rows
            if row["depart_date"] is not None and row["price_cents"] is not None
        )
        oldest = _text(bounds["oldest"]) if bounds is not None else None
        newest = _text(bounds["newest"]) if bounds is not None else None
        return HistorySummary(newest_observed_at=newest, oldest_observed_at=oldest, points=points)

    def recent_daily_prices(
        self,
        origin: str,
        destination: str,
        currency: Currency,
        limit: int,
    ) -> list[int]:
        """Return recent per-date minimums, newest observation first."""
        rows = self._connection.execute(
            """
            SELECT MIN(price_cents) AS price_cents
            FROM observations
            WHERE origin = ? AND destination = ? AND currency = ?
            GROUP BY depart_date
            ORDER BY MAX(observed_at) DESC
            LIMIT ?
            """,
            (origin, destination, currency.value, limit),
        ).fetchall()
        return [int(row["price_cents"]) for row in rows if row["price_cents"] is not None]

    def get_alert(self, fingerprint: str) -> PriorAlert | None:
        """Return the last alert for this fingerprint."""
        row = self._connection.execute(
            "SELECT price_cents, alerted_at FROM alerts WHERE fingerprint = ?",
            (fingerprint,),
        ).fetchone()
        if row is None or row["alerted_at"] is None:
            return None
        return PriorAlert(alerted_at=str(row["alerted_at"]), price_cents=int(row["price_cents"]))

    def save_alert(self, fingerprint: str, price_cents: int, alerted_at: str) -> None:
        """Remember that this fingerprint was sent."""
        self._connection.execute(
            """
            INSERT INTO alerts (fingerprint, price_cents, alerted_at) VALUES (?, ?, ?)
            ON CONFLICT(fingerprint) DO UPDATE SET
                price_cents = excluded.price_cents,
                alerted_at = excluded.alerted_at
            """,
            (fingerprint, price_cents, alerted_at),
        )
        self._connection.commit()

    def get_health(self, scraper_id: str) -> HealthState:
        """Return health for one source, or a fresh record."""
        row = self._connection.execute(
            "SELECT * FROM scraper_health WHERE scraper_id = ?",
            (scraper_id,),
        ).fetchone()
        if row is None:
            return fresh_health(scraper_id)
        return _health_from_row(scraper_id, row)

    def save_health(self, state: HealthState) -> None:
        """Upsert health for one source."""
        self._connection.execute(
            """
            INSERT INTO scraper_health (
                scraper_id, consecutive_failures, status, last_outcome, last_detail,
                last_run_at, broken_since, alerted_broken
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scraper_id) DO UPDATE SET
                consecutive_failures = excluded.consecutive_failures,
                status = excluded.status,
                last_outcome = excluded.last_outcome,
                last_detail = excluded.last_detail,
                last_run_at = excluded.last_run_at,
                broken_since = excluded.broken_since,
                alerted_broken = excluded.alerted_broken
            """,
            (
                state.scraper_id,
                state.consecutive_failures,
                state.status.value,
                None if state.last_outcome is None else state.last_outcome.value,
                state.last_detail,
                state.last_run_at,
                state.broken_since,
                int(state.alerted_broken),
            ),
        )
        self._connection.commit()

    def list_health(self) -> list[HealthState]:
        """Return every stored health row, ordered by source."""
        rows = self._connection.execute(
            "SELECT scraper_id FROM scraper_health ORDER BY scraper_id",
        ).fetchall()
        return [self.get_health(str(row["scraper_id"])) for row in rows]

    def get_progress(self, scraper_id: str, origin: str, destination: str) -> ProgressRow | None:
        """Return schedule progress for one route."""
        row = self._connection.execute(
            """
            SELECT * FROM route_progress
            WHERE scraper_id = ? AND origin = ? AND destination = ?
            """,
            (scraper_id, origin, destination),
        ).fetchone()
        if row is None:
            return None
        return _progress_from_row(row)

    def save_progress(self, row: ProgressRow) -> None:
        """Upsert schedule progress."""
        self._connection.execute(
            """
            INSERT INTO route_progress (
                scraper_id, origin, destination, next_due_at,
                focus_date, last_checked_at, last_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scraper_id, origin, destination) DO UPDATE SET
                next_due_at = excluded.next_due_at,
                focus_date = excluded.focus_date,
                last_checked_at = excluded.last_checked_at,
                last_status = excluded.last_status
            """,
            (
                row.scraper_id,
                row.origin,
                row.destination,
                row.next_due_at,
                row.focus_date,
                row.last_checked_at,
                row.last_status,
            ),
        )
        self._connection.commit()

    def get_heat(self, origin: str, destination: str) -> HeatRow | None:
        """Return the hot-until timestamp for a route."""
        row = self._connection.execute(
            "SELECT hot_until FROM route_heat WHERE origin = ? AND destination = ?",
            (origin, destination),
        ).fetchone()
        if row is None:
            return None
        return HeatRow(destination=destination, hot_until=_text(row["hot_until"]), origin=origin)

    def save_heat(self, row: HeatRow) -> None:
        """Upsert the hot-until timestamp."""
        self._connection.execute(
            """
            INSERT INTO route_heat (origin, destination, hot_until) VALUES (?, ?, ?)
            ON CONFLICT(origin, destination) DO UPDATE SET hot_until = excluded.hot_until
            """,
            (row.origin, row.destination, row.hot_until),
        )
        self._connection.commit()

    def get_backoff(self, scraper_id: str) -> BackoffRow:
        """Return the backoff row, or a zero streak."""
        row = self._connection.execute(
            "SELECT * FROM scraper_backoff WHERE scraper_id = ?",
            (scraper_id,),
        ).fetchone()
        if row is None:
            return BackoffRow(blocked_streak=0, next_allowed_at=None, scraper_id=scraper_id)
        return BackoffRow(
            blocked_streak=int(row["blocked_streak"]),
            next_allowed_at=_text(row["next_allowed_at"]),
            scraper_id=scraper_id,
        )

    def save_backoff(self, row: BackoffRow) -> None:
        """Upsert backoff for one source."""
        self._connection.execute(
            """
            INSERT INTO scraper_backoff (scraper_id, blocked_streak, next_allowed_at)
            VALUES (?, ?, ?)
            ON CONFLICT(scraper_id) DO UPDATE SET
                blocked_streak = excluded.blocked_streak,
                next_allowed_at = excluded.next_allowed_at
            """,
            (row.scraper_id, row.blocked_streak, row.next_allowed_at),
        )
        self._connection.commit()

    def load_watch(self, defaults: WatchPreferences) -> WatchPreferences:
        """Return the saved watch list, writing ``defaults`` the first time."""
        row = self._connection.execute(
            "SELECT anywhere, fare_kinds, trip FROM watch_preference WHERE id = 1",
        ).fetchone()
        if row is None:
            self.save_watch(defaults)
            return defaults
        trip = parse_trip(str(row["trip"]))
        return WatchPreferences(
            anywhere=int(row["anywhere"]) == 1,
            dates=_codes(
                self._connection,
                "SELECT depart_date AS value FROM watch_date ORDER BY 1",
            ),
            destinations=_codes(
                self._connection, "SELECT code AS value FROM watch_destination ORDER BY 1"
            ),
            enabled_sources=_codes(
                self._connection, "SELECT source AS value FROM watch_source ORDER BY 1"
            ),
            fare_kinds=_fare_kinds(row["fare_kinds"]),
            months=_codes(self._connection, "SELECT month AS value FROM watch_month ORDER BY 1"),
            origins=_codes(self._connection, "SELECT code AS value FROM watch_origin ORDER BY 1"),
            trip=TripKind.ONE_WAY if trip is None else trip,
        )

    def save_watch(self, preferences: WatchPreferences) -> None:
        """Replace the saved watch list."""
        self._connection.execute("DELETE FROM watch_origin")
        self._connection.execute("DELETE FROM watch_destination")
        self._connection.execute("DELETE FROM watch_month")
        self._connection.execute("DELETE FROM watch_date")
        self._connection.execute("DELETE FROM watch_source")
        self._connection.execute(
            """
            INSERT INTO watch_preference (id, anywhere, fare_kinds, trip) VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                anywhere = excluded.anywhere,
                fare_kinds = excluded.fare_kinds,
                trip = excluded.trip
            """,
            (int(preferences.anywhere), ",".join(preferences.fare_kinds), preferences.trip.value),
        )
        self._connection.executemany(
            "INSERT INTO watch_origin (code) VALUES (?)",
            [(code,) for code in preferences.origins],
        )
        self._connection.executemany(
            "INSERT INTO watch_destination (code) VALUES (?)",
            [(code,) for code in preferences.destinations],
        )
        self._connection.executemany(
            "INSERT INTO watch_month (month) VALUES (?)",
            [(month,) for month in preferences.months],
        )
        self._connection.executemany(
            "INSERT INTO watch_date (depart_date) VALUES (?)",
            [(depart_date,) for depart_date in preferences.dates],
        )
        self._connection.executemany(
            "INSERT INTO watch_source (source) VALUES (?)",
            [(source,) for source in preferences.enabled_sources],
        )
        self._connection.commit()

    def get_update_offset(self) -> int:
        """Return the next Telegram update id to read."""
        row = self._connection.execute(
            "SELECT update_offset FROM telegram_cursor WHERE id = 1",
        ).fetchone()
        if row is None:
            return 0
        return int(row["update_offset"])

    def save_update_offset(self, offset: int) -> None:
        """Remember the next Telegram update id."""
        self._connection.execute(
            """
            INSERT INTO telegram_cursor (id, update_offset) VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET update_offset = excluded.update_offset
            """,
            (offset,),
        )
        self._connection.commit()


def _ensure_fare_kinds_column(connection: sqlite3.Connection) -> None:
    rows = connection.execute("PRAGMA table_info(watch_preference)").fetchall()
    names = {str(row["name"]) for row in rows}
    if "fare_kinds" in names:
        return
    connection.execute(
        "ALTER TABLE watch_preference ADD COLUMN fare_kinds TEXT NOT NULL DEFAULT 'cash,miles'",
    )


def _fare_kinds(value: object) -> tuple[str, ...]:
    if not isinstance(value, str) or not value.strip():
        return ()
    return tuple(part for part in value.split(",") if part)


def _codes(connection: sqlite3.Connection, query: str) -> tuple[str, ...]:
    rows = connection.execute(query).fetchall()
    return tuple(str(row["value"]) for row in rows)


def _health_from_row(scraper_id: str, row: sqlite3.Row) -> HealthState:
    return HealthState(
        alerted_broken=int(row["alerted_broken"]) == 1,
        broken_since=_text(row["broken_since"]),
        consecutive_failures=int(row["consecutive_failures"]),
        last_detail=_text(row["last_detail"]),
        last_outcome=_scrape_status(row["last_outcome"]),
        last_run_at=_text(row["last_run_at"]),
        scraper_id=scraper_id,
        status=_health_status(row["status"]),
    )


def _progress_from_row(row: sqlite3.Row) -> ProgressRow:
    return ProgressRow(
        destination=str(row["destination"]),
        focus_date=_text(row["focus_date"]),
        last_checked_at=_text(row["last_checked_at"]),
        last_status=_text(row["last_status"]),
        next_due_at=_text(row["next_due_at"]),
        origin=str(row["origin"]),
        scraper_id=str(row["scraper_id"]),
    )


def _text(value: object) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    return None


def _health_status(value: object) -> HealthStatus:
    if isinstance(value, str):
        match value:
            case HealthStatus.BROKEN:
                return HealthStatus.BROKEN
            case HealthStatus.OK:
                return HealthStatus.OK
            case _:
                return HealthStatus.OK
    return HealthStatus.OK


def _scrape_status(value: object) -> ScrapeStatus | None:
    if not isinstance(value, str):
        return None
    return _enum_member(ScrapeStatus, value)


def _enum_member(enum_type: type[ScrapeStatus], value: str) -> ScrapeStatus | None:
    for member in enum_type:
        if value == member:
            return member
    return None
