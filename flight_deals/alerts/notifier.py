"""Sends deal and admin messages. Construct one per process."""

from __future__ import annotations

from flight_deals.alerts.telegram import TelegramConfig, read_telegram_config, send_telegram


class TelegramNotifier:
    """Telegram sender wired into the scheduler and the health monitor."""

    def __init__(self, config: TelegramConfig) -> None:
        """Store the chats this notifier writes to."""
        self._config = config

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> TelegramNotifier:
        """Build a notifier from ``TELEGRAM_*`` variables."""
        return cls(read_telegram_config(environment))

    def send_admin(self, text: str) -> None:
        """Send a broken or recovered notice."""
        self._send(self._config.admin_chat_id, text)

    @property
    def telegram_config(self) -> TelegramConfig:
        """Return the token and chats this notifier uses."""
        return self._config

    def send_deals(self, text: str) -> None:
        """Send a deal message."""
        self._send(self._config.chat_id, text)

    def _send(self, chat_id: str | None, text: str) -> None:
        send_telegram(self._config, chat_id, text)
