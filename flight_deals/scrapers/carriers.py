"""TAP, Iberia, Lufthansa, and Air France KLM scrapers."""

from __future__ import annotations

from flight_deals.domain.enums import Source
from flight_deals.domain.types import SearchRequest
from flight_deals.scrapers.site import SiteScraper
from flight_deals.scrapers.urls import air_france_klm_url, iberia_url, lufthansa_url, tap_url


class AirFranceKlmScraper(SiteScraper):
    """Air France and KLM group fare search."""

    covers_anywhere = False
    display_name = "Air France KLM"
    source = Source.AIR_FRANCE_KLM

    def url(self, request: SearchRequest) -> str:
        """Return the Air France KLM search URL."""
        return air_france_klm_url(request)


class IberiaScraper(SiteScraper):
    """Iberia fare search."""

    covers_anywhere = False
    display_name = "Iberia"
    source = Source.IBERIA

    def url(self, request: SearchRequest) -> str:
        """Return the Iberia search URL."""
        return iberia_url(request)


class LufthansaScraper(SiteScraper):
    """Lufthansa fare search."""

    covers_anywhere = False
    display_name = "Lufthansa"
    source = Source.LUFTHANSA

    def url(self, request: SearchRequest) -> str:
        """Return the Lufthansa search URL."""
        return lufthansa_url(request)


class TapScraper(SiteScraper):
    """TAP fare search."""

    covers_anywhere = False
    display_name = "TAP"
    source = Source.TAP

    def url(self, request: SearchRequest) -> str:
        """Return the TAP search URL."""
        return tap_url(request)
