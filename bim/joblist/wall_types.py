"""The types a person gave the inside walls of a floor, into the BIM model and into the list (W1.546; design: architecture/design/wall-types.md)."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bim.faults import BadAnswer
from bim.bimmodel import BimModel, Source, TypeSaidIn, Wall
from bim.bimmodel.type_said import NOT_GIVEN
from bim.joblist import places as pl
from bim.joblist.runs import named, straight

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading


@dataclass(frozen=True)
class TypesSaid:
    """What a person said of one floor: each type by its name, what it is made of ("": not said), and its walls by their ids in this reading.
    `when`: date and time. Nothing of who answered is kept."""
    when: str
    types: tuple[tuple[str, str, tuple[str, ...]], ...]


def runs_of(h: Held, st: str) -> list[dict]:
    """The straight runs of inside wall of a floor, from the top of the plan down: each with its place, by which an answer names it, and its walls as read."""
    read = {now: i for (at, i), now in h.ids.items() if at == st and now in h.model.walls}
    runs = [(*named(run), run) for run in straight([w for w in h.model.walls.values() if w.storey == st and not w.external])]
    return [{"place": place, "long_m": round(sum(w.length for w in run), 2), "at": list(at), "walls": sorted(read[w.id] for w in run)}
            for place, at, run in sorted(runs, key=lambda x: (-round(x[1][1]), x[1][0], x[0]))]


def hold(h: Held, r: Reading, inside: Sequence[str]) -> None:
    """Puts the types into the BIM model, once the walls of the floor are held. A wall that an answer took out since has none. The question which type each wall
    is stays for those that nobody gave one."""
    for name, made, walls in r.types.types if r.types else ():
        by = Source(r.sheet, r.page, f"typed by you at the second stop, {r.types.when}")
        for now in (x for i in walls if (x := h.ids.get((r.storey, i))) in inside):
            if not (got := h.model.say_type(TypeSaidIn(now, name, made, by))).accepted:
                raise BadAnswer(f"{r.storey}: the type of a wall was refused by the rule {got.rule}")          # its message says the person's own words
    if left := [i for i in inside if i not in h.model.types_said]:
        h.note(r.storey, "type", about=left)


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


__all__ = ["TypesSaid", "by_type", "hold", "runs_of"]
