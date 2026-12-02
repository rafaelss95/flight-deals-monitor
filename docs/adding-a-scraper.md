# Add a source

Kayak and Decolar are not included. The slot is an object with the same shape as the others, registered in `src/scrapers/registry.ts`.

```ts
import type { Page } from "playwright";
import type { ScrapeResult, SearchRequest } from "../domain/types.js";

export const kayakScraper = {
  id: "kayak",
  displayName: "Kayak",
  coversFlexibleDates: false,
  async search(request: SearchRequest, page: Page): Promise<ScrapeResult> {
    // Open the search URL, read the visible text, and return a fare
    // only when the price and the date are on the page.
    return { status: "empty", fares: [], detail: "not implemented yet", htmlSnapshot: null };
  },
};
```

Rules:

- `id` is lowercase English, matching the folder and the key in `config/settings.json`.
- Set `coversFlexibleDates: true` only if one visit already returns several dates (like the Google calendar). The scheduler then steps `calendarStrideDays`. Otherwise it steps `dateStrideDays`, one date per visit.
- Pass the draft through `normalizeFare`. It rejects the fare if the cents do not match the displayed text. There is no default price.
- Use `no_availability` when the site says there is no flight. Use `blocked` for a captcha or a 403. Use `malformed` when an `R$` appears with no date.
- The fare link is the search URL you opened, with origin, destination, and date.
- Add the scraper to `allScrapers` and an option in the `repair-scraper.yml` workflow.
- A parser test with a real snippet of HTML or text is worth more than a selector with no proof.

The shared card parser is `src/scrapers/itinerary-text.ts`. It requires a confirmed date on the page, both IATA codes, and a block with a time, a duration, airports, and `R$`.
