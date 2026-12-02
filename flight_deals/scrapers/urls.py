"""Search URLs for the airline sites and Skyscanner."""

from __future__ import annotations

from typing import assert_never
from urllib.parse import urlencode

from flight_deals.domain.enums import Cabin, FareKind, TripKind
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
            "rtn": "1" if _is_round_trip(request) else "0",
        },
    )
    if request.destination is None:
        return (
            "https://www.skyscanner.com.br/transporte/passagens-aereas/"
            f"{origin}/{_ANYWHERE}/?{query}"
        )
    destination = request.destination.lower()
    stamp = _compact_date(request.focus_date)
    path = f"{origin}/{destination}/{stamp}"
    if _is_round_trip(request) and request.return_date is not None:
        path = f"{path}/{_compact_date(request.return_date)}"
    return f"https://www.skyscanner.com.br/transporte/passagens-aereas/{path}/?{query}"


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
            "redemption": "true" if request.fare_kind == FareKind.MILES else "false",
            "sort": "PRICE",
            "trip": "RT" if _is_round_trip(request) else "OW",
        },
    )
    if _is_round_trip(request) and request.return_date is not None:
        query = urlencode(
            {
                "adt": str(request.adults),
                "cabin": _cabin_word(request.cabin).title(),
                "chd": _CHILD_COUNT,
                "destination": request.destination or "",
                "inbound": f"{request.return_date}T00:00:00.000Z",
                "inf": _INFANT_COUNT,
                "origin": request.origin,
                "outbound": f"{request.focus_date}T00:00:00.000Z",
                "redemption": "true" if request.fare_kind == FareKind.MILES else "false",
                "sort": "PRICE",
                "trip": "RT",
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
    if _is_round_trip(request) and request.return_date is not None:
        query = urlencode(
            {
                "departureDate": request.focus_date,
                "from": request.origin,
                "numAdults": str(request.adults),
                "numChildren": _CHILD_COUNT,
                "numInfants": _INFANT_COUNT,
                "returnDate": request.return_date,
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
            "tripType": "RT" if _is_round_trip(request) else "OW",
        },
    )
    if _is_round_trip(request) and request.return_date is not None:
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
                "returnDate": request.return_date,
                "tripType": "RT",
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
            "triptype": "RT" if _is_round_trip(request) else "OW",
        },
    )
    if _is_round_trip(request) and request.return_date is not None:
        query = urlencode(
            {
                "adt": str(request.adults),
                "begindate": request.focus_date,
                "chd": _CHILD_COUNT,
                "enddate": request.return_date,
                "from": request.origin,
                "inf": _INFANT_COUNT,
                "market": "BR",
                "to": request.destination or "",
                "triptype": "RT",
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
    if _is_round_trip(request) and request.return_date is not None:
        query = urlencode(
            {
                "Adult": str(request.adults),
                "DepartureDate": request.focus_date,
                "Destination": request.destination or "",
                "Origin": request.origin,
                "ReturnDate": request.return_date,
            },
        )
    return f"https://www.lufthansa.com/br/en/flight-search?{query}"


def air_france_klm_url(request: SearchRequest) -> str:
    """Return an Air France KLM group one-way URL."""
    date = request.focus_date.replace("-", "")
    destination = request.destination or ""
    connections = f"{request.origin}:A:{date}>{destination}:A"
    if _is_round_trip(request) and request.return_date is not None:
        back = request.return_date.replace("-", "")
        connections = f"{connections}-{destination}:A:{back}>{request.origin}:A"
    query = urlencode(
        {
            "cabinClass": _cabin_word(request.cabin).upper(),
            "connections": connections,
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
    if _is_round_trip(request) and request.return_date is not None:
        back_year, back_month, back_day = request.return_date.split("-")
        query = urlencode(
            {
                "c[0].as": request.destination or "",
                "c[0].ds": request.origin,
                "c[0].std": f"{month}/{day}/{year}",
                "c[1].as": request.origin,
                "c[1].ds": request.destination or "",
                "c[1].std": f"{back_month}/{back_day}/{back_year}",
                "cc": request.currency.value,
                "f.dl": "3",
                "f.dr": "3",
                "p[0].c": str(request.adults),
                "p[0].cp": "false",
                "p[0].t": "ADT",
            },
        )
    return f"https://www.voeazul.com.br/br/pt/home/selecao-voo?{query}"


def _is_round_trip(request: SearchRequest) -> bool:
    return request.trip == TripKind.ROUND_TRIP and request.return_date is not None


def _compact_date(iso_date: str) -> str:
    year, month, day = iso_date.split("-")
    return f"{year[2:]}{month}{day}"


def _cabin_word(cabin: Cabin) -> str:
    match cabin:
        case Cabin.ECONOMY:
            return "economy"
        case _ as unreachable:
            assert_never(unreachable)
