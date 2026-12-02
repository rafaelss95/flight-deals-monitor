"""English alert text. Money and dates follow the configured country."""

from __future__ import annotations

from dataclasses import dataclass

from flight_deals.configuration.countries import Country
from flight_deals.deals.detect import DealDecision
from flight_deals.domain.dates import format_trip_date
from flight_deals.domain.enums import ScrapeStatus
from flight_deals.domain.money import format_money
from flight_deals.domain.types import NormalizedFare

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
        lines.append(f"{hidden_count} other dates on this route are also on sale.")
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
    price = format_money(deal.fare.price_cents, country)
    comparison = _comparison(deal.decision, deal.fare.price_cents, country)
    airlines = ", ".join(deal.fare.airlines) if deal.fare.airlines else "airline not shown"
    return "\n".join(
        (
            f"• {format_trip_date(deal.fare.depart_date, country)}: {price}{comparison}",
            f"  {_stops(deal.fare.stops)} · {airlines}",
            f"  {deal.fare.url}",
        ),
    )


def _comparison(decision: DealDecision, price_cents: int, country: Country) -> str:
    parts: list[str] = []
    if decision.percent_below is not None and decision.average_cents is not None:
        percent = round(decision.percent_below * _PERCENT_SCALE)
        average = format_money(decision.average_cents, country)
        parts.append(f"{percent}% below the average of {average}")
    if decision.target_cents is not None and price_cents <= decision.target_cents:
        parts.append(f"under the cap of {format_money(decision.target_cents, country)}")
    if not parts:
        return ""
    return f" ({' and '.join(parts)})"


def _stops(stops: int | None) -> str:
    if stops is None:
        return "Stops not shown"
    if stops == _NONSTOP:
        return "Nonstop"
    if stops == _ONE_STOP:
        return "1 stop"
    return f"{stops} stops"
