# Add a source

Follow [docs/coding-standards.md](/docs/coding-standards.md) for style. This page is only the scraper steps.

The current scrapers are Air France KLM, Azul, GOL, Google Flights, Iberia, LATAM, Lufthansa, Skyscanner, and TAP.

## Steps

1. Add a sorted member to `Source` in `flight_deals/domain/enums.py`.
2. Add a subclass of `Scraper` or `SiteScraper` and register `new YourScraper(country)` in `create_scrapers()` in the same order as `Source`.
3. Build a real search URL. `SiteScraper.search` opens it, classifies a block or a no-flight page, and parses only a card that shows the date, both airports, and a price.
4. Set `covers_anywhere` only when the site has an anywhere or explore page. Store the place name the page prints. Do not guess an IATA code.
5. Set `covers_flexible_dates` only when one visit returns many dates. Otherwise the scheduler steps one date at a time.
6. Add the id to the choice list in `.github/workflows/repair-scraper.yml`, kept sorted.
7. Add a parser or URL test. A fixture of real page text is the useful proof.

`flight_deals/application.py` builds the process with constructor injection. Do not keep a module-level scraper instance.

A datacenter IP often receives HTTP 403 or a captcha. That result is `blocked`. The health monitor counts it. It does not invent a price. Say that in the README source table when you add the site.

## Shape

```python
from flight_deals.configuration.countries import Country
from flight_deals.domain.enums import ScrapeStatus, Source
from flight_deals.domain.types import ScrapeResult, SearchRequest
from flight_deals.scrapers.base import Scraper
from flight_deals.scrapers.page import BrowserPage


class ExampleScraper(Scraper):
    """One site search. Replace the names with the site you are adding."""

    covers_anywhere = False
    covers_flexible_dates = False
    display_name = "Example"
    source = Source.EXAMPLE

    def __init__(self, country: Country) -> None:
        """Store the country whose currency the cards use."""
        self._country = country

    def search(self, request: SearchRequest, page: BrowserPage) -> ScrapeResult:
        """Open the search URL and return a fare only when the page shows it."""
        _ = request, page, self._country
        return ScrapeResult(
            detail="not implemented yet",
            fares=(),
            html_snapshot=None,
            status=ScrapeStatus.EMPTY,
        )
```

`Source.EXAMPLE` in that sample is the member you add. It is not in the tree until you add it.
