"""Singular and plural phrases for counts the user can read."""

from __future__ import annotations


def counted(count: int, singular: str, plural: str) -> str:
    """Return ``count`` followed by ``singular`` or ``plural``."""
    if count == 1:
        return f"{count} {singular}"
    return f"{count} {plural}"
