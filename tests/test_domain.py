"""Money, dates, normalization, and airport codes."""

from datetime import UTC, datetime

import pytest

from flight_deals.configuration.airports import resolve_airport
from flight_deals.configuration.countries import Country
from flight_deals.domain.dates import (
    add_days,
    format_trip_date,
    is_iso_date,
    month_number,
    page_confirms_date,
    parse_calendar_label_date,
    span_days,
)
from flight_deals.domain.enums import Cabin, Currency, FareKind, Source, parse_command_flag
from flight_deals.domain.money import (
    format_money,
    is_absurd_price,
    parse_displayed_amount,
    parse_displayed_miles,
    parse_whole_amount,
)
from flight_deals.domain.normalize import cheapest_per_date, normalize_fare, split_absurd
from flight_deals.domain.routes import build_route_pairs
from flight_deals.domain.types import FareDraft, NormalizedFare
from flight_deals.errors import ConfigError


def test_reads_brazilian_real_and_rejects_a_bare_number() -> None:
    parsed = parse_displayed_amount("from R$ 1.530", Country.BRAZIL)
    assert parsed is not None
    assert parsed.cents == 153_000
    assert parse_displayed_amount("R$\u00a0588", Country.BRAZIL) == parse_displayed_amount(
        "R$ 588",
        Country.BRAZIL,
    )
    cents = parse_displayed_amount("total R$ 1.234,56", Country.BRAZIL)
    assert cents is not None and cents.cents == 123_456
    assert parse_displayed_amount("588", Country.BRAZIL) is None
    assert parse_displayed_amount("US$ 200", Country.BRAZIL) is None
    assert parse_displayed_amount("R$ 10", Country.ARGENTINA) is None


def test_a_miles_deal_uses_the_mile_word() -> None:
    from flight_deals.alerts.format import DealLine, format_deal_message
    from flight_deals.deals.detect import DealDecision
    from flight_deals.domain.enums import DealReason

    fare = normalize_fare(
        _draft(
            currency=Currency.MILES,
            displayed_price="9.000 milhas",
            fare_kind=FareKind.MILES,
            price_cents=9_000,
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert fare is not None
    text = format_deal_message(
        "LATAM",
        [
            DealLine(
                decision=DealDecision(
                    average_cents=15_000,
                    is_deal=True,
                    percent_below=0.4,
                    reason=DealReason.BELOW_AVERAGE,
                    sample_count=8,
                    span_days=10,
                    target_cents=None,
                ),
                fare=fare,
            ),
        ],
        1,
        Country.BRAZIL,
    )
    assert "9.000 miles" in text
    assert "1 other date on this route is also on sale." in text


def test_miles_are_read_only_when_the_page_names_them() -> None:
    parsed = parse_displayed_miles("ida por 12.345 milhas")
    assert parsed is not None and parsed.cents == 12_345
    assert parse_displayed_miles("R$ 1.530") is None
    draft = _draft(
        currency=Currency.MILES,
        displayed_price="12.345 milhas",
        fare_kind=FareKind.MILES,
        price_cents=12_345,
    )
    fare = normalize_fare(draft, cabin=Cabin.ECONOMY, country=Country.BRAZIL)
    assert fare is not None and fare.price_cents == 12_345
    assert (
        normalize_fare(
            _draft(displayed_price="12.345 milhas", fare_kind=FareKind.MILES, price_cents=12_345),
            cabin=Cabin.ECONOMY,
            country=Country.BRAZIL,
        )
        is None
    )


def test_whole_cell_amount() -> None:
    whole = parse_whole_amount("1.530", Country.BRAZIL)
    assert whole is not None and whole.cents == 153_000
    assert parse_whole_amount("day 588", Country.BRAZIL) is None
    assert parse_whole_amount("1.234,5", Country.BRAZIL) is None


def test_format_money_uses_the_country() -> None:
    text = format_money(58_800, Country.BRAZIL)
    assert "588" in text
    assert is_absurd_price(1_000, 2_000, 8_000_000)
    assert not is_absurd_price(58_800, 2_000, 8_000_000)


def test_dates_and_locale_month_names() -> None:
    assert is_iso_date("2027-03-16")
    assert not is_iso_date("2027-02-31")
    assert add_days("2027-03-16", 1) == "2027-03-17"
    assert month_number("março", Country.BRAZIL) == 3
    assert month_number("mai", Country.BRAZIL) == 5
    label = parse_calendar_label_date("terça-feira, 16 de março de 2027", Country.BRAZIL)
    assert label == "2027-03-16"
    assert page_confirms_date("voo 2027-03-16", "2027-03-16", Country.BRAZIL)
    assert "2027" in format_trip_date("2027-03-16", Country.BRAZIL)
    assert span_days("2026-11-01T00:00:00+00:00", "2026-11-20T00:00:00+00:00") == 19


def test_any_iata_code_is_a_route_endpoint() -> None:
    with pytest.raises(ConfigError):
        resolve_airport("NO")
    extra = resolve_airport("NRT")
    assert extra.code == "NRT"
    assert extra.metro == "NRT"
    assert resolve_airport("GRU").metro == "SAO"
    assert resolve_airport("CGH").metro == "SAO"
    assert resolve_airport("REC").metro == "REC"
    assert parse_command_flag("nope") is None
    pairs = build_route_pairs(
        (resolve_airport("GRU"),),
        (resolve_airport("CGH"), resolve_airport("GRU"), resolve_airport("REC")),
    )
    assert [destination.code for _, destination in pairs] == ["REC"]


def _draft(**overrides: object) -> FareDraft:
    base = {
        "airlines": ("Azul",),
        "currency": Currency.BRL,
        "depart_date": "2027-03-16",
        "destination": "REC",
        "displayed_price": "R$ 588",
        "fare_kind": FareKind.CASH,
        "observed_at": "2026-12-02T12:00:00+00:00",
        "origin": "GRU",
        "price_cents": 58_800,
        "return_date": None,
        "source": Source.GOOGLE_FLIGHTS,
        "stops": 0,
        "url": "https://example.test/fare",
    }
    return FareDraft(**(base | overrides))


def test_normalize_requires_the_displayed_price() -> None:
    fare = normalize_fare(_draft(), cabin=Cabin.ECONOMY, country=Country.BRAZIL)
    assert fare is not None
    assert fare.price_cents == 58_800
    assert (
        normalize_fare(_draft(price_cents=1), cabin=Cabin.ECONOMY, country=Country.BRAZIL) is None
    )
    assert (
        normalize_fare(_draft(destination="Lisboa"), cabin=Cabin.ECONOMY, country=Country.BRAZIL)
        is not None
    )
    assert (
        normalize_fare(_draft(destination="GRU"), cabin=Cabin.ECONOMY, country=Country.BRAZIL)
        is None
    )


def test_cheapest_per_date_and_absurd_split() -> None:
    first = normalize_fare(_draft(), cabin=Cabin.ECONOMY, country=Country.BRAZIL)
    second = normalize_fare(
        _draft(displayed_price="R$ 400", price_cents=40_000, airlines=()),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert first is not None and second is not None
    chosen = cheapest_per_date([first, second])
    assert chosen[0].price_cents == 40_000
    sane, absurd = split_absurd(chosen, 2_000, 8_000_000)
    assert len(sane) == 1 and absurd == 0
    _ = datetime.now(UTC)
    assert isinstance(first, NormalizedFare)
