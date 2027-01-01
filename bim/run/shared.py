"""The second stop asks which sides of a floor join a neighbour's house, and takes the answer (W1.531; design:
architecture/design/run-questions.md, "A wall shared with a neighbour"). What follows from it stands in `bim/joblist/sides.py`."""
from __future__ import annotations

from collections.abc import Collection, Mapping

from bim.bimmodel import BimModel
from bim.joblist import lines as li
from bim.joblist.sides import SharedSaid, parted, sides_of
from bim.run import gates
from bim.run.gates import Refused
from bim.run.question import FloorQuestion

ASK = (" Does a side of this house join a neighbour's? Give the numbers on the picture, or say none. "
       "If only a part of a side joins, say how many metres of it.")
# for the one who writes the answer file, never read out to a person
HOW = ('With "yes" the answer may hold "shared": "none"; or each side that joins a neighbour\'s, by its "place" in the question\'s "sides", not its number: '
       '"all", or how many metres of it.')
NONE, ALL, KIND = "none", "all", "Outside walls"


def seen(m: BimModel, st: str) -> list[dict]:
    """The sides of the floor as the question holds them, numbered as on the picture: those that are in a length."""
    return [{"side": n, "place": s.place, "long_m": round(s.long, 2), "at": list(s.at)} for n, s in enumerate((s for s in sides_of(m, st) if s.middle), 1)]


def asked(seen_: Mapping, not_yours: Collection[str]) -> dict:
    """What the question file holds for it. Empty: it is not asked, as no outside wall is held, or they are not the person's work."""
    return {"sides": seen_["sides"]} if seen_.get("sides") and KIND not in not_yours else {}


def taken(got: Mapping, floor: str, question: Mapping) -> SharedSaid | None:
    """The shared sides in an answer of the second stop. None: nothing was said of them. One that cannot be is refused, and nothing of the answer is kept."""
    if (x := got.get("shared")) is None or not question:
        return None
    at, sides = f"the second stop, {floor}, shared", {s["place"]: s for s in question["sides"]}
    when = gates.when(got, f"the second stop, {floor}", "with the shared sides")
    if x == NONE:
        return SharedSaid(when)
    if not isinstance(x, Mapping) or not x:
        raise Refused(f"{at}: {x!r} is no answer. It is {NONE!r}, or each side by its place")
    if other := [p for p in x if p not in sides]:
        raise Refused(f"{at}: {other[0]!r} is no side of this floor. A side goes by its \"place\" in the question, as {next(iter(sides))!r}, not by its number")
    return SharedSaid(when, tuple((p, sides[p]["side"], _part(n, sides[p], at)) for p, n in x.items()))


def _part(n: object, side: Mapping, at: str) -> float | None:
    if n == ALL:
        return None
    where = f"{at}, side {side['side']}"
    if isinstance(n, bool) or not isinstance(n, int | float):
        raise Refused(f"{where}: {n!r} is not {ALL!r} or a number of metres")
    if not 0 < n < side["long_m"]:
        raise Refused(f"{where}: {n:g} m is not a part of its {side['long_m']:.2f} m. All of it is {ALL!r}")
    return float(n)


def typed(said: SharedSaid | None) -> str:
    """For the draft's first sheet: what a person typed for a floor. Nothing where nothing was."""
    if said is None:
        return ""
    of = [f"side {n}{'' if part is None else f', {part:g} m of it'}" for _, n, part in said.sides]
    return f" You typed which sides join a neighbour's house: {'; '.join(of) or NONE}."



def _onto(lines: list[li.Line], st: str, m: BimModel, said: SharedSaid) -> list[li.Line]:
    """Each length of the outside walls of this floor in its two parts."""
    return [y for x in lines for y in (parted(x, m, said) if x.item in li.PARTED and x.storey == st else [x])]


QUESTION = FloorQuestion(
    "shared", ("sides",), how=HOW, seen=lambda h, st: {"sides": seen(h.model, st)}, asked=lambda seen_, at: asked(seen_, at.not_yours),
    words=lambda question, _: ASK * bool(question), taken=lambda got, question, at: taken(got, at.floor, question), typed=lambda _, said, __: typed(said),
    onto_lines=_onto)

__all__ = ["ASK", "HOW", "QUESTION", "asked", "seen", "taken", "typed"]
