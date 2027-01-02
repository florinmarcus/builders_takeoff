"""What each answer changed, and the job as if we had stopped asking sooner
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from bim.faults import BadAnswer
from bim.bimmodel import quantities as qty
from bim.joblist import asks as ak
from bim.joblist import lines as li
from bim.joblist import no_floor as nf
from bim.joblist import questions as qs
from bim.joblist.answers.state import Seen, Work
from bim.joblist.answers.work import work
from bim.joblist.compare import changed, pair_rooms
from bim.joblist.held import Reading

SAME = 0.005
OUTLINED = dict.fromkeys(("stair_in", "lift_in", "void_in"), qty.holes_in_floor) | {"open_above": qty.holes_in_ceiling}      # what a hole with a known outline settles
BANDS = (10, 25, 50)                      # percent


@dataclass(frozen=True)
class Answer:
    question: str
    spots: Mapping[str, str]              # each place, and the choice there
    seconds: float | None = None
    m2: Mapping[str, nf.M2] = field(default_factory=dict)     # by place: how many m2 have no floor, where the choice takes it


@dataclass(frozen=True)
class Step:
    answer: Answer
    work: Work
    changes: list[tuple[li.Line | None, li.Line | None]]      # the lines whose number or state it changed, before and after
    asked: str                            # the question and what was chosen, in words, as they stood when it was answered
    chosen: tuple[str, ...]


def play(pair: Sequence[Sequence[Reading]], asks: Sequence[ak.Ask], seen: Sequence[Seen], answers: Sequence[Answer]) -> tuple[Work, list[Step]]:
    """The list with no answers, and again after each one, in the order they were given. An answer to nothing that was ever asked stops the run."""
    first = work(pair, asks, seen)
    said, m2, steps, works = {}, {}, [], [first]
    for n, a in enumerate(answers, 1):
        words = in_words(a, works, n)
        at = {s.place: s for w in works for q in w.questions if q.id == a.question for s in q.spots} if a.m2 else {}
        if other := sorted(set(a.m2) - set(a.spots)):
            raise BadAnswer(f"answer {n}: m2 for a place it gives no answer at: {', '.join(other)}")
        if why := next((y for p, x in a.m2.items() if p in at and (y := nf.refused(at[p], a.spots[p], x))), ""):
            raise BadAnswer(f"answer {n}: {why}")
        said, m2 = said | dict(a.spots), {p: x for p, x in m2.items() if p not in a.spots} | dict(a.m2)
        was, now = works[-1], work(pair, asks, seen, said, m2)
        steps.append(Step(a, now, changed(was.lines, now.lines, _rooms(was, now), clear=True), *words))
        works.append(now)
    return first, steps


def in_words(a: Answer, works: Sequence[Work], n: int = 1) -> tuple[str, tuple[str, ...]]:
    """The question of an answer and what was chosen, as they stood in the last run that offered them. One that names no question, no place or no choice is an error;
    one about a hole whose outline is known by now is read, and not needed; one to a tag that stands at two doors is for neither, and both are asked (W1.388)."""
    asked = [w.offered[a.question] for w in reversed(works) if a.question in w.offered]
    known = {p for p in a.spots if _outlined(works[-1], a.question, p)}
    if not asked and not (known and known == set(a.spots)):
        raise BadAnswer(f"answer {n}: there is no question {a.question!r}")
    if not a.spots:
        raise BadAnswer(f"answer {n}, to {a.question!r}, names no place")
    out = []
    for place, key in a.spots.items():
        choices = next((of[place] for _, of in asked if place in of), None)
        if choices is None and place in known:
            out.append(qs.pick(qs.ASKED[a.question][1], key).words + " (not needed: its outline is known)")
            continue
        if choices is None and any(qs.fits_two(place, list(of)) for _, of in asked):
            out.append(qs.pick(qs.ASKED[a.question][1], key).words + " (not used: that tag stands at two doors, so each is asked about)")
            continue
        if choices is None:
            raise BadAnswer(f"answer {n}: question {a.question!r} has no place {place!r}")
        out.append(qs.pick(choices, key).words)
    return asked[0][0] if asked else qs.ASKED[a.question][0], tuple(dict.fromkeys(out))


def _outlined(w: Work, question: str, place: str) -> bool:
    """Whether a hole held cuts the floor, or opens the ceiling, of every room the place names: the outline says what the question would have asked."""
    kind, storey, rooms = (*place.split("|"), "", "")[:3]
    ids = w.held(storey, names := rooms.split(","))
    return kind == question and kind in OUTLINED and len(ids) == len(names) and all(i in w.both[0].model.rooms and OUTLINED[kind](w.both[0].model, i) for i in ids)


def _rooms(was: Work, now: Work) -> dict[str, str]:
    return pair_rooms(was.both[0].model, now.both[0].model)


@dataclass(frozen=True)
class Stop:
    """The list as if we had stopped after so many answers, against the list with all of them: that is the measure here, and not the truth."""
    after: int
    lines: int
    clear: int
    same: int
    bands: tuple[int, ...]                # lines off by up to each of BANDS percent, then by more
    missing: int                          # lines only one of the two lists has
    worst: tuple[li.Line, float, float] | None                # the line furthest off, with its number then and with all answers


def replay(first: Work, steps: Sequence[Step], stops: Iterable[int] = range(0, 1000, 5)) -> list[Stop]:
    works = [first, *(s.work for s in steps)]
    return [stop(n, works[n], works[-1]) for n in sorted({*(n for n in stops if n < len(works)), len(works) - 1})]


def stop(n: int, then: Work, full: Work) -> Stop:
    to = _rooms(then, full)
    was, now = li.keyed(then.lines), li.keyed(full.lines, lambda r: to.get(r, f"new {r}"))
    both = [(x, was[k].quantity, x.quantity) for k, x in now.items() if k in was]
    off = [(x, a, b, abs(a - b) / b * 100 if b else math.inf) for x, a, b in both if abs(a - b) > SAME]
    edges = (0, *BANDS, math.inf)
    worst = max(off, key=lambda x: x[3], default=None)
    return Stop(n, len(then.lines), sum(x.clear for x in then.lines), len(both) - len(off), tuple(sum(lo < p <= hi for *_, p in off) for lo, hi in pairwise(edges)),
                len(set(was) ^ set(now)), worst[:3] if worst else None)
