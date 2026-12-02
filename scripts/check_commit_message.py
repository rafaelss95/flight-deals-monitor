"""Conventional Commits check. ``chore`` is not allowed. Types are alphabetical."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_TYPES = ("build", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
_PATTERN = re.compile(rf"^({'|'.join(_TYPES)})(\([a-z0-9-]+\))?!?: .+")


def main() -> int:
    """Validate a title from the environment or a commit message file."""
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        text = os.environ.get("COMMIT_TITLE", "")
    subject = text.splitlines()[0].strip() if text else ""
    if _PATTERN.match(subject):
        return 0
    allowed = ", ".join(_TYPES)
    sys.stdout.write(
        "Commit subject must be a Conventional Commit without chore.\n"
        f"Allowed types: {allowed}\nGot: {subject}\n"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
