import type { Page } from "playwright";
import type { ScrapeResult, SearchRequest } from "../../domain/types.js";
import { clipHtml, classifyPage, pageShowsCurrencyBrl } from "../page-signals.js";
import { textHasBrlPrice } from "../itinerary-text.js";
import { googleFlightsUrl } from "./encode.js";
import { collectGoogleFares, type CalendarCell } from "./parse.js";

export const googleFlightsScraper = {
  id: "google-flights",
  displayName: "Google Flights",
  coversFlexibleDates: true,
  async search(request: SearchRequest, page: Page): Promise<ScrapeResult> {
    const url = googleFlightsUrl(
      request.origin,
      request.destination,
      request.focusDate,
      request.adults,
    );
    try {
      const response = await page.goto(url, { waitUntil: "domcontentloaded" });
      await dismissConsent(page);
      await page
        // Wait for result copy the pt-BR page shows, or an English block page.
        .getByText(
          /resultados encontrados|não encontramos|nenhum voo|unusual traffic|access denied/i,
        )
        .first()
        .waitFor({ timeout: 20_000 })
        .catch(() => undefined);
      const title = await page.title();
      const bodyText = await page
        .locator("body")
        .innerText()
        .catch(() => "");
      const signal = classifyPage({
        httpStatus: response?.status() ?? null,
        title,
        text: bodyText,
      });
      if (signal === "blocked")
        return failure("blocked", "Google Flights asked for verification or refused access.", page);

      let cells: CalendarCell[] = [];
      const departure = page.locator("input[aria-label='Partida']").first();
      if ((await departure.count()) > 0) {
        await departure.click({ timeout: 5_000 }).catch(() => undefined);
        await page.waitForTimeout(1_200);
        cells = await readCalendarCells(page);
      }

      const fares = collectGoogleFares({
        bodyText,
        cells,
        request,
        observedAt: new Date().toISOString(),
      });
      if (fares.length > 0) {
        return {
          status: "ok",
          fares,
          detail: `${fares.length} dates with a visible price.`,
          htmlSnapshot: null,
        };
      }
      if (signal === "no_availability") {
        return {
          status: "no_availability",
          fares: [],
          detail: "Google Flights said there are no flights.",
          htmlSnapshot: null,
        };
      }
      if (textHasBrlPrice(bodyText) || pageShowsCurrencyBrl(bodyText)) {
        return failure(
          "malformed",
          "The page has price text, but no date was tied to an amount.",
          page,
        );
      }
      return failure("empty", "The page opened with no price and no no-availability notice.", page);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      return failure("error", message, page);
    }
  },
};

async function readCalendarCells(page: Page): Promise<CalendarCell[]> {
  return page.evaluate(() => {
    const cells: { ariaLabel: string; lines: string[] }[] = [];
    const seen = new Set<string>();
    for (const el of document.querySelectorAll("[aria-label]")) {
      const ariaLabel = el.getAttribute("aria-label") ?? "";
      if (!ariaLabel.includes(" de ")) continue;
      const cell = el.closest("[role='gridcell']");
      if (!cell) continue;
      if (seen.has(ariaLabel)) continue;
      seen.add(ariaLabel);
      const lines = (cell as HTMLElement).innerText
        .split(/\n/)
        .map((line) => line.trim())
        .filter((line) => line.length > 0);
      cells.push({ ariaLabel, lines });
    }
    return cells;
  });
}

async function dismissConsent(page: Page): Promise<void> {
  // Button labels as shown on the pt-BR consent dialog.
  const button = page.getByRole("button", { name: /aceitar tudo|accept all|concordo/i }).first();
  if (await button.isVisible({ timeout: 1_500 }).catch(() => false)) {
    await button.click().catch(() => undefined);
  }
}

async function failure(
  status: "blocked" | "malformed" | "empty" | "error",
  detail: string,
  page: Page,
): Promise<ScrapeResult> {
  const html = await page.content().catch(() => "");
  return { status, fares: [], detail, htmlSnapshot: clipHtml(html) };
}
