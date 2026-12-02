import { chromium, type Browser, type BrowserContext, type Page } from "playwright";
import type { BrowserSettings } from "../config/types.js";

export class BrowserPool {
  private browser: Browser | null = null;
  private readonly contexts = new Map<string, BrowserContext>();

  constructor(private readonly settings: BrowserSettings) {}

  async start(): Promise<void> {
    if (this.browser) return;
    this.browser = await chromium.launch({
      headless: this.settings.headless,
      args: ["--disable-dev-shm-usage"],
    });
  }

  async close(): Promise<void> {
    await this.browser?.close();
    this.browser = null;
    this.contexts.clear();
  }

  async withPage<T>(scraperId: string, fn: (page: Page) => Promise<T>): Promise<T> {
    await this.start();
    const context = await this.contextFor(scraperId);
    const page = await context.newPage();
    try {
      return await fn(page);
    } finally {
      await page.close().catch(() => undefined);
    }
  }

  private async contextFor(scraperId: string): Promise<BrowserContext> {
    const existing = this.contexts.get(scraperId);
    if (existing) return existing;
    if (!this.browser) throw new Error("Browser is closed.");
    const context = await this.browser.newContext({
      locale: "pt-BR",
      timezoneId: "America/Sao_Paulo",
      viewport: { width: 1366, height: 900 },
      extraHTTPHeaders: { "accept-language": "pt-BR,pt;q=0.9,en;q=0.5" },
    });
    context.setDefaultNavigationTimeout(this.settings.navigationTimeoutMs);
    context.setDefaultTimeout(this.settings.navigationTimeoutMs);
    this.contexts.set(scraperId, context);
    return context;
  }
}
