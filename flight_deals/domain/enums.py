"""Fixed vocabularies. Members are alphabetical."""

from __future__ import annotations

from enum import StrEnum
from typing import assert_never


class BotCommand(StrEnum):
    """Commands the Telegram chat accepts."""

    ANYWHERE = "anywhere"
    DATES = "dates"
    DESTINATIONS = "destinations"
    FARE = "fare"
    HELP = "help"
    MONTHS = "months"
    ORIGINS = "origins"
    SETTINGS = "settings"
    SOURCE = "source"
    SOURCES = "sources"
    START = "start"
    TRIP = "trip"


class Cabin(StrEnum):
    """Cabin this version searches."""

    ECONOMY = "economy"


class Command(StrEnum):
    """Command-line actions."""

    HEALTH = "health"
    ONCE = "once"
    SMOKE = "smoke"


class CommandFlag(StrEnum):
    """Flags accepted by the once command."""

    DATE = "date"
    DESTINATION = "destination"
    ORIGIN = "origin"
    SOURCE = "source"


class Currency(StrEnum):
    """Currencies the country table can format."""

    ARS = "ARS"
    BRL = "BRL"
    CLP = "CLP"
    COP = "COP"
    EUR = "EUR"
    GBP = "GBP"
    MILES = "MILES"
    PEN = "PEN"
    PLN = "PLN"
    PYG = "PYG"
    USD = "USD"
    UYU = "UYU"


class DealReason(StrEnum):
    """Why a price was or was not called a deal."""

    ABOVE_THRESHOLD = "above_threshold"
    BELOW_AVERAGE = "below_average"
    BELOW_AVERAGE_AND_TARGET = "below_average_and_target"
    BELOW_TARGET = "below_target"
    INSUFFICIENT_HISTORY = "insufficient_history"


class DestinationKind(StrEnum):
    """Sentinel stored when a search has no single airport."""

    ANYWHERE = "*"


class FareKind(StrEnum):
    """Whether a stored amount is money or the miles printed on the page."""

    CASH = "cash"
    MILES = "miles"


class HealthStatus(StrEnum):
    """Whether a source is currently considered broken."""

    BROKEN = "broken"
    OK = "ok"


class LogLevel(StrEnum):
    """Severity of a monitor log line."""

    ERROR = "error"
    INFO = "info"
    WARN = "warn"


class PageSignal(StrEnum):
    """What a fetched page is telling the scraper."""

    BLOCKED = "blocked"
    NO_AVAILABILITY = "no_availability"


class ScrapeStatus(StrEnum):
    """Outcome of one search."""

    ABSURD = "absurd"
    BLOCKED = "blocked"
    EMPTY = "empty"
    ERROR = "error"
    MALFORMED = "malformed"
    NO_AVAILABILITY = "no_availability"
    OK = "ok"


class SmokeScope(StrEnum):
    """Smoke-test selection that is not itself a source."""

    ALL = "all"


class Switch(StrEnum):
    """On or off for a chat setting."""

    OFF = "off"
    ON = "on"


class TripKind(StrEnum):
    """Whether a saved watch is one way or round trip."""

    ONE_WAY = "one-way"
    ROUND_TRIP = "round-trip"


class Source(StrEnum):
    """Sites the monitor can open."""

    AIR_FRANCE_KLM = "air-france-klm"
    AZUL = "azul"
    GOL = "gol"
    GOOGLE_FLIGHTS = "google-flights"
    IBERIA = "iberia"
    LATAM = "latam"
    LUFTHANSA = "lufthansa"
    SKYSCANNER = "skyscanner"
    TAP = "tap"


def parse_bot_command(value: str) -> BotCommand | None:
    """Return the chat command named by ``value``, or ``None``."""
    for command in BotCommand:
        if value == command:
            return command
    return None


def parse_command_flag(value: str) -> CommandFlag | None:
    """Return the flag named by ``value``, or ``None`` when it is unknown."""
    match value:
        case CommandFlag.DATE:
            return CommandFlag.DATE
        case CommandFlag.DESTINATION:
            return CommandFlag.DESTINATION
        case CommandFlag.ORIGIN:
            return CommandFlag.ORIGIN
        case CommandFlag.SOURCE:
            return CommandFlag.SOURCE
        case _:
            return None


def parse_command(value: str | None) -> Command | None:
    """Return the command named by ``value``, or ``None`` when it is unknown."""
    match value:
        case Command.HEALTH:
            return Command.HEALTH
        case Command.ONCE:
            return Command.ONCE
        case Command.SMOKE:
            return Command.SMOKE
        case _:
            return None


def parse_switch(value: str) -> Switch | None:
    """Return ``on`` or ``off``, or ``None`` when ``value`` is neither."""
    match value:
        case Switch.OFF:
            return Switch.OFF
        case Switch.ON:
            return Switch.ON
        case _:
            return None


def parse_trip(value: str) -> TripKind | None:
    """Return the trip kind named by ``value``, or ``None``."""
    match value:
        case TripKind.ONE_WAY:
            return TripKind.ONE_WAY
        case TripKind.ROUND_TRIP:
            return TripKind.ROUND_TRIP
        case _:
            return None


def parse_fare_kind(value: str) -> FareKind | None:
    """Return the fare kind named by ``value``, or ``None``."""
    match value:
        case FareKind.CASH:
            return FareKind.CASH
        case FareKind.MILES:
            return FareKind.MILES
        case _:
            return None


def parse_source(value: str) -> Source | None:
    """Return the source named by ``value``, or ``None`` when it is unknown."""
    for source in Source:
        if value == source:
            return source
    return None


def same_health(left: HealthStatus, right: HealthStatus) -> bool:
    """Return whether two health states are the same member."""
    match left:
        case HealthStatus.BROKEN:
            return right == HealthStatus.BROKEN
        case HealthStatus.OK:
            return right == HealthStatus.OK
        case _ as unreachable:
            assert_never(unreachable)


def is_readable_status(status: ScrapeStatus) -> bool:
    """Return whether the page was understood, even if it had no flight."""
    match status:
        case ScrapeStatus.NO_AVAILABILITY | ScrapeStatus.OK:
            return True
        case (
            ScrapeStatus.ABSURD
            | ScrapeStatus.BLOCKED
            | ScrapeStatus.EMPTY
            | ScrapeStatus.ERROR
            | ScrapeStatus.MALFORMED
        ):
            return False
        case _ as unreachable:
            assert_never(unreachable)


def is_failure_status(status: ScrapeStatus) -> bool:
    """Return whether the outcome should count toward a breakage streak."""
    return not is_readable_status(status)


def is_backoff_status(status: ScrapeStatus) -> bool:
    """Return whether the source should pause before the next search."""
    match status:
        case ScrapeStatus.BLOCKED | ScrapeStatus.ERROR:
            return True
        case (
            ScrapeStatus.ABSURD
            | ScrapeStatus.EMPTY
            | ScrapeStatus.MALFORMED
            | ScrapeStatus.NO_AVAILABILITY
            | ScrapeStatus.OK
        ):
            return False
        case _ as unreachable:
            assert_never(unreachable)
