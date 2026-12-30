"""The staircases of two readings side by side (W1.418; design: architecture/design/quantities.md, "Two readings"). Both readings are of one plan, so a staircase
is the same one where it stands in the same place: never by the words of its line, which hold measured numbers."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, Staircase
from bim.bimmodel import geometry as g
from bim.joblist.doubts import STAIRCASE, Doubt
from bim.joblist.staircases import EPS, GOING_M, WIDTH_M

if TYPE_CHECKING:
    from bim.joblist.held import Held
    from bim.joblist.lines import Line

SHARED = 0.5                              # two boxes round treads are of one stair when they share over this much of the smaller
Box = tuple[float, float, float, float]


def _shared(a: Box, b: Box) -> float:
    """How much of the smaller box lies in the other."""
    (ring, other) = ([(x[0], x[1]), (x[2], x[1]), (x[2], x[3]), (x[0], x[3])] for x in (a, b))
    least = min(g.shoelace_area(ring), g.shoelace_area(other))
    return g.shared_area([ring], [other]) / least if least else 0.0


def pair_stairs(a: Held, b: Held) -> dict[str, str]:
    """The second reading's staircases to the first's between the same two floors, the most alike in place first. Several alike have all their places in common, and pair in their order."""
    near = []
    for n, s in enumerate(b.model.staircases.values()):
        for k, o in enumerate(a.model.staircases.values()):
            if (s.storey, s.up_to) == (o.storey, o.up_to):
                share = max(_shared(x, y) for st, x in a.stair_at[o.id] for at, y in b.stair_at[s.id] if st == at)
                if share > SHARED:
                    near.append((-round(share, 2), n, k, s.id, o.id))
    out: dict[str, str] = {}
    for *_, s, o in sorted(near):
        if s not in out and o not in out.values():
            out[s] = o
    return out


def stairs_apart(a: Held, b: Held) -> None:
    """Every staircase the two readings do not both have, or not as one: a doubt on it, in the first reading's table. So its line needs none for being apart."""
    pairs = pair_stairs(a, b)
    theirs = {o: s for s, o in pairs.items()}
    for o in a.model.staircases.values():
        if o.id not in theirs:
            a.note(o.storey, "stair_once", about=(o.id,))
        elif why := _otherwise(o, b.model.staircases[theirs[o.id]]):
            a.note(o.storey, "stair_apart", why, about=(o.id,))
    told: set = set()                                         # the runs asked about: each staircase more has one of its own
    for s in (s for s in b.model.staircases.values() if s.id not in pairs):
        places = b.stair_at[s.id]
        if ask := next(((at, x) for at, x, _ in a.stair_alone if (at, x) not in told and any(at == st and _shared(x, y) > SHARED for st, y in places)), None):
            told.add(ask)                                     # the first reading asks about that run already
            continue
        new = next(((st, x) for st, x in places if (st, x) not in told and not _known(a, st, x)), None)
        st, box = new or places[0]
        told.add((st, box))
        a.lost(st, "stair_alone", f"{s.width.number:.2f} m wide, {s.drawn} tread lines", "our second reading found it and the first did not" if new else "our second reading counts one more staircase here than the first",
               at=((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
    for st, box, words in b.stair_alone:
        if not _known(a, st, box):
            a.lost(st, "stair_alone", *words, at=((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))


def _known(a: Held, st: str, box: Box) -> bool:
    """Whether the first reading has a run there: in a staircase, or asked about."""
    return any(at == st and _shared(x, box) > SHARED for at, x in (*(y for of in a.stair_at.values() for y in of), *((at, x) for at, x, _ in a.stair_alone)))


def _otherwise(x: Staircase, y: Staircase) -> str:
    """What the second reading gives for a staircase, and the first does not: only what is over the limits by which two plans show one."""
    def steps(s: Staircase) -> str:
        return "a number of steps not known" if s.steps.number is None else f"{'about ' * (s.steps.basis is Basis.ASSUMED)}{s.steps.number:.0f} steps"
    n, m = x.steps.number, y.steps.number
    same = n == m or (None not in (n, m) and x.steps.basis is y.steps.basis is Basis.ASSUMED and abs(n - m) <= 1)
    return "; ".join([*[f"{y.width.number:.2f} m wide, not {x.width.number:.2f}"] * (not math.isclose(x.width.number, y.width.number, abs_tol=WIDTH_M + EPS)),
                      *[f"{y.going.number * 1000:.0f} mm going, not {x.going.number * 1000:.0f}"] * (not math.isclose(x.going.number, y.going.number, abs_tol=GOING_M + EPS)),
                      *[f"{steps(y)}, not {steps(x)}"] * (not same), *[f"{y.turn}, not {x.turn}"] * (x.turn != y.turn), *[f"{y.flights} flights, not {x.flights}"] * (x.flights != y.flights)])


def as_second(x: Line, two: Sequence[Line], pairs: Mapping[str, str]) -> Line | None:
    """What of the second reading stands against this line of staircases: those in the same places, in however many lines it has them. None: it has none of them."""
    ids = tuple(s for s, o in pairs.items() if o in x.elements)
    lines = [y for y in two if y.item == STAIRCASE and set(ids) & set(y.elements)]
    if not lines:
        return None
    return replace(lines[0], what=x.what, quantity=len(ids), elements=ids, doubts=tuple(dict.fromkeys(d for y in lines for d in y.doubts if set(d.about) & set(ids))))


def said_already(d: Doubt, by: Sequence[Doubt]) -> bool:
    """The second reading's doubt on a staircase the first has too: one question of a kind, however its numbers read."""
    return any(y.kind == d.kind for y in by)


__all__ = ["as_second", "pair_stairs", "said_already", "stairs_apart"]
