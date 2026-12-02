# Flight deal monitor

Self-hosted monitor that looks for cheap flights between the airports you list. It opens the site, reads the price on the screen, and sends a Telegram message when the fare is about 30% below the average it has learned. It does not use a paid flight API and does not spend AI tokens in normal operation.

Miles are out of scope for this version.

## What counts as a deal

Every price that is read becomes an observation in SQLite (`data/flight-deals.sqlite`), in cents, in the currency the page showed. The route average is the mean of the lowest price already seen on each departure date, over the last 180 days.

A date becomes an alert when all of these hold:

- at least 8 dates have been observed and the first and last observations are 7 or more days apart
- the price is 30% or more below that average, or the price is at or below a cap you set in `targets` inside `flight_deals/configuration/settings.py`

The same alert is not repeated. It is sent again only if the price drops another 5% and 3 hours have passed. One search sends at most 5 dates to Telegram.

An absurd price (below 2,000 cents or above 8,000,000 cents, configurable) is discarded. For Brazil those bounds format as R$ 20,00 and R$ 80.000,00. For the United States they format as $20.00 and $80,000.00. The program does not fill in, convert, or guess a value the page did not show.

## Routes and dates

The monitor can watch any IATA airport to any other IATA airport. The codes it watches are `ORIGIN_CODES` and `DESTINATION_CODES` in `flight_deals/configuration/settings.py`. Any three-letter code is valid. There is no airport catalog. Replace either tuple and redeploy. `search_anywhere` in `build_routes()` turns anywhere search on or off.

The sample `ORIGIN_CODES` in settings are only a starting list. Replace them with the airports you want to watch:

<!-- sort:example-origins -->

- AJU
- BSB
- CGH
- GIG
- GRU
- SDU
- VCP

<!-- /sort:example-origins -->

The example destinations mix several countries. They are not a catalog:

<!-- sort:example-destinations -->

- CDG
- EZE
- JFK
- LHR
- LIS
- REC

<!-- /sort:example-destinations -->

Google Flights and Skyscanner also search anywhere from each origin when `search_anywhere` is true. Google Explore stores the city name the page shows (for example `Lisboa` or `New York`), not a guessed IATA code, so those round-trip cards do not mix into a one-way airport average. The other airlines search `DESTINATION_CODES`. Airports in the same city are not paired. GRU, CGH, and VCP share Sao Paulo. GIG and SDU share Rio. Add a `Metro` member in `flight_deals/configuration/airports.py` when two codes you watch are the same city.

The window is the next 365 days, economy, 1 adult. Airline searches are one way. Google Explore reports the trip the page shows. Money and dates follow the `Country` on the settings. The shipped settings use Brazil (`pt-BR`, BRL). The same formatters work for the other countries in that enum.

## Pace

One Chromium. There is a random wait of 20 to 45 seconds between searches, and the sites take turns. A normal route is checked again about an hour later. A hot route is checked again in about 15 minutes, for 48 hours. If a site refuses the request, the wait doubles from 1 minute up to 15 minutes.

## Sources

Each source is a subclass of `Scraper`. The process in `flight_deals/application.py` builds the repository, deal detector, Telegram notifier, health monitor, browser, and scheduler through constructors. There is no global singleton. To add a source, see [docs/adding-a-scraper.md](/docs/adding-a-scraper.md).

Checked on December 2, 2026, from a datacenter IP. Airline sites often refuse that kind of address. The monitor records `blocked` and does not invent a price. Turn a source off with `enabled=False` in settings.

<!-- sort:sources -->

| Source | Result |
| --- | --- |
| Air France KLM | Not proven live. A datacenter IP may block the page. |
| Azul | Blocked. HTTP 403, Access Denied (Akamai). |
| GOL | Blocked. HTTP 403, Access Denied (Akamai). |
| Google Flights | Worked. GRU to REC, 61 dates with a visible price. The cheapest on that read was R$ 571 on Mar 30, 2027. |
| Iberia | Not proven live. A datacenter IP may block the page. |
| LATAM | Blocked. HTTP 403, Access Denied. |
| Lufthansa | Not proven live. A datacenter IP may block the page. |
| Skyscanner | Blocked. HTTP 200 with the page "Are you a person or a robot?". |
| TAP | Not proven live. A datacenter IP may block the page. |

<!-- /sort:sources -->

## Example Telegram messages

These values are fictional. `flight_deals/alerts/examples.py` renders them with the same formatters the notifier uses. One sample uses Brazil and one uses the United States.

### Deal alert, Brazil

```text
Deal · Google Flights
GRU → LIS

• 15 de jun. de 2027: R$ 1.800,00 (40% below the average of R$ 3.000,00)
  Nonstop · Example Air
  https://example.test/flights/gru-lis

2 other dates on this route are also on sale.
```

### Deal alert, United States

```text
Deal · Google Flights
JFK → LHR

• Jun 15, 2027: $450.00 (40% below the average of $750.00)
  Nonstop · Example Air
  https://example.test/flights/jfk-lhr

1 other dates on this route are also on sale.
```

### Admin alert

```text
Broken source: Azul
Consecutive failures: 3
Status: blocked
Detail: HTTP 403
Incident: example-2026-12-02-azul
No price was invented. If GitHub is configured, an issue was opened for a coding agent. Merging stays manual.
```

## Commands

Python 3.13 and [uv](https://docs.astral.sh/uv/) are required. Versions in `pyproject.toml` are exact (`==`).

```bash
uv sync --frozen
uv run playwright install --with-deps chromium
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy flight_deals
uv run flight-deals smoke google-flights
uv run flight-deals once --source google-flights --origin CDG --destination JFK --date 2027-03-16
uv run python -m flight_deals
```

`smoke` does not write to the database. The long-running process is `uv run python -m flight_deals`.

## Checks

Contributor rules are in [docs/coding-standards.md](/docs/coding-standards.md). Ruff, mypy, pytest, deptry, vulture, and `scripts/check_sorted.py` enforce them. pre-commit runs the same checks.

## Configuration

BotFather creates the bot and returns a token. Routes, dates, and sources can then be changed in that chat. The first run copies `settings.py`. Later messages are stored in SQLite and used on the next search. Restarting the process keeps them.

Send these commands in the deal chat:

- `/settings` shows the watch list
- `/origins add GRU` and `/origins remove GRU`
- `/destinations add LIS` and `/destinations remove LIS`
- `/anywhere on` and `/anywhere off`
- `/trip one-way` and `/trip round-trip`
- `/months 2027-06 2027-07` and `/months clear`
- `/dates 2027-06-15` and `/dates clear`
- `/sources` and `/source azul off`

Round trip is saved. Scrapers still open one-way pages and only store a return fare when the page shows one.

Copy `.env.example` to `.env`. Docker Compose loads that file. These variables are sorted:

| Variable | What it does |
| --- | --- |
| `DATABASE_PATH` | SQLite file for prices and health. |
| `GITHUB_REPOSITORY` | `owner/name` used when a repair issue is opened. |
| `GITHUB_TOKEN` | Optional. Fine-grained token so a broken source can open an issue. |
| `INCIDENT_DIR` | HTML and JSON written when a source breaks. |
| `TELEGRAM_ADMIN_CHAT_ID` | Chat for broken and recovered notices. Empty uses the deal chat. |
| `TELEGRAM_BOT_TOKEN` | Token from BotFather. Empty means the alert is only written to the log. |
| `TELEGRAM_CHAT_ID` | Chat that receives deal alerts. |

Pace, currency, and price caps stay in `flight_deals/configuration/settings.py`. Change those in a pull request and redeploy. Routes, months, dates, and which sources run can be changed in the Telegram chat instead.

## Telegram and repair

Without `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, the alert is only written to the log. The bot and VM steps are in [docs/deploy.md](/docs/deploy.md).

If a source comes back empty, malformed, absurd, blocked, or in error for 3 searches in a row, the monitor messages the admin chat, writes HTML and JSON under `data/incidents/`, and, when GitHub is configured, opens a `[scraper-broken]` issue and dispatches `Repair scraper`. A page that says there is no flight does not count. Nothing is merged automatically. See [docs/repair.md](/docs/repair.md).

## How the pieces fit

```mermaid
flowchart LR
  subgraph app [create_monitor]
    Scheduler
    Scrapers
    Repository[ObservationRepository]
    Detector[DealDetector]
    Notifier[TelegramNotifier]
    Health[HealthMonitor]
  end
  Scheduler --> Scrapers
  Scheduler --> Repository
  Scheduler --> Detector
  Scheduler --> Notifier
  Scheduler --> Health
  Health --> Repository
  Health --> Notifier
```

```mermaid
flowchart TD
  start[Pick the next due search] --> delay[Wait 20 to 45 seconds]
  delay --> open[Open the site in Chromium]
  open --> read[Read the price on the page]
  read --> store[Store the observation]
  store --> deal{At least 30 percent below the route average?}
  deal -->|yes| telegram[Send Telegram]
  deal -->|no| progress[Advance the focus date]
  telegram --> progress
  progress --> start
```

```mermaid
flowchart TD
  fare[Fare from the page] --> absurd{Inside the allowed cents range?}
  absurd -->|no| drop[Discard it]
  absurd -->|yes| history[Mean of the cheapest price per departure date]
  history --> samples{At least 8 dates spanning 7 days?}
  samples -->|no| target{At or below a configured cap?}
  samples -->|yes| below{At least 30 percent below the mean?}
  below -->|yes| dedupe{Same fingerprint already sent, unless another 5 percent and 3 hours?}
  below -->|no| target
  target -->|yes| dedupe
  target -->|no| keep[Store only]
  dedupe -->|new| send[Send one message per route]
  dedupe -->|already sent| keep
```

```mermaid
flowchart TD
  result[Search result] --> kind{ok or no availability?}
  kind -->|yes| reset[Reset the failure counter]
  kind -->|no| count[Add one consecutive failure]
  count --> threshold{Three failures in a row?}
  threshold -->|no| wait[Try again later]
  threshold -->|yes| incident[Write the incident and message the admin]
  incident --> issue[Open a GitHub issue and dispatch Repair scraper]
  issue --> review[The repository owner approves the pull request]
  reset --> recovered{Was it broken?}
  recovered -->|yes| notice[Message that the source recovered]
```

## Docker

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f
docker compose run --rm monitor python -m flight_deals smoke google-flights
```

There is also a systemd unit at `deploy/flight-deals.service`.

## What you need to do

- Create the bot with @BotFather and fill in `.env`.
- Bring up the VM (the guide covers Oracle Always Free Ampere) and leave port 22 open only to your IP. The monitor only makes outbound HTTPS calls.
- Optional: a fine-grained PAT for this repository, with Issues and Actions read and write, for the repair hook.
- Optional: caps in `targets` in the route configuration.
- Review any fix pull request. There is no auto-merge.
- Protect `main` so a change arrives only through a pull request that the repository owner approved. The ruleset steps are in [docs/branch-protection.md](/docs/branch-protection.md). This agent could not apply them with the available token.

## References

The Google Flights `tfs` encoder in `flight_deals/scrapers/google_flights/encode.py` is local. The MIT notices for the public layout it follows are in `NOTICE`.
