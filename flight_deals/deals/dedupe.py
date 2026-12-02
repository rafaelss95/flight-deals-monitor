"""Do not send the same offer again unless the price improved."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flight_deals.domain.dates import parse_moment
from flight_deals.domain.enums import DestinationKind
from flight_deals.domain.types import NormalizedFare
from flight_deals.errors import ConfigError

_SECONDS_PER_MINUTE = 60


@dataclass(frozen=True, slots=True)
class PriorAlert:
    """The last time this fingerprint was sent."""

    alerted_at: str
    price_cents: int


def deal_fingerprint(fare: NormalizedFare) -> str:
    """Identify one offer across searches."""
    return_date = fare.return_date if fare.return_date is not None else ""
    return (
        f"{fare.source.value}|{fare.origin}|{fare.destination}|"
        f"{fare.depart_date}|{return_date}|{fare.currency.value}"
    )


def is_new_alert(
    previous: PriorAlert | None,
    price_cents: int,
    moment: datetime,
    realert_drop_ratio: float,
    minimum_realert_minutes: int,
) -> bool:
    """Return whether this price should be sent."""
    if previous is None:
        return True
    improved_ceiling = math_floor(previous.price_cents * (1 - realert_drop_ratio))
    if price_cents > improved_ceiling:
        return False
    elapsed = moment - _parse(previous.alerted_at)
    return elapsed.total_seconds() >= minimum_realert_minutes * _SECONDS_PER_MINUTE


def route_key(origin: str, destination: str | None) -> str:
    """Key a route, using the anywhere sentinel when there is no airport."""
    stored = destination if destination is not None else DestinationKind.ANYWHERE.value
    return f"{origin}|{stored}"


def math_floor(value: float) -> int:
    """Floor toward zero for the positive prices this monitor stores."""
    return int(value)


def _parse(value: str) -> datetime:
    parsed = parse_moment(value)
    if parsed is None:
        message = f"invalid alert time {value}"
        raise ConfigError(message)
    return parsed
