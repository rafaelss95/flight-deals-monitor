"""English alert text. Money and dates follow the configured country."""

from __future__ import annotations

from dataclasses import dataclass
from typing import assert_never

from babel.numbers import format_decimal

from flight_deals.configuration.countries import Country, country_profile
from flight_deals.deals.detect import DealDecision
from flight_deals.domain.dates import format_trip_date
from flight_deals.domain.enums import FareKind, ScrapeStatus
from flight_deals.domain.money import format_money
from flight_deals.domain.types import NormalizedFare
from flight_deals.domain.wording import counted

_PERCENT_SCALE = 100
_NONSTOP = 0
_ONE_STOP = 1


@dataclass(frozen=True, slots=True)
class DealLine:
    """One fare that qualified as a deal."""

    decision: DealDecision
    fare: NormalizedFare


def format_deal_message(
    source_name: str,
    deals: list[DealLine],
    hidden_count: int,
    country: Country,
) -> str:
    """Build the Telegram message for one route."""
    if not deals:
        return ""
    first = deals[0]
    lines = [f"Deal · {source_name}", f"{first.fare.origin} → {first.fare.destination}", ""]
    for deal in deals:
        lines.append(_format_one(deal, country))
        lines.append("")
    if hidden_count > 0:
        lines.append(_other_dates(hidden_count))
    return "\n".join(lines).strip()


def format_broken_message(
    *,
    consecutive_failures: int,
    detail: str,
    display_name: str,
    incident_id: str,
    outcome: ScrapeStatus,
) -> str:
    """Build the admin message for a broken source."""
    return "\n".join(
        (
            f"Broken source: {display_name}",
            f"Consecutive failures: {consecutive_failures}",
            f"Status: {outcome.value}",
            f"Detail: {detail}",
            f"Incident: {incident_id}",
            (
                "No price was invented. If GitHub is configured, an issue was opened for a coding "
                "agent. Merging stays manual."
            ),
        ),
    )


def format_recovered_message(display_name: str) -> str:
    """Build the admin message for a recovered source."""
    return f"Source recovered: {display_name}\nThe latest search returned a readable page again."


def _format_one(deal: DealLine, country: Country) -> str:
    price = _amount(deal.fare.price_cents, deal.fare.fare_kind, country)
    comparison = _comparison(deal.decision, deal.fare.price_cents, deal.fare.fare_kind, country)
    airlines = ", ".join(deal.fare.airlines) if deal.fare.airlines else "airline not shown"
    return "\n".join(
        (
            f"• {format_trip_date(deal.fare.depart_date, country)}: {price}{comparison}",
            f"  {_stops(deal.fare.stops)} · {airlines}",
            f"  {deal.fare.url}",
        ),
    )


def _comparison(
    decision: DealDecision,
    price_cents: int,
    fare_kind: FareKind,
    country: Country,
) -> str:
    parts: list[str] = []
    if decision.percent_below is not None and decision.average_cents is not None:
        percent = round(decision.percent_below * _PERCENT_SCALE)
        average = _amount(decision.average_cents, fare_kind, country)
        parts.append(f"{percent}% below the average of {average}")
    if decision.target_cents is not None and price_cents <= decision.target_cents:
        parts.append(f"under the cap of {_amount(decision.target_cents, fare_kind, country)}")
    if not parts:
        return ""
    return f" ({' and '.join(parts)})"


def _amount(amount: int, fare_kind: FareKind, country: Country) -> str:
    match fare_kind:
        case FareKind.CASH:
            return format_money(amount, country)
        case FareKind.MILES:
            number = format_decimal(amount, locale=country_profile(country).babel_locale)
            return f"{number} miles"
        case _ as unreachable:
            assert_never(unreachable)


def _other_dates(count: int) -> str:
    if count == 1:
        return "1 other date on this route is also on sale."
    noun = counted(count, "other date", "other dates")
    return f"{noun} on this route are also on sale."


def _stops(stops: int | None) -> str:
    if stops is None:
        return "Stops not shown"
    if stops == _NONSTOP:
        return "Nonstop"
    if stops == _ONE_STOP:
        return "1 stop"
    return f"{stops} stops"
