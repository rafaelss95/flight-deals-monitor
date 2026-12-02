"""Fictional alert text rendered by the real formatters."""

from __future__ import annotations

from flight_deals.alerts.format import DealLine, format_broken_message, format_deal_message
from flight_deals.configuration.countries import Country
from flight_deals.deals.detect import DealDecision
from flight_deals.domain.enums import Cabin, Currency, DealReason, FareKind, ScrapeStatus, Source
from flight_deals.domain.types import NormalizedFare


def example_deal_message() -> str:
    """Return one fictional deal alert formatted for Brazil."""
    return _deal(
        average_cents=300_000,
        country=Country.BRAZIL,
        currency=Currency.BRL,
        destination="LIS",
        displayed_price="R$ 1.800",
        hidden_count=2,
        origin="GRU",
        price_cents=180_000,
        url="https://example.test/flights/gru-lis",
    )


def example_deal_message_united_states() -> str:
    """Return one fictional deal alert formatted for the United States."""
    return _deal(
        average_cents=75_000,
        country=Country.UNITED_STATES,
        currency=Currency.USD,
        destination="LHR",
        displayed_price="$450.00",
        hidden_count=1,
        origin="JFK",
        price_cents=45_000,
        url="https://example.test/flights/jfk-lhr",
    )


def example_admin_message() -> str:
    """Return one fictional broken-source alert."""
    return format_broken_message(
        consecutive_failures=3,
        detail="HTTP 403",
        display_name="Azul",
        incident_id="example-2026-12-02-azul",
        outcome=ScrapeStatus.BLOCKED,
    )


def _deal(
    *,
    average_cents: int,
    country: Country,
    currency: Currency,
    destination: str,
    displayed_price: str,
    hidden_count: int,
    origin: str,
    price_cents: int,
    url: str,
) -> str:
    fare = NormalizedFare(
        airlines=("Example Air",),
        cabin=Cabin.ECONOMY,
        currency=currency,
        depart_date="2027-06-15",
        destination=destination,
        displayed_price=displayed_price,
        fare_kind=FareKind.CASH,
        observed_at="2026-12-02T15:00:00+00:00",
        origin=origin,
        price_cents=price_cents,
        return_date=None,
        source=Source.GOOGLE_FLIGHTS,
        stops=0,
        url=url,
    )
    decision = DealDecision(
        average_cents=average_cents,
        is_deal=True,
        percent_below=0.4,
        reason=DealReason.BELOW_AVERAGE,
        sample_count=10,
        span_days=21,
        target_cents=None,
    )
    return format_deal_message(
        "Google Flights",
        [DealLine(decision=decision, fare=fare)],
        hidden_count,
        country,
    )
