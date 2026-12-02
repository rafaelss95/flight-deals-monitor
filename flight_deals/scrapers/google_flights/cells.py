"""One cell of the Google Flights price calendar."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CalendarCell:
    """Accessible name and the lines drawn inside a calendar cell."""

    aria_label: str
    lines: tuple[str, ...]
