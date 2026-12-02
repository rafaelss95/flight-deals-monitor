"""Known airports, plus a resolver for any other IATA code."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from flight_deals.configuration.countries import Country
from flight_deals.errors import ConfigError


class AirportCode(StrEnum):
    """Airports with a city, country, and metro in this catalog."""

    AJU = "AJU"
    AMS = "AMS"
    ASU = "ASU"
    BEL = "BEL"
    BOG = "BOG"
    BSB = "BSB"
    BVB = "BVB"
    CDG = "CDG"
    CGB = "CGB"
    CGH = "CGH"
    CGR = "CGR"
    CNF = "CNF"
    CWB = "CWB"
    EZE = "EZE"
    FCO = "FCO"
    FLN = "FLN"
    FOR = "FOR"
    GIG = "GIG"
    GRU = "GRU"
    GYN = "GYN"
    JFK = "JFK"
    JPA = "JPA"
    LHR = "LHR"
    LIM = "LIM"
    LIS = "LIS"
    MAD = "MAD"
    MAO = "MAO"
    MCO = "MCO"
    MCP = "MCP"
    MIA = "MIA"
    MVD = "MVD"
    NAT = "NAT"
    PMW = "PMW"
    POA = "POA"
    PVH = "PVH"
    RBR = "RBR"
    REC = "REC"
    SCL = "SCL"
    SDU = "SDU"
    SLZ = "SLZ"
    SSA = "SSA"
    THE = "THE"
    VCP = "VCP"
    VIE = "VIE"
    VIX = "VIX"
    WAW = "WAW"


@dataclass(frozen=True, slots=True)
class Airport:
    """One airport, including the metro used to skip same-city pairs."""

    city: str
    code: str
    country: Country | None
    metro: str


def _airport(city: str, code: AirportCode, country: Country, metro: str) -> Airport:
    return Airport(city=city, code=str(code), country=country, metro=metro)


AIRPORTS: dict[AirportCode, Airport] = {
    AirportCode.AJU: _airport("Aracaju", AirportCode.AJU, Country.BRAZIL, "AJU"),
    AirportCode.AMS: _airport("Amsterdam", AirportCode.AMS, Country.NETHERLANDS, "AMS"),
    AirportCode.ASU: _airport("Asuncion", AirportCode.ASU, Country.PARAGUAY, "ASU"),
    AirportCode.BEL: _airport("Belem", AirportCode.BEL, Country.BRAZIL, "BEL"),
    AirportCode.BOG: _airport("Bogota", AirportCode.BOG, Country.COLOMBIA, "BOG"),
    AirportCode.BSB: _airport("Brasilia", AirportCode.BSB, Country.BRAZIL, "BSB"),
    AirportCode.BVB: _airport("Boa Vista", AirportCode.BVB, Country.BRAZIL, "BVB"),
    AirportCode.CDG: _airport("Paris", AirportCode.CDG, Country.FRANCE, "PAR"),
    AirportCode.CGB: _airport("Cuiaba", AirportCode.CGB, Country.BRAZIL, "CGB"),
    AirportCode.CGH: _airport("Sao Paulo", AirportCode.CGH, Country.BRAZIL, "SAO"),
    AirportCode.CGR: _airport("Campo Grande", AirportCode.CGR, Country.BRAZIL, "CGR"),
    AirportCode.CNF: _airport("Belo Horizonte", AirportCode.CNF, Country.BRAZIL, "CNF"),
    AirportCode.CWB: _airport("Curitiba", AirportCode.CWB, Country.BRAZIL, "CWB"),
    AirportCode.EZE: _airport("Buenos Aires", AirportCode.EZE, Country.ARGENTINA, "BUE"),
    AirportCode.FCO: _airport("Rome", AirportCode.FCO, Country.ITALY, "ROM"),
    AirportCode.FLN: _airport("Florianopolis", AirportCode.FLN, Country.BRAZIL, "FLN"),
    AirportCode.FOR: _airport("Fortaleza", AirportCode.FOR, Country.BRAZIL, "FOR"),
    AirportCode.GIG: _airport("Rio de Janeiro", AirportCode.GIG, Country.BRAZIL, "RIO"),
    AirportCode.GRU: _airport("Sao Paulo", AirportCode.GRU, Country.BRAZIL, "SAO"),
    AirportCode.GYN: _airport("Goiania", AirportCode.GYN, Country.BRAZIL, "GYN"),
    AirportCode.JFK: _airport("New York", AirportCode.JFK, Country.UNITED_STATES, "NYC"),
    AirportCode.JPA: _airport("Joao Pessoa", AirportCode.JPA, Country.BRAZIL, "JPA"),
    AirportCode.LHR: _airport("London", AirportCode.LHR, Country.UNITED_KINGDOM, "LON"),
    AirportCode.LIM: _airport("Lima", AirportCode.LIM, Country.PERU, "LIM"),
    AirportCode.LIS: _airport("Lisbon", AirportCode.LIS, Country.PORTUGAL, "LIS"),
    AirportCode.MAD: _airport("Madrid", AirportCode.MAD, Country.SPAIN, "MAD"),
    AirportCode.MAO: _airport("Manaus", AirportCode.MAO, Country.BRAZIL, "MAO"),
    AirportCode.MCO: _airport("Orlando", AirportCode.MCO, Country.UNITED_STATES, "MCO"),
    AirportCode.MCP: _airport("Macapa", AirportCode.MCP, Country.BRAZIL, "MCP"),
    AirportCode.MIA: _airport("Miami", AirportCode.MIA, Country.UNITED_STATES, "MIA"),
    AirportCode.MVD: _airport("Montevideo", AirportCode.MVD, Country.URUGUAY, "MVD"),
    AirportCode.NAT: _airport("Natal", AirportCode.NAT, Country.BRAZIL, "NAT"),
    AirportCode.PMW: _airport("Palmas", AirportCode.PMW, Country.BRAZIL, "PMW"),
    AirportCode.POA: _airport("Porto Alegre", AirportCode.POA, Country.BRAZIL, "POA"),
    AirportCode.PVH: _airport("Porto Velho", AirportCode.PVH, Country.BRAZIL, "PVH"),
    AirportCode.RBR: _airport("Rio Branco", AirportCode.RBR, Country.BRAZIL, "RBR"),
    AirportCode.REC: _airport("Recife", AirportCode.REC, Country.BRAZIL, "REC"),
    AirportCode.SCL: _airport("Santiago", AirportCode.SCL, Country.CHILE, "SCL"),
    AirportCode.SDU: _airport("Rio de Janeiro", AirportCode.SDU, Country.BRAZIL, "RIO"),
    AirportCode.SLZ: _airport("Sao Luis", AirportCode.SLZ, Country.BRAZIL, "SLZ"),
    AirportCode.SSA: _airport("Salvador", AirportCode.SSA, Country.BRAZIL, "SSA"),
    AirportCode.THE: _airport("Teresina", AirportCode.THE, Country.BRAZIL, "THE"),
    AirportCode.VCP: _airport("Campinas", AirportCode.VCP, Country.BRAZIL, "SAO"),
    AirportCode.VIE: _airport("Vienna", AirportCode.VIE, Country.AUSTRIA, "VIE"),
    AirportCode.VIX: _airport("Vitoria", AirportCode.VIX, Country.BRAZIL, "VIX"),
    AirportCode.WAW: _airport("Warsaw", AirportCode.WAW, Country.POLAND, "WAW"),
}

DESTINATIONS_OF_INTEREST: tuple[AirportCode, ...] = tuple(AirportCode)

_IATA_LENGTH = 3

EXAMPLE_ORIGINS: tuple[str, ...] = ("AJU", "BSB", "CGH", "GIG", "GRU", "SDU", "VCP")


def airport(code: AirportCode) -> Airport:
    """Return the catalog record for ``code``."""
    return AIRPORTS[code]


def parse_airport_code(value: str) -> AirportCode:
    """Return a catalog code, or raise when ``value`` is not in the catalog."""
    try:
        return AirportCode(value)
    except ValueError as error:
        message = f"{value} is not in the airport catalog"
        raise ConfigError(message) from error


def resolve_airport(code: str) -> Airport:
    """Return a catalog airport, or a plain record for any other IATA code."""
    if len(code) != _IATA_LENGTH or not code.isalpha() or not code.isupper():
        message = f"{code} is not an IATA airport code"
        raise ConfigError(message)
    try:
        return airport(AirportCode(code))
    except ValueError:
        return Airport(city=code, code=code, country=None, metro=code)
