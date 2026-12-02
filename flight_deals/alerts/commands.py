"""Turn one Telegram message into an updated watch list."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import assert_never

from flight_deals.configuration.airports import resolve_airport
from flight_deals.configuration.watch import WatchPreferences, is_month_token
from flight_deals.domain.dates import is_iso_date
from flight_deals.domain.enums import (
    BotCommand,
    FareKind,
    Source,
    Switch,
    TripKind,
    parse_bot_command,
    parse_fare_kind,
    parse_source,
    parse_switch,
    parse_trip,
)
from flight_deals.errors import ConfigError

_ADD = "add"
_CLEAR = "clear"
_REMOVE = "remove"
_SOURCE_WORD_COUNT = 2


@dataclass(frozen=True, slots=True)
class CommandReply:
    """The watch list after one message, and the text to send back."""

    preferences: WatchPreferences
    text: str


def apply_command(preferences: WatchPreferences, text: str) -> CommandReply:
    """Apply one chat message. Unknown text returns the command list."""
    words = text.strip().split()
    if not words:
        return _show(preferences)
    command = parse_bot_command(_command_name(words[0]))
    if command is None:
        return CommandReply(preferences=preferences, text=_help())
    return _dispatch(preferences, command, tuple(words[1:]))


def _dispatch(
    preferences: WatchPreferences,
    command: BotCommand,
    words: tuple[str, ...],
) -> CommandReply:
    match command:
        case BotCommand.DATES | BotCommand.MONTHS | BotCommand.TRIP:
            return _when(preferences, command, words)
        case BotCommand.FARE:
            return _fare(preferences, words)
        case BotCommand.HELP | BotCommand.SETTINGS | BotCommand.START:
            return _info(preferences, command)
        case (
            BotCommand.ANYWHERE
            | BotCommand.DESTINATIONS
            | BotCommand.ORIGINS
            | BotCommand.SOURCE
            | BotCommand.SOURCES
        ):
            return _where(preferences, command, words)
        case _ as unreachable:
            assert_never(unreachable)


def _where(
    preferences: WatchPreferences,
    command: BotCommand,
    words: tuple[str, ...],
) -> CommandReply:
    match command:
        case BotCommand.ANYWHERE:
            return _anywhere(preferences, words)
        case BotCommand.DESTINATIONS:
            return _destinations(preferences, words)
        case BotCommand.ORIGINS:
            return _origins(preferences, words)
        case BotCommand.SOURCE:
            return _source(preferences, words)
        case BotCommand.SOURCES:
            return CommandReply(preferences=preferences, text=_source_lines(preferences))
        case (
            BotCommand.DATES
            | BotCommand.FARE
            | BotCommand.HELP
            | BotCommand.MONTHS
            | BotCommand.SETTINGS
            | BotCommand.START
            | BotCommand.TRIP
        ):
            return _info(preferences, BotCommand.HELP)
        case _ as unreachable:
            assert_never(unreachable)


def _when(
    preferences: WatchPreferences,
    command: BotCommand,
    words: tuple[str, ...],
) -> CommandReply:
    match command:
        case BotCommand.DATES:
            return _dates(preferences, words)
        case BotCommand.MONTHS:
            return _months(preferences, words)
        case BotCommand.TRIP:
            return _trip(preferences, words)
        case (
            BotCommand.ANYWHERE
            | BotCommand.DESTINATIONS
            | BotCommand.FARE
            | BotCommand.HELP
            | BotCommand.ORIGINS
            | BotCommand.SETTINGS
            | BotCommand.SOURCE
            | BotCommand.SOURCES
            | BotCommand.START
        ):
            return _info(preferences, BotCommand.HELP)
        case _ as unreachable:
            assert_never(unreachable)


def _info(preferences: WatchPreferences, command: BotCommand) -> CommandReply:
    match command:
        case BotCommand.HELP:
            return CommandReply(preferences=preferences, text=_help())
        case BotCommand.SETTINGS | BotCommand.START:
            return _show(preferences)
        case (
            BotCommand.ANYWHERE
            | BotCommand.DATES
            | BotCommand.DESTINATIONS
            | BotCommand.FARE
            | BotCommand.MONTHS
            | BotCommand.ORIGINS
            | BotCommand.SOURCE
            | BotCommand.SOURCES
            | BotCommand.TRIP
        ):
            return CommandReply(preferences=preferences, text=_help())
        case _ as unreachable:
            assert_never(unreachable)


def _command_name(token: str) -> str:
    name = token.removeprefix("/")
    return name.split("@", 1)[0].lower()


def _show(preferences: WatchPreferences) -> CommandReply:
    dates = ", ".join(preferences.dates) if preferences.dates else "the next year"
    months = ", ".join(preferences.months) if preferences.months else "every month"
    trip = _trip_label(preferences.trip)
    lines = (
        "Routes",
        f"Origins: {_codes(preferences.origins)}",
        f"Destinations: {_codes(preferences.destinations)}",
        f"Anywhere: {_switch_label(enabled=preferences.anywhere)}",
        f"Trip: {trip}",
        f"Fares: {_fare_lines(preferences)}",
        f"Months: {months}",
        f"Dates: {dates}",
        "Sources:",
        _source_lines(preferences),
        "",
        "Send /help for the commands.",
    )
    return CommandReply(preferences=preferences, text="\n".join(lines))


_HELP = """Commands
/settings
/origins add GRU
/origins remove GRU
/destinations add LIS
/destinations remove LIS
/anywhere on
/anywhere off
/trip one-way
/trip round-trip
/fare miles off
/months 2027-06 2027-07
/months clear
/dates 2027-06-15
/dates clear
/sources
/source azul off"""


def _help() -> str:
    return _HELP


def _origins(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    edited = _edit_codes(preferences.origins, words, "Origins")
    if edited.codes is None:
        return CommandReply(preferences=preferences, text=edited.text)
    updated = replace(preferences, origins=edited.codes)
    return CommandReply(preferences=updated, text=edited.text)


def _destinations(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    edited = _edit_codes(preferences.destinations, words, "Destinations")
    if edited.codes is None:
        return CommandReply(preferences=preferences, text=edited.text)
    updated = replace(preferences, destinations=edited.codes)
    return CommandReply(preferences=updated, text=edited.text)


def _anywhere(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if not words:
        label = _switch_label(enabled=preferences.anywhere)
        return CommandReply(preferences=preferences, text=f"Anywhere: {label}")
    switch = parse_switch(words[0].lower())
    if switch is None or len(words) != 1:
        return CommandReply(preferences=preferences, text="Send /anywhere on or /anywhere off.")
    enabled = _is_on(switch)
    updated = replace(preferences, anywhere=enabled)
    return CommandReply(preferences=updated, text=f"Anywhere: {_switch_label(enabled=enabled)}")


def _trip(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if not words:
        return CommandReply(preferences=preferences, text=f"Trip: {_trip_label(preferences.trip)}")
    kind = parse_trip(words[0].lower())
    if kind is None or len(words) != 1:
        return CommandReply(preferences=preferences, text="Send /trip one-way or /trip round-trip.")
    updated = replace(preferences, trip=kind)
    note = ""
    if kind == TripKind.ROUND_TRIP:
        note = " The return date is 7 days after departure."
    return CommandReply(preferences=updated, text=f"Trip: {_trip_label(kind)}.{note}")


def _fare(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if not words:
        return CommandReply(preferences=preferences, text=f"Fares: {_fare_lines(preferences)}")
    if len(words) != _SOURCE_WORD_COUNT:
        return CommandReply(preferences=preferences, text="Send /fare miles off.")
    kind = parse_fare_kind(words[0].lower())
    switch = parse_switch(words[1].lower())
    if kind is None:
        return CommandReply(preferences=preferences, text="Send cash or miles.")
    if switch is None:
        return CommandReply(preferences=preferences, text="Send on or off after cash or miles.")
    enabled = _with_fare(preferences.fare_kinds, kind, switch)
    updated = replace(preferences, fare_kinds=enabled)
    return CommandReply(preferences=updated, text=f"Fares: {_fare_lines(updated)}")


def _months(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if not words:
        listed = ", ".join(preferences.months) if preferences.months else "every month"
        return CommandReply(preferences=preferences, text=f"Months: {listed}")
    if words == (_CLEAR,):
        updated = replace(preferences, months=())
        return CommandReply(preferences=updated, text="Months: every month")
    invalid = tuple(token for token in words if not is_month_token(token))
    if invalid:
        return CommandReply(
            preferences=preferences,
            text=f"{invalid[0]} is not a month. Use 2027-06.",
        )
    months = tuple(sorted(set(words)))
    updated = replace(preferences, months=months)
    return CommandReply(preferences=updated, text=f"Months: {', '.join(months)}")


def _dates(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if not words:
        listed = ", ".join(preferences.dates) if preferences.dates else "the next year"
        return CommandReply(preferences=preferences, text=f"Dates: {listed}")
    if words == (_CLEAR,):
        updated = replace(preferences, dates=())
        return CommandReply(preferences=updated, text="Dates: the next year")
    invalid = tuple(token for token in words if not is_iso_date(token))
    if invalid:
        return CommandReply(
            preferences=preferences,
            text=f"{invalid[0]} is not a date. Use 2027-06-15.",
        )
    dates = tuple(sorted(set(words)))
    updated = replace(preferences, dates=dates)
    return CommandReply(preferences=updated, text=f"Dates: {', '.join(dates)}")


def _source(preferences: WatchPreferences, words: tuple[str, ...]) -> CommandReply:
    if len(words) != _SOURCE_WORD_COUNT:
        return CommandReply(preferences=preferences, text="Send /source azul off.")
    source = parse_source(words[0].lower())
    switch = parse_switch(words[1].lower())
    if source is None:
        return CommandReply(preferences=preferences, text=f"Unknown source: {words[0]}")
    if switch is None:
        return CommandReply(preferences=preferences, text="Send on or off after the source name.")
    enabled = _with_source(preferences.enabled_sources, source, switch)
    updated = replace(preferences, enabled_sources=enabled)
    return CommandReply(
        preferences=updated,
        text=f"{source.value} {_switch_label(enabled=_is_on(switch))}",
    )


@dataclass(frozen=True, slots=True)
class _CodeEdit:
    codes: tuple[str, ...] | None
    text: str


def _edit_codes(current: tuple[str, ...], words: tuple[str, ...], label: str) -> _CodeEdit:
    if not words:
        return _CodeEdit(codes=None, text=f"{label}: {_codes(current)}")
    action = words[0].lower()
    raw = words[1:]
    if action == _CLEAR and not raw:
        return _CodeEdit(codes=(), text=f"{label}: none")
    if action not in {_ADD, _REMOVE} or not raw:
        return _CodeEdit(codes=None, text=f"Send /{label.lower()} add CODE or remove CODE.")
    try:
        codes = tuple(resolve_airport(token.upper()).code for token in raw)
    except ConfigError as error:
        return _CodeEdit(codes=None, text=str(error))
    if action == _ADD:
        merged = tuple(sorted(set(current).union(codes)))
        return _CodeEdit(codes=merged, text=f"{label}: {_codes(merged)}")
    removed = tuple(code for code in current if code not in codes)
    return _CodeEdit(codes=removed, text=f"{label}: {_codes(removed)}")


def _with_source(enabled: tuple[str, ...], source: Source, switch: Switch) -> tuple[str, ...]:
    match switch:
        case Switch.ON:
            return tuple(sorted({*enabled, source.value}))
        case Switch.OFF:
            return tuple(item for item in enabled if item != source.value)
        case _ as unreachable:
            assert_never(unreachable)


def _with_fare(enabled: tuple[str, ...], kind: FareKind, switch: Switch) -> tuple[str, ...]:
    match switch:
        case Switch.ON:
            return tuple(sorted({*enabled, kind.value}))
        case Switch.OFF:
            return tuple(item for item in enabled if item != kind.value)
        case _ as unreachable:
            assert_never(unreachable)


def _fare_lines(preferences: WatchPreferences) -> str:
    parts = [
        f"{kind.value} {_switch_label(enabled=kind.value in preferences.fare_kinds)}"
        for kind in FareKind
    ]
    return ", ".join(parts)


def _source_lines(preferences: WatchPreferences) -> str:
    lines = [
        f"{source.value} {_switch_label(enabled=source.value in preferences.enabled_sources)}"
        for source in Source
    ]
    return "\n".join(lines)


def _codes(codes: tuple[str, ...]) -> str:
    if not codes:
        return "none"
    return ", ".join(codes)


def _switch_label(*, enabled: bool) -> str:
    if enabled:
        return Switch.ON.value
    return Switch.OFF.value


def _is_on(switch: Switch) -> bool:
    match switch:
        case Switch.ON:
            return True
        case Switch.OFF:
            return False
        case _ as unreachable:
            assert_never(unreachable)


def _trip_label(kind: TripKind) -> str:
    match kind:
        case TripKind.ONE_WAY:
            return "one way"
        case TripKind.ROUND_TRIP:
            return "round trip"
        case _ as unreachable:
            assert_never(unreachable)
