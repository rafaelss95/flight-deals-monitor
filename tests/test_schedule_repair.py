"""Scheduling, repair issues, and one stored search."""

from datetime import UTC, datetime
from pathlib import Path

from flight_deals.alerts.notifier import TelegramNotifier
from flight_deals.alerts.telegram import TelegramConfig
from flight_deals.configuration.countries import Country
from flight_deals.configuration.settings import build_routes, build_settings
from flight_deals.database.repository import ObservationRepository
from flight_deals.deals.detector import DealDetector
from flight_deals.domain.enums import Cabin, Currency, FareKind, ScrapeStatus, Source
from flight_deals.domain.normalize import normalize_fare
from flight_deals.domain.types import FareDraft, NormalizedFare, ScrapeResult
from flight_deals.health.issue import IncidentReport, build_issue_body, issue_title
from flight_deals.health.monitor import HealthMonitor
from flight_deals.health.repair import HttpReply, RepairConfiguration, record_breakage
from flight_deals.runtime.handle import handle_scrape
from flight_deals.schedule.pick import DueCandidate, jittered_milliseconds, pick_next_search
from flight_deals.scrapers.airlines import AzulScraper


class _MemoryHttp:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None,
        headers: dict[str, str],
    ) -> HttpReply:
        _ = content, headers
        self.calls.append(f"{method} {url}")
        if url.endswith("/issues?state=open&labels=scraper-broken&per_page=50"):
            return HttpReply(status=200, text="[]")
        return HttpReply(status=201, text="{}")


def test_pick_prefers_hot_and_respects_backoff() -> None:
    moment = datetime(2026, 12, 2, 15, tzinfo=UTC)
    hot = DueCandidate(
        destination="REC",
        fare_kind="cash",
        focus_date=None,
        hot=True,
        next_due_at=None,
        origin="GRU",
        scraper_id="latam",
    )
    cold = DueCandidate(
        destination="SSA",
        fare_kind="cash",
        focus_date=None,
        hot=False,
        next_due_at=None,
        origin="AJU",
        scraper_id="gol",
    )
    picked = pick_next_search([cold, hot], moment, None, {})
    assert picked is not None and picked.scraper_id == "latam"
    rotated = pick_next_search([cold, hot], moment, "latam", {})
    assert rotated is not None and rotated.scraper_id != "latam"
    blocked = pick_next_search([hot], moment, None, {"latam": "2026-12-02T16:00:00+00:00"})
    assert blocked is None
    assert jittered_milliseconds(60_000, 0.25, 0) == 45_000
    assert jittered_milliseconds(60_000, 0, 0.4) == 60_000


def test_repair_writes_files_and_opens_an_issue(tmp_path: Path) -> None:
    report = IncidentReport(
        consecutive_failures=3,
        detail="HTTP 403",
        display_name="Azul",
        html_snapshot="<html>Access Denied</html>",
        incident_id="2026-12-02-azul",
        observed_at="2026-12-02T12:00:00+00:00",
        outcome=ScrapeStatus.BLOCKED,
        scraper_id="azul",
    )
    client = _MemoryHttp()
    record_breakage(
        RepairConfiguration(
            incident_directory=str(tmp_path),
            ref="main",
            repository="rafaelss95/flight-deals-monitor",
            token="token",
        ),
        report,
        client,
    )
    assert (tmp_path / "2026-12-02-azul.json").exists()
    assert issue_title("azul").startswith("[scraper-broken]")
    assert "Do not auto-merge" in build_issue_body(report)
    assert any(call.startswith("POST") for call in client.calls)


def test_handle_scrape_alerts_once() -> None:
    repository = ObservationRepository.open(":memory:")
    settings = build_settings()
    for index in range(8):
        observed = datetime(2026, 11, 20 + index, 12, tzinfo=UTC).isoformat()
        fare = normalize_fare(
            FareDraft(
                airlines=("Azul",),
                currency=Currency.BRL,
                depart_date=f"2027-05-{index + 1:02d}",
                destination="REC",
                displayed_price="R$ 1.000",
                fare_kind=FareKind.CASH,
                observed_at=observed,
                origin="GRU",
                price_cents=100_000,
                return_date=None,
                source=Source.GOOGLE_FLIGHTS,
                stops=0,
                url="https://example.test/history",
            ),
            cabin=Cabin.ECONOMY,
            country=Country.BRAZIL,
        )
        assert fare is not None
        repository.insert_observation(fare)
    deal = normalize_fare(
        FareDraft(
            airlines=("Azul",),
            currency=Currency.BRL,
            depart_date="2027-04-02",
            destination="REC",
            displayed_price="R$ 600",
            fare_kind=FareKind.CASH,
            observed_at="2026-12-09T15:00:00+00:00",
            origin="GRU",
            price_cents=60_000,
            return_date=None,
            source=Source.GOOGLE_FLIGHTS,
            stops=0,
            url="https://example.test/deal",
        ),
        cabin=Cabin.ECONOMY,
        country=Country.BRAZIL,
    )
    assert isinstance(deal, NormalizedFare)
    sent: list[str] = []

    class _Capture(TelegramNotifier):
        def send_deals(self, text: str) -> None:
            sent.append(text)

    notifier = _Capture(TelegramConfig(admin_chat_id=None, chat_id=None, token=None))
    result = ScrapeResult(
        detail="1 fare", fares=(deal,), html_snapshot=None, status=ScrapeStatus.OK
    )
    summary = handle_scrape(
        destination="REC",
        detector=DealDetector(settings),
        display_name="Google Flights",
        moment_result=result,
        notifier=notifier,
        now=datetime(2026, 12, 9, 15, tzinfo=UTC),
        origin="GRU",
        repository=repository,
        settings=settings,
        targets=(),
    )
    assert summary.deals == 1
    assert sent
    routes = build_routes()
    assert routes.origins
    repository.close()


def test_health_monitor_alerts_once(tmp_path: Path) -> None:
    repository = ObservationRepository.open(":memory:")
    settings = build_settings()
    sent: list[str] = []

    class _Capture(TelegramNotifier):
        def send_admin(self, text: str) -> None:
            sent.append(text)

    monitor = HealthMonitor(
        repository,
        _Capture(TelegramConfig(admin_chat_id=None, chat_id=None, token=None)),
        settings,
        {"INCIDENT_DIR": str(tmp_path)},
    )
    scraper = AzulScraper(Country.BRAZIL)
    blocked = ScrapeResult(
        detail="HTTP 403", fares=(), html_snapshot="<html>", status=ScrapeStatus.BLOCKED
    )
    for minute in range(3):
        monitor.record(scraper, blocked, datetime(2026, 12, 2, 12, minute, tzinfo=UTC))
    assert repository.get_health("azul").status.value == "broken"
    assert len(sent) == 1
    repository.close()
