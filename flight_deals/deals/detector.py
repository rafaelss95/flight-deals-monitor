"""Deal rules bound to the process settings."""

from __future__ import annotations

from datetime import datetime

from flight_deals.configuration.settings import Settings
from flight_deals.deals.dedupe import PriorAlert, is_new_alert
from flight_deals.deals.detect import DealDecision, DealInput, HistorySummary, evaluate_deal


class DealDetector:
    """Evaluates prices using the thresholds in :class:`Settings`."""

    def __init__(self, settings: Settings) -> None:
        """Store the settings this detector reads."""
        self._settings = settings

    def evaluate(
        self,
        history: HistorySummary,
        price_cents: int,
        target_cents: int | None,
    ) -> DealDecision:
        """Return the decision for one price."""
        deal = self._settings.deal
        return evaluate_deal(
            DealInput(
                history=history,
                minimum_history_span_days=deal.minimum_history_span_days,
                minimum_samples=deal.minimum_samples,
                price_cents=price_cents,
                target_cents=target_cents,
                threshold=deal.percent_below_average,
            ),
        )

    def should_alert(self, previous: PriorAlert | None, price_cents: int, moment: datetime) -> bool:
        """Return whether this price is new enough to send."""
        deal = self._settings.deal
        return is_new_alert(
            previous,
            price_cents,
            moment,
            deal.realert_drop_ratio,
            deal.minimum_realert_minutes,
        )
