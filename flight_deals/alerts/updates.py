"""Read Telegram commands and store the watch list they describe."""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from flight_deals.alerts.commands import apply_command
from flight_deals.alerts.telegram import TelegramConfig, send_telegram
from flight_deals.configuration.watch import WatchPreferences
from flight_deals.database.repository import ObservationRepository
from flight_deals.domain.enums import LogLevel
from flight_deals.errors import NotifierError
from flight_deals.log_event import log_event

_CLIENT_ERROR = 400
_POLL_TIMEOUT_SECONDS = 15


@dataclass(frozen=True, slots=True)
class ChatUpdate:
    """One text message from a chat."""

    chat_id: str
    text: str
    update_id: int


def drain_commands(
    config: TelegramConfig,
    repository: ObservationRepository,
    preferences: WatchPreferences,
    client: httpx.Client | None = None,
) -> WatchPreferences:
    """Apply new messages from the deal chat and return the saved watch list."""
    if config.token is None or config.chat_id is None:
        return preferences
    offset = repository.get_update_offset()
    try:
        following, updates = fetch_updates(config, offset, client)
    except NotifierError as error:
        log_event(LogLevel.WARN, "Telegram updates were not read.", detail=str(error))
        return preferences
    current = preferences
    for update in updates:
        if update.chat_id != config.chat_id:
            continue
        reply = apply_command(current, update.text)
        current = reply.preferences
        _reply(config, reply.text)
    if current != preferences:
        repository.save_watch(current)
    repository.save_update_offset(following)
    return current


def fetch_updates(
    config: TelegramConfig,
    offset: int,
    client: httpx.Client | None = None,
) -> tuple[int, tuple[ChatUpdate, ...]]:
    """Return the next offset and the text updates at or after ``offset``."""
    if config.token is None:
        return offset, ()
    http = client if client is not None else httpx.Client(timeout=_POLL_TIMEOUT_SECONDS)
    close = client is None
    try:
        response = http.get(
            f"https://api.telegram.org/bot{config.token}/getUpdates",
            params={"allowed_updates": '["message"]', "offset": offset, "timeout": 0},
        )
    except httpx.HTTPError as error:
        message = f"Telegram updates failed: {error}"
        raise NotifierError(message) from error
    finally:
        if close:
            http.close()
    if response.status_code >= _CLIENT_ERROR:
        message = f"Telegram updates returned {response.status_code}"
        raise NotifierError(message)
    return _parsed_updates(response.text, offset)


def _parsed_updates(body: str, offset: int) -> tuple[int, tuple[ChatUpdate, ...]]:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as error:
        message = "Telegram updates were not JSON"
        raise NotifierError(message) from error
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        message = "Telegram updates were rejected"
        raise NotifierError(message)
    result = payload.get("result")
    if not isinstance(result, list):
        return offset, ()
    updates = tuple(_chat_update(item) for item in result)
    kept = tuple(item for item in updates if item is not None)
    if not kept:
        return offset, ()
    following = max(item.update_id for item in kept) + 1
    return following, kept


def _chat_update(item: object) -> ChatUpdate | None:
    if not isinstance(item, dict):
        return None
    update_id = item.get("update_id")
    message = item.get("message")
    if not isinstance(update_id, int) or not isinstance(message, dict):
        return None
    text = message.get("text")
    chat = message.get("chat")
    if not isinstance(text, str) or not isinstance(chat, dict):
        return None
    chat_id = chat.get("id")
    if isinstance(chat_id, int):
        return ChatUpdate(chat_id=str(chat_id), text=text, update_id=update_id)
    if isinstance(chat_id, str):
        return ChatUpdate(chat_id=chat_id, text=text, update_id=update_id)
    return None


def _reply(config: TelegramConfig, text: str) -> None:
    try:
        send_telegram(config, config.chat_id, text)
    except NotifierError as error:
        log_event(LogLevel.WARN, "The settings reply was not sent.", detail=str(error))
