"""Two counted rooms held as one, and nobody told (W1.250, P290): the scorer's second kind of wrong area with no flag."""
from __future__ import annotations

from collections.abc import Mapping, Sequence


def merged_with_no_flag(rows: Sequence[Mapping], rooms: Mapping[str, Mapping], group: Mapping[str, set]) -> dict[str, list[str]]:
    """For each room held as sure under one name: the counted rooms in it, when the count does not say they are open to each other.
    A space with no name or with two is always a question, and an assumed one is marked: those are flagged."""
    inside: dict[str, list[str]] = {}
    for r in rows:
        if r["room"]:
            inside.setdefault(r["room"], []).append(r["id"])
    return {h: mates for h, mates in inside.items() if len(rooms[h]["names"]) == 1
            and rooms[h]["outline_basis"] not in ("assumed", "missing") and not set(mates) <= group[mates[0]]}
