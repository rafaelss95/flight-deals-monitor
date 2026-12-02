"""Route pairs and optional price caps."""

from __future__ import annotations

from flight_deals.configuration.airports import Airport
from flight_deals.domain.types import TargetPrice


def build_route_pairs(
    origins: tuple[Airport, ...],
    destinations: tuple[Airport, ...],
) -> list[tuple[Airport, Airport]]:
    """Pair origins with destinations, skipping the same airport and the same metro."""
    pairs: list[tuple[Airport, Airport]] = []
    for origin in origins:
        for destination in destinations:
            if origin.code == destination.code:
                continue
            if origin.metro == destination.metro:
                continue
            pairs.append((origin, destination))
    return pairs


def find_target(
    targets: tuple[TargetPrice, ...],
    origin: str,
    destination: str,
) -> TargetPrice | None:
    """Return the cap for this pair, if one was configured."""
    for target in targets:
        if target.origin == origin and target.destination == destination:
            return target
    return None
