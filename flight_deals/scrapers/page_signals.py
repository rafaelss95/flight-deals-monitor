"""Classify a fetched page without inventing a price."""

from __future__ import annotations

import re

from flight_deals.domain.enums import PageSignal

_FORBIDDEN = 403
_TOO_MANY = 429
_UNAUTHORIZED = 401
_HTML_LIMIT = 400_000

_BLOCKED = (
    re.compile(r"unusual traffic", re.IGNORECASE),
    re.compile(r"tráfego incomum", re.IGNORECASE),
    re.compile(r"our systems have detected", re.IGNORECASE),
    re.compile(r"access denied", re.IGNORECASE),
    re.compile(r"acesso negado", re.IGNORECASE),
    re.compile(r"pardon our interruption", re.IGNORECASE),
    re.compile(r"are you a person or a robot", re.IGNORECASE),
    re.compile(r"verify you are human", re.IGNORECASE),
    re.compile(r"confirme que você é humano", re.IGNORECASE),
    re.compile(r"não pudemos permitir", re.IGNORECASE),
    re.compile(r"não é possível permitir seu acesso", re.IGNORECASE),
    re.compile(r"px-captcha", re.IGNORECASE),
    re.compile(r"cf-challenge", re.IGNORECASE),
    re.compile(r"errors\.edgesuite\.net", re.IGNORECASE),
    re.compile(r"reference\s*#", re.IGNORECASE),
)

_NO_AVAILABILITY = (
    re.compile(r"não há voos", re.IGNORECASE),
    re.compile(r"nenhum voo", re.IGNORECASE),
    re.compile(r"nenhum resultado", re.IGNORECASE),
    re.compile(r"não encontramos voos", re.IGNORECASE),
    re.compile(r"não encontramos resultados", re.IGNORECASE),
    re.compile(r"sem resultados", re.IGNORECASE),
    re.compile(r"não há disponibilidade", re.IGNORECASE),
    re.compile(r"trecho não disponível", re.IGNORECASE),
    re.compile(r"no flights found", re.IGNORECASE),
    re.compile(r"no results found", re.IGNORECASE),
)


def classify_page(*, http_status: int | None, text: str, title: str) -> PageSignal | None:
    """Return a signal when the page is a block or an explicit empty result."""
    blob = f"{title}\n{text}"
    if http_status in {_UNAUTHORIZED, _FORBIDDEN, _TOO_MANY}:
        return PageSignal.BLOCKED
    if any(pattern.search(blob) for pattern in _BLOCKED):
        return PageSignal.BLOCKED
    if any(pattern.search(blob) for pattern in _NO_AVAILABILITY):
        return PageSignal.NO_AVAILABILITY
    return None


def page_shows_currency_brl(text: str) -> bool:
    """Return whether the page states that prices are in Brazilian real."""
    return (
        re.search(r"R\$|moeda\s+brl|\bbrl\b", text.replace("\u00a0", " "), re.IGNORECASE)
        is not None
    )


def page_shows_airports(text: str, origin: str, destination: str) -> bool:
    """Return whether both airport codes appear on the page."""
    upper = text.upper()
    return origin in upper and destination in upper


def clip_html(html: str) -> str:
    """Keep an incident snapshot bounded."""
    if len(html) > _HTML_LIMIT:
        return html[:_HTML_LIMIT]
    return html
