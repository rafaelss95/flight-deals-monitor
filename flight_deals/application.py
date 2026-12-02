"""Wire the process. Nothing here is a global singleton."""

from __future__ import annotations

from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.browser.pool import BrowserPool
from flight_deals.configuration.settings import build_routes, build_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.detector import DealDetector
from flight_deals.health.monitor import HealthMonitor
from flight_deals.runtime.loop import Monitor
from flight_deals.scrapers.registry import create_scrapers, enabled_scrapers


def create_monitor(environment: dict[str, str], database_path: str) -> Monitor:
    """Build a monitor from settings and the environment."""
    settings = build_settings()
    routes = build_routes()
    repository = ObservationRepository.open(database_path)
    notifier = TelegramNotifier.from_environment(environment)
    return Monitor(
        browser=BrowserPool(settings.browser),
        detector=DealDetector(settings),
        health=HealthMonitor(repository, notifier, settings, environment),
        notifier=notifier,
        repository=repository,
        routes=routes,
        scrapers=enabled_scrapers(create_scrapers(settings.country), settings.scrapers),
        settings=settings,
    )
