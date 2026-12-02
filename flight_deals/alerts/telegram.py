"""Telegram Bot API. Without a token the message is only logged."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from flight_deals.domain.enums import LogLevel
from flight_deals.errors import NotifierError
from flight_deals.log_event import log_event

_CLIENT_ERROR = 400
_PREVIEW_LIMIT = 500


@dataclass(frozen=True, slots=True)
class TelegramConfig:
    """Bot token and the chats that receive messages. Keys are alphabetical."""

    admin_chat_id: str | None
    chat_id: str | None
    token: str | None


def read_telegram_config(environment: dict[str, str]) -> TelegramConfig:
    """Read Telegram settings from the environment."""
    token = _blank(environment.get("TELEGRAM_BOT_TOKEN"))
    chat_id = _blank(environment.get("TELEGRAM_CHAT_ID"))
    admin = _blank(environment.get("TELEGRAM_ADMIN_CHAT_ID"))
    return TelegramConfig(admin_chat_id=admin or chat_id, chat_id=chat_id, token=token)


def send_telegram(config: TelegramConfig, chat_id: str | None, text: str) -> bool:
    """Send ``text``. Return ``False`` when Telegram is not configured."""
    if config.token is None or chat_id is None:
        log_event(
            LogLevel.WARN,
            "Telegram is not configured. The message was only written to the log.",
            text=text[:_PREVIEW_LIMIT],
        )
        return False
    response = httpx.post(
        f"https://api.telegram.org/bot{config.token}/sendMessage",
        headers={"content-type": "application/json"},
        json={"chat_id": chat_id, "disable_web_page_preview": False, "text": text},
        timeout=30,
    )
    if response.status_code >= _CLIENT_ERROR:
        message = f"Telegram returned {response.status_code}: {response.text[:300]}"
        raise NotifierError(message)
    return True


def _blank(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    return trimmed
