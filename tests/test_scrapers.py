"""Parsers, URLs, and scraper decisions with a fake page."""

from datetime import UTC, datetime

from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import build_settings
from flight_deals.domain.enums import (
    Cabin,
    Currency,
    FareKind,
    PageSignal,
    ScrapeStatus,
    Source,
    TripKind,
)
from flight_deals.domain.types import SearchRequest
from flight_deals.scrapers.google_flights.cells import CalendarCell
from flight_deals.scrapers.google_flights.encode import encode_tfs
from flight_deals.scrapers.google_flights.explore import (
    fares_from_explore_text,
    parse_explore_cards,
)
from flight_deals.scrapers.google_flights.parse import collect_google_fares
from flight_deals.scrapers.google_flights.scraper import GoogleFlightsScraper
from flight_deals.scrapers.itinerary import parse_itinerary_fares
from flight_deals.scrapers.page import PageView
from flight_deals.scrapers.page_signals import classify_page
from flight_deals.scrapers.registry import create_scrapers, enabled_scrapers
from flight_deals.scrapers.urls import (
    air_france_klm_url,
    azul_url,
    gol_url,
    iberia_url,
    latam_url,
    lufthansa_url,
    skyscanner_url,
    tap_url,
)

_PAGE = """
17 resultados encontrados.
Acompanhe os preços de São Paulo a Recife no dia 2027-03-16
14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas 158 kg CO2e R$ 588
17:35 – 20:40 LATAMOperado por Latam Airlines Brasil 3h 5 min GRU–REC Sem escalas R$ 601
16:30 – 23:25 Gol 6h 55 min GRU–REC 2 paradas CNF R$ 860
"""

_EXPLORE = """São Paulo GRU
Miami
2 – 10 de mai. de 2027
1 parada
11h 22 min
R$ 2.726
Lisboa
29 de jan. – 6 de fev. de 2027
Sem escalas
R$ 4.025
"""


def _request(destination: str | None = "REC") -> SearchRequest:
    return SearchRequest(
        adults=1,
        cabin=Cabin.ECONOMY,
        currency=Currency.BRL,
        destination=destination,
        fare_kind=FareKind.CASH,
        focus_date="2027-03-16",
        locale="pt-BR",
        observed_at=datetime(2026, 12, 2, 12, tzinfo=UTC),
        origin="GRU",
        return_date=None,
        trip=TripKind.ONE_WAY,
        window_end="2027-12-01",
        window_start="2026-12-03",
    )


def test_itinerary_cards_keep_only_the_shown_route() -> None:
    fares = parse_itinerary_fares(
        country=Country.BRAZIL,
        depart_date="2027-03-16",
        destination="REC",
        observed_at="2026-12-02T12:00:00+00:00",
        origin="GRU",
        source=Source.GOOGLE_FLIGHTS,
        text=_PAGE,
        url="https://example.test",
    )
    assert [fare.price_cents for fare in fares] == [58_800, 60_100, 86_000]
    assert fares[1].airlines == ("LATAM",)
    assert fares[2].stops == 2
    assert (
        parse_itinerary_fares(
            country=Country.BRAZIL,
            depart_date="2027-04-01",
            destination="REC",
            observed_at="2026-12-02T12:00:00+00:00",
            origin="GRU",
            source=Source.LATAM,
            text=_PAGE,
            url="https://example.test",
        )
        == []
    )


def test_explore_keeps_the_place_name() -> None:
    cards = parse_explore_cards(_EXPLORE, Country.BRAZIL)
    assert [card.place for card in cards] == ["Miami", "Lisboa"]
    assert cards[0].depart_date == "2027-05-02"
    assert cards[0].stops == 1
    assert cards[1].stops == 0
    fares = fares_from_explore_text(
        country=Country.BRAZIL,
        observed_at="2026-12-02T12:00:00+00:00",
        origin="GRU",
        text=_EXPLORE,
        url="https://www.google.com/travel/explore",
    )
    assert fares[0].destination == "Miami"
    assert (
        fares_from_explore_text(
            country=Country.BRAZIL,
            observed_at="2026-12-02T12:00:00+00:00",
            origin="AJU",
            text=_EXPLORE,
            url="https://example.test",
        )
        == []
    )


def test_known_google_flights_token() -> None:
    encoded = encode_tfs(adults=1, destination="REC", focus_date="2027-03-16", origin="GRU")
    assert encoded == "GhoSCjIwMjctMDMtMTZqBRIDR1JVcgUSA1JFQ0IBAUgBmAEC"


def test_calendar_cells_need_a_currency_and_both_airports() -> None:
    body = "Voos GRU REC Moeda BRL R$ 588"
    fares = collect_google_fares(
        body_text=body,
        cells=(CalendarCell(aria_label="terça-feira, 16 de março de 2027", lines=("16", "588")),),
        country=Country.BRAZIL,
        observed_at="2026-12-02T12:00:00+00:00",
        request=_request(),
    )
    assert fares[0].price_cents == 58_800
    assert (
        collect_google_fares(
            body_text="no airports",
            cells=(),
            country=Country.BRAZIL,
            observed_at="2026-12-02T12:00:00+00:00",
            request=_request(),
        )
        == []
    )


def test_page_signals_and_urls() -> None:
    assert classify_page(http_status=403, text="", title="") is PageSignal.BLOCKED
    assert (
        classify_page(http_status=200, text="no flights found", title="")
        is PageSignal.NO_AVAILABILITY
    )
    request = _request()
    assert "GRU".lower() in skyscanner_url(request)
    assert "/anywhere/" in skyscanner_url(_request(None))
    assert "oferta-voos" in latam_url(request)
    assert "voegol" in gol_url(request)
    assert "voeazul" in azul_url(request)
    assert "flytap" in tap_url(request)
    assert "iberia" in iberia_url(request)
    assert "lufthansa" in lufthansa_url(request)
    assert "airfrance" in air_france_klm_url(request)
    from flight_deals.scrapers.carriers import (
        AirFranceKlmScraper,
        IberiaScraper,
        LufthansaScraper,
        TapScraper,
    )

    for scraper in (
        AirFranceKlmScraper(Country.BRAZIL),
        IberiaScraper(Country.BRAZIL),
        LufthansaScraper(Country.BRAZIL),
        TapScraper(Country.BRAZIL),
    ):
        assert request.origin in scraper.url(request)


class _FakePage:
    def __init__(self, view: PageView) -> None:
        self.view = view

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        _ = url, open_calendar
        return self.view


def test_google_scraper_reports_blocked_and_empty() -> None:
    scraper = GoogleFlightsScraper(Country.BRAZIL)
    blocked = scraper.search(
        _request(),
        _FakePage(
            PageView(
                body_text="Access Denied", calendar=(), html="<html>", status=403, title="Denied"
            )
        ),
    )
    assert blocked.status is ScrapeStatus.BLOCKED
    empty = scraper.search(
        _request(None),
        _FakePage(PageView(body_text="GRU", calendar=(), html="", status=200, title="Explore")),
    )
    assert empty.status is ScrapeStatus.EMPTY
    scrapers = create_scrapers(Country.BRAZIL)
    assert [item.source.value for item in scrapers] == [
        "air-france-klm",
        "azul",
        "gol",
        "google-flights",
        "iberia",
        "latam",
        "lufthansa",
        "skyscanner",
        "tap",
    ]
    flags = build_settings().scrapers
    assert len(enabled_scrapers(scrapers, flags)) == 9


def test_round_trip_and_miles_urls_keep_the_dates_the_page_must_show() -> None:
    request = _request()
    request = SearchRequest(
        adults=request.adults,
        cabin=request.cabin,
        currency=Currency.MILES,
        destination=request.destination,
        fare_kind=FareKind.MILES,
        focus_date=request.focus_date,
        locale=request.locale,
        observed_at=request.observed_at,
        origin=request.origin,
        return_date="2027-03-23",
        trip=TripKind.ROUND_TRIP,
        window_end=request.window_end,
        window_start=request.window_start,
    )
    assert "trip=RT" in latam_url(request)
    assert "redemption=true" in latam_url(request)
    assert "returnDate=2027-03-23" in gol_url(request)
    assert "c%5B1%5D" in azul_url(request) or "c[1]" in azul_url(request)
    assert "270323" in skyscanner_url(request)
    assert "ReturnDate=2027-03-23" in lufthansa_url(request)
    assert "enddate=2027-03-23" in iberia_url(request)
    assert "returnDate=2027-03-23" in tap_url(request)
    assert "20270323" in air_france_klm_url(request)
    outbound = encode_tfs(adults=1, destination="REC", focus_date="2027-03-16", origin="GRU")
    both = encode_tfs(
        adults=1,
        destination="REC",
        focus_date="2027-03-16",
        origin="GRU",
        return_date="2027-03-23",
    )
    assert outbound != both
    text = "dia 2027-03-16\n14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas 12.345 milhas\n"
    fares = parse_itinerary_fares(
        country=Country.BRAZIL,
        depart_date="2027-03-16",
        destination="REC",
        fare_kind=FareKind.MILES,
        observed_at="2026-12-02T12:00:00+00:00",
        origin="GRU",
        return_date="2027-03-23",
        source=Source.LATAM,
        text=text,
        url="https://example.test",
    )
    assert fares and fares[0].price_cents == 12_345
    assert fares[0].fare_kind is FareKind.MILES
    from flight_deals.scrapers.airlines import LatamScraper
    from flight_deals.scrapers.page import BrowserPage

    class _Page:
        def capture(self, url: str, *, open_calendar: bool) -> PageView:
            _ = url, open_calendar
            return PageView(
                body_text=(
                    "dia 2027-03-16 volta 2027-03-23\n"
                    "14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas R$ 588\n"
                ),
                calendar=(),
                html="",
                status=200,
                title="LATAM",
            )

    cash = SearchRequest(
        adults=request.adults,
        cabin=request.cabin,
        currency=Currency.BRL,
        destination=request.destination,
        fare_kind=FareKind.CASH,
        focus_date=request.focus_date,
        locale=request.locale,
        observed_at=request.observed_at,
        origin=request.origin,
        return_date=request.return_date,
        trip=TripKind.ROUND_TRIP,
        window_end=request.window_end,
        window_start=request.window_start,
    )
    page: BrowserPage = _Page()
    result = LatamScraper(Country.BRAZIL).search(cash, page)
    assert result.fares and result.fares[0].return_date == "2027-03-23"
    assert (
        collect_google_fares(
            body_text="GRU REC 12.345 milhas 2027-03-16",
            cells=(),
            country=Country.BRAZIL,
            observed_at="2026-12-02T12:00:00+00:00",
            request=request,
        )
        == []
    )
