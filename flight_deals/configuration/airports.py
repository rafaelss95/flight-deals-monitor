"""Turn an IATA code into an airport. Any three-letter code is accepted."""

from __future__ import annotations

from dataclasses import dataclass

from flight_deals.errors import ConfigError

_IATA_LENGTH = 3

# Codes that share a city. A code missing here is its own metro, so it is not skipped.
_METRO_BY_CODE: dict[str, str] = {
    "CGH": "SAO",
    "GIG": "RIO",
    "GRU": "SAO",
    "SDU": "RIO",
    "VCP": "SAO",
}


@dataclass(frozen=True, slots=True)
class Airport:
    """One airport. ``metro`` is how same-city pairs are skipped."""

    code: str
    metro: str


def resolve_airport(code: str) -> Airport:
    """Return an airport for any IATA code."""
    if len(code) != _IATA_LENGTH or not code.isalpha() or not code.isupper():
        message = f"{code} is not an IATA airport code"
        raise ConfigError(message)
    return Airport(code=code, metro=_METRO_BY_CODE.get(code, code))
