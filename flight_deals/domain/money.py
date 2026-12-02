"""Read and format amounts. Nothing here invents a price."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import assert_never

from babel.numbers import format_currency

from flight_deals.configuration.countries import Country, country_profile

_CENTS_PER_UNIT = 100
_THOUSANDS_OR_PLAIN = r"(\d{1,3}(?:\.\d{3})+|\d+)"
_DISPLAYED_REAL = re.compile(rf"R\$\s*{_THOUSANDS_OR_PLAIN}(?:,(\d{{2}}))?", re.UNICODE)
_DISPLAYED_MILES = re.compile(
    rf"(?<!\d){_THOUSANDS_OR_PLAIN}\s+(?:milhas|miles|pontos|points)\b",
    re.IGNORECASE,
)
_WHOLE_REAL = re.compile(rf"^{_THOUSANDS_OR_PLAIN}(?:,(\d{{2}}))?$", re.UNICODE)
_FRACTION_DIGITS = 2


@dataclass(frozen=True, slots=True)
class ParsedAmount:
    """Cents and the exact text they were read from."""

    cents: int
    displayed: str


def parse_displayed_amount(text: str, country: Country) -> ParsedAmount | None:
    """Read an amount only when the page shows that country's currency sign."""
    match country:
        case Country.BRAZIL:
            return _parse_displayed_real(text)
        case (
            Country.ARGENTINA
            | Country.AUSTRIA
            | Country.CHILE
            | Country.COLOMBIA
            | Country.FRANCE
            | Country.ITALY
            | Country.NETHERLANDS
            | Country.PARAGUAY
            | Country.PERU
            | Country.POLAND
            | Country.PORTUGAL
            | Country.SPAIN
            | Country.UNITED_KINGDOM
            | Country.UNITED_STATES
            | Country.URUGUAY
        ):
            return None
        case _ as unreachable:
            assert_never(unreachable)


def parse_whole_amount(text: str, country: Country) -> ParsedAmount | None:
    """Read a price that is the entire string, such as a calendar cell."""
    match country:
        case Country.BRAZIL:
            return _parse_whole_real(text)
        case (
            Country.ARGENTINA
            | Country.AUSTRIA
            | Country.CHILE
            | Country.COLOMBIA
            | Country.FRANCE
            | Country.ITALY
            | Country.NETHERLANDS
            | Country.PARAGUAY
            | Country.PERU
            | Country.POLAND
            | Country.PORTUGAL
            | Country.SPAIN
            | Country.UNITED_KINGDOM
            | Country.UNITED_STATES
            | Country.URUGUAY
        ):
            return None
        case _ as unreachable:
            assert_never(unreachable)


def parse_displayed_miles(text: str) -> ParsedAmount | None:
    """Read a mile or point total only when the page names that unit."""
    match = _DISPLAYED_MILES.search(text.replace("\u00a0", " "))
    if match is None:
        return None
    digits = match.group(1).replace(".", "").replace(" ", "")
    if not digits.isdigit():
        return None
    amount = int(digits)
    if amount <= 0:
        return None
    displayed = " ".join(match.group(0).split())
    return ParsedAmount(cents=amount, displayed=displayed)


def format_money(cents: int, country: Country) -> str:
    """Format ``cents`` with the currency and locale of ``country``."""
    profile = country_profile(country)
    return format_currency(
        cents / _CENTS_PER_UNIT,
        profile.currency.value,
        locale=profile.babel_locale,
    )


def is_absurd_price(cents: int, minimum_cents: int, maximum_cents: int) -> bool:
    """Return whether ``cents`` falls outside the accepted range."""
    return cents < minimum_cents or cents > maximum_cents


def _parse_displayed_real(text: str) -> ParsedAmount | None:
    match = _DISPLAYED_REAL.search(text.replace("\u00a0", " "))
    if match is None:
        return None
    cents = _to_cents(match.group(1), match.group(2))
    if cents is None or cents <= 0:
        return None
    displayed = " ".join(match.group(0).split())
    return ParsedAmount(cents=cents, displayed=displayed)


def _parse_whole_real(text: str) -> ParsedAmount | None:
    trimmed = text.replace("\u00a0", " ").strip()
    match = _WHOLE_REAL.fullmatch(trimmed)
    if match is None:
        return None
    cents = _to_cents(match.group(1), match.group(2))
    if cents is None or cents <= 0:
        return None
    return ParsedAmount(cents=cents, displayed=trimmed)


def _to_cents(units: str, fraction: str | None) -> int | None:
    digits = units.replace(".", "")
    if not digits.isdigit():
        return None
    if fraction is not None and (len(fraction) != _FRACTION_DIGITS or not fraction.isdigit()):
        return None
    whole = int(digits)
    frac = 0 if fraction is None else int(fraction)
    return whole * _CENTS_PER_UNIT + frac
