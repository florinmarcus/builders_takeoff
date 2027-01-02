"""The stops ask whether only a part of the job is theirs, once, and after a yes which rooms of each floor are not (W1.543; design:
architecture/design/part-of-a-job.md). The cut that follows from it is `bim/joblist/scope.py`, and the words of the draft `bim/run/theirs.py`."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from bim.joblist import floor_said as fs
from bim.joblist.held import Held, is_listed
from bim.joblist.scope import PartSaid, place
from bim.run.gates import Floor, Refused
from bim.run.question import FloorQuestion

FIRST_ASK = " Is the whole job yours, or only a part of it? If only a part: which floors are not yours? Which rooms are not is asked at the second stop."
# for the one who writes the answer file, never read out to a person
FIRST_HOW = ('"only_a_part": true where only a part of the job is theirs; then "not_my_floors" may hold the names of the floors that are not: they are not '
             'read. Left out, all of it is theirs.')
ASK = " Which rooms on this floor are not yours? Give the numbers on the picture, or say none."
HOW = ('With "yes" the answer may hold "not_mine": "none"; or a list, the "place" of each room that is not theirs, as the question\'s "rooms" have it, not its '
       'number.')
NONE = "none"
NONE_LEFT_OUT = "You said that only a part of this job is yours, and no floor and no room was left out: these numbers are of the WHOLE job."
NOT_THEIRS = "You said at the first stop that this floor is not your work. It was not read."


def not_my_floors(got: Mapping, floors: Sequence[Floor]) -> tuple[str, ...] | None:
    """The floors that the answer of the first stop says are not theirs. None: the whole job is theirs, and no room is asked about."""
    at, part, out = "the first stop", got.get("only_a_part", False), got.get("not_my_floors", [])
    if not isinstance(part, bool):
        raise Refused(f"{at}, only_a_part: {part!r} is not true or false")
    if not isinstance(out, list):
        raise Refused(f"{at}, not_my_floors: it must be a list of the floors' names")
    if out and not part:
        raise Refused(f"{at}: not_my_floors names floors, and only_a_part is not true")
    if lost := [x for x in out if x not in [f.name for f in floors]]:
        raise Refused(f"{at}, not_my_floors: {lost[0]!r} is no floor of this answer; they are {', '.join(f.name for f in floors)}")
    if len(set(out)) == len(floors):
        raise Refused(f"{at}, not_my_floors: it names every floor, so nothing is left to measure")
    return tuple(out) if part else None


def seen(h: Held, st: str) -> list[dict]:
    """The rooms of the floor that are listed, from the top of the plan down: each with its place, by which an answer names it."""
    rooms = [(r, place(r)) for r in h.model.rooms.values() if r.storey == st and is_listed(r)]
    return [{"place": fs.place_of(r), "called": fs.called(r), "at": list(at)} for r, at in sorted(rooms, key=lambda x: (-round(x[1][1]), x[1][0]))]


def asked(seen_: Mapping, only_a_part: bool) -> dict:
    """What the question file holds for it: each room with its number. Empty: it is not asked."""
    return numbered(seen_) if only_a_part else {}


def numbered(seen_: Mapping) -> dict:
    """The rooms with their numbers on the picture, for each question that speaks of rooms: the one place that gives them."""
    return {"rooms": [{"room": n, **x} for n, x in enumerate(seen_["rooms"], 1)]} if seen_.get("rooms") else {}


def taken(got: Mapping, floor: str, question: Mapping) -> PartSaid | None:
    """The rooms that are not theirs, in an answer of the second stop. None: nothing was said of them. One that cannot be is refused, and nothing of the
    answer is kept."""
    if (x := got.get("not_mine")) is None:
        return None
    at = f"the second stop, {floor}, not_mine"
    if not question:
        raise Refused(f"{at}: no room was asked about here. Rooms are asked about where the first stop's answer has "
                      '"only_a_part": true, and the floor has any')
    rooms = {r["place"]: tuple(r["at"]) for r in question["rooms"]}
    if x != NONE and (not isinstance(x, list) or not x):
        raise Refused(f"{at}: {shown(x)} is no answer. It is {NONE!r}, or a list with the place of each room that is not theirs")
    out = [] if x == NONE else x
    if lost := [p for p in out if not isinstance(p, str) or p not in rooms]:
        raise Refused(f"{at}: {shown(lost[0])} is no room of this floor. A room goes by its \"place\" in the question, as {next(iter(rooms))!r}, "
                      "not by its number or name")
    return PartSaid(tuple(at_ for p, at_ in rooms.items() if p in out), tuple(at_ for p, at_ in rooms.items() if p not in out))


def shown(x: object) -> str:
    """What was written for a room, as a refusal may say it: one goes into the status file, and a room's name does not."""
    return repr(x) if isinstance(x, int) or isinstance(x, str) and (x.isdigit() or fs.PLACE.fullmatch(x)) else "what stands there"


def typed(got: Mapping, said: PartSaid | None, question: Mapping) -> str:
    """For the draft's first sheet: what a person said of the rooms of a floor. Nothing where they were not asked about."""
    if not question:
        return ""
    if said is None:
        return " Nobody said which of its rooms are not yours, so all of them are taken as yours."
    if not said.others:
        return " You said that all its rooms are yours."
    return f" Not your work here, as you said: {'; '.join(r['called'] for r in question['rooms'] if r['place'] in got['not_mine'])}."


def notes(floors: Collection[str] | None, said: Mapping[str, PartSaid], in_no_room: Mapping[str, str] | None = None) -> list[str]:
    """Once for the job, where only a part of it is theirs. `said`: of each floor. One where no room is theirs is out whole, and is named, so that one who
    does the outside alone sees it. `in_no_room`: by floor, the sizes of what is there in no room: that may be their part (W1.587)."""
    if floors is None:
        return []
    if not (parts := {st: p for st, p in said.items() if p.others}) and not floors:
        return [NONE_LEFT_OUT]
    rough = {st: m2 for st, m2 in (in_no_room or {}).items() if st in parts and not parts[st].theirs}
    whole, rooms = (", ".join(st for st, p in parts.items() if bool(p.theirs) == some and st not in rough) for some in (False, True))
    out = ["ONLY YOUR PART of this job is in the numbers, as you said at the stops."]
    if floors:
        out.append(f"Not your work, and not read, so its amounts are not known: {', '.join(floors)}.")
    if whole:
        out.append(f"No room is yours on: {whole}. So its outside walls are not in your part either: they are on the sheet 'Not in this draft'.")
    out += [f"On {st} none of the rooms we found is yours, but {m2} there is in no room and may be yours: measure it by hand. "
            f"The outside walls of {st} are on the sheet 'Not in this draft'." for st, m2 in rough.items()]
    if rooms:
        out.append(f"Some rooms are not yours on: {rooms}. Their amounts are on the sheet 'Not in this draft'.")
    return [" ".join(out)]


QUESTION = FloorQuestion(
    "not_mine", ("rooms",), how=HOW, seen=lambda h, st: {"rooms": seen(h, st)}, asked=lambda seen_, at: asked(seen_, bool(at.first.get("only_a_part"))),
    words=lambda question, _: ASK * bool(question), taken=lambda got, question, at: taken(got, at.floor, question), typed=typed)

__all__ = ["ASK", "FIRST_ASK", "FIRST_HOW", "HOW", "NOT_THEIRS", "QUESTION", "asked", "not_my_floors", "notes", "numbered", "seen", "shown", "taken", "typed"]
