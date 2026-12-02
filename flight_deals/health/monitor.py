"""Record health and open an incident when a source stays broken."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from flight_deals.alerts.format import format_broken_message, format_recovered_message
from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.configuration.settings import Settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import HealthStatus, same_health
from flight_deals.domain.types import ScrapeResult
from flight_deals.health.issue import IncidentReport
from flight_deals.health.repair import HttpClient, read_repair_configuration, record_breakage
from flight_deals.health.tracker import HealthState, apply_outcome
from flight_deals.scrapers.base import Scraper


class HealthMonitor:
    """Updates health and notifies the admin when a source breaks or recovers."""

    def __init__(
        self,
        repository: ObservationRepository,
        notifier: TelegramNotifier,
        settings: Settings,
        environment: dict[str, str],
        client: HttpClient | None = None,
    ) -> None:
        """Store the collaborators this monitor calls."""
        self._client = client
        self._environment = environment
        self._notifier = notifier
        self._repository = repository
        self._settings = settings

    def record(self, scraper: Scraper, result: ScrapeResult, moment: datetime) -> HealthState:
        """Apply one result and alert if the source just broke or recovered."""
        previous = self._repository.get_health(scraper.source.value)
        update = apply_outcome(
            previous,
            result.status,
            result.detail,
            moment,
            self._settings.schedule.failure_threshold,
        )
        self._repository.save_health(update.state)
        broken = same_health(update.state.status, HealthStatus.BROKEN)
        if update.became_broken or (broken and not update.state.alerted_broken):
            return self._alert_broken(scraper, result, moment, update.state)
        if update.recovered:
            self._notifier.send_admin(format_recovered_message(scraper.display_name))
        return update.state

    def _alert_broken(
        self,
        scraper: Scraper,
        result: ScrapeResult,
        moment: datetime,
        state: HealthState,
    ) -> HealthState:
        incident_id = f"{as_utc_text(moment).replace(':', '-')}-{scraper.source.value}"
        report = IncidentReport(
            consecutive_failures=state.consecutive_failures,
            detail=result.detail,
            display_name=scraper.display_name,
            html_snapshot=result.html_snapshot,
            incident_id=incident_id,
            observed_at=as_utc_text(moment),
            outcome=result.status,
            scraper_id=scraper.source.value,
        )
        record_breakage(read_repair_configuration(self._environment), report, self._client)
        self._notifier.send_admin(
            format_broken_message(
                consecutive_failures=state.consecutive_failures,
                detail=result.detail,
                display_name=scraper.display_name,
                incident_id=incident_id,
                outcome=result.status.value,
            ),
        )
        alerted = replace(state, alerted_broken=True)
        self._repository.save_health(alerted)
        return alerted
