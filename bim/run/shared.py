"""The second stop asks which sides of a floor join a neighbour's house, and takes the answer (W1.531; design:
architecture/design/run-questions.md, "A wall shared with a neighbour"). What follows from it stands in `bim/joblist/sides.py`."""
from __future__ import annotations

from collections.abc import Collection, Mapping

from bim.bimmodel import BimModel
from bim.joblist import lines as li
from bim.joblist.scope import PartSaid
from bim.joblist.sides import Given, SharedSaid, parted, sides_of
from bim.run import gates, part
from bim.run.gates import Refused
from bim.run.question import FloorQuestion

ASK = (" Does a side of this house join a neighbour's? Give the numbers on the picture, or say none. "
       "If only a part of a side joins, say how many metres of it.")
NOT_HOME_ASK = {                          # by whether sides, and whether rooms, are asked about
    (True, True): " Is one of these sides, or a room, not of this home, as a porch, a terrace or a garden wall?",
    (True, False): " Is one of these sides not of this home, as a porch or a garden wall?", (False, True): " Is a room not of this home, as a terrace?"}
# for the one who writes the answer file, never read out to a person
HOW = ('With "yes" the answer may hold "shared": "none"; or, inside "shared", each side that joins a neighbour\'s, by its "place" in the question\'s "sides", '
       'not its number: "all", or how many metres of it. There too each side that is not of this home: "not of this home", or {"not of this home": metres}; '
       'and each such room, by its "place" in "rooms": "not of this home". Where only such things are given and no side joins, "joins": "none" goes inside '
       '"shared" too, beside the places and never beside "shared". A whole answer: {"says": "yes", "shared": {"6.30 m at 8.15;3.00": "not of this home", '
       '"joins": "none"}, "shown": "...", "answered": "..."}.')
NONE, ALL, KIND, NOT_HOME, JOINS = "none", "all", "Outside walls", "not of this home", "joins"


def seen(m: BimModel, st: str) -> list[dict]:
    """The sides of the floor as the question holds them, numbered as on the picture: those that are in a length."""
    return [{"side": n, "place": s.place, "long_m": round(s.long, 2), "at": list(s.at)} for n, s in enumerate((s for s in sides_of(m, st) if s.middle), 1)]


def asked(seen_: Mapping, not_yours: Collection[str]) -> dict:
    """What the question file holds for it: the sides, where the outside walls are the person's work, and the rooms. Empty: there is neither, and it is not
    asked."""
    sides = {"sides": seen_["sides"]} if seen_.get("sides") and KIND not in not_yours else {}
    return {**sides, **part.numbered(seen_)}


def words(question: Mapping) -> str:
    sides, rooms = (bool(question.get(x)) for x in ("sides", "rooms"))
    return ASK * sides + NOT_HOME_ASK[sides, rooms] if sides or rooms else ""


def taken(got: Mapping, floor: str, question: Mapping) -> SharedSaid | None:
    """The shared sides, and what is not of this home, in an answer of the second stop. None: nothing was said of them. One that cannot be is refused, and
    nothing of the answer is kept."""
    if (x := got.get("shared")) is None or not question:
        return None
    at, sides, rooms = f"the second stop, {floor}, shared", *({s["place"]: s for s in question.get(of, ())} for of in ("sides", "rooms"))
    when = gates.when(got, f"the second stop, {floor}", "with the shared sides")
    if x == NONE:
        return SharedSaid(when)
    _check(x, sides, rooms, at)
    off = {p: ALL if n == NOT_HOME else n[NOT_HOME] for p, n in x.items() if p in sides and _is_off(n)}
    join = {p: n for p, n in x.items() if p in sides and p not in off}
    if join and JOINS in x:
        raise Refused(f"{at}: it says that no side joins a neighbour's, and side {sides[next(iter(join))]['side']} that it does")

    def given(of: Mapping) -> Given:
        return tuple((p, sides[p]["side"], _part(n, sides[p], at)) for p, n in of.items())
    return SharedSaid(when, given(join) or (() if JOINS in x else None), given(off), _rooms(rooms, [p for p in x if p in rooms]))


def _is_off(n: object) -> bool:
    return n == NOT_HOME or isinstance(n, Mapping) and [*n] == [NOT_HOME]


def _check(x: object, sides: Mapping[str, Mapping], rooms: Mapping[str, Mapping], at: str) -> None:
    """Whether an answer speaks of sides and rooms of this floor, in the words there are for each."""
    if not isinstance(x, Mapping) or not x:
        raise Refused(f"{at}: {x!r} is no answer. It is {NONE!r}, or each side by its place")
    if x.get(JOINS, NONE) != NONE:
        raise Refused(f"{at}, {JOINS}: it is {NONE!r}, or left out. A side that joins goes by its place")
    if other := [p for p in x if p not in (*sides, *rooms, JOINS)]:
        raise Refused(f"{at}: {other[0]!r} is no side of this floor. "
                      f'A side goes by its "place" in the question, as {next(iter(sides or rooms))!r}, not by its number')
    if bad := [rooms[p]["room"] for p, n in x.items() if p in rooms and n != NOT_HOME]:
        raise Refused(f"{at}, room {bad[0]}: of a room it can only be said that it is {NOT_HOME!r}")


def _rooms(rooms: Mapping[str, Mapping], out: Collection[str]) -> PartSaid | None:
    """Those that are not of this home, and the others that the person was shown."""
    gone, here = (tuple(tuple(r["at"]) for p, r in rooms.items() if (p in out) is is_out) for is_out in (True, False))
    return PartSaid(gone, here) if out else None


def _part(n: object, side: Mapping, at: str) -> float | None:
    if n == ALL:
        return None
    where = f"{at}, side {side['side']}"
    if isinstance(n, bool) or not isinstance(n, int | float):
        raise Refused(f"{where}: {n!r} is not {ALL!r} or a number of metres")
    if not 0 < n < side["long_m"]:
        raise Refused(f"{where}: {n:g} m is not a part of its {side['long_m']:.2f} m. All of it is {ALL!r}")
    return float(n)


def typed(got: Mapping, said: SharedSaid | None, question: Mapping) -> str:
    """For the draft's first sheet: what a person typed for a floor. Nothing where nothing was."""
    if said is None:
        return ""
    join, off = ([f"side {n}{'' if much is None else f', {much:g} m of it'}" for _, n, much in of or ()] for of in (said.sides, said.not_home))
    off += [r["called"] for r in question.get("rooms", ()) if r["place"] in got["shared"]] if said.rooms else []
    told = f" You typed which sides join a neighbour's house: {'; '.join(join) or NONE}." if said.sides is not None else ""
    return told + (f" Not of this home, as you said: {'; '.join(off)}. It is on the sheet 'Not in this draft'." if off else "")


def _onto(lines: list[li.Line], st: str, m: BimModel, said: SharedSaid) -> list[li.Line]:
    """Each length of the outside walls of this floor in its parts."""
    return [y for x in lines for y in (parted(x, m, said) if x.item in li.PARTED and x.storey == st else [x])]


QUESTION = FloorQuestion(
    "shared", ("sides", "rooms"), how=HOW, seen=lambda h, st: {"sides": seen(h.model, st), "rooms": part.seen(h, st)},
    asked=lambda seen_, at: asked(seen_, at.not_yours), words=lambda question, _: words(question),
    taken=lambda got, question, at: taken(got, at.floor, question), typed=typed, onto_lines=_onto)

__all__ = ["ASK", "HOW", "QUESTION", "asked", "seen", "taken", "typed", "words"]
