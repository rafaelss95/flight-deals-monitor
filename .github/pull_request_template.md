## What changed

<!-- One or two sentences. The title should be a Conventional Commit, for example `feat: add a fare cap`. -->

## Checks

- [ ] `uv run ruff check .`
- [ ] `uv run ruff format --check .`
- [ ] `uv run mypy flight_deals`
- [ ] `uv run pytest`
- [ ] `docker build -t flight-deals-monitor .`

## Notes

- Scrapers only report a price the page actually shows.
- Nothing in this repository auto-merges.
