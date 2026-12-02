"""Turn an IATA code into an airport. Any three-letter code is accepted."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from flight_deals.errors import ConfigError

_IATA_LENGTH = 3


class Metro(StrEnum):
    """Cities that use more than one airport code."""

    RIO = "RIO"
    SAO = "SAO"


# A code missing here is its own metro, so it is not skipped.
_METRO_BY_CODE: dict[str, Metro] = {
    "CGH": Metro.SAO,
    "GIG": Metro.RIO,
    "GRU": Metro.SAO,
    "SDU": Metro.RIO,
    "VCP": Metro.SAO,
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
    shared = _METRO_BY_CODE.get(code)
    metro = code if shared is None else shared.value
    return Airport(code=code, metro=metro)
