"""The answers given at the third stop, put into the list one after the other, as far as each still holds (design: architecture/design/run.md, "Which doubts";
architecture/design/run-also.md)."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from bim.joblist import answers as an
from bim.joblist import questions as qs
from bim.run import also, height_on_walls, how_many, listing, money
from bim.run import job as jb
from bim.run.gates import Floor, Refused, doubt
from bim.run.listing import Storey


class Said:
    """The list with the answers taken so far. `keys`: the mark of each floor that is measured; `first`: what was answered before this stop.
    `given`: the choice at every place; `carried`: those that came through another answer."""

    def __init__(self, storeys: Sequence[Storey], first: Sequence[an.Answer], keys: Mapping[str, str], floors: Collection[Floor]) -> None:
        self.storeys, self.keys, self.m2, self.notes, self.carried = storeys, keys, {}, [], []
        self.given = {p: c for a in first for p, c in a.spots.items()}
        works = listing.works(storeys, self.given)
        self.answers: list[list[an.Answer]] = [list(first) for _ in works]
        self.works = height_on_walls.on_the_walls(storeys, works, self.answers, self.given, floors)

    def take(self, name: str, q: Mapping, got: Mapping, job_said: bool) -> None:
        """One answer file, with what it carries. `q`: its question's file, `name` its folder; `job_said`: a person said what the job is.
        One that cannot be taken is refused, and stops the run."""
        choice = doubt(got, q["places"], [c["key"] for c in q["choices"]])
        if twice := [x for x in self.carried if x.place in q["places"]]:
            raise Refused(f"the third stop: {name} answers \"{twice[0].of['text']}\" itself, and another answer carries to the same place: "
                          'take that out of its "also"')
        others = also.taken(got.get("also", []), q, choice, self.given)
        if job_said and q["question"] == jb.STATUS:           # of a run begun before the job was asked first
            self.notes.append(f"An earlier answer at the third stop to \"{q['text']}\" is not used: what was said the job is takes its place.")
        elif self._put(q, choice, got.get("m2")):             # one that holds no more carries nothing
            for x in others:
                self._carry(x)

    def _carry(self, x: also.Carried) -> None:
        if self.given.get(x.place, x.choice) != x.choice:
            raise Refused(f"the third stop, also: {x.of['id']} is the same fact as the question itself, and has another answer there")
        if x.place not in self.given and self._put({**x.of, "places": [x.place]}, {x.place: x.choice}, None):
            self.carried.append(x)

    def _put(self, q: Mapping, choice: dict[str, str], m2: object) -> bool:
        """Into the list, as far as it still holds; whether any of it does."""
        old, on, choice = _still(q, choice, self.keys, self.works)
        much = how_many.taken(m2, q["places"], on, self.works)
        if old or not any(on):
            self.notes.append(_not_used(q, old))
        if not any(on):
            return False
        self.m2 |= much
        for of, new in zip(self.answers, how_many.answers(q["question"], on, much), strict=True):
            of += new
        for of, more in zip(self.answers, money.follow(self.works, choice | self.given), strict=True):          # the same fact in other words
            of += [an.Answer("reader", more)] if more else []
            choice = choice | more
        self.given |= choice
        self.works = listing.works(self.storeys, self.given, self.m2)
        return True


def _still(q: Mapping, choice: dict[str, str], keys: Mapping[str, str], works: Sequence[an.Work]) -> tuple[set[str], list[dict[str, str]], dict[str, str]]:
    """What of an answer of gate 3 holds: the floors whose reading it was not given on, its places that are still asked in each part of the list, and
    all that it says from here on. Its places on the other floors stand (W1.519). `keys`: the mark of each floor that is measured."""
    old = {s for s, k in q["stands_on"].items() if keys.get(s) != k}
    on = [{p: c for p, c in choice.items() if _offers(w, q["question"], p, c, old)} for w in works]
    return old, on, {p: c for a in on for p, c in a.items()} if old else choice


def _not_used(q: Mapping, old: Collection[str]) -> str:
    why = "its floor was read again or is not measured" if old else "nothing asks it any more"
    floors = ", ".join(s for s in q["stands_on"] if s in old or not old)
    return " ".join((f"An answer at the third stop was not used, as {why}:", q.get("asks", q["text"]), *([f"{floors}."] if floors else []),
                     "Where that is still in doubt, it was asked again or the list marks it."))


def _offers(w: an.Work, question: str, place: str, choice: str, old: Collection[str]) -> bool:
    """Whether this list asks the question of this place, with this choice. `old`: floors whose reading it was not given on: no place
    there counts, nor one of no known floor."""
    at = {s.storey for q in w.questions if q.id == question for s in q.spots if s.place == place}
    if old and (not at or at & set(old)):
        return False
    of = w.offered.get(question, ("", {}))[1].get(place)
    return of is not None and choice in (qs.UNKNOWN, *(c.key for c in of))


__all__ = ["Said"]
