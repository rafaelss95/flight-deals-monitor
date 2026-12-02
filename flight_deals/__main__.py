"""``python -m flight_deals`` runs the monitor. ``python -m flight_deals health`` checks it."""

from __future__ import annotations

import sys

from flight_deals.cli import main, run_process
from flight_deals.domain.enums import parse_command


def _entry() -> None:
    """Dispatch the process entrypoint."""
    if parse_command(sys.argv[1] if len(sys.argv) > 1 else None) is None and len(sys.argv) == 1:
        run_process()
        return
    sys.exit(main())


if __name__ == "__main__":
    _entry()
