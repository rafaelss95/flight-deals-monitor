"""Open or comment on a scraper-broken issue. The workflow only calls this script."""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime

from flight_deals.domain.dates import as_utc_text
from flight_deals.domain.enums import ScrapeStatus, parse_source
from flight_deals.health.issue import IncidentReport
from flight_deals.health.repair import read_repair_configuration, record_breakage


def main() -> int:
    """Create the repair issue described by the workflow environment."""
    raw = os.environ.get("SCRAPER", "")
    source = parse_source(raw)
    if source is None:
        sys.stdout.write(f"Unknown scraper: {raw}\n")
        return 1
    detail = os.environ.get("DETAIL", "").strip() or "(dispatched manually)"
    incident = os.environ.get("INCIDENT_ID", "").strip() or "(no id)"
    report = IncidentReport(
        consecutive_failures=0,
        detail=detail,
        display_name=source.value,
        html_snapshot=None,
        incident_id=incident,
        observed_at=as_utc_text(datetime.now(UTC)),
        outcome=ScrapeStatus.ERROR,
        scraper_id=source.value,
    )
    record_breakage(read_repair_configuration(dict(os.environ)), report)
    sys.stdout.write(f"Repair request recorded for {source.value}. Nothing was merged.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
