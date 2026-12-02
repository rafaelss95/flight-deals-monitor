"""Search URLs for the airline sites and Skyscanner."""

from __future__ import annotations

from typing import assert_never
from urllib.parse import urlencode

from flight_deals.domain.enums import Cabin
from flight_deals.domain.types import SearchRequest

_ANYWHERE = "anywhere"
_CHILD_COUNT = "0"
_INFANT_COUNT = "0"


def skyscanner_url(request: SearchRequest) -> str:
    """Return a Skyscanner one-way URL, or the anywhere page."""
    origin = request.origin.lower()
    query = urlencode(
        {
            "adultsv2": str(request.adults),
            "cabinclass": _cabin_word(request.cabin),
            "currency": request.currency.value,
            "locale": request.locale,
            "rtn": "0",
        },
    )
    if request.destination is None:
        return (
            "https://www.skyscanner.com.br/transporte/passagens-aereas/"
            f"{origin}/{_ANYWHERE}/?{query}"
        )
    year, month, day = request.focus_date.split("-")
    stamp = f"{year[2:]}{month}{day}"
    destination = request.destination.lower()
    return (
        "https://www.skyscanner.com.br/transporte/passagens-aereas/"
        f"{origin}/{destination}/{stamp}/?{query}"
    )


def latam_url(request: SearchRequest) -> str:
    """Return a LATAM one-way URL."""
    query = urlencode(
        {
            "adt": str(request.adults),
            "cabin": _cabin_word(request.cabin).title(),
            "chd": _CHILD_COUNT,
            "destination": request.destination or "",
            "inf": _INFANT_COUNT,
            "origin": request.origin,
            "outbound": f"{request.focus_date}T00:00:00.000Z",
            "redemption": "false",
            "sort": "PRICE",
            "trip": "OW",
        },
    )
    return f"https://www.latamairlines.com/br/pt/oferta-voos?{query}"


def gol_url(request: SearchRequest) -> str:
    """Return a GOL one-way URL."""
    query = urlencode(
        {
            "departureDate": request.focus_date,
            "from": request.origin,
            "numAdults": str(request.adults),
            "numChildren": _CHILD_COUNT,
            "numInfants": _INFANT_COUNT,
            "to": request.destination or "",
        },
    )
    return f"https://www.voegol.com.br/itineraries?{query}"


def tap_url(request: SearchRequest) -> str:
    """Return a TAP one-way URL."""
    query = urlencode(
        {
            "adt": str(request.adults),
            "chd": _CHILD_COUNT,
            "departureDate": request.focus_date,
            "destination": request.destination or "",
            "inf": _INFANT_COUNT,
            "language": "pt",
            "market": "BR",
            "origin": request.origin,
            "tripType": "OW",
        },
    )
    return f"https://booking.flytap.com/booking/flights?{query}"


def iberia_url(request: SearchRequest) -> str:
    """Return an Iberia one-way URL."""
    query = urlencode(
        {
            "adt": str(request.adults),
            "begindate": request.focus_date,
            "chd": _CHILD_COUNT,
            "from": request.origin,
            "inf": _INFANT_COUNT,
            "market": "BR",
            "to": request.destination or "",
            "triptype": "OW",
        },
    )
    return f"https://www.iberia.com/web/book-a-flight/?{query}"


def lufthansa_url(request: SearchRequest) -> str:
    """Return a Lufthansa one-way URL."""
    query = urlencode(
        {
            "Adult": str(request.adults),
            "DepartureDate": request.focus_date,
            "Destination": request.destination or "",
            "Origin": request.origin,
        },
    )
    return f"https://www.lufthansa.com/br/en/flight-search?{query}"


def air_france_klm_url(request: SearchRequest) -> str:
    """Return an Air France KLM group one-way URL."""
    date = request.focus_date.replace("-", "")
    destination = request.destination or ""
    query = urlencode(
        {
            "cabinClass": _cabin_word(request.cabin).upper(),
            "connections": f"{request.origin}:A:{date}>{destination}:A",
            "pax": f"{request.adults}:0:0:0:0:0:0:0",
        },
    )
    return f"https://wwws.airfrance.com.br/search/offers?{query}"


def azul_url(request: SearchRequest) -> str:
    """Return an Azul one-way URL."""
    year, month, day = request.focus_date.split("-")
    query = urlencode(
        {
            "c[0].as": request.destination or "",
            "c[0].ds": request.origin,
            "c[0].std": f"{month}/{day}/{year}",
            "cc": request.currency.value,
            "f.dl": "3",
            "f.dr": "3",
            "p[0].c": str(request.adults),
            "p[0].cp": "false",
            "p[0].t": "ADT",
        },
    )
    return f"https://www.voeazul.com.br/br/pt/home/selecao-voo?{query}"


def _cabin_word(cabin: Cabin) -> str:
    match cabin:
        case Cabin.ECONOMY:
            return "economy"
        case _ as unreachable:
            assert_never(unreachable)
