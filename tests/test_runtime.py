"""Runtime loop, command line, Telegram, and the airline page flow."""

from __future__ import annotations

from datetime import UTC

import httpx
import pytest

from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.alerts.telegram import TelegramConfig, send_telegram
from flight_deals.browser.pool import BrowserPool, PlaywrightSession
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import BrowserSettings, build_routes, build_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.enums import FareKind, ScrapeStatus, TripKind
from flight_deals.domain.routes import build_route_pairs
from flight_deals.errors import NotifierError
from flight_deals.health.monitor import HealthMonitor
from flight_deals.runtime.loop import Monitor, run_cycle
from flight_deals.scrapers.airlines import LatamScraper
from flight_deals.scrapers.page import PageView
from flight_deals.scrapers.registry import create_scrapers


class _Session:
    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        _ = url, open_calendar
        return PageView(
            body_text="Access Denied", calendar=(), html="<html>", status=403, title="Denied"
        )

    def close(self) -> None:
        return None


def test_one_cycle_records_a_block_and_backs_off(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    settings = build_settings()
    repository = ObservationRepository.open(":memory:")
    notifier = TelegramNotifier(TelegramConfig(admin_chat_id=None, chat_id=None, token=None))
    azul = next(item for item in create_scrapers(settings.country) if item.source.value == "azul")
    monitor = Monitor(
        browser=BrowserPool(settings.browser, opener=lambda _settings: _Session()),
        detector=DealDetector(settings),
        health=HealthMonitor(repository, notifier, settings, {"INCIDENT_DIR": str(tmp_path)}),
        notifier=notifier,
        repository=repository,
        routes=build_routes(),
        scrapers=(azul,),
        settings=settings,
    )
    assert run_cycle(monitor, None, lambda: True) == "azul"
    assert repository.get_health("azul").consecutive_failures == 1
    assert repository.get_backoff("azul").blocked_streak == 1
    repository.close()


def test_a_miles_round_trip_is_searched_without_marking_cash_health(tmp_path: object) -> None:
    from pathlib import Path

    assert isinstance(tmp_path, Path)
    from flight_deals.configuration.watch import WatchPreferences
    from flight_deals.domain.enums import Currency, FareKind, TripKind

    settings = build_settings()
    repository = ObservationRepository.open(":memory:")
    repository.save_watch(
        WatchPreferences(
            anywhere=False,
            dates=(),
            destinations=("REC",),
            enabled_sources=("azul",),
            fare_kinds=(FareKind.MILES.value,),
            months=(),
            origins=("GRU",),
            trip=TripKind.ROUND_TRIP,
        ),
    )
    notifier = TelegramNotifier(TelegramConfig(admin_chat_id=None, chat_id=None, token=None))
    azul = next(item for item in create_scrapers(settings.country) if item.source.value == "azul")
    monitor = Monitor(
        browser=BrowserPool(settings.browser, opener=lambda _settings: _Session()),
        detector=DealDetector(settings),
        health=HealthMonitor(repository, notifier, settings, {"INCIDENT_DIR": str(tmp_path)}),
        notifier=notifier,
        repository=repository,
        routes=build_routes(),
        scrapers=(azul,),
        settings=settings,
    )
    assert run_cycle(monitor, None, lambda: True) == "azul"
    assert repository.get_health("azul").consecutive_failures == 1
    from flight_deals.domain.enums import ScrapeStatus
    from flight_deals.runtime.loop import _counts_for_health, _currency, _return_date

    assert _return_date(TripKind.ONE_WAY, "2027-06-01", "2027-08-01") is None
    assert _return_date(TripKind.ROUND_TRIP, "2027-06-01", "2027-06-03") == "2027-06-03"
    assert _currency(settings, FareKind.MILES) is Currency.MILES
    assert _counts_for_health(FareKind.MILES, ScrapeStatus.EMPTY) is False
    assert _counts_for_health(FareKind.CASH, ScrapeStatus.OK) is True
    repository.close()


def test_route_pairs_skip_the_same_metro() -> None:
    routes = build_routes()
    pairs = build_route_pairs(routes.origins, routes.destinations_of_interest)
    assert pairs
    assert all(origin.metro != destination.metro for origin, destination in pairs)


def test_latam_reads_a_card() -> None:
    text = (
        "17 resultados encontrados.\n"
        "dia 2027-03-16\n"
        "14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas R$ 588\n"
    )

    class _Page:
        def capture(self, url: str, *, open_calendar: bool) -> PageView:
            _ = url, open_calendar
            return PageView(body_text=text, calendar=(), html="", status=200, title="LATAM")

    from datetime import datetime as moment_type

    from flight_deals.domain.enums import Cabin, Currency
    from flight_deals.domain.types import SearchRequest

    result = LatamScraper(Country.BRAZIL).search(
        SearchRequest(
            adults=1,
            cabin=Cabin.ECONOMY,
            currency=Currency.BRL,
            destination="REC",
            fare_kind=FareKind.CASH,
            focus_date="2027-03-16",
            locale="pt-BR",
            observed_at=moment_type(2026, 12, 2, tzinfo=UTC),
            origin="GRU",
            return_date=None,
            trip=TripKind.ONE_WAY,
            window_end="2027-12-01",
            window_start="2026-12-03",
        ),
        _Page(),
    )
    assert result.status is ScrapeStatus.OK
    assert result.fares[0].price_cents == 58_800


def test_cli_usage_and_health(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    from pathlib import Path

    from flight_deals.cli import main

    assert isinstance(tmp_path, Path)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "health.sqlite"))
    assert main([]) == 0
    assert main(["nope"]) == 1
    assert main(["health"]) == 0


def test_telegram_without_a_token_and_with_a_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        send_telegram(TelegramConfig(admin_chat_id=None, chat_id=None, token=None), None, "hi")
        is False
    )

    class _Response:
        status_code = 500
        text = "no"

    def _post(*_args: object, **_kwargs: object) -> _Response:
        return _Response()

    monkeypatch.setattr(httpx, "post", _post)
    with pytest.raises(NotifierError):
        send_telegram(TelegramConfig(admin_chat_id="1", chat_id="1", token="token"), "1", "hi")


class _Button:
    def is_visible(self) -> bool:
        return False


class _Locator:
    @property
    def first(self) -> _Locator:
        return self

    def inner_text(self) -> str:
        return "GRU REC R$ 10"

    def count(self) -> int:
        return 0

    def is_visible(self) -> bool:
        return False

    def click(self, timeout: int = 0) -> None:
        _ = timeout


class _Response:
    status = 200


class _Page:
    def goto(self, url: str, *, wait_until: str) -> _Response:
        _ = url, wait_until
        return _Response()

    def get_by_role(self, role: str, *, name: str) -> _Locator:
        _ = role, name
        return _Locator()

    def wait_for_timeout(self, milliseconds: int) -> None:
        _ = milliseconds

    def locator(self, selector: str) -> _Locator:
        _ = selector
        return _Locator()

    def content(self) -> str:
        return "<html></html>"

    def title(self) -> str:
        return "Flights"

    def evaluate(self, script: str) -> list[object]:
        _ = script
        return []


class _Closer:
    def close(self) -> None:
        return None

    def stop(self) -> None:
        return None


def test_playwright_session_reads_a_fake_page() -> None:
    session = PlaywrightSession(browser=_Closer(), manager=_Closer(), page=_Page())  # type: ignore[arg-type]
    view = session.capture("https://example.test", open_calendar=True)
    assert view.status == 200
    assert "GRU" in view.body_text
    session.close()


def test_commands_and_money_edges() -> None:
    from flight_deals.domain.enums import Command, parse_command, parse_source
    from flight_deals.domain.money import parse_whole_amount

    assert parse_command("health") is Command.HEALTH
    assert parse_command("nope") is None
    assert parse_source("azul") is not None
    assert parse_whole_amount("10", Country.CHILE) is None
    settings = BrowserSettings(headless=True, navigation_timeout_milliseconds=1000)
    assert settings.headless
