"""The second stop asks what a person's work is on the floors and ceilings of an altered house, where the old house stands (W1.569; design:
architecture/design/old-work.md). What follows from it stands in `bim/joblist/scope.py`, the one cut."""
from __future__ import annotations

from collections.abc import Collection, Mapping

from bim.joblist import lines as li
from bim.joblist.old_work import KINDS, NEW, WHAT, WorkSaid
from bim.run import gates, part
from bim.run.gates import Refused
from bim.run.question import AtFloor, FloorQuestion

ITEMS = {"ceiling": li.CEILING, "floor": li.FLOOR}            # in the order they are asked: more hangs on a ceiling
OF = {"ceiling": "Ceilings", "floor": "Floors"}               # the kind of work each belongs to, as the first stop names it
ASK = " What is your work here, where the old house stands?"
EACH = {"ceiling": " Of the ceiling: all new, hung or fixed under the old one; a new finish on what is there; it stays as it is; or it differs by room?",
        "floor": " Of the floor: all new; a new finish on what is there; it stays as it is; or it differs by room?"}
ROOMS = (" One answer for all of it counts for every room on the picture, a new room too. So where any room is new, answer room by room, by the numbers on the "
         "picture. If you do not know, say so.")
# for the one who writes the answer file, never read out to a person
HOW = ('With "yes" the answer may hold "old_work": {"ceiling": ..., "floor": ...}, each "new", "finish" (a new finish on what is there), "stays" or '
       '"unknown", for every room, a new one too; or, where it differs by room or a room is new, one of these for each room, by its "place" in the '
       'question\'s "rooms", not its number. A whole answer: {"says": "yes", "old_work": {"ceiling": "finish", "floor": {"12.40 m2 at 3.10;2.05": "stays"}}, '
       '"shown": "...", "answered": "..."}.')
UNKNOWN = "unknown"
WORDS = {**WHAT, NEW: "all new"}


def asked(seen: Mapping, at: AtFloor) -> dict:
    """What the question file holds for it: the rooms with their numbers, and what of them is asked about. Empty: it is not asked."""
    on = [x for x in ITEMS if OF[x] not in at.not_yours]
    rooms = part.numbered(seen)
    return {**rooms, "work_on": on} if on and rooms and not at.all_new else {}


def words(question: Mapping) -> str:
    return ASK + "".join(EACH[x] for x in question["work_on"]) + ROOMS if question else ""


def taken(got: Mapping, floor: str, question: Mapping) -> WorkSaid | None:
    """What the work is, in an answer of the second stop. None: nothing was said of it. One that cannot be is refused, and nothing of the answer is kept."""
    if (x := got.get("old_work")) is None:
        return None
    at = f"the second stop, {floor}, old_work"
    if not question:
        raise Refused(f"{at}: it was not asked here. It is asked where the job alters an old house, and the floor has rooms")
    when = gates.when(got, f"the second stop, {floor}", "with the work on the old house")
    if not isinstance(x, Mapping) or not x:
        raise Refused(f"{at}: {_told_as(x)} is no answer. It is what the work is on the ceiling, on the floor, or on both")
    if set(x) - {*ITEMS}:
        raise Refused(f"{at}: it speaks of the ceiling and the floor alone")
    if out := [k for k in x if k not in question["work_on"]]:
        raise Refused(f"{at}: the {out[0]} was not asked about, as it is not your work")
    by = {ITEMS[k]: _one(x[k], question["rooms"], f"{at}, {k}") for k in ITEMS if k in x}
    by = {item: said for item, said in by.items() if (said if isinstance(said, str) else any(kind for _, kind in said))}
    return WorkSaid(when, by) if by else None


def _one(x: object, rooms: Collection[Mapping], at: str) -> str | tuple:
    """Of the ceiling or of the floor: for all of it, or a place in each room shown with what was said of it."""
    if not isinstance(x, Mapping):
        return _kind(x, at)
    numbers = {r["place"]: r["room"] for r in rooms}
    if not x:
        raise Refused(f"{at}: that is no answer. It is one of {', '.join(map(repr, KINDS))}, or one of them for each room")
    if lost := [p for p in x if p not in numbers]:
        raise Refused(f"{at}: {part.shown(lost[0])} is no room of this floor. A room goes by its \"place\" in the question, as {next(iter(numbers))!r}, "
                      "not by its number or name")
    said = {p: _kind(kind, f"{at}, room {numbers[p]}") for p, kind in x.items()}
    return tuple((tuple(r["at"]), said.get(r["place"], "")) for r in rooms)


def _kind(x: object, at: str) -> str:
    if x not in [*KINDS, UNKNOWN]:
        raise Refused(f"{at}: {_told_as(x)} is no answer. It is one of {', '.join(map(repr, (*KINDS, UNKNOWN)))}")
    return "" if x == UNKNOWN else str(x)


def _told_as(x: object) -> str:
    """What was written, as a refusal may say it: that goes into the status file, and a room's name, or other words off a sheet, do not (`part.shown`)."""
    return repr(x) if isinstance(x, str) and x in WORDS else part.shown(x)


def typed(said: WorkSaid | None, question: Mapping) -> str:
    """For the draft's first sheet: what a person said of it, and of what nobody did. Nothing where it was not asked."""
    if not question:
        return ""
    by = said.by if said else {}
    told = [f"its {x}{_told(by[ITEMS[x]], question['rooms'])}" for x in question["work_on"] if ITEMS[x] in by]
    left = [f"its {x}" for x in question["work_on"] if ITEMS[x] not in by]
    return (f" Your work where the old house stands, as you said: {'; '.join(told)}." if told else "") + (
        f" Nobody said what your work is on {' and '.join(left)} where the old house stands: all of it is counted as new work, in doubt." if left else "")


def _told(said: str | tuple, rooms: Collection[Mapping]) -> str:
    if isinstance(said, str):
        return f": {WORDS[said]}{'' if said == NEW else ', every room of it, a new one too'}"
    called = {kind: [r["called"] for r, (_, x) in zip(rooms, said, strict=True) if x == kind] for kind in KINDS}
    left = [r["called"] for r, (_, x) in zip(rooms, said, strict=True) if not x]
    told = [f"{WORDS[kind]} in {', '.join(of)}" for kind, of in called.items() if of]
    told += [f"nobody said of {', '.join(left)}: what this draft counts of them is counted as new work, in doubt"] if left else []
    return f", by room: {'; '.join(told)}"


QUESTION = FloorQuestion(
    "old_work", ("rooms", "work_on"), how=HOW, seen=lambda h, st: {"rooms": part.seen(h, st)}, asked=asked, words=lambda question, _: words(question),
    taken=lambda got, question, at: taken(got, at.floor, question), typed=lambda _, said, question: typed(said, question))

__all__ = ["ASK", "HOW", "QUESTION", "asked", "taken", "typed", "words"]
