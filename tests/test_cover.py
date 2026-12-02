"""Cover the command entrypoint, browser opener, and leftover branches."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

import pytest

from flight_deals.browser.pool import PlaywrightSession, open_chromium
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import BrowserSettings
from flight_deals.database.repository import ObservationRepository
from flight_deals.domain.dates import (
    format_trip_date,
    iso_date_in_time_zone,
    month_number,
    next_focus_date,
    page_confirms_date,
)
from flight_deals.domain.enums import FareKind, ScrapeStatus
from flight_deals.domain.types import ScrapeResult
from flight_deals.health.tracker import apply_outcome, fresh_health
from flight_deals.scrapers.google_flights.explore import parse_explore_cards
from flight_deals.scrapers.itinerary import parse_itinerary_fares


def test_entrypoint_and_health_rows(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    from pathlib import Path

    from flight_deals.__main__ import _entry
    from flight_deals.cli import main

    assert isinstance(tmp_path, Path)
    monkeypatch.setattr(sys, "argv", ["flight-deals"])
    monkeypatch.setattr("flight_deals.__main__.run_process", lambda: None)
    _entry()
    monkeypatch.setattr(sys, "argv", ["flight-deals", "health"])
    with pytest.raises(SystemExit):
        _entry()
    database = tmp_path / "health.sqlite"
    monkeypatch.setenv("DATABASE_PATH", str(database))
    repository = ObservationRepository.open(str(database))
    update = apply_outcome(
        fresh_health("azul"),
        ScrapeStatus.OK,
        "fine",
        datetime(2026, 12, 2, tzinfo=UTC),
        3,
    )
    repository.save_health(update.state)
    repository.close()
    assert main(["health"]) == 0


def test_open_chromium_uses_the_injected_launcher(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Page:
        def set_default_navigation_timeout(self, timeout: int) -> None:
            _ = timeout

    class _Context:
        def new_page(self) -> _Page:
            return _Page()

    class _Browser:
        def new_context(self, viewport: dict[str, int]) -> _Context:
            _ = viewport
            return _Context()

        def close(self) -> None:
            return None

    class _Chromium:
        def launch(self, *, headless: bool) -> _Browser:
            _ = headless
            return _Browser()

    class _Manager:
        chromium = _Chromium()

        def stop(self) -> None:
            return None

    class _Playwright:
        def start(self) -> _Manager:
            return _Manager()

    monkeypatch.setattr("flight_deals.browser.pool.sync_playwright", lambda: _Playwright())
    session = open_chromium(BrowserSettings(headless=True, navigation_timeout_milliseconds=1000))
    session.close()


def test_calendar_click_and_dates() -> None:
    class _Field:
        def count(self) -> int:
            return 1

        def click(self, timeout: int = 0) -> None:
            _ = timeout

        def is_visible(self) -> bool:
            return True

        @property
        def first(self) -> _Field:
            return self

        def inner_text(self) -> str:
            return "body"

    class _Page:
        def goto(self, url: str, *, wait_until: str) -> object:
            _ = url, wait_until

            class _Response:
                status = 200

            return _Response()

        def get_by_role(self, role: str, *, name: str) -> _Field:
            _ = role, name
            return _Field()

        def wait_for_timeout(self, milliseconds: int) -> None:
            _ = milliseconds

        def locator(self, selector: str) -> _Field:
            _ = selector
            return _Field()

        def content(self) -> str:
            return "<html>"

        def title(self) -> str:
            return "title"

        def evaluate(self, script: str) -> list[dict[str, object]]:
            _ = script
            return [{"ariaLabel": "16 de março de 2027", "lines": ["16", "588"]}]

    class _Closer:
        def close(self) -> None:
            return None

        def stop(self) -> None:
            return None

    view = PlaywrightSession(browser=_Closer(), manager=_Closer(), page=_Page()).capture(  # type: ignore[arg-type]
        "https://example.test",
        open_calendar=True,
    )
    assert view.calendar
    assert next_focus_date("2027-01-01", "2027-01-01", "2027-02-01", 45) == "2027-01-01"
    assert format_trip_date("not-a-date", Country.BRAZIL) == "not-a-date"
    assert month_number("nope", Country.BRAZIL) is None
    assert iso_date_in_time_zone(datetime(2026, 12, 2, 3, tzinfo=UTC), "America/Sao_Paulo")
    assert page_confirms_date("16 de março de 2027", "2027-03-16", Country.BRAZIL)
    assert parse_explore_cards("nothing", Country.BRAZIL) == []
    assert (
        parse_itinerary_fares(
            country=Country.BRAZIL,
            depart_date="2027-03-16",
            destination="SSA",
            observed_at="2026-12-02T00:00:00+00:00",
            origin="GIG",
            source=__import__("flight_deals.domain.enums", fromlist=["Source"]).Source.GOL,
            text="2027-03-16\n14:10 – 17:15 Azul 3h 5 min GRU–REC Sem escalas R$ 588",
            url="https://example.test",
        )
        == []
    )
    assert isinstance(view.status, int)


def test_smoke_success(monkeypatch: pytest.MonkeyPatch) -> None:
    from flight_deals.browser.pool import BrowserPool
    from flight_deals.cli import main
    from flight_deals.domain.enums import Cabin, Currency, Source
    from flight_deals.domain.normalize import normalize_fare
    from flight_deals.domain.types import FareDraft

    fare = normalize_fare(
        FareDraft(
            airlines=("Azul",),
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
            stops=0,
            url="https://example.test",
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert fare is not None

    def _with_page(self: BrowserPool, action: object) -> ScrapeResult:
        _ = self, action
        return ScrapeResult(detail="ok", fares=(fare,), html_snapshot=None, status=ScrapeStatus.OK)

    monkeypatch.setattr(BrowserPool, "with_page", _with_page)
    assert main(["smoke", "all"]) == 0
    assert main(["once", "--source", "azul"]) == 0
