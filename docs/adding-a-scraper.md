# Add a source

Kayak and Decolar are not included. Add one subclass of `Scraper` and register it in `create_scrapers()`.

```python
from flight_deals.configuration.countries import Country
from flight_deals.domain.enums import ScrapeStatus, Source
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.page import BrowserPage


class KayakScraper(Scraper):
    """Kayak fare search."""

    covers_anywhere = False
    covers_flexible_dates = False
    display_name = "Kayak"
    source = Source.KAYAK

    def __init__(self, country: Country) -> None:
        """Store the country whose currency the cards use."""
        self._country = country

    def search(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        """Open the search URL and return a fare only when the page shows it."""
        _ = request, page
        return ScrapeResult(
            detail="not implemented yet",
            fares=(),
            html_snapshot=None,
            status=ScrapeStatus.EMPTY,
        )
```

`flight_deals/application.py` builds the process with constructor injection. Do not add a module-level scraper instance.

Rules:

- Add the source to the `Source` enum, members kept alphabetical, and a toggle in settings.
- Set `covers_flexible_dates` only if one visit already returns several dates. The scheduler then steps `calendar_stride_days`. Otherwise it steps `date_stride_days`.
- Set `covers_anywhere` only if the site has an anywhere or explore search. Record the place name the page shows. Do not invent an IATA code.
- Pass each draft through `normalize_fare`. It rejects the fare if the cents do not match the displayed text.
- Raise `ScraperBlockedError` for a captcha or a 403. Raise `ScraperParseError` when a price cannot be tied to a date. Return `ScrapeStatus.NO_AVAILABILITY` when the site says there is no flight.
- The fare link is the search URL you opened.
- Add the class to `create_scrapers()` in source order, and add the id to `.github/workflows/repair-scraper.yml`.
- A parser test with a real snippet of page text is worth more than a selector with no proof.

The shared card parser is `flight_deals/scrapers/itinerary.py`. Google explore cards are parsed in `flight_deals/scrapers/google_flights/explore.py` and keep the city name as the destination. Month names come from the country locale, not from a hardcoded list.
