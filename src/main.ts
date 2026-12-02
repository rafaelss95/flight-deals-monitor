import { BrowserPool } from "./browser/pool.js";
import { loadRoutes, loadSettings } from "./config/load.js";
import { Store } from "./db/database.js";
import { log } from "./log.js";
import { runMonitor } from "./runtime/loop.js";
import { enabledScrapers } from "./scrapers/registry.js";

const configDir = process.env.CONFIG_DIR?.trim() || "config";
const databasePath = process.env.DATABASE_PATH?.trim() || "data/flight-deals.sqlite";

const settings = loadSettings(configDir);
const routes = loadRoutes(configDir);
const store = Store.open(databasePath);
const browser = new BrowserPool(settings.browser);
let stopped = false;

const stop = (): void => {
  if (stopped) return;
  stopped = true;
  log("info", "Stopping the monitor.");
};

process.on("SIGINT", stop);
process.on("SIGTERM", stop);

try {
  await runMonitor({
    settings,
    routes,
    scrapers: enabledScrapers(settings.scrapers),
    store,
    browser,
    env: process.env,
    isStopped: () => stopped,
  });
} finally {
  await browser.close();
  store.close();
}
