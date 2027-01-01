"""The second stop asks how high the ceiling of a floor is, and takes the height (W1.518; design: architecture/design/run.md, "How high the ceiling is").
What follows from it the list works out (`bim/joblist/height_said.py`)."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence

from bim.bimmodel.room_rules import ROOM_H_M
from bim.joblist import questions as qs
from bim.joblist.answers import Answer, Work
from bim.joblist.height_said import HeightSaid
from bim.run import gates, listing
from bim.run.gates import Floor, Refused

ASK = (" How high is the ceiling on this floor, and do the inside walls stop at it? If some rooms are higher or lower, name them. "
       "If you do not know, say so.")
# for the one who writes the answer file, never read out to a person
HOW = ('With "yes" the answer may hold "height": "ceiling_m": metres, of most rooms, or "unknown"; "walls_stop": "yes", "no" or "unknown"; and "rooms": '
       'those that differ, by their names in the question\'s "height", each with metres or "unknown".')
UNKNOWN, STOPS = "unknown", {"yes": True, "no": False, "unknown": None}
THERE = {True: "The inside walls stop there.", False: "The inside walls do not stop there.", None: "Whether the inside walls stop there is not known."}
NEEDED_BY = {"Inside walls", "Wall finishes"}                 # the kinds of work whose areas need it


def asked(seen: Mapping, not_yours: Collection[str]) -> dict:
    """What the question file holds for it: the rooms by name. Empty: it is not asked."""
    return {} if set(not_yours) >= NEEDED_BY else {"height": seen.get("height") or {"rooms": {}}}


def taken(got: Mapping, floor: str, question: Mapping) -> HeightSaid | None:
    """The height in an answer of the second stop. None: none was given. One that cannot be is refused, and nothing of the answer is kept."""
    if (x := got.get("height")) is None or not question:
        return None
    at, rooms = f"the second stop, {floor}, height", question["height"]["rooms"]
    if not isinstance(x, Mapping):
        raise Refused(f"{at}: {x!r} is no answer")
    if lost := sorted(set(x) - {"ceiling_m", "walls_stop", "rooms"}):
        raise Refused(f"{at}: it may not hold {', '.join(map(repr, lost))}")
    stops, own = x.get("walls_stop", UNKNOWN), x.get("rooms") or {}
    if not isinstance(stops, str) or stops not in STOPS:
        raise Refused(f"{at}: walls_stop is 'yes', 'no' or 'unknown'")
    if not isinstance(own, Mapping):
        raise Refused(f"{at}: rooms names each room that differs, with its height")
    if other := [name for name in own if name not in rooms]:
        raise Refused(f"{at}: {other[0]!r} is no room of this floor. They are {', '.join(rooms)}")
    number = _metres(x.get("ceiling_m", UNKNOWN), at)
    each = tuple((tuple(rooms[name]), _metres(n, f"{at}, {name}")) for name, n in own.items())
    if number is None and not any(n for _, n in each):
        return None
    return HeightSaid(number, STOPS[stops], gates.when(got, f"the second stop, {floor}", "with the height"), each)


def typed(got: Mapping, said: HeightSaid | None) -> str:
    """For the draft's first sheet: the heights that a person typed for a floor, in their own words (W1.537). Nothing where none was."""
    if said is None:
        return ""
    def high(n: object) -> str:
        return "not known" if n in (None, UNKNOWN) else f"{n:g} m"
    own = [f"{name} {high(n)}" for name, n in (got["height"].get("rooms") or {}).items()]
    return f" You typed its ceiling height: {'; '.join((high(said.number), *own))}. {THERE[said.stops]}"


def _metres(n: object, at: str) -> float | None:
    """Metres that a room can be high, by the BIM model's own limits."""
    if n == UNKNOWN:
        return None
    lo, hi = ROOM_H_M
    if isinstance(n, bool) or not isinstance(n, int | float):
        raise Refused(f"{at}: {n!r} is not a number of metres, or 'unknown'")
    if not lo <= n <= hi:
        raise Refused(f"{at}: {n:g} m is no ceiling height: from floor to ceiling a room is {lo:g} to {hi:g} m. Give it in metres, as 2.4")
    return float(n)


def on_the_walls(storeys: Sequence[listing.Storey], works: list[Work], answers: list[list[Answer]], given: dict[str, str],
                 floors: Iterable[Floor]) -> list[Work]:
    """The list with what was said of the inside walls as the answer to its own question, so that nobody is asked twice. It adds that to `answers` and
    `given`. With no height given: the list as it is."""
    word = {f.name: "yes" if f.height.stops else UNKNOWN for f in floors if f.height and f.height.stops is not False}
    said = {}
    for w, mine in zip(works, answers, strict=True):
        for q in (q for q in w.open if q.id in qs.SAME_FACT):
            if on := {s.place: word[s.storey] for s in q.spots if s.storey in word}:
                mine.append(Answer(q.id, on))
                said |= on
    given |= said
    return listing.works(storeys, given) if said else works


__all__ = ["ASK", "HOW", "asked", "on_the_walls", "taken", "typed"]
