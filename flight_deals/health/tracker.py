"""Count consecutive failures and mark a source broken."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import HealthStatus, ScrapeStatus, is_failure_status, same_health


@dataclass(frozen=True, slots=True)
class HealthState:
    """Persisted health of one source."""

    alerted_broken: bool
    broken_since: str | None
    consecutive_failures: int
    last_detail: str | None
    last_outcome: ScrapeStatus | None
    last_run_at: str | None
    scraper_id: str
    status: HealthStatus


@dataclass(frozen=True, slots=True)
class HealthUpdate:
    """The transition caused by one search."""

    became_broken: bool
    recovered: bool
    state: HealthState


def fresh_health(scraper_id: str) -> HealthState:
    """Return a source that has never been searched."""
    return HealthState(
        alerted_broken=False,
        broken_since=None,
        consecutive_failures=0,
        last_detail=None,
        last_outcome=None,
        last_run_at=None,
        scraper_id=scraper_id,
        status=HealthStatus.OK,
    )


def apply_outcome(
    previous: HealthState,
    outcome: ScrapeStatus,
    detail: str,
    moment: datetime,
    failure_threshold: int,
) -> HealthUpdate:
    """Apply one search outcome to ``previous``."""
    last_run_at = as_utc_text(moment)
    if not is_failure_status(outcome):
        return _recovered(previous, outcome, detail, last_run_at)
    return _failed(previous, outcome, detail, last_run_at, failure_threshold)


def _recovered(
    previous: HealthState,
    outcome: ScrapeStatus,
    detail: str,
    last_run_at: str,
) -> HealthUpdate:
    recovered = same_health(previous.status, HealthStatus.BROKEN)
    return HealthUpdate(
        became_broken=False,
        recovered=recovered,
        state=HealthState(
            alerted_broken=False if recovered else previous.alerted_broken,
            broken_since=None,
            consecutive_failures=0,
            last_detail=detail,
            last_outcome=outcome,
            last_run_at=last_run_at,
            scraper_id=previous.scraper_id,
            status=HealthStatus.OK,
        ),
    )


def _failed(
    previous: HealthState,
    outcome: ScrapeStatus,
    detail: str,
    last_run_at: str,
    failure_threshold: int,
) -> HealthUpdate:
    consecutive = previous.consecutive_failures + 1
    broken = consecutive >= failure_threshold
    already = same_health(previous.status, HealthStatus.BROKEN)
    became_broken = broken and not already
    return HealthUpdate(
        became_broken=became_broken,
        recovered=False,
        state=HealthState(
            alerted_broken=False if became_broken else previous.alerted_broken,
            broken_since=(previous.broken_since or last_run_at) if broken else None,
            consecutive_failures=consecutive,
            last_detail=detail,
            last_outcome=outcome,
            last_run_at=last_run_at,
            scraper_id=previous.scraper_id,
            status=HealthStatus.BROKEN if broken else HealthStatus.OK,
        ),
    )
