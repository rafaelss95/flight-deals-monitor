"""Construct the scrapers. No module-level instances."""

from __future__ import annotations

from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import ScraperToggle
from flight_deals.domain.enums import Source
from flight_deals.scrapers.airlines import AzulScraper, GolScraper, LatamScraper, SkyscannerScraper
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.carriers import (
    AirFranceKlmScraper,
    IberiaScraper,
    LufthansaScraper,
    TapScraper,
)
from flight_deals.scrapers.google_flights.scraper import GoogleFlightsScraper


def create_scrapers(country: Country) -> tuple[Scraper, ...]:
    """Return one scraper per site, in source order."""
    return (
        AirFranceKlmScraper(country),
        AzulScraper(country),
        GolScraper(country),
        GoogleFlightsScraper(country),
        IberiaScraper(country),
        LatamScraper(country),
        LufthansaScraper(country),
        SkyscannerScraper(country),
        TapScraper(country),
    )


def enabled_scrapers(
    scrapers: tuple[Scraper, ...],
    flags: dict[Source, ScraperToggle],
) -> tuple[Scraper, ...]:
    """Keep scrapers whose toggle is enabled."""
    return tuple(scraper for scraper in scrapers if _enabled(flags.get(scraper.source)))


def find_scraper(scrapers: tuple[Scraper, ...], source: Source) -> Scraper | None:
    """Return the scraper for ``source``."""
    for scraper in scrapers:
        if scraper.source == source:
            return scraper
    return None


def _enabled(toggle: ScraperToggle | None) -> bool:
    if toggle is None:
        return False
    return toggle.enabled
