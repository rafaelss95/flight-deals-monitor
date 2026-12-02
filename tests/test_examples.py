"""The README samples are the formatter output, not a hand-written message."""

from pathlib import Path

from flight_deals.alerts.examples import (
    example_admin_message,
    example_deal_message,
    example_deal_message_united_states,
)


def test_readme_samples_match_the_formatters() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    assert example_deal_message() in readme
    assert example_deal_message_united_states() in readme
    assert example_admin_message() in readme
    assert "fictional" in readme
