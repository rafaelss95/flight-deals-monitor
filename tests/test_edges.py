"""Branches the main examples do not hit."""

from datetime import UTC, datetime

import pytest

from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.alerts.telegram import TelegramConfig, send_telegram
from flight_deals.application import create_monitor
from flight_deals.browser.pool import BrowserPool
from flight_deals.cli import main
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import build_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.dates import add_days, as_utc_text, span_days
from flight_deals.domain.enums import (
    Cabin,
    Command,
    Currency,
    FareKind,
    HealthStatus,
    LogLevel,
    ScrapeStatus,
    Source,
    TripKind,
    is_backoff_status,
    is_failure_status,
    parse_command,
    same_health,
)
from flight_deals.domain.money import parse_displayed_amount, parse_whole_amount
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.routes import find_target
from flight_deals.domain.types import FareDraft, ScrapeResult, SearchRequest, TargetPrice
from flight_deals.errors import ConfigError, ScraperParseError
from flight_deals.health.issue import IncidentReport
from flight_deals.health.repair import HttpReply, RepairConfiguration, record_breakage
from flight_deals.log_event import log_event
from flight_deals.runtime.handle import handle_scrape
from flight_deals.runtime.loop import Monitor, run_monitor
from flight_deals.schedule.pick import DueCandidate, pick_next_search, wait_milliseconds
from flight_deals.scrapers.airlines import GolScraper, SkyscannerScraper
from flight_deals.scrapers.google_flights.cells import CalendarCell
from flight_deals.scrapers.google_flights.scraper import GoogleFlightsScraper
from flight_deals.scrapers.page import PageView
from flight_deals.scrapers.registry import create_scrapers, find_scraper


class _Page:
    def __init__(self, view: PageView) -> None:
        self.view = view

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        _ = url, open_calendar
        return self.view


def _request(destination: str | None = "REC") -> SearchRequest:
    return SearchRequest(
        adults=1,
        cabin=Cabin.ECONOMY,
        currency=Currency.BRL,
        destination=destination,
        fare_kind=FareKind.CASH,
        focus_date="2027-03-16",
        locale="pt-BR",
        observed_at=datetime(2026, 12, 2, tzinfo=UTC),
        origin="GRU",
        return_date=None,
        trip=TripKind.ONE_WAY,
        window_end="2027-12-01",
        window_start="2026-12-03",
    )


def test_google_route_outcomes() -> None:
    scraper = GoogleFlightsScraper(Country.BRAZIL)
    priced = scraper.search(
        _request(),
        _Page(
            PageView(
                body_text="GRU REC Moeda BRL",
                calendar=(CalendarCell(aria_label="16 de março de 2027", lines=("16", "588")),),
                html="",
                status=200,
                title="Flights",
            ),
        ),
    )
    assert priced.status is ScrapeStatus.OK
    empty_notice = scraper.search(
        _request(),
        _Page(PageView(body_text="não há voos", calendar=(), html="", status=200, title="Flights")),
    )
    assert empty_notice.status is ScrapeStatus.NO_AVAILABILITY
    malformed = scraper.search(
        _request(),
        _Page(
            PageView(
                body_text="GRU REC R$ 10", calendar=(), html="<b>", status=200, title="Flights"
            )
        ),
    )
    assert malformed.status is ScrapeStatus.MALFORMED
    explore = "GRU\nMiami\n2 – 10 de mai. de 2027\nSem escalas\nR$ 2.726\n"
    found = scraper.search(
        _request(None),
        _Page(PageView(body_text=explore, calendar=(), html="", status=200, title="Explore")),
    )
    assert found.status is ScrapeStatus.OK


def test_airline_empty_and_refused_pages() -> None:
    gol = GolScraper(Country.BRAZIL)
    assert (
        gol.search(_request(None), _Page(PageView("", (), "", 200, "GOL"))).status
        is ScrapeStatus.ERROR
    )
    unavailable = gol.search(
        _request(),
        _Page(PageView("não há voos", (), "", 200, "GOL")),
    )
    assert unavailable.status is ScrapeStatus.NO_AVAILABILITY
    malformed = gol.search(_request(), _Page(PageView("R$ 10", (), "<html>", 200, "GOL")))
    assert malformed.status is ScrapeStatus.MALFORMED
    empty = SkyscannerScraper(Country.BRAZIL).search(
        _request(None),
        _Page(PageView("hello", (), "<html>", 200, "Sky")),
    )
    assert empty.status is ScrapeStatus.EMPTY


def test_cli_smoke_and_once(monkeypatch: pytest.MonkeyPatch) -> None:
    def _with_page(self: BrowserPool, action: object) -> ScrapeResult:
        _ = self, action
        return ScrapeResult(
            detail="blocked", fares=(), html_snapshot=None, status=ScrapeStatus.BLOCKED
        )

    monkeypatch.setattr(BrowserPool, "with_page", _with_page)
    assert main(["smoke", "azul"]) == 1
    assert main(["once", "--source", "gol", "--origin", "CDG", "--destination", "JFK"]) == 1
    assert main(["once", "--source", "nope"]) == 1


def test_monitor_starts_and_stops(tmp_path: object, monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "db.sqlite"))
    monitor = create_monitor({"INCIDENT_DIR": str(tmp_path)}, str(tmp_path / "db.sqlite"))
    calls = {"count": 0}

    def _stopped() -> bool:
        calls["count"] += 1
        return calls["count"] > 1

    class _Session:
        def capture(self, url: str, *, open_calendar: bool) -> PageView:
            _ = url, open_calendar
            return PageView("Access Denied", (), "<html>", 403, "no")

        def close(self) -> None:
            return None

    monitor = Monitor(
        browser=BrowserPool(monitor.settings.browser, opener=lambda _settings: _Session()),
        detector=monitor.detector,
        health=monitor.health,
        notifier=monitor.notifier,
        repository=monitor.repository,
        routes=monitor.routes,
        scrapers=(create_scrapers(Country.BRAZIL)[0],),
        settings=monitor.settings,
    )
    run_monitor(monitor, _stopped)
    monitor.repository.close()


def test_small_edges() -> None:
    assert parse_command("once") is Command.ONCE
    assert parse_command("smoke") is Command.SMOKE
    assert same_health(HealthStatus.OK, HealthStatus.BROKEN) is False
    assert is_failure_status(ScrapeStatus.ERROR)
    assert is_backoff_status(ScrapeStatus.OK) is False
    with pytest.raises(ConfigError):
        add_days("nope", 1)
    with pytest.raises(ConfigError):
        as_utc_text(datetime(2026, 1, 1))  # noqa: DTZ001
    assert span_days("not-a-date", "also-not") == 0
    assert parse_displayed_amount("R$ 0", Country.BRAZIL) is None
    assert parse_whole_amount("0", Country.BRAZIL) is None
    assert find_target(
        (TargetPrice(destination="REC", origin="GRU", target_cents=10),), "GRU", "REC"
    )
    assert find_target((), "GRU", "REC") is None
    moment = datetime(2026, 12, 2, 15, tzinfo=UTC)
    candidate = DueCandidate(
        destination="REC",
        fare_kind="cash",
        focus_date=None,
        hot=False,
        next_due_at="2026-12-02T16:00:00+00:00",
        origin="GRU",
        scraper_id="azul",
    )
    assert pick_next_search([candidate], moment, None, {}) is None
    assert wait_milliseconds([candidate], {}, moment) > 0
    log_event(LogLevel.ERROR, "boom")
    log_event(LogLevel.WARN, "careful")
    log_event(LogLevel.INFO, "ok", extra=1)
    assert (
        send_telegram(TelegramConfig(admin_chat_id=None, chat_id="1", token=None), "1", "x")
        is False
    )
    scrapers = create_scrapers(Country.BRAZIL)
    assert find_scraper(scrapers, Source.GOL) is not None
    draft = FareDraft(
        airlines=(),
        currency=Currency.USD,
        depart_date="2027-03-16",
        destination="REC",
        displayed_price="R$ 10",
        fare_kind=FareKind.CASH,
        observed_at="2026-12-02T00:00:00+00:00",
        origin="GRU",
        price_cents=1_000,
        return_date=None,
        source=Source.GOL,
        stops=9,
        url="https://example.test",
    )
    assert normalize_fare(draft, cabin=Cabin.ECONOMY, country=Country.BRAZIL) is None


def test_absurd_prices_are_not_stored() -> None:
    repository = ObservationRepository.open(":memory:")
    settings = build_settings()
    fare = normalize_fare(
        FareDraft(
            airlines=(),
            currency=Currency.BRL,
            depart_date="2027-03-16",
            destination="REC",
            displayed_price="R$ 10",
            fare_kind=FareKind.CASH,
            observed_at="2026-12-02T00:00:00+00:00",
            origin="GRU",
            price_cents=1_000,
            return_date=None,
            source=Source.AZUL,
            stops=None,
            url="https://example.test",
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert fare is not None
    summary = handle_scrape(
        destination="REC",
        detector=DealDetector(settings),
        display_name="Azul",
        moment_result=ScrapeResult(
            detail="low", fares=(fare,), html_snapshot=None, status=ScrapeStatus.OK
        ),
        notifier=__import__(
            "flight_deals.alerts.notifier", fromlist=["TelegramNotifier"]
        ).TelegramNotifier(
            TelegramConfig(admin_chat_id=None, chat_id=None, token=None),
        ),
        now=datetime(2026, 12, 2, tzinfo=UTC),
        origin="GRU",
        repository=repository,
        settings=settings,
        targets=(),
    )
    assert summary.outcome is ScrapeStatus.ABSURD
    repository.close()


class _FailingHttp:
    def request(
        self, method: str, url: str, *, content: bytes | None, headers: dict[str, str]
    ) -> HttpReply:
        _ = method, content, headers
        if "labels" in url and method == "GET":
            return HttpReply(status=500, text="no")
        return HttpReply(status=500, text="no")


def test_repair_without_token_and_failed_github(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    report = IncidentReport(
        consecutive_failures=1,
        detail="timeout",
        display_name="GOL",
        html_snapshot=None,
        incident_id="incident",
        observed_at="2026-12-02T00:00:00+00:00",
        outcome=ScrapeStatus.ERROR,
        scraper_id="gol",
    )
    record_breakage(
        RepairConfiguration(
            incident_directory=str(tmp_path), ref="main", repository=None, token=None
        ),
        report,
    )
    record_breakage(
        RepairConfiguration(
            incident_directory=str(tmp_path),
            ref="main",
            repository="rafaelss95/flight-deals-monitor",
            token="bot",
        ),
        report,
        _FailingHttp(),
    )


def test_remaining_branches() -> None:
    from flight_deals.configuration.settings import ScraperToggle
    from flight_deals.domain.enums import Source
    from flight_deals.scrapers.page_signals import clip_html, page_shows_currency_brl
    from flight_deals.scrapers.registry import enabled_scrapers, find_scraper
    from flight_deals.scrapers.site import SiteScraper

    assert clip_html("x" * 10) == "x" * 10
    assert page_shows_currency_brl("no money") is False
    scrapers = create_scrapers(Country.BRAZIL)
    assert find_scraper(scrapers, Source.AZUL) is not None
    disabled = {source: ScraperToggle(enabled=False) for source in Source}
    assert enabled_scrapers(scrapers, disabled) == ()
    assert scrapers[0].url(_request())
    with pytest.raises(ScraperParseError):
        SiteScraper._from_view(scrapers[0], _request(), object())  # type: ignore[arg-type]
    repository = ObservationRepository.open(":memory:")
    summary = handle_scrape(
        destination="REC",
        detector=DealDetector(build_settings()),
        display_name="Azul",
        moment_result=ScrapeResult(
            detail="blocked", fares=(), html_snapshot=None, status=ScrapeStatus.BLOCKED
        ),
        notifier=TelegramNotifier(TelegramConfig(admin_chat_id=None, chat_id=None, token=None)),
        now=datetime(2026, 12, 2, tzinfo=UTC),
        origin="GRU",
        repository=repository,
        settings=build_settings(),
        targets=(),
    )
    assert summary.outcome is ScrapeStatus.BLOCKED
    repository.close()
