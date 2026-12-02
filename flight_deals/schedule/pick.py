"""Choose the next search and apply jitter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flight_deals.domain.dates import as_utc_text, parse_moment

_FALLBACK_WAIT_MILLISECONDS = 30_000
_MINIMUM_WAIT_MILLISECONDS = 1_000
_MAXIMUM_WAIT_MILLISECONDS = 60_000


@dataclass(frozen=True, slots=True)
class DueCandidate:
    """One route that might be due."""

    destination: str
    fare_kind: str
    focus_date: str | None
    hot: bool
    next_due_at: str | None
    origin: str
    scraper_id: str


def jittered_milliseconds(base_milliseconds: int, ratio: float, random_unit: float) -> int:
    """Swing ``base_milliseconds`` by ``ratio`` using a unit in ``[0, 1]``."""
    swing = (random_unit * 2 - 1) * ratio
    return max(0, round(base_milliseconds * (1 + swing)))


def pick_next_search(
    candidates: list[DueCandidate],
    moment: datetime,
    last_scraper_id: str | None,
    blocked_until: dict[str, str | None],
) -> DueCandidate | None:
    """Return the next due search, rotating sources and preferring hot routes."""
    now_text = as_utc_text(moment)
    due = [candidate for candidate in candidates if _is_due(candidate, now_text, blocked_until)]
    if not due:
        return None
    others = [candidate for candidate in due if candidate.scraper_id != last_scraper_id]
    pool = others or due
    return min(pool, key=_sort_key)


def soonest_future(values: list[str | None], now_text: str) -> str | None:
    """Return the earliest timestamp strictly after ``now_text``."""
    future = [value for value in values if value is not None and value > now_text]
    if not future:
        return None
    return min(future)


def wait_milliseconds(
    candidates: list[DueCandidate],
    blocked_until: dict[str, str | None],
    moment: datetime,
) -> int:
    """Return how long to sleep before checking the queue again."""
    now_text = as_utc_text(moment)
    target = soonest_future(
        [candidate.next_due_at for candidate in candidates] + list(blocked_until.values()),
        now_text,
    )
    if target is None:
        return _FALLBACK_WAIT_MILLISECONDS
    parsed = parse_moment(target)
    if parsed is None:
        return _FALLBACK_WAIT_MILLISECONDS
    delta = int((parsed - moment.astimezone(parsed.tzinfo)).total_seconds() * 1000)
    return min(max(_MINIMUM_WAIT_MILLISECONDS, delta), _MAXIMUM_WAIT_MILLISECONDS)


def _is_due(candidate: DueCandidate, now_text: str, blocked_until: dict[str, str | None]) -> bool:
    blocked = blocked_until.get(candidate.scraper_id)
    if blocked is not None and blocked > now_text:
        return False
    return candidate.next_due_at is None or candidate.next_due_at <= now_text


def _sort_key(candidate: DueCandidate) -> tuple[int, str, str, str]:
    hot_rank = 0 if candidate.hot else 1
    due = candidate.next_due_at or ""
    return (hot_rank, due, f"{candidate.origin}{candidate.destination}", candidate.scraper_id)
