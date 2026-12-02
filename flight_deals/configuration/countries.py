"""Country, locale, and currency used to format money and dates."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never

from flight_deals.domain.enums import Currency


class Country(StrEnum):
    """Countries the monitor can format money and dates for."""

    ARGENTINA = "AR"
    AUSTRIA = "AT"
    BRAZIL = "BR"
    CHILE = "CL"
    COLOMBIA = "CO"
    FRANCE = "FR"
    ITALY = "IT"
    NETHERLANDS = "NL"
    PARAGUAY = "PY"
    PERU = "PE"
    POLAND = "PL"
    PORTUGAL = "PT"
    SPAIN = "ES"
    UNITED_KINGDOM = "GB"
    UNITED_STATES = "US"
    URUGUAY = "UY"


@dataclass(frozen=True, slots=True)
class CountryProfile:
    """Locale and currency for one country."""

    babel_locale: str
    country: Country
    currency: Currency
    language_tag: str


_PROFILES: dict[Country, CountryProfile] = {
    Country.ARGENTINA: CountryProfile("es_AR", Country.ARGENTINA, Currency.ARS, "es-AR"),
    Country.AUSTRIA: CountryProfile("de_AT", Country.AUSTRIA, Currency.EUR, "de-AT"),
    Country.BRAZIL: CountryProfile("pt_BR", Country.BRAZIL, Currency.BRL, "pt-BR"),
    Country.CHILE: CountryProfile("es_CL", Country.CHILE, Currency.CLP, "es-CL"),
    Country.COLOMBIA: CountryProfile("es_CO", Country.COLOMBIA, Currency.COP, "es-CO"),
    Country.FRANCE: CountryProfile("fr_FR", Country.FRANCE, Currency.EUR, "fr-FR"),
    Country.ITALY: CountryProfile("it_IT", Country.ITALY, Currency.EUR, "it-IT"),
    Country.NETHERLANDS: CountryProfile("nl_NL", Country.NETHERLANDS, Currency.EUR, "nl-NL"),
    Country.PARAGUAY: CountryProfile("es_PY", Country.PARAGUAY, Currency.PYG, "es-PY"),
    Country.PERU: CountryProfile("es_PE", Country.PERU, Currency.PEN, "es-PE"),
    Country.POLAND: CountryProfile("pl_PL", Country.POLAND, Currency.PLN, "pl-PL"),
    Country.PORTUGAL: CountryProfile("pt_PT", Country.PORTUGAL, Currency.EUR, "pt-PT"),
    Country.SPAIN: CountryProfile("es_ES", Country.SPAIN, Currency.EUR, "es-ES"),
    Country.UNITED_KINGDOM: CountryProfile("en_GB", Country.UNITED_KINGDOM, Currency.GBP, "en-GB"),
    Country.UNITED_STATES: CountryProfile("en_US", Country.UNITED_STATES, Currency.USD, "en-US"),
    Country.URUGUAY: CountryProfile("es_UY", Country.URUGUAY, Currency.UYU, "es-UY"),
}


def country_profile(country: Country) -> CountryProfile:
    """Return the locale and currency for ``country``."""
    match country:
        case (
            Country.ARGENTINA
            | Country.AUSTRIA
            | Country.BRAZIL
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
            return _PROFILES[country]
        case _ as unreachable:
            assert_never(unreachable)


def parse_country(value: str) -> Country | None:
    """Return the country whose code is ``value``, or ``None``."""
    for country in Country:
        if value == country:
            return country
    return None
