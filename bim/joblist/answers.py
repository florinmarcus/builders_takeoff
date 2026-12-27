"""The list worked out again with answers, the questions still open, what each answer changed, and the job as if we had stopped asking sooner
(design: architecture/design/questions.md). An answer changes the list by a run of the same code, never by hand."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise

from bim.joblist import asks as ak
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.compare import Row, changed, compare, pair_rooms
from bim.joblist.doubts import KINDS, US, Doubt, text, told
from bim.joblist.held import Held, Reading, hold

ASK = "ask "                              # the questions a person wrote for this one job go by their number
WALL_M = 0.3                              # two walls this near each other, end for end, are one
SAME = 0.005
BANDS = (10, 25, 50)                      # percent


@dataclass(frozen=True)
class Seen:
    """What a look at the marked plans found: a question on the lines of these elements, never a number."""
    storey: str
    cause: str
    items: tuple[str, ...]
    elements: tuple[str, ...]
    choices: tuple[qs.Choice, ...] = ()

    @property
    def place(self) -> str:
        return f"looked|{self.storey}|{self.cause}"


@dataclass(frozen=True)
class Spot:
    """One place a question is about."""
    place: str
    storey: str
    text: str
    choices: tuple[qs.Choice, ...]
    about: tuple[tuple[str, ...], tuple[str, ...]]            # the elements held, in the first reading and in the second
    at: tuple[tuple[float, float], ...]   # where to look, when no element held says it
    lines: tuple[int, ...]                # the numbers of the lines it touches, from 1
    moves: tuple[int, ...]                # those whose number or state it can change; beside the others it is only named
    answer: str = ""


@dataclass(frozen=True)
class Question:
    id: str
    who: str
    text: str
    spots: tuple[Spot, ...]
    weight: float                         # of the lines it touches, each as a share of its item in the whole house

    @property
    def lines(self) -> tuple[int, ...]:
        return tuple(sorted({n for s in self.spots for n in s.lines}))

    @property
    def order(self) -> tuple:
        """What sorts the questions: the lines it can change, what is in doubt on them, and the lines that only name it."""
        return -len({n for s in self.spots for n in s.moves}), -round(self.weight, 6), -len(self.lines), self.id


@dataclass
class Work:
    """One run: both readings held, the lines, and the questions."""
    both: tuple[Held, Held]
    asks: tuple[ak.Ask, ...]
    said: Mapping[str, str]
    seen: tuple[Seen, ...]
    names: tuple[dict[str, str], dict[str, str]]              # each reading's elements held to their lasting names
    lines: list[li.Line] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    extra: list[li.Line] = field(default_factory=list)

    @cached_property
    def questions(self) -> tuple[Question, ...]:
        """All that is in doubt, one question a kind, answered or not; the one that can change most lines first, then the one with most in doubt."""
        spots: dict[str, dict[str, Spot]] = {}
        on: dict[str, list[int]] = {}
        moves: dict[str, list[int]] = {}
        found: dict[str, Doubt] = {}
        for d in (*self.both[0].doubts, *(d for x in self.lines for d in (*x.doubts, *x.own))):
            found.setdefault(self._key(d), d)
        for n, x in enumerate(self.lines, 1):
            for k in dict.fromkeys(self._key(d) for d in (*x.doubts, *x.own)):
                on.setdefault(k, []).append(n)
            for k in dict.fromkeys(self._key(d) for d in (*x.doubts, *x.own) if d.about_item(x.item)):
                moves.setdefault(k, []).append(n)
        for k, d in found.items():
            spots.setdefault(ASK + str(d.waits) if d.waits else d.asks, {})[k] = self._spot(k, d, tuple(on.get(k, ())), tuple(moves.get(k, ())))
        out = []
        for i, of in spots.items():
            ask = next((a for a in self.asks if i == ASK + str(a.number)), None)
            words = ask.text if ask else qs.ASKED[i][0] if i in qs.ASKED and i != "looked" else next(iter(of.values())).text
            out.append(self._question(i, "estimator" if ask else KINDS[i].who, words, tuple(of.values())))
        return tuple(sorted(out, key=lambda q: q.order))

    @property
    def open(self) -> tuple[Question, ...]:
        """What is still to be asked, in that order. A place no answer can bear on any more is not asked about; a kind that touches no line is asked, once."""
        out = []
        for q in self.questions:
            left = tuple(s for s in q.spots if not s.answer and s.choices and (s.lines or not (q.id.startswith(ASK) or qs.reached(q.id))))
            if left and q.who != US:
                out.append(self._question(q.id, q.who, q.text, left))
        return tuple(sorted(out, key=lambda q: q.order))

    def _question(self, i: str, who: str, words: str, spots: tuple[Spot, ...]) -> Question:
        def much(s: Spot) -> float:
            return sum(self._share(self.lines[n - 1]) for n in s.moves)
        spots = tuple(sorted(spots, key=lambda s: (-round(much(s), 6), -len(s.moves))))          # the place with most in doubt first
        return Question(i, who, words, spots, sum(self._share(self.lines[n - 1]) for n in {n for s in spots for n in s.moves}))

    def _key(self, d: Doubt) -> str:
        return ASK + str(d.waits) if d.waits else d.place or qs.place(d, lambda i: self.names[0].get(i, i))

    def _share(self, x: li.Line) -> float:
        whole = sum(y.quantity for y in self.lines if y.item == x.item and y.what != li.TOTAL)
        return x.quantity / whole if x.what != li.TOTAL and whole else 0.0

    def _spot(self, k: str, d: Doubt, lines: tuple[int, ...], moves: tuple[int, ...]) -> Spot:
        first = [x for x in self.both[0].doubts if self._key(x) == k]
        second = [x for x in self.both[1].doubts if x.place == k and not d.waits]
        about = [tuple(dict.fromkeys(i for x in of for i in x.about)) for of in (first or ([d] if not second else []), second)]
        if d.kind == "differ" and d.about:                    # both outlines, to choose between
            about = [d.about, tuple(i for i, was in pair_rooms(self.both[0].model, self.both[1].model).items() if was in d.about and i.startswith("R"))]
        if d.waits:
            a = next(a for a in self.asks if a.number == d.waits)
            options = tuple(qs.Choice(c, w, qs.SETTLES) for c, w in a.says.items())
        else:
            options = next((s.choices for s in self.seen if s.choices and s.place == k), None) or (qs.choices(d) if d.asks in qs.ASKED else ())
        said = told_from(k, options, self.said)
        return Spot(k, d.storey, d.text, options, (about[0], about[1]), tuple(dict.fromkeys(x.at for x in (first or second or [d]) if x.at)), lines, moves, said.words if said else d.answer)


def told_from(place: str, options: Sequence[qs.Choice], said: Mapping[str, str]) -> qs.Choice | None:
    return qs.pick(options, said[place]) if place in said and options else None


def _put(d: Doubt, chosen: Mapping[str, qs.Choice], said: Mapping[str, str]) -> tuple[Doubt, qs.Choice | None]:
    c = chosen.get(d.place) or (told_from(d.place, qs.choices(d), said) if d.asks in qs.ASKED and qs.is_asked(d) else None)
    return (told(d, c.words, c.does != qs.KEPT), c) if c else (d, None)


def _chosen(both: Sequence[Held], names: Sequence[Mapping[str, str]], said: Mapping[str, str]) -> dict[str, qs.Choice]:
    """The choice at each place, out of those offered there: the first reading's, if it doubts the place too. One place, one answer, in both readings."""
    out: dict[str, qs.Choice] = {}
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            if d.waits is None and d.place not in out and qs.is_asked(d) and (c := told_from(d.place, qs.choices(d), said)):
                out[d.place] = c
    return out


def _names(both: Sequence[Held]) -> tuple[dict[str, str], dict[str, str]]:
    """What each element held is called in every run: the first reading's own id, which no answer moves. The second reading's go by the first's in the same place."""
    a, b = both
    one, two = ({i: r.split("/")[0] if i.startswith("R") else r for (_, r), i in h.ids.items()} for h in both)
    pairs = pair_rooms(a.model, b.model, listed=False) | _pair_walls(a, b)
    return one, {i: one.get(pairs.get(i, ""), f"2:{r}") for i, r in two.items()}


def _pair_walls(a: Held, b: Held) -> dict[str, str]:
    out = {}
    for w in b.model.walls.values():
        near = {v.id: min(max(math.dist(w.start, p), math.dist(w.end, q)) for p, q in ((v.start, v.end), (v.end, v.start))) for v in a.model.walls.values() if v.storey == w.storey}
        if near and min(near.values()) < WALL_M:
            out[w.id] = min(near, key=lambda i: near[i])
    return out


def _placed(h: Held, names: Mapping[str, str]) -> None:
    h.doubts = [d if d.waits else replace(d, place=qs.place(d, lambda i: names.get(i, i))) for d in h.doubts]


def _settle(both: Sequence[Held], names: Sequence[Mapping[str, str]], chosen: Mapping[str, qs.Choice]) -> None:
    """The answers onto the doubts of both readings, and what they change: in both, whichever of them had the doubt."""
    bare, more = set(), []
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            c, on = chosen.get(d.place) if d.waits is None else None, {n[i] for i in d.about if i in n}
            if c and c.does == qs.NAMES:
                h.names.update(dict.fromkeys(d.about, c.name))
            if c and c.does == qs.SHORTER:
                bare |= on
            more += [(c, on)] if c and c.settles else []
    for h, n in zip(both, names, strict=True):
        h.bare |= {i for i in h.model.rooms if n.get(i) in bare}
        out = [d if d.waits else _put(d, chosen, {})[0] for d in h.doubts]
        h.doubts = [next((told(d, c.words, True) for c, rooms in more if d.asks in c.settles and rooms & {n.get(i) for i in d.about} and not d.answer), d) for d in out]


def _taken_out(both: Sequence[Held], names: Sequence[Mapping[str, str]], chosen: Mapping[str, qs.Choice]) -> list[list[tuple[tuple[str, str], Doubt]]]:
    """The doors an answer took out, in each reading, whichever of them had the doubt: each by its id there, and what the rooms beside it then say."""
    gone = {n[i]: c for h, n in zip(both, names, strict=True) for d in h.doubts if d.waits is None and (c := chosen.get(d.place)) and c.does == qs.DROPS
            for i in d.about if i in h.model.openings}
    out = []
    for h, n in zip(both, names, strict=True):
        ids, mine = {i: k for k, i in h.ids.items()}, []
        for o in (o for o in h.model.openings.values() if n.get(o.id) in gone):
            mark = f"door {o.mark}" if o.mark else "a door with no tag" if o.kind == "door" else "the open way"
            mine.append((ids[o.id], told(Doubt("door_out", o.storey, text("door_out", mark), tuple(pl.doorway(h.model, o))), gone[n[o.id]].words, True)))
        out.append(mine)
    return out


def work(pair: Sequence[Sequence[Reading]], asks: Sequence[ak.Ask] = (), seen: Sequence[Seen] = (), said: Mapping[str, str] | None = None) -> Work:
    """The list, start to end, with these answers: `said` holds a choice for each place, and for each question by number ("ask 3")."""
    said = dict(said or {})
    asks = ak.answered(asks, {k.removeprefix(ASK): v for k, v in said.items() if k.startswith(ASK)})
    both = tuple(hold(r, asks) for r in pair)
    names = _names(both)
    for h, n in zip(both, names, strict=True):
        _placed(h, n)
    chosen = _chosen(both, names, said)
    if any(gone := _taken_out(both, names, chosen)):
        both = tuple(hold(r, asks, {i for i, _ in x}) for r, x in zip(pair, gone, strict=True))
        names = _names(both)
        for h, n, x in zip(both, names, gone, strict=True):
            h.doubts += dict.fromkeys(d for _, d in x)
            _placed(h, n)
    _settle(both, names, chosen)

    def put(d: Doubt) -> tuple[Doubt, bool]:
        d, c = _put(d, chosen, said)
        return d, c is not None and c.does == qs.OTHER
    lines, rows, extra = compare(*map(li.lines, both), pair_rooms(both[0].model, both[1].model), put, lambda i: names[0].get(i, i))
    for x in seen:
        lines = _looked(both[0], lines, x, said)
    return Work(both, asks, said, tuple(seen), names, lines, rows, extra)


def _looked(h: Held, lines: Sequence[li.Line], x: Seen, said: Mapping[str, str]) -> list[li.Line]:
    d = Doubt("looked", x.storey, x.cause, x.elements, place=x.place)
    c = told_from(x.place, x.choices or qs.choices(d), said)
    hit = {y.key for y in lines if y.storey == x.storey and y.what != li.TOTAL and y.item in x.items and set(x.elements) & set(y.elements)}
    out = []
    for y in lines:
        off = [i for i in c.less if i in y.elements] if c and y.key in hit else []
        whole = y.item == li.OUTSIDE_WALL and h.model.is_closed(x.storey)      # measured round the ring: no wall can come off it alone
        out.append(y if not off or whole else replace(y, quantity=y.quantity - sum(h.model.walls[i].length for i in off), elements=tuple(e for e in y.elements if e not in off)))
        if off and whole:
            c = replace(c, does=qs.KEPT)
    d = told(d, c.words, c.does != qs.KEPT) if c else d
    return li.doubted(out, lambda y: [d] if y.key in hit else ())


@dataclass(frozen=True)
class Answer:
    question: str
    spots: Mapping[str, str]              # each place, and the choice there
    seconds: float | None = None


@dataclass(frozen=True)
class Step:
    answer: Answer
    work: Work
    changes: list[tuple[li.Line | None, li.Line | None]]      # the lines whose number or state it changed, before and after
    asked: str                            # the question and what was chosen, in words, as they stood when it was answered
    chosen: tuple[str, ...]


def play(pair: Sequence[Sequence[Reading]], asks: Sequence[ak.Ask], seen: Sequence[Seen], answers: Sequence[Answer]) -> tuple[Work, list[Step]]:
    """The list with no answers, and again after each one, in the order they were given."""
    first = was = work(pair, asks, seen)
    said, steps = {}, []
    for a in answers:
        said = said | dict(a.spots)
        now = work(pair, asks, seen, said)
        steps.append(Step(a, now, changed(was.lines, now.lines, _rooms(was, now), clear=True), *_in_words(a, was)))
        was = now
    return first, steps


def _in_words(a: Answer, was: Work) -> tuple[str, tuple[str, ...]]:
    q = next((q for q in was.questions if q.id == a.question), None)
    offered = {s.place: s.choices for s in q.spots} if q else {}
    return q.text if q else a.question, tuple(dict.fromkeys(c.words if (c := told_from(k, offered.get(k, ()), a.spots)) else v for k, v in a.spots.items()))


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


__all__ = ["ASK", "BANDS", "Answer", "Question", "Seen", "Spot", "Step", "Stop", "Work", "play", "replay", "stop", "work"]
