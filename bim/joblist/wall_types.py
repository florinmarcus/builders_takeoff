"""The types a person gave the inside walls of a floor, into the BIM model and into the list (W1.546; design: architecture/design/wall-types.md)."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bim.bimmodel import Source, TypeSaidIn, Wall
from bim.bimmodel.type_said import NOT_GIVEN
from bim.joblist import places as pl
from bim.joblist import spans as sp
from bim.joblist.runs import from_end, named, straight

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading


SCREEN, STANDS = WORDS = "glazed screen", "stands already"          # what a person says of a wall, or of a part of one, that is no type of partition


@dataclass(frozen=True)
class TypesSaid:
    """What a person said of one floor: each type by its name, what it is made of ("": not said), and its walls by their ids in this reading.
    `parts`: of a wall that they parted, or that is one of WORDS: from where to where along it, and which type or word.
    `when`: date and time. Nothing of who answered is kept."""
    when: str
    types: tuple[tuple[str, str, tuple[str, ...]], ...]
    parts: tuple[tuple[str, tuple[tuple[float, float, str], ...]], ...] = ()
    no_glass: bool = False                # they said that there is no glazed screen


@dataclass(frozen=True)
class Group:
    """Inside walls that stand on one line: what they are called, what they are made of or which of WORDS they are, and what of each wall."""
    called: str
    made: str
    name: str
    of: dict[str, tuple[sp.Span, ...]]


def runs_of(h: Held, st: str) -> list[dict]:
    """The straight runs of inside wall of a floor, from the top of the plan down: each with its place, by which an answer names it, and its walls as read.
    `from`: the end that its metres count from; `along`: each wall from there, from where to where, and whether it runs the other way."""
    read = {now: i for (at, i), now in h.ids.items() if at == st and now in h.model.walls}
    runs = [(*named(run), run) for run in straight([w for w in h.model.walls.values() if w.storey == st and not w.external])]
    out = []
    for place, at, run in sorted(runs, key=lambda x: (-round(x[1][1]), x[1][0], x[0])):
        begins, along = from_end(run)
        out.append({"place": place, "long_m": round(sum(w.length for w in run), 2), "at": list(at), "walls": sorted(read[w.id] for w in run),
                    "from": list(begins), "along": [[read[w.id], a, b, is_back] for w, a, b, is_back in along]})
    return out


def hold(h: Held, r: Reading, inside: Sequence[str]) -> None:
    """Puts the types into the BIM model, once the walls of the floor are held; of a wall that is parted they stand beside it. A wall that an answer took out
    since has none. The question which type each wall is stays for those that nobody gave one, or not for all of it."""
    made_of = dict.fromkeys(WORDS, "")
    if r.types and (r.types.types or r.types.parts) and not (r.types.no_glass or any(name == SCREEN for _, its in r.types.parts for *_, name in its)):
        h.glass_unsaid.add(r.storey)
    for name, made, walls in r.types.types if r.types else ():
        made_of[name] = made
        by = Source(r.sheet, r.page, f"typed by you at the second stop, {r.types.when}")
        for now in (x for i in walls if (x := h.ids.get((r.storey, i))) in inside):
            if not (got := h.model.say_type(TypeSaidIn(now, name, made, by))).accepted:
                raise ValueError(f"{r.storey}: the type of a wall was refused by the rule {got.rule}")          # its message says the person's own words
    for i, its in r.types.parts if r.types else ():
        if (now := h.ids.get((r.storey, i))) in inside:
            h.typed[now] = tuple((a, b, name, made_of[name]) for a, b, name in its)
    if left := [i for i in inside if i not in h.model.types_said and sp.rest(h.model.walls[i], _spans(h, i))]:
        h.note(r.storey, "type", about=left)


def _spans(h: Held, i: str) -> list[sp.Span]:
    return [(a, b) for a, b, *_ in h.typed.get(i, ())]


def no_partition(h: Held, w: Wall) -> float:
    """How many metres of a wall a person said are no partition of theirs: a screen, or standing already."""
    return sp.long(sp.common([(a, b) for a, b, name, _ in h.typed.get(w.id, ()) if name in WORDS], sp.whole(w)))


def by_type(h: Held, walls: Sequence[Wall]) -> list[Group]:
    """The inside walls of one floor as the list groups them: by drawn thickness; and where a person gave types on this floor by type first, then those with
    none, then what is no partition of theirs (W1.546, W1.572)."""
    of: dict[str, dict[str, tuple[sp.Span, ...]]] = {}
    made: dict[str, str] = {"": "", **{x: x for x in WORDS}}
    for w in walls:
        said = [(0.0, w.length, x.name, x.made)] if (x := h.model.types_said.get(w.id)) else h.typed.get(w.id, ())
        for name in dict.fromkeys(name for _, _, name, _ in said):
            if its := sp.common([(a, b) for a, b, n, _ in said if n == name], sp.whole(w)):
                of.setdefault(name, {})[w.id] = its
        made |= {name: m for _, _, name, m in said if name not in WORDS}
        if left := sp.rest(w, [(a, b) for a, b, *_ in said]):
            of.setdefault("", {})[w.id] = left
    called = {name: f"{name}, " if name in WORDS else f"type {name or NOT_GIVEN}, " if set(of) != {""} else "" for name in of}
    thick = {w.id: pl.wall_group(w.thickness) for w in walls}
    bands = [pl.wall_group(x / 1000) for x in pl.BANDS_MM]
    return [Group(called[name] + band, made[name], name, its) for name in sorted(of, key=lambda n: (n in WORDS, not n, n.casefold()))
            for band in bands if (its := {i: s for i, s in of[name].items() if thick[i] == band})]


__all__ = ["SCREEN", "STANDS", "WORDS", "Group", "TypesSaid", "by_type", "hold", "no_partition", "runs_of"]
