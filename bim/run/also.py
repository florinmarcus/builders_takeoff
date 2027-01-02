"""The other open questions that stand beside the one a person is asked at the third stop, so that one answer can also serve the places it is true of (W1.523;
design: architecture/design/run-also.md). The session says by id which; code only lists them, and takes nothing by itself."""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

from bim.joblist import questions as qs
from bim.joblist.answers import Work
from bim.joblist.doubts import Doubt
from bim.joblist.lines import TOTAL, Line
from bim.run.gates import Refused
from bim.run.money import BIG, SMALL, Asked

HOW = ('Where the answer to this question also answers one of "also_open", the answer may hold "also": a list of {"id", "choice": one of its own keys, '
       '"why": in one plain sentence, what makes it the same}. Where that choice says "needs_yes", show the person all of those at once, on the pictures '
       'also-1.png ... (a question of a whole floor is on none), and add "person_said_yes": true only once they have said yes. Which to carry: '
       'bim/run/prompts/also.v1.md. Ask again where you are not sure.')
FREE = (qs.SETTLES, qs.KEPT)              # an answer that takes nothing off, adds nothing and changes nothing


class Beside(NamedTuple):
    """One place of another open question. `id`: what the session names it by, and the number on the picture."""
    id: str
    of: Asked
    place: str


def still_open(left: Sequence[Asked], now: Asked) -> list[Beside]:
    """Every place of the other big and medium questions, the dearest first."""
    places = [(x, p) for x in left if x is not now and x.size != SMALL for p in x.places]
    return [Beside(f"a{n}", x, p) for n, (x, p) in enumerate(places, 1)]


def needs_yes(x: Asked, choice: qs.Choice) -> bool:
    """Whether the person must say yes before this answer is carried to a place of this question."""
    return choice.key != qs.UNKNOWN and (x.size == BIG or choice.does not in FREE)


def asked(beside: Sequence[Beside], keys: Mapping[str, str]) -> dict:
    """What the question's file says of them. `keys`: the mark of each floor's reading. An answer that asks "how many m2?" next is not
    among those a place can take from another: that place is asked itself."""
    def one(b: Beside) -> dict:
        spots = [s for s in b.of.spots if s.place == b.place]
        floors = list(dict.fromkeys(s.storey for s in spots))
        return {"id": b.id, "place": b.place, "question": b.of.question, "size": b.of.size, "floors": floors, "text": b.of.text,
                "says": list(dict.fromkeys(s.text for s in spots)),
                "choices": [{"key": c.key, "words": c.words, "then": qs.THEN[c.does], "needs_yes": needs_yes(b.of, c)}
                            for c in b.of.choices if not (c.takes_m2 and any(s.most_m2 is not None or s.rooms_m2 for s in spots))],
                "stands_on": {s: keys[s] for s in b.of.storeys if s in floors}}
    return {"also_open": [one(b) for b in beside], "how_to_carry": HOW} if beside else {}


class Carried(NamedTuple):
    """An answer carried to one more place. `of`: what the question's file says of that place; `at`: the question the person answered, and its floors."""
    of: Mapping
    choice: str
    why: str
    at: str

    @property
    def place(self) -> str:
        return self.of["place"]


def taken(also: object, q: Mapping, said: Mapping[str, str], given: Mapping[str, str]) -> list[Carried]:
    """What an answer carries to other places. `q`: the question's file; `said`: the choice at each of its own places;
    `given`: every place answered before. One that cannot be taken is refused, and nothing of the whole answer is kept."""
    where, open_, out = "the third stop, also", {x["id"]: x for x in q.get("also_open", ())}, []
    asks, mark, _ = q.get("asks", q["text"]).partition("?")
    at = f'"{asks}{mark}"' + (f" ({', '.join(q['stands_on'])})" if q["stands_on"] else "")
    if not isinstance(also, list) or not all(isinstance(x, Mapping) for x in also):
        raise Refused(f'{where}: it must be a list, each with "id", "choice" and "why"')
    if also and set(said.values()) <= {qs.UNKNOWN}:
        raise Refused(f"{where}: \"I don't know\" answers no other place")
    for x in also:
        if lost := sorted(set(x) - {"id", "choice", "why", "person_said_yes"}):
            raise Refused(f"{where}: it may not hold {', '.join(map(repr, lost))}")
        if (of := open_.get(i := x.get("id")) if isinstance(x.get("id"), str) else None) is None:
            raise Refused(f"{where}: {x.get('id')!r} is not one of the open questions beside this one")
        if of["place"] in given or i in {y.of["id"] for y in out}:
            raise Refused(f"{where}: {i} has an answer already")
        c = next((c for c in of["choices"] if c["key"] == x.get("choice") != qs.UNKNOWN), None)
        if c is None:
            keys = ", ".join(c["key"] for c in of["choices"] if c["key"] != qs.UNKNOWN)
            raise Refused(f"{where}: {x.get('choice')!r} is no answer that can be carried to {i}; they are {keys}")
        if not isinstance(why := x.get("why"), str) or not why.strip():
            raise Refused(f"{where}: {i} does not say why it is the same")
        if c["needs_yes"] and x.get("person_said_yes") is not True:
            raise Refused(f"{where}: {i}, \"{c['words']}\", changes the list, so the person must say yes to it first")
        out.append(Carried(of, c["key"], " ".join(why.split()).rstrip("."), at))
    return out


def told(works: Sequence[Work], carried: Sequence[Carried]) -> list[str]:
    """Writes on each doubt that was answered through another, and on each line it reaches, where the answer came from and why; what the draft's first
    sheet says of them."""
    of = {x.place: x for x in carried}

    def more(d: Doubt) -> Doubt:
        if not d.answer or not (x := of.get(d.place)):
            return d
        return replace(d, answer=f"{d.answer}, as you answered {x.at}: {x.why}", found=d.found and f"by your answer to {x.at}, as {x.why}: {d.found}")
    for w in works:
        w.both[0].doubts[:] = map(more, w.both[0].doubts)
        w.lines[:] = [_line(x, more) for x in w.lines]
    n = len(of)
    return [f"{n} place{' was' if n == 1 else 's were'} answered through another: see 'Your answers'."] if n else []


def _line(x: Line, more: Callable[[Doubt], Doubt]) -> Line:
    """A line with that on its doubts and in its own words. What another doubt on it says in the same words stays. A total's words name its own doubts
    alone, never its rooms'."""
    now, how = {d: more(d) for d in (*x.doubts, *x.own)}, x.how
    its = {d: now[d] for d in (x.own if x.what == TOTAL else now)}
    same = {d.found for d, new in its.items() if d == new}
    for found in dict.fromkeys(d.found for d, new in its.items() if d != new and d.found):
        said = "; ".join(dict.fromkeys(new.found for d, new in its.items() if d != new and d.found == found))
        at = re.search(rf"; {re.escape(found)}(?=;|$)", how)
        how = f"{how}; {said}" if found in same or not at else f"{how[:at.start()]}; {said}{how[at.end():]}"
    return replace(x, doubts=tuple(now[d] for d in x.doubts), own=tuple(now[d] for d in x.own), how=how)


def picture(floor: int | str) -> str:
    """The name of a floor's picture of them, beside the question's own. By number: a floor's name may hold what no file name may."""
    return f"also-{floor}.png"


def draw(beside: Sequence[Beside], floors: Sequence[str], show: Callable[[str, list[Beside], Path], None], folder: Path) -> None:
    """A picture for each floor that has one of them, each place marked with its id."""
    for old in folder.glob(picture("*")):
        if old.stem.removeprefix(Path(picture("")).stem).isdigit():               # not the passing file of another start of the same run,
            old.unlink(missing_ok=True)                       # which may be here at the same moment
    for n, name in enumerate(floors, 1):
        if on := [b for b in beside if any(s.place == b.place and s.storey == name for s in b.of.spots)]:
            show(name, on, folder / picture(n))


__all__ = ["Beside", "Carried", "asked", "draw", "needs_yes", "picture", "still_open", "taken", "told"]
