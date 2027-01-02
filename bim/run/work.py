"""The kinds of work of a job: covered by the run, not covered yet, or ruled out by a person (design: architecture/design/run.md, rule 4). None is left unsaid."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass

from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist.doubts import AREAS, KINDS, Doubt
from bim.joblist.needs import NotMeasured


@dataclass(frozen=True)
class Work:
    """One kind of work: the needs of `needs.NEEDS` it holds, and the items of the list the run puts in the draft for it."""
    name: str
    needs: tuple[str, ...]
    items: tuple[str, ...] = ()           # none: the run does not cover it
    parts: tuple[str, ...] = ()           # how `needs.left_out` begins the names of what it leaves out of this kind


WORKS = (
    Work("Floors", ("Floor area",), (li.FLOOR, li.DOORWAY), ("Floor: ", li.DOORWAY)),
    Work("Ceilings", ("Ceiling area",), (li.CEILING,), ("Ceiling: ", "Walls up to a ceiling that slopes", "Roof lights")),
    Work("Inside walls", ("Inside walls, length", "Inside walls, area",
                          "Dry lining extras: casings round beams and columns, angles and corner beads, edge trims, free ends, special junctions"),
         (li.INSIDE_WALL, *AREAS), ("Inside walls that wait",)),
    Work("Inside doors", ("Inside doors",), (li.INSIDE_DOOR,)),
    Work("Skirting", ("Skirting length",), (), ("Skirting: ", "Kitchen units along")),
    Work("Outside walls", ("Outside walls, length", "Outside walls, length round the outside face", "Storey heights, and the area of the outside walls (brick, block, cladding)"),
         (li.OUTSIDE_WALL, li.ROUND, li.SHARED_WALL, li.SHARED_ROUND)),
    Work("Outside doors", ("Outside doors",), (), ("Outside doors and open ways",)),
    Work("Windows", ("Windows: count, size, sills, lintels",), (), ("Window sills",)),
    Work("Wall finishes", ("Walls of the rooms, area (plaster, tiling, paint)",), (li.ROOM_WALLS,)),
    Work("Finishes", ("Finishes: floors, walls, ceilings, decoration",)),
    Work("Door frames and ironmongery", ("Door frames, linings, architraves, ironmongery and lintels",)),
    Work("Insulation and boarding", ("Insulation, screeds, membranes, boarding",)),
    Work("Roof", ("Roof: covering, timbers, gutters, downpipes",)),
    Work("Foundations", ("Foundations, ground floor build-up, digging",)),
    Work("Structure", ("Structure: beams, lintels, floor joists, posts",)),
    Work("Stairs", ("Stairs, balustrades, lift",)),
    Work("Chimney and built-out parts", ("Chimney, fireplace, bay roofs, boxings and other built-out parts",)),
    Work("Drains", ("Drains and waste pipes, above and below ground",)),
    Work("Services", ("Heating, hot and cold water, gas, electrics, ventilation, alarms",)),
    Work("Kitchen, bathroom and fittings", ("Kitchen, bathroom and other fittings; built-in cupboards",)),
    Work("Outside works", ("Outside works: paths, drives, fences, gates, garden",)),
    Work("Taking down and site set-up", ("Taking down, clearing, scaffold, site set-up, waste",)),
)
NAMES = tuple(w.name for w in WORKS)
RULED_OUT, NOT_COVERED = "Ruled out at the first stop: a person said that it is not their work.", "The run does not cover it yet."


def kept(not_yours: Collection[str]) -> tuple[str, ...]:
    """The items of the list that go in the draft."""
    return tuple(i for w in WORKS if w.name not in not_yours for i in w.items)


IN_PART = " (but for the m2 of the new finish that you named on a floor or a ceiling, which are in it)"


def not_covered(not_yours: Collection[str], lines: Iterable[li.Line]) -> list[str]:
    """The kinds of work that the run does not cover, for the first sheet. Of finishes the draft may have some, by a person's word (W1.569)."""
    some = any(x.is_finish for x in lines)
    return [w.name + IN_PART * (some and w.name == "Finishes") for w in WORKS if not w.items and w.name not in not_yours]


def not_measured(lines: Sequence[li.Line], storeys: Sequence[str], left_out: Iterable[NotMeasured], not_yours: Collection[str]) -> list[NotMeasured]:
    """Every kind of work the draft does not hold, with the reason: ruled out, not covered, or looked for and not found. `left_out`: the parts of a kind that are covered in part."""
    out, live = [], [w for w in WORKS if w.items and w.name not in not_yours]
    for n in needs.NEEDS:
        w = next(w for w in WORKS if n.name in w.needs)
        if w.name in not_yours:
            out.append(NotMeasured(n.name, None, RULED_OUT, "Nothing to do, unless the work changes."))
        elif not w.items or not n.met_by:                     # a kind that is covered in part: this need of it is not
            out.append(NotMeasured(n.name, None, NOT_COVERED, n.where))
        elif storeys:
            out += needs.not_measured(lines, storeys, (n,))
    gone = tuple(p for w in WORKS if w not in live for p in w.parts)
    return out + [x for x in left_out if not x.name.startswith(gone)]


def bears(d: Doubt, items: Collection[str]) -> bool:
    """Whether a doubt has a place in this draft: it can reach a line of these items, or it can reach none of any kind and is said of the whole job."""
    k = KINDS[d.kind]
    on = {*k.changes, *k.adds, *k.named_on}
    return not on or bool(on & set(items))


__all__ = ["NAMES", "NOT_COVERED", "RULED_OUT", "WORKS", "Work", "bears", "kept", "not_covered", "not_measured"]
