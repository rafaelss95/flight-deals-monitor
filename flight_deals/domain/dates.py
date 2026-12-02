"""Calendar arithmetic and locale-aware date text."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from babel.dates import format_date, get_month_names

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.errors import ConfigError

_CALENDAR_LABEL = re.compile(r"(\d{1,2})\s+\S+\s+([^\s.]+)\.?\s+\S+\s+(\d{4})", re.IGNORECASE)


def is_iso_date(value: str) -> bool:
    """Return whether ``value`` is a real ``YYYY-MM-DD`` date."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False
    return parsed.isoformat() == value


def add_days(iso_date: str, days: int) -> str:
    """Return ``iso_date`` shifted by ``days``."""
    if not is_iso_date(iso_date):
        message = f"Invalid date: {iso_date}"
        raise ConfigError(message)
    return (date.fromisoformat(iso_date) + timedelta(days=days)).isoformat()


def iso_date_in_time_zone(moment: datetime, time_zone: str) -> str:
    """Return the calendar date of an aware ``moment`` in ``time_zone``."""
    if moment.tzinfo is None:
        message = "naive datetime is not allowed"
        raise ConfigError(message)
    return moment.astimezone(ZoneInfo(time_zone)).date().isoformat()


def format_trip_date(iso_date: str, country: Country) -> str:
    """Format a trip date in the locale of ``country``."""
    if not is_iso_date(iso_date):
        return iso_date
    return format_date(
        date.fromisoformat(iso_date),
        format="medium",
        locale=country_profile(country).babel_locale,
    )


def span_days(earliest: str, latest: str) -> int:
    """Return whole days from ``earliest`` to ``latest``."""
    start = parse_moment(earliest)
    end = parse_moment(latest)
    if start is None or end is None:
        return 0
    return (end - start).days


def parse_calendar_label_date(label: str, country: Country) -> str | None:
    """Read a day, month name, and year from a calendar label."""
    match = _CALENDAR_LABEL.search(label)
    if match is None:
        return None
    day_text, month_text, year_text = match.group(1), match.group(2), match.group(3)
    month = month_number(month_text, country)
    if month is None:
        return None
    iso = _iso(int(year_text), month, int(day_text))
    if not is_iso_date(iso):
        return None
    return iso


def page_confirms_date(text: str, iso_date: str, country: Country) -> bool:
    """Return whether ``text`` shows ``iso_date`` in a form the locale uses."""
    if not is_iso_date(iso_date):
        return False
    if iso_date in text:
        return True
    parsed = date.fromisoformat(iso_date)
    locale = country_profile(country).babel_locale
    rendered = (
        format_date(parsed, format="long", locale=locale),
        format_date(parsed, format="medium", locale=locale),
        format_date(parsed, format="d MMM", locale=locale),
        format_date(parsed, format="d MMMM y", locale=locale),
        parsed.strftime("%d/%m/%Y"),
    )
    lowered = text.lower()
    return any(candidate.lower() in lowered for candidate in rendered)


def next_focus_date(
    current: str | None,
    window_start: str,
    window_end: str,
    stride_days: int,
) -> str:
    """Step the focused date forward, wrapping to the start of the window."""
    if current is None or current < window_start or current > window_end:
        return window_start
    candidate = add_days(current, stride_days)
    if candidate > window_end:
        return window_start
    return candidate


def month_number(token: str, country: Country) -> int | None:
    """Resolve a locale month name, full or short, to a month number."""
    cleaned = token.lower().removesuffix(".")
    locale = country_profile(country).babel_locale
    for width in ("wide", "abbreviated"):
        names = get_month_names(width=width, locale=locale)
        for index, name in names.items():
            if name and cleaned == name.lower().removesuffix("."):
                return int(index)
    return None


def as_utc_text(moment: datetime) -> str:
    """Serialize an aware datetime as UTC ISO-8601."""
    if moment.tzinfo is None:
        message = "naive datetime is not allowed"
        raise ConfigError(message)
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def parse_moment(value: str) -> datetime | None:
    """Parse an ISO timestamp, treating a missing offset as UTC."""
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return datetime(
            parsed.year,
            parsed.month,
            parsed.day,
            parsed.hour,
            parsed.minute,
            parsed.second,
            tzinfo=UTC,
        )
    return parsed.astimezone(UTC)


def _iso(year: int, month: int, day: int) -> str:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return ""


def utc_now() -> datetime:
    """Return the current time with a UTC offset."""
    return datetime.now(UTC)
