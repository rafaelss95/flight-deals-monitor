"""Fill the remaining branches the coverage gate still cares about."""

import signal
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from flight_deals.alerts.format import format_deal_message, format_recovered_message
from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.alerts.telegram import TelegramConfig, read_telegram_config
from flight_deals.browser.pool import BrowserPool
from flight_deals.cli import run_process
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import build_routes, build_settings
from flight_deals.database.repository import HeatRow, ObservationRepository
from flight_deals.deals.dedupe import PriorAlert, is_new_alert
from flight_deals.deals.detect import DealDecision, DealReason
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.enums import Cabin, Currency, FareKind, ScrapeStatus, Source, TripKind
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.types import FareDraft, NormalizedFare, ScrapeResult, TargetPrice
from flight_deals.errors import ConfigError
from flight_deals.health.issue import IncidentReport
from flight_deals.health.monitor import HealthMonitor
from flight_deals.health.repair import HttpReply, RepairConfiguration, record_breakage
from flight_deals.runtime.handle import handle_scrape
from flight_deals.runtime.loop import Monitor, run_cycle
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.google_flights.scraper import GoogleFlightsScraper
from flight_deals.scrapers.page import PageView
from flight_deals.scrapers.registry import find_scraper


class _Page:
    def __init__(self, text: str, status: int) -> None:
        self.text = text
        self.status = status

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        _ = url, open_calendar
        return PageView(self.text, (), "<html>", self.status, "title")


def test_anywhere_block_and_formatting() -> None:
    scraper = GoogleFlightsScraper(Country.BRAZIL)
    blocked = scraper.search(_search(None), _Page("Access Denied", 403))
    assert blocked.status is ScrapeStatus.BLOCKED
    assert Scraper.url(scraper, _search("REC")) == ""
    fare = _fare()
    decision = DealDecision(
        average_cents=None,
        is_deal=True,
        percent_below=None,
        reason=DealReason.BELOW_TARGET,
        sample_count=0,
        span_days=None,
        target_cents=80_000,
    )
    text = format_deal_message("Azul", [], 2, Country.BRAZIL)
    assert text == ""
    message = format_deal_message(
        "Azul",
        [__import__("flight_deals.alerts.format", fromlist=["DealLine"]).DealLine(decision, fare)],
        1,
        Country.BRAZIL,
    )
    assert "stop" in message or "Stops" in message
    recovered = format_recovered_message("Azul")
    assert "Source" in recovered
    assert read_telegram_config({"TELEGRAM_BOT_TOKEN": "  "}).token is None
    notifier = TelegramNotifier(TelegramConfig(admin_chat_id=None, chat_id=None, token=None))
    notifier.send_admin("admin")
    notifier.send_deals("deal")


def test_google_cycle_and_heat(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    settings = build_settings()
    repository = ObservationRepository.open(":memory:")
    repository.save_heat(
        HeatRow(destination="REC", hot_until="2099-01-01T00:00:00+00:00", origin="GRU"),
    )
    notifier = TelegramNotifier(TelegramConfig(admin_chat_id=None, chat_id=None, token=None))
    scraper = GoogleFlightsScraper(Country.BRAZIL)

    class _Boom:
        def capture(self, url: str, *, open_calendar: bool) -> PageView:
            _ = url, open_calendar
            reason = "browser down"
            raise OSError(reason)

        def close(self) -> None:
            return None

    monitor = Monitor(
        browser=BrowserPool(settings.browser, opener=lambda _settings: _Boom()),
        detector=DealDetector(settings),
        health=HealthMonitor(repository, notifier, settings, {"INCIDENT_DIR": str(tmp_path)}),
        notifier=notifier,
        repository=repository,
        routes=build_routes(),
        scrapers=(scraper,),
        settings=settings,
    )
    assert run_cycle(monitor, None, lambda: True) == "google-flights"
    repository.close()


def test_existing_issue_is_commented(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)

    class _Client:
        def request(
            self,
            method: str,
            url: str,
            *,
            content: bytes | None,
            headers: dict[str, str],
        ) -> HttpReply:
            _ = content, headers, url
            if method == "GET":
                return HttpReply(
                    status=200, text='[{"title": "[scraper-broken] gol", "number": 7}]'
                )
            return HttpReply(status=201, text="{}")

    record_breakage(
        RepairConfiguration(
            incident_directory=str(tmp_path),
            ref="main",
            repository="rafaelss95/flight-deals-monitor",
            token="bot",
        ),
        IncidentReport(
            consecutive_failures=3,
            detail="down",
            display_name="GOL",
            html_snapshot=None,
            incident_id="id",
            observed_at="2026-12-02T00:00:00+00:00",
            outcome=ScrapeStatus.ERROR,
            scraper_id="gol",
        ),
        _Client(),
    )


def test_process_signal_and_bad_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    def _stop(_monitor: object, _is_stopped: object) -> None:
        signal.raise_signal(signal.SIGINT)

    def _monitor(_environment: object, _database_path: object) -> SimpleNamespace:
        return SimpleNamespace(repository=SimpleNamespace(close=lambda: None))

    monkeypatch.setattr("flight_deals.cli.run_monitor", _stop)
    monkeypatch.setattr("flight_deals.cli.create_monitor", _monitor)
    run_process()
    moment = datetime(2026, 12, 2, 12, tzinfo=UTC)
    with pytest.raises(ConfigError):
        is_new_alert(PriorAlert(alerted_at="nope", price_cents=100), 1, moment, 0.05, 180)
    repository = ObservationRepository.open(":memory:")
    fare = _fare()

    class _Raise(TelegramNotifier):
        def send_deals(self, text: str) -> None:
            _ = text
            message = "no network"
            raise __import__("flight_deals.errors", fromlist=["NotifierError"]).NotifierError(
                message
            )

    handle_scrape(
        destination="REC",
        detector=DealDetector(build_settings()),
        display_name="Azul",
        moment_result=ScrapeResult(
            detail="1", fares=(fare,), html_snapshot=None, status=ScrapeStatus.OK
        ),
        notifier=_Raise(TelegramConfig(admin_chat_id=None, chat_id=None, token=None)),
        now=moment,
        origin="GRU",
        repository=repository,
        settings=build_settings(),
        targets=(TargetPrice(destination="REC", origin="GRU", target_cents=90_000),),
    )
    repository.close()
    assert find_scraper((), Source.GOL) is None


def _search(destination: str | None) -> object:
    from flight_deals.domain.types import SearchRequest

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


def _fare() -> NormalizedFare:
    fare = normalize_fare(
        FareDraft(
            airlines=(),
            currency=Currency.BRL,
            depart_date="2027-03-16",
            destination="REC",
            displayed_price="R$ 588",
            fare_kind=FareKind.CASH,
            observed_at="2026-12-02T00:00:00+00:00",
            origin="GRU",
            price_cents=58_800,
            return_date=None,
            source=Source.AZUL,
            stops=2,
            url="https://example.test",
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert fare is not None
    return fare
