"""Text of the GitHub issue opened when a source breaks."""

from __future__ import annotations

from dataclasses import dataclass

from flight_deals.domain.enums import ScrapeStatus
from flight_deals.domain.wording import counted

_HTML_LIMIT = 40_000


@dataclass(frozen=True, slots=True)
class IncidentReport:
    """One breakage, including a slice of the page."""

    consecutive_failures: int
    detail: str
    display_name: str
    html_snapshot: str | None
    incident_id: str
    observed_at: str
    outcome: ScrapeStatus
    scraper_id: str


def issue_title(scraper_id: str) -> str:
    """Return the stable issue title for a source."""
    return f"[scraper-broken] {scraper_id}"


def build_issue_body(report: IncidentReport) -> str:
    """Describe the breakage for a person or a coding agent."""
    html = report.html_snapshot[:_HTML_LIMIT] if report.html_snapshot else "(no HTML)"
    lines = (
        (
            f"Scraper `{report.scraper_id}` ({report.display_name}) was marked broken after "
            f"{counted(report.consecutive_failures, 'search', 'searches')} in a row "
            "with no readable price."
        ),
        "",
        f"- Status: `{report.outcome.value}`",
        f"- When: {report.observed_at}",
        f"- Incident: `{report.incident_id}`",
        f"- Detail: {report.detail}",
        "",
        (
            "The monitor does not invent prices. This issue asks a coding agent to open a fix "
            "pull request. The repository owner approves it. Do not auto-merge."
        ),
        "",
        "How to reproduce on the monitor machine:",
        "",
        "```bash",
        f"uv run flight-deals smoke {report.scraper_id}",
        "```",
        "",
        "Where to edit:",
        "",
        "- `flight_deals/scrapers/`",
        "- Parsers may only return a value the HTML actually shows.",
        (
            "- If the status is `blocked` (HTTP 403, captcha, Access Denied), the VPS IP may "
            "have been rejected. Check that before changing a selector."
        ),
        "",
        "<details><summary>Page HTML (truncated)</summary>",
        "",
        "```html",
        html,
        "```",
        "",
        "</details>",
    )
    return "\n".join(lines)
