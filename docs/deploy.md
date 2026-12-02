# Deploy

The monitor only needs outbound internet (HTTPS). Do not open any port besides SSH. Oracle Cloud Always Free is one place that fits. Any Ubuntu VM with Docker or Python 3.13 works the same way.

## 1. Telegram bot

1. In Telegram, open [@BotFather](https://t.me/BotFather).
2. Send `/newbot`.
3. Pick a name (for example `Flight deals`) and a username that ends in `bot`.
4. BotFather returns a token. Put it in `TELEGRAM_BOT_TOKEN`. Do not commit that value.
5. Open the bot you just created and send `/start` or any message.
6. In a browser, open `https://api.telegram.org/botYOUR_TOKEN/getUpdates`.
7. `result[0].message.chat.id` is the chat number. Put it in `TELEGRAM_CHAT_ID`.
8. If broken-source notices should go to the same place, leave `TELEGRAM_ADMIN_CHAT_ID` empty. To split them, create a group, add the bot, and read that group's `chat.id` (group ids are negative).
9. After the process is running, message the bot in that chat. `/settings` shows the watch list. `/origins`, `/destinations`, `/anywhere`, `/trip`, `/months`, `/dates`, and `/source` change it. The next search uses the new list. Only that chat is accepted.

## 2. Example: Oracle Cloud Always Free

1. Create an account at [oraclecloud.com](https://www.oraclecloud.com/) and open the console for the region you want (Sao Paulo `sa-saopaulo-1` is usually the closest).
2. Menu **Compute** → **Instances** → **Create instance**.
3. Image: **Canonical Ubuntu 24.04**.
4. Shape: **VM.Standard.A1.Flex** (Ampere, ARM). Always Free covers up to 4 OCPUs and 24 GB across the account. 1 OCPU and 6 GB are enough for one Chromium. If creation fails for lack of capacity, try another region or another time. The A1 quota is sometimes exhausted.
5. Boot disk: 50 GB is enough. The Docker image with Chromium is a few gigabytes.
6. Network: a VNIC with a public IP. On the security list (and the network security group, if you use one), allow inbound only on port 22, preferably limited to your IP. Outbound can stay open.
7. Paste your public SSH key.
8. Create the instance and note the public IP.

The Ubuntu image user on Oracle is `ubuntu`.

```bash
ssh ubuntu@YOUR_IP
```

## 3. Docker on the VM

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker ubuntu
```

Log out of SSH and back in so the `docker` group applies.

```bash
git clone https://github.com/rafaelss95/flight-deals-monitor.git
cd flight-deals-monitor
cp .env.example .env
nano .env
```

Fill in at least the token and the chat. To use the repair hook, create a token under GitHub → Settings → Developer settings → Fine-grained tokens, limited to this repository, with **Issues** read/write and **Actions** read/write. Put it in `GITHUB_TOKEN` and check `GITHUB_REPOSITORY=rafaelss95/flight-deals-monitor`.

```bash
docker compose up -d --build
docker compose logs -f
```

The first build downloads Python and Chromium. It can take a few minutes.

Check Google Flights inside the container:

```bash
docker compose run --rm monitor python -m flight_deals smoke google-flights
```

`status: ok` and `fares` greater than zero means the page showed a price. `blocked` on the other sources, from this kind of IP, is the expected result until the site's edge lets the request through.

Pace, currency, and the first route list are Python in `flight_deals/configuration/settings.py`. Change a threshold there and redeploy. After the bot is running, change origins, destinations, months, dates, and sources in the deal chat. There is no JSON config file. The bot needs the token and the chat ids in `.env`.

Logs:

```bash
docker compose logs -f --tail 100
```

The database and incidents stay in `./data` on the VM. Copy that directory if you recreate the instance.

## 4. Without Docker (systemd)

On the VM, install Python 3.13 and uv:

```bash
sudo apt-get update
sudo apt-get install -y git curl
curl -LsSf https://astral.sh/uv/0.13.12/install.sh | sh
cd /opt
sudo git clone https://github.com/rafaelss95/flight-deals-monitor.git
sudo chown -R ubuntu:ubuntu /opt/flight-deals-monitor
cd /opt/flight-deals-monitor
uv python install 3.13
uv sync --frozen
uv run playwright install --with-deps chromium
cp .env.example .env
nano .env
```

In `.env`, use absolute paths:

```bash
DATABASE_PATH=/opt/flight-deals-monitor/data/flight-deals.sqlite
INCIDENT_DIR=/opt/flight-deals-monitor/data/incidents
```

```bash
sudo cp deploy/flight-deals.service /etc/systemd/system/flight-deals.service
sudo systemctl daemon-reload
sudo systemctl enable --now flight-deals.service
journalctl -u flight-deals.service -f
```

`ExecStart` uses `uv run python -m flight_deals`. Check that `uv` is on the `ubuntu` user's `PATH`.

## 5. What to look at on the first day

- `docker compose run --rm monitor python -m flight_deals health` (or `uv run flight-deals health` outside Docker) shows whether a source has already been marked broken.
- Without about a week of history, the "30% below" alert does not fire. A cap in `targets` fires immediately.
- A deal arrives in the chat with the route, date, price, percent, source, and the search link.
- A repair issue is created only after the `Repair scraper` workflow is on the `main` branch. This repository has to be merged before `workflow_dispatch` works. The incident file under `data/incidents/` is written even without a token.
