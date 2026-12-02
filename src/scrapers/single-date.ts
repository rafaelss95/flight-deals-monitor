import type { Page } from "playwright";
import type { ScrapeResult, SearchRequest } from "../domain/types.js";
import { parseItineraryFares, textHasBrlPrice } from "./itinerary-text.js";
import { clipHtml, classifyPage } from "./page-signals.js";

export interface SingleDateSpec {
  id: string;
  displayName: string;
  url: (request: SearchRequest) => string;
}

export function createSingleDateScraper(spec: SingleDateSpec) {
  return {
    id: spec.id,
    displayName: spec.displayName,
    coversFlexibleDates: false,
    async search(request: SearchRequest, page: Page): Promise<ScrapeResult> {
      const url = spec.url(request);
      try {
        const response = await page.goto(url, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(3_000);
        const title = await page.title();
        const bodyText = await page
          .locator("body")
          .innerText()
          .catch(() => "");
        const httpStatus = response?.status() ?? null;
        const signal = classifyPage({ httpStatus, title, text: bodyText });
        if (signal === "blocked") {
          const snippet = bodyText.replaceAll(/\s+/g, " ").trim().slice(0, 180);
          const detail = `HTTP ${httpStatus ?? "?"} em ${title || spec.displayName}. ${snippet}`;
          return { status: "blocked", fares: [], detail, htmlSnapshot: await htmlOf(page) };
        }
        const fares = parseItineraryFares({
          text: bodyText,
          source: spec.id,
          origin: request.origin,
          destination: request.destination,
          departDate: request.focusDate,
          url,
          observedAt: new Date().toISOString(),
        });
        if (fares.length > 0) {
          return {
            status: "ok",
            fares,
            detail: `${fares.length} visible fares for ${request.focusDate}.`,
            htmlSnapshot: null,
          };
        }
        if (signal === "no_availability") {
          return {
            status: "no_availability",
            fares: [],
            detail: "The page said there is no flight on that date.",
            htmlSnapshot: null,
          };
        }
        if (textHasBrlPrice(bodyText)) {
          return {
            status: "malformed",
            fares: [],
            detail:
              "The page showed R$, but the price was not on a flight card with a confirmed date.",
            htmlSnapshot: await htmlOf(page),
          };
        }
        return {
          status: "empty",
          fares: [],
          detail: "The page did not show a fare for the requested date.",
          htmlSnapshot: await htmlOf(page),
        };
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        return { status: "error", fares: [], detail: message, htmlSnapshot: await htmlOf(page) };
      }
    },
  };
}

async function htmlOf(page: Page): Promise<string> {
  return clipHtml(await page.content().catch(() => ""));
}
