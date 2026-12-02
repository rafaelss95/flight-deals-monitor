"""Azul, GOL, LATAM, and Skyscanner scrapers."""

from __future__ import annotations

from flight_deals.domain.enums import Source
from flight_deals.domain.types import SearchRequest
from flight_deals.scrapers.site import SiteScraper
from flight_deals.scrapers.urls import azul_url, gol_url, latam_url, skyscanner_url


class AzulScraper(SiteScraper):
    """Azul fare search."""

    covers_anywhere = False
    display_name = "Azul"
    source = Source.AZUL

    def url(self, request: SearchRequest) -> str:
        """Return the Azul search URL."""
        return azul_url(request)


class GolScraper(SiteScraper):
    """GOL fare search."""

    covers_anywhere = False
    display_name = "GOL"
    source = Source.GOL

    def url(self, request: SearchRequest) -> str:
        """Return the GOL search URL."""
        return gol_url(request)


class LatamScraper(SiteScraper):
    """LATAM fare search."""

    covers_anywhere = False
    display_name = "LATAM"
    source = Source.LATAM

    def url(self, request: SearchRequest) -> str:
        """Return the LATAM search URL."""
        return latam_url(request)


class SkyscannerScraper(SiteScraper):
    """Skyscanner fare search, including an anywhere page."""

    covers_anywhere = True
    display_name = "Skyscanner"
    source = Source.SKYSCANNER

    def url(self, request: SearchRequest) -> str:
        """Return the Skyscanner search URL."""
        return skyscanner_url(request)
