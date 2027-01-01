"""The stops ask whether inside walls are priced by type, once, and after a yes which type each one is (W1.546; design:
architecture/design/wall-types.md). What follows from it stands in `bim/joblist/wall_types.py`."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Protocol

from bim.bimmodel.type_said import MADE, NOT_GIVEN, plain
from bim.joblist.wall_types import TypesSaid, runs_of
from bim.run import gates
from bim.run.gates import Floor, Refused
from bim.run.question import FloorQuestion

FIRST_ASK = " Do you price inside walls by type?"
# for the one who writes the answer file, never read out to a person
FIRST_HOW = '"by_type": true where inside walls are priced by type. Left out, nothing more is asked of it.'
ASK = (" Which type is each inside wall? Give each type with the numbers of its walls on the second picture, and if you know it whether it is framed, or brick "
       "or block. We do not read the types, and the plan may not show them. A wall that you leave out is listed with its type not given.")
LARGE = " There are {} inside walls on this floor, so that picture is drawn twice as large."
HOW = ('With "yes" the answer may hold "types": by the name of each type "walls": the "place" of each of its walls in the question\'s "inside_walls", not its '
       'number; and, if it is said, "made": "framed" or "brick or block".')
class Looked(Protocol):
    """A floor after its second stop."""
    floor: Floor


KIND, PICTURE, MANY = "Inside walls", "walls.png", 40
NOTE = "Inside walls are listed by type, floor by floor: one name may mean two walls on two floors, so no type is added up over the house."


def wanted(got: Mapping, not_yours: Collection[str]) -> bool:
    """Whether the answer of the first stop says so. Never where the inside walls are not the person's work."""
    if not isinstance(x := got.get("by_type", False), bool):
        raise Refused(f"the first stop, by_type: {x!r} is not true or false")
    return x and KIND not in not_yours


def asked(seen: Mapping, is_wanted: bool) -> dict:
    """What the question file holds for it: each straight run with its number, which goes on from those of the outside sides. Empty: it is not asked."""
    if not is_wanted or not seen.get("inside_walls"):
        return {}
    return {"inside_walls": [{"wall": n, **x} for n, x in enumerate(seen["inside_walls"], 1 + len(seen.get("sides") or ()))], "walls_picture": PICTURE}


def words(question: Mapping) -> str:
    if not question:
        return ""
    n = len(question["inside_walls"])
    return ASK + LARGE.format(n) * (n > MANY)


def taken(got: Mapping, floor: str, question: Mapping) -> TypesSaid | None:
    """The types in an answer of the second stop. None: none was given. One that cannot be is refused, and nothing of the answer is kept. A refusal goes into
    the status file, so it never says a type's name, which is the person's own: a type goes by its place in the answer."""
    if (x := got.get("types")) is None:
        return None
    at = f"the second stop, {floor}, types"
    if not question:
        raise Refused(f"{at}: no type was asked for here. Inside walls are asked about where the first stop's answer has "
                      '"by_type": true, and the floor has any')
    runs = {w["place"]: w for w in question["inside_walls"]}
    when = gates.when(got, f"the second stop, {floor}", "with the types")
    if not isinstance(x, Mapping) or not x:
        raise Refused(f"{at}: that is no answer. It is each type by its name, with its walls")
    out: list[tuple[str, str, tuple[str, ...]]] = []
    names: dict[str, int] = {}
    whose: dict[str, int] = {}
    for n, (raw, its) in enumerate(x.items(), 1):
        name = " ".join(raw.split())
        if not name:
            raise Refused(f"{at}: type {n} has no name")
        if plain(name) == plain(NOT_GIVEN):
            raise Refused(f"{at}: type {n} can not have that name. The walls you leave out are called so")
        if other := names.get(plain(name)):
            raise Refused(f"{at}: the names of types {other} and {n} differ in capitals or spaces alone. "
                          "Write one type in one way, or give one of them another name")
        names[plain(name)] = n
        out.append((name, *_one(its, f"{at}, type {n}", runs, whose, n)))
    return TypesSaid(when, tuple(out))


def _one(its: object, at: str, runs: Mapping[str, Mapping], whose: dict[str, int], n: int) -> tuple[str, tuple[str, ...]]:
    """What a type is made of, and its walls. `whose`: the type that each place has already."""
    if not isinstance(its, Mapping) or not isinstance(places := its.get("walls"), list) or not places:
        raise Refused(f"{at}: it has no walls. Give the place of each, or leave the type out")
    if set(its) - {"walls", "made"}:
        raise Refused(f"{at}: it holds no more than walls and made")
    if (made := its.get("made", "")) not in ("", *MADE):
        raise Refused(f"{at}: what it is made of is {' or '.join(map(repr, MADE))}, or left out")
    for p in places:
        if not isinstance(p, str) or p not in runs:
            raise Refused(f"{at}: one of its walls is no inside wall of this floor. "
                          f'A wall goes by its "place" in the question, as {next(iter(runs))!r}, not by its number')
        if p in whose:
            raise Refused(f"{at}: wall {runs[p]['wall']} has type {whose[p]} already")
        whose[p] = n
    return made, tuple(i for p in places for i in runs[p]["walls"])


def typed(said: TypesSaid | None, question: Mapping) -> str:
    """For the draft's first sheet: what a person typed for a floor. Nothing where nothing was."""
    if said is None:
        return ""
    given = {i for *_, walls in said.types for i in walls}
    left = sum(not given & set(x["walls"]) for x in question["inside_walls"])
    of = "; ".join(f"{name}{made and f', {made}'}" for name, made, _ in said.types)
    return f" You typed the types of its inside walls: {of}." + f" {left} of its {len(question['inside_walls'])} inside walls have no type given." * bool(left)


def notes(looked: Iterable[Looked]) -> Sequence[str]:
    """Once for the job."""
    return [NOTE] if any(x.floor.told.get("types") for x in looked) else []



def _read(x: Mapping) -> TypesSaid:
    """As `house.json` has it."""
    return TypesSaid(x["when"], tuple((name, made, tuple(walls)) for name, made, walls in x["types"]))


QUESTION = FloorQuestion(
    "types", ("inside_walls",), how=HOW, seen=lambda h, st: {"inside_walls": runs_of(h, st)},
    asked=lambda seen_, at: asked(seen_, wanted(at.first, at.not_yours)), words=lambda question, _: words(question),
    taken=lambda got, question, at: taken(got, at.floor, question), typed=lambda _, said, question: typed(said, question),
    into_reading=lambda r, said: replace(r, types=said), read=_read)

__all__ = ["FIRST_ASK", "FIRST_HOW", "HOW", "MANY", "PICTURE", "QUESTION", "asked", "notes", "taken", "typed", "wanted", "words"]
