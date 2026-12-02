"""Google Flights ``tfs`` parameter.

Field numbers follow the public protobuf layout documented by fast-flights (MIT).
The encoder itself is local. See NOTICE.
"""

from __future__ import annotations

import base64
from urllib.parse import urlencode

from flight_deals.configuration.countries import Country, country_profile

_FIELD_AIRPORT = 2
_FIELD_DATE = 2
_FIELD_DESTINATION = 14
_FIELD_FLIGHT = 3
_FIELD_ORIGIN = 13
_FIELD_PASSENGERS = 8
_FIELD_SEAT = 9
_FIELD_TRIP = 19
_PASSENGER_ADULT = 1
_SEAT_ECONOMY = 1
_TRIP_ONE_WAY = 2
_VARINT_CONTINUATION = 0x80
_VARINT_MASK = 0x7F
_WIRE_LENGTH = 2
_WIRE_VARINT = 0


def google_flights_url(
    origin: str,
    destination: str,
    focus_date: str,
    adults: int,
    country: Country,
) -> str:
    """Return a one-way Google Flights search URL for ``country``."""
    token = encode_tfs(adults=adults, destination=destination, focus_date=focus_date, origin=origin)
    profile = country_profile(country)
    query = urlencode(
        {
            "curr": profile.currency.value,
            "gl": profile.country.value.lower(),
            "hl": profile.language_tag,
            "tfs": token,
        },
    )
    return f"https://www.google.com/travel/flights/search?{query}"


def encode_tfs(*, adults: int, destination: str, focus_date: str, origin: str) -> str:
    """Encode one adult economy one-way search."""
    payload = bytearray()
    _write_submessage(payload, _FIELD_FLIGHT, _flight_data(focus_date, origin, destination))
    _write_packed(payload, _FIELD_PASSENGERS, [_PASSENGER_ADULT] * adults)
    _write_varint_field(payload, _FIELD_SEAT, _SEAT_ECONOMY)
    _write_varint_field(payload, _FIELD_TRIP, _TRIP_ONE_WAY)
    return base64.b64encode(payload).decode("ascii")


def _flight_data(focus_date: str, origin: str, destination: str) -> bytearray:
    payload = bytearray()
    _write_string(payload, _FIELD_DATE, focus_date)
    _write_submessage(payload, _FIELD_ORIGIN, _airport(origin))
    _write_submessage(payload, _FIELD_DESTINATION, _airport(destination))
    return payload


def _airport(code: str) -> bytearray:
    payload = bytearray()
    _write_string(payload, _FIELD_AIRPORT, code)
    return payload


def _write_string(payload: bytearray, field: int, value: str) -> None:
    encoded = value.encode()
    _write_tag(payload, field, _WIRE_LENGTH)
    _write_varint(payload, len(encoded))
    payload.extend(encoded)


def _write_submessage(payload: bytearray, field: int, child: bytearray) -> None:
    _write_tag(payload, field, _WIRE_LENGTH)
    _write_varint(payload, len(child))
    payload.extend(child)


def _write_varint_field(payload: bytearray, field: int, value: int) -> None:
    _write_tag(payload, field, _WIRE_VARINT)
    _write_varint(payload, value)


def _write_packed(payload: bytearray, field: int, values: list[int]) -> None:
    packed = bytearray()
    for value in values:
        _write_varint(packed, value)
    _write_tag(payload, field, _WIRE_LENGTH)
    _write_varint(payload, len(packed))
    payload.extend(packed)


def _write_tag(payload: bytearray, field: int, wire: int) -> None:
    _write_varint(payload, (field << 3) | wire)


def _write_varint(payload: bytearray, value: int) -> None:
    rest = value
    while rest > _VARINT_MASK:
        payload.append((rest & _VARINT_MASK) | _VARINT_CONTINUATION)
        rest >>= 7
    payload.append(rest)
