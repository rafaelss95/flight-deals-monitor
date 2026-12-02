# Flight deal monitor

Self-hosted monitor that looks for cheap flights from Aracaju, Sao Paulo, Brasilia, and Rio. It opens the site, reads the price on the screen, and sends a Telegram message when the fare is about 30% below the average it has learned. It does not use a paid flight API and does not spend AI tokens in normal operation.

Miles are out of scope for this version.

## What counts as a deal

Every price that is read becomes an observation in SQLite (`data/flight-deals.sqlite`), in cents, in the currency the page showed. The route average is the mean of the lowest price already seen on each departure date, over the last 180 days.

A date becomes an alert when:

- at least 8 dates have been observed and the first and last observations are 7 or more days apart; and
- the price is 30% or more below that average; or
- the price is at or below a cap you set in `config/routes.json`.

The same alert is not repeated. It is sent again only if the price drops another 5% and 3 hours have passed. One search sends at most 5 dates to Telegram; the rest are counted in the same message and marked so they do not ping again.

An absurd price (below R$ 20 or above R$ 80,000, configurable) is discarded. The program does not fill in, convert, or guess a value the page did not show.

## Routes and dates

Origins: AJU, GRU, CGH, VCP, BSB, GIG, SDU. Maceio is excluded.

Destinations: Brazilian capitals except Maceio (Sao Paulo and Rio use the airports above), South America, the USA, Europe, plus Warsaw (WAW) and Vienna (VIE). The list lives in `config/routes.json`. Pairs in the same metro (GRU–CGH, GIG–SDU) are skipped.

The window is the next 365 days, one way, economy, 1 adult, in BRL.

Google Flights returns the price calendar around the focused date (61 dates in one search during verification). The focus moves 45 days on each visit, so the route covers the year across searches. Skyscanner, LATAM, GOL, and Azul read one date per visit and step forward 7 days.

## Pace

One Chromium. There is a random wait of 20 to 45 seconds between searches, and the sites take turns. A normal route is checked again about an hour later. A hot route (it just produced a deal, or the price is volatile) is checked again in about 15 minutes, for 48 hours. If a site refuses the request, the wait doubles from 1 minute up to 15 minutes.

With hundreds of pairs and five sources, a full pass takes hours. Tighten or loosen that in `config/settings.json`. Going faster raises the chance of a block.

## Sources

Each source is a module under `src/scrapers/` and returns the same normalized fare. To add Kayak or Decolar later, see [docs/adding-a-scraper.md](docs/adding-a-scraper.md).

Checked on December 2, 2026, from the build environment (a datacenter IP):

| Source         | Result                                                                                                |
| -------------- | ----------------------------------------------------------------------------------------------------- |
| Google Flights | Worked. GRU→REC, 61 dates with a visible price. The cheapest on that read was R$ 571 on Mar 30, 2027. |
| Skyscanner     | Blocked. HTTP 200 with the page “Are you a person or a robot?”.                                       |
| LATAM          | Blocked. HTTP 403, Access Denied.                                                                     |
| GOL            | Blocked. HTTP 403, Access Denied (Akamai).                                                            |
| Azul           | Blocked. HTTP 403, Access Denied (Akamai).                                                            |

The four blocked sources have a search URL and a card parser (time, airports, `R$`). On this IP the fare page never rendered, so that parser was not proven live. If the VPS is refused too, the monitor marks the source broken and does not invent a price. Turn a source off with `"enabled": false` in `config/settings.json`.

## Commands

```bash
npm ci
npx playwright install --with-deps chromium
npm test
npm run typecheck
npm run lint
npm run format:check
npm run smoke -- google-flights
npm run smoke -- all
npm run once -- --scraper google-flights --origin GRU --destination REC --date 2027-03-16
npm run dev
```

`smoke` does not write to the database. The long-running process is `npm run dev` (TypeScript directly) or `npm run build && npm start`.

## Checks

Node 22 (see `.node-version` and `engines`). Oxlint is the only linter: its recommended rules are the `correctness` category, turned on as errors for the TypeScript, import, Node, promise, unicorn, oxc, and Vitest plugins. ESLint is not installed beside it, so the two tools cannot disagree. Prettier checks formatting. Commit messages and the pull request title use [Conventional Commits](https://www.conventionalcommits.org/). `simple-git-hooks` runs lint-staged and commitlint locally; CI runs the same checks plus the build.

## Telegram and repair

Copy `.env.example` to `.env`.

Without `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, the alert is only written to the log. The bot and Oracle VM steps are in [docs/deploy-oracle.md](docs/deploy-oracle.md).

If a source comes back empty, malformed, absurd, blocked, or in error for 3 searches in a row, the monitor:

1. messages the admin chat;
2. writes HTML and JSON under `data/incidents/`;
3. opens (or comments on) a `[scraper-broken]` issue and dispatches the `Repair scraper` workflow, if `GITHUB_TOKEN` and `GITHUB_REPOSITORY` are set.

A page that itself says there is no flight does not count as breakage. Nothing is merged automatically. The hook is described in [docs/repair.md](docs/repair.md).

## Docker

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f
docker compose run --rm monitor node --disable-warning=ExperimentalWarning dist/cli.js smoke google-flights
```

There is also a systemd unit at `deploy/flight-deals.service` for running Node directly on the VM.

## What you need to do

- Create the bot with @BotFather and fill in `.env`.
- Bring up the VM (the guide covers Oracle Always Free Ampere) and leave port 22 open only to your IP. The monitor only makes outbound HTTPS calls.
- Optional: a fine-grained PAT for this repository, with Issues and Actions read and write, for the repair hook.
- Optional: caps in `config/routes.json`, shaped like `{ "origin": "GRU", "destination": "LIS", "targetCents": 250000 }`.
- Review any fix pull request. There is no auto-merge.
- You do not need a flight-API account or an AI key for day-to-day running.

Sites can block a datacenter IP and can change their HTML. The default pace is intentionally low. Use it to watch your own trip.

## References

The shape of the Google Flights `tfs` parameter follows the public layout documented by [fast-flights](https://github.com/AWeirdDev/flights) (MIT) and [fast-flights-ts](https://github.com/decocms/fast-flights-ts) (MIT). The encoder here is local; the license notice is in `NOTICE`. Alerting, storage, and health took [FareBot](https://github.com/nikosklms/FareBot) (MIT) as a behavior reference, without copying its code.
