# Coding standards

These rules apply to every change in this repository. Other docs describe a task. They do not repeat this list.

## Language

Write code, docs, commits, logs, and alerts in English.

Do not use an em dash in prose. Do not use a semicolon in prose. Use a period or a comma and start a new sentence when you need a break.

## Types and control flow

Use `enum.StrEnum` or `enum.Enum` for a fixed set. Keep members sorted.

Dispatch on an enum with `match`. Finish the match with `assert_never` so a new member fails the type check.

Raise a subclass of `FlightDealsError` from `flight_deals/errors.py`. Do not raise a bare `Exception` or a string.

Prefer `elif` when branches are mutually exclusive.

Use timezone-aware `datetime` values with `datetime.UTC` or `zoneinfo`. Do not create a naive datetime.

## Names and imports

Do not abbreviate names. Write `database`, not `db`.

Import this package with absolute imports such as `flight_deals.domain.types`. Do not use a relative import.

## Sorting

Sort enum members, dataclass fields, dict keys, JSON keys, import lists, `.gitignore` entries, and the marked lists in `README.md`.

`scripts/check_sorted.py` enforces that order.

## Dependencies and commits

Pin every dependency with `==` in `pyproject.toml`. Commit `uv.lock`.

Commit subjects follow Conventional Commits. Allowed types, in order, are `build`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style`, and `test`. Do not use `chore`.

## Prices

A scraper may report only a price the page shows. Do not invent, convert, or fill in a fare.
