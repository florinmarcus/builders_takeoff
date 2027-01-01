"""The types a person gave the inside walls of a floor (W1.546; design: architecture/design/quantities.md)."""
from __future__ import annotations

from collections.abc import Sequence

from bim.bimmodel import BimModel, Wall
from bim.bimmodel.type_said import NOT_GIVEN
from bim.joblist import places as pl


def by_type(m: BimModel, walls: Sequence[Wall]) -> list[tuple[str, list[Wall]]]:
    """The inside walls of one floor as the list groups them, with what each group is called: by drawn thickness; and where a person gave types on this floor
    by type first, those with none last (W1.546)."""
    said = {w.id: m.types_said[w.id].name for w in walls if w.id in m.types_said}
    of: dict[str, list[Wall]] = {name: [] for name in sorted({*said.values()}, key=str.casefold)} | {"": []}
    for w in walls:
        of[said.get(w.id, "")].append(w)
    called = {name: "" if not said else f"type {name or NOT_GIVEN}, " for name in of}
    bands = [pl.wall_group(x / 1000) for x in pl.BANDS_MM]
    return [(called[name] + band, its) for name, all_ in of.items() for band in bands if (its := [w for w in all_ if pl.wall_group(w.thickness) == band])]


__all__ = ["by_type"]
