"""One Chromium for the process. Tests can pass a fake opener."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, TypeVar

from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from flight_deals.configuration.settings import BrowserSettings
from flight_deals.scrapers.google_flights.cells import CalendarCell
from flight_deals.scrapers.page import BrowserPage, PageView

_CALENDAR_SCRIPT = """
() => {
  const cells = [];
  const seen = new Set();
  for (const element of document.querySelectorAll("[aria-label]")) {
    const ariaLabel = element.getAttribute("aria-label") || "";
    if (!ariaLabel.includes(" de ")) continue;
    const cell = element.closest("[role='gridcell']");
    if (!cell || seen.has(ariaLabel)) continue;
    seen.add(ariaLabel);
    const lines = cell.innerText.split(/\\n/).map((line) => line.trim()).filter((line) => line);
    cells.push({ ariaLabel, lines });
  }
  return cells;
}
"""
_VIEWPORT_HEIGHT = 900
_VIEWPORT_WIDTH = 1366


class Session(Protocol):
    """A browser session the pool can close."""

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        """Open a URL."""

    def close(self) -> None:
        """Close the browser."""


_Result = TypeVar("_Result")


class BrowserPool:
    """Opens pages one at a time."""

    def __init__(
        self,
        settings: BrowserSettings,
        opener: Callable[[BrowserSettings], Session] | None = None,
    ) -> None:
        """Store settings and an optional opener used by tests."""
        self._opener = opener or open_chromium
        self._settings = settings

    def with_page(self, action: Callable[[BrowserPage], _Result]) -> _Result:
        """Run ``action`` with one page, then close it."""
        session = self._opener(self._settings)
        try:
            return action(session)
        finally:
            session.close()


def open_chromium(settings: BrowserSettings) -> Session:
    """Launch Chromium and wrap the first page."""
    manager = sync_playwright().start()
    browser = manager.chromium.launch(headless=settings.headless)
    context = browser.new_context(viewport={"height": _VIEWPORT_HEIGHT, "width": _VIEWPORT_WIDTH})
    page = context.new_page()
    page.set_default_navigation_timeout(settings.navigation_timeout_milliseconds)
    return PlaywrightSession(browser=browser, manager=manager, page=page)


class PlaywrightSession:
    """Adapt a Playwright page to :class:`BrowserPage`."""

    def __init__(self, *, browser: Browser, manager: Playwright, page: Page) -> None:
        """Keep the handles that :meth:`close` must release."""
        self._browser = browser
        self._manager = manager
        self._page = page

    def capture(self, url: str, *, open_calendar: bool) -> PageView:
        """Navigate, dismiss a consent dialog, and read the body."""
        response = self._page.goto(url, wait_until="domcontentloaded")
        _dismiss_consent(self._page)
        self._page.wait_for_timeout(1_200 if open_calendar else 3_000)
        calendar: tuple[CalendarCell, ...] = ()
        if open_calendar:
            calendar = _read_calendar(self._page)
        status = None if response is None else response.status
        return PageView(
            body_text=_body_text(self._page),
            calendar=calendar,
            html=self._page.content(),
            status=status,
            title=self._page.title(),
        )

    def close(self) -> None:
        """Stop Playwright."""
        self._browser.close()
        self._manager.stop()


def _dismiss_consent(page: Page) -> None:
    button = page.get_by_role("button", name="accept").first
    if button.is_visible():
        button.click()


def _body_text(page: Page) -> str:
    try:
        return page.locator("body").inner_text()
    except PlaywrightError:
        return ""


def _read_calendar(page: Page) -> tuple[CalendarCell, ...]:
    departure = page.locator("input[aria-label='Partida']").first
    if departure.count() > 0:
        departure.click(timeout=5_000)
        page.wait_for_timeout(1_200)
    raw = page.evaluate(_CALENDAR_SCRIPT)
    if not isinstance(raw, list):
        return ()
    cells: list[CalendarCell] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        label = item.get("ariaLabel")
        lines = item.get("lines")
        if isinstance(label, str) and isinstance(lines, list):
            cells.append(CalendarCell(aria_label=label, lines=tuple(str(line) for line in lines)))
    return tuple(cells)
