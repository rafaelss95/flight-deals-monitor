"""Fictional alert text rendered by the real formatters."""

from __future__ import annotations

from flight_deals.alerts.format import DealLine, format_broken_message, format_deal_message
from flight_deals.configuration.countries import Country
from flight_deals.deals.detect import DealDecision
from flight_deals.domain.enums import Cabin, Currency, DealReason, Source
from flight_deals.domain.types import NormalizedFare


def example_deal_message() -> str:
    """Return one fictional deal alert."""
    fare = NormalizedFare(
        airlines=("Example Air",),
        cabin=Cabin.ECONOMY,
        currency=Currency.BRL,
        depart_date="2027-06-15",
        destination="LIS",
        displayed_price="R$ 1.800",
        observed_at="2026-12-02T15:00:00+00:00",
        origin="GRU",
        price_cents=180_000,
        return_date=None,
        source=Source.GOOGLE_FLIGHTS,
        stops=0,
        url="https://example.test/flights/gru-lis",
    )
    decision = DealDecision(
        average_cents=300_000,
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
        2,
        Country.BRAZIL,
    )


def example_admin_message() -> str:
    """Return one fictional broken-source alert."""
    return format_broken_message(
        consecutive_failures=3,
        detail="HTTP 403",
        display_name="Azul",
        incident_id="example-2026-12-02-azul",
        outcome="blocked",
    )
