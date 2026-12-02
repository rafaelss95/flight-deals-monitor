"""Check every commit since origin/main uses a Conventional Commit subject."""

from __future__ import annotations

import re
import subprocess
import sys

_TYPES = ("build", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
_PATTERN = re.compile(rf"^({'|'.join(_TYPES)})(\([a-z0-9-]+\))?!?: .+")


def main() -> int:
    """Return 0 when every commit subject on this branch is valid."""
    output = subprocess.check_output(
        ["git", "log", "--no-merges", "--format=%s", "origin/main..HEAD"],  # noqa: S607
        text=True,
    )
    failed = [line for line in output.splitlines() if line and _PATTERN.match(line) is None]
    if not failed:
        return 0
    sys.stdout.write("Commits that are not Conventional Commits:\n")
    sys.stdout.write("\n".join(failed) + "\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
