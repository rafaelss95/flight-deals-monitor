"""The watch list the Telegram chat can change. Settings are the first copy."""

from __future__ import annotations

from dataclasses import dataclass

from flight_deals.configuration.settings import RouteConfiguration, Settings
from flight_deals.domain.dates import add_days, is_iso_date, next_focus_date
from flight_deals.domain.enums import FareKind, Source, TripKind

_LAST_MONTH = 12
_MONTH_LENGTH = 7
_MONTH_DASH = 4
_HORIZON_GUARD = 400


@dataclass(frozen=True, slots=True)
class WatchPreferences:
    """Airports, dates, and sources the running process should open."""

    anywhere: bool
    dates: tuple[str, ...]
    destinations: tuple[str, ...]
    enabled_sources: tuple[str, ...]
    fare_kinds: tuple[str, ...]
    months: tuple[str, ...]
    origins: tuple[str, ...]
    trip: TripKind


def default_watch(routes: RouteConfiguration, settings: Settings) -> WatchPreferences:
    """Copy the shipped routes and source toggles."""
    enabled = tuple(
        source.value
        for source in Source
        if source in settings.scrapers and settings.scrapers[source].enabled
    )
    return WatchPreferences(
        anywhere=routes.search_anywhere,
        dates=(),
        destinations=tuple(sorted(airport.code for airport in routes.destinations_of_interest)),
        enabled_sources=enabled,
        fare_kinds=(FareKind.CASH.value, FareKind.MILES.value),
        months=(),
        origins=tuple(sorted(airport.code for airport in routes.origins)),
        trip=TripKind.ONE_WAY,
    )


def choose_focus(
    stored: str | None,
    window_start: str,
    window_end: str,
    dates: tuple[str, ...],
    months: tuple[str, ...],
) -> str | None:
    """Return the departure date to open, or ``None`` when the watch list excludes the window."""
    if dates:
        return _pick_listed(stored, window_start, window_end, dates)
    if months:
        start = _inside(stored, window_start, window_end)
        return _first_matching_month(start, window_start, window_end, months)
    return _inside(stored, window_start, window_end)


def advance_focus(
    current: str,
    window_start: str,
    window_end: str,
    stride_days: int,
    dates: tuple[str, ...],
    months: tuple[str, ...],
) -> str:
    """Move to the next watched departure date, wrapping inside the horizon."""
    if dates:
        picked = _pick_listed(_day_after(current), window_start, window_end, dates)
        return current if picked is None else picked
    stepped = next_focus_date(current, window_start, window_end, stride_days)
    if not months:
        return stepped
    picked = _first_matching_month(stepped, window_start, window_end, months)
    return stepped if picked is None else picked


def is_month_token(value: str) -> bool:
    """Return whether ``value`` is ``YYYY-MM``."""
    if len(value) != _MONTH_LENGTH or value[_MONTH_DASH] != "-":
        return False
    year, month = value[:_MONTH_DASH], value[_MONTH_DASH + 1 :]
    if not year.isdigit() or not month.isdigit():
        return False
    return 1 <= int(month) <= _LAST_MONTH


def _pick_listed(
    stored: str | None,
    window_start: str,
    window_end: str,
    dates: tuple[str, ...],
) -> str | None:
    allowed = tuple(
        item for item in dates if window_start <= item <= window_end and is_iso_date(item)
    )
    if not allowed:
        return None
    if stored in allowed:
        return stored
    later = tuple(item for item in allowed if stored is None or item >= stored)
    if later:
        return later[0]
    return allowed[0]


def _inside(stored: str | None, window_start: str, window_end: str) -> str:
    if stored is None or stored < window_start or stored > window_end:
        return window_start
    return stored


def _day_after(iso_date: str) -> str:
    if not is_iso_date(iso_date):
        return iso_date
    return add_days(iso_date, 1)


def _first_matching_month(
    start: str,
    window_start: str,
    window_end: str,
    months: tuple[str, ...],
) -> str | None:
    cursor = start
    seen = start
    for _ in range(_HORIZON_GUARD):
        if window_start <= cursor <= window_end and cursor[:_MONTH_LENGTH] in months:
            return cursor
        nxt = add_days(cursor, 1) if is_iso_date(cursor) else window_end
        if nxt > window_end:
            nxt = window_start
        if nxt == seen:
            return None
        cursor = nxt
    return None
