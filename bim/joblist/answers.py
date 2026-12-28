"""The list worked out again with answers, the questions still open, what each answer changed, and the job as if we had stopped asking sooner
(design: architecture/design/questions.md). An answer changes the list by a run of the same code, never by hand."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise

from bim.joblist import asks as ak
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.compare import (
    Row,
    changed,
    compare,
    differ_place,
    doors_apart,
    pair_rooms,
)
from bim.joblist.doubts import (
    AREAS,
    GOVERNS,
    KINDS,
    PLACE,
    POINTS,
    SHARE,
    US,
    Doubt,
    in_item,
    in_points,
    text,
    told,
)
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
    elements: tuple[str, ...]             # by the first reading's own ids, as `less` of a choice: an id held is another one in another run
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
    size: float | None                    # the points it could move; None: not known
    answer: str = ""
    settled: bool = False                 # the answer leaves nothing to doubt here


@dataclass(frozen=True)
class Question:
    id: str
    who: str
    text: str
    spots: tuple[Spot, ...]               # the biggest first

    @property
    def lines(self) -> tuple[int, ...]:
        return tuple(sorted({n for s in self.spots for n in s.lines}))

    @property
    def order(self) -> tuple:
        """What sorts the questions: the points it could move, the most first; those of no known size last."""
        known = [s.size for s in self.spots if s.size is not None]
        return not known, -round(sum(known), 6), self.id


@dataclass
class Work:
    """One run: both readings held, the lines, and the questions."""
    both: tuple[Held, Held]
    asks: tuple[ak.Ask, ...]
    said: Mapping[str, str]
    seen: tuple[Seen, ...]
    names: tuple[dict[str, Name], dict[str, Name]]            # each reading's elements held in this run, to their lasting names
    lines: list[li.Line] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    extra: list[li.Line] = field(default_factory=list)

    @cached_property
    def questions(self) -> tuple[Question, ...]:
        """All that is in doubt, one question a kind, answered or not, the biggest first."""
        spots: dict[str, dict[str, Spot]] = {}
        on: dict[str, list[int]] = {}
        moves: dict[str, list[tuple[int, Doubt]]] = {}
        found: dict[str, Doubt] = {}
        for d in (*self.both[0].doubts, *(d for x in self.lines for d in (*x.doubts, *x.own))):
            found.setdefault(self._key(d), d)
        for n, x in enumerate(self.lines, 1):
            for k in dict.fromkeys(self._key(d) for d in (*x.doubts, *x.own)):
                on.setdefault(k, []).append(n)
            for d in (d for d in (*x.doubts, *x.own) if d.about_item(x.item)):
                moves.setdefault(self._key(d), []).append((n, d))
        for k, d in found.items():
            spots.setdefault(ASK + str(d.waits) if d.waits else d.asks, {})[k] = self._spot(k, d, tuple(on.get(k, ())), moves.get(k, ()))
        out = []
        for i, of in spots.items():
            ask = next((a for a in self.asks if i == ASK + str(a.number)), None)
            words = ask.text if ask else qs.ASKED[i][0] if i in qs.ASKED and i != "looked" else next(iter(of.values())).text
            out.append(self._question(i, "estimator" if ask else KINDS[i].who, words, tuple(of.values())))
        return tuple(sorted(out, key=lambda q: q.order))

    @property
    def open(self) -> tuple[Question, ...]:
        """All that is still open, in that order: `asked` and `marks` together. A place no answer can bear on any more is not asked about; a kind that touches no line is asked, once."""
        out = []
        for q in self.questions:
            left = tuple(s for s in q.spots if not s.answer and s.choices and (s.lines or not (q.id.startswith(ASK) or qs.reached(q.id))))
            if left and q.who != US:
                out.append(self._question(q.id, q.who, q.text, left))
        return tuple(sorted(out, key=lambda q: q.order))

    @property
    def asked(self) -> tuple[Question, ...]:
        """What is put to a person: each place that could move SHARE of the job's points, and each whose size is not known."""
        return self._cut(True)

    @property
    def marks(self) -> tuple[Question, ...]:
        """The rest: shown on its lines, to be opened and answered by who wants to. Nothing is settled by not being asked."""
        return self._cut(False)

    def _cut(self, big: bool) -> tuple[Question, ...]:
        least = SHARE * _points(self.lines)
        parts = ((q, tuple(s for s in q.spots if (s.size is None or s.size >= least) == big)) for q in self.open)
        return tuple(sorted((replace(q, spots=x) for q, x in parts if x), key=lambda q: q.order))

    @cached_property
    def offered(self) -> dict[str, tuple[str, dict[str, tuple[qs.Choice, ...]]]]:
        """All an answer may name: each question, its words, its places and what each can be answered with. Also where the two readings are apart by too
        little to be asked about, and a question written for the job that waits for nothing here."""
        out = {q.id: (q.text, {s.place: s.choices for s in q.spots}) for q in self.questions}
        for a in self.asks:
            i = ASK + str(a.number)
            out.setdefault(i, (a.text, {i: tuple(qs.Choice(c, w, qs.SETTLES) for c, w in a.says.items())}))
        words, choices = qs.ASKED["differ"]
        slight = {differ_place(r.line, self._last): choices for r in self.rows if r.slight}
        if slight:
            out["differ"] = (words, slight | out.get("differ", ("", {}))[1])
        return out

    def _last(self, i: str) -> str:
        return self.names[0][i][1] if i in self.names[0] else i

    def held(self, storey: str, names: Iterable[str]) -> tuple[str, ...]:
        """The first reading's own ids to the ids held in this run."""
        return _held(self.names[0], storey, names)

    def _question(self, i: str, who: str, words: str, spots: tuple[Spot, ...]) -> Question:
        return Question(i, who, words, tuple(sorted(spots, key=lambda s: (s.size is None, -round(s.size or 0.0, 6)))))

    def _key(self, d: Doubt) -> str:
        return ASK + str(d.waits) if d.waits else d.place or qs.place(d, self._last)

    def _worth(self, moved: Iterable[tuple[int, Doubt]]) -> float | None:
        """The points in doubt: by the doubt's own size, the same on every line of an item; else by the lines' own numbers. None: nothing says how much."""
        own, sized = {}, {}
        for x, d in ((self.lines[n - 1], d) for n, d in moved):
            part = KINDS[d.asks].part
            if d.size:
                sized[x.item] = max(sized.get(x.item, 0.0), in_item(d.size, x.item) * part)
            elif x.what != li.TOTAL and (d.about or d.waits):
                own[x.key] = replace(x, quantity=x.quantity * part)
        return max(_points(own.values()), in_points(sized, PLACE)) if own or sized else None

    def _spot(self, k: str, d: Doubt, lines: tuple[int, ...], moved: Sequence[tuple[int, Doubt]]) -> Spot:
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
        size = _points(self.lines, GOVERNS[d.asks]) if d.asks in GOVERNS else self._worth(moved) if moved else 0.0 if lines else None
        return Spot(k, d.storey, d.text, options, (about[0], about[1]), tuple(dict.fromkeys(x.at for x in (first or second or [d]) if x.at)), lines, tuple(dict.fromkeys(n for n, _ in moved)), size,
                    said.words if said else d.answer, said.does != qs.KEPT if said else d.settled)


def _points(lines: Iterable[li.Line], points: Mapping[str, float] = POINTS) -> float:
    """The points of these lines. A total is its rooms' and adds none."""
    by: Counter[str] = Counter()
    for x in lines:
        by[x.item] += x.quantity * (x.what != li.TOTAL)
    return in_points(by, points=points)


def told_from(place: str, options: Sequence[qs.Choice], said: Mapping[str, str]) -> qs.Choice | None:
    return qs.pick(options, said[place]) if place in said and options else None


def _put(d: Doubt, chosen: Mapping[str, qs.Choice], said: Mapping[str, str]) -> tuple[Doubt, qs.Choice | None]:
    c = chosen.get(d.place) or (told_from(d.place, qs.choices(d), said) if d.asks in qs.ASKED and qs.is_asked(d) else None)
    return (told(d, c.words, c.does != qs.KEPT), c) if c else (d, None)


def _chosen(both: Sequence[Held], said: Mapping[str, str]) -> dict[str, qs.Choice]:
    """The choice at each place, out of those offered there: the first reading's, if it doubts the place too. One place, one answer, in both readings."""
    out: dict[str, qs.Choice] = {}
    for h in both:
        for d in h.doubts:
            if d.waits is None and d.place not in out and qs.is_asked(d) and (c := told_from(d.place, qs.choices(d), said)):
                out[d.place] = c
    return out


Name = tuple[str, str]                    # a storey, and what one of its elements is called in every run and in both readings


def _names(both: Sequence[Held]) -> tuple[dict[Name, Name], dict[Name, Name]]:
    """Each reading's own ids, as (storey, id), to lasting names, from the run with no answers. The id held is no name: it moves when another element is
    left out. The second reading's go by the first's in the same place."""
    a, b = both
    pairs = pair_rooms(a.model, b.model, listed=False) | _pair_walls(a, b)
    own = own_ids(a)
    return {k: k for k in own.values()}, {_raw(k): own.get(pairs.get(i, ""), _second(_raw(k))) for k, i in b.ids.items()}


def own_ids(h: Held) -> dict[str, Name]:
    """Each id held to the reading's own, under which a question seen by eye keeps it."""
    return {i: _raw(k) for k, i in h.ids.items()}


def _held(names: Mapping[str, Name], storey: str, of: Iterable[str]) -> tuple[str, ...]:
    want = {(storey, x) for x in of}
    return tuple(i for i, k in names.items() if k in want)


def _raw(k: Name) -> Name:
    return k[0], k[1].split("/")[0] if k[1].startswith("R") else k[1]            # the parts of a space an answer parts keep its name


def _second(k: Name) -> Name:
    return k[0], f"2:{k[1]}"


def _called(both: Sequence[Held], names: Sequence[Mapping[Name, Name]]) -> tuple[dict[str, Name], dict[str, Name]]:
    """Each id held in this run to its lasting name. The one way from an element in a doubt or an answer to the same element in another run."""
    one, two = map(own_ids, both)
    return {i: names[0].get(k, k) for i, k in one.items()}, {i: names[1].get(k, _second(k)) for i, k in two.items()}


def _pair_walls(a: Held, b: Held) -> dict[str, str]:
    out = {}
    for w in b.model.walls.values():
        near = {v.id: min(max(math.dist(w.start, p), math.dist(w.end, q)) for p, q in ((v.start, v.end), (v.end, v.start))) for v in a.model.walls.values() if v.storey == w.storey}
        if near and min(near.values()) < WALL_M:
            out[w.id] = min(near, key=lambda i: near[i])
    return out


def _spots(h: Held) -> dict[tuple, str]:
    """The places that lie at a point of the plan, by that point; not where two doubts of a kind share it."""
    out: dict[tuple, set[str]] = {}
    for d in h.doubts:
        if d.at and not d.waits:
            out.setdefault((d.asks, d.storey, d.at), set()).add(d.place)
    return {k: next(iter(v)) for k, v in out.items() if len(v) == 1}


def _place_all(both: Sequence[Held], names: Sequence[Mapping[str, Name]], before: Sequence[Mapping[tuple, str]], says: dict[str, str]) -> None:
    """The doubts of each reading first, then the doors that differ: a new difference never takes the place of a doubt that was asked there before."""
    for h, n, at in zip(both, names, before, strict=True):
        _placed(h, n, at, says)
    doors_apart(*both)
    _placed(both[0], names[0], before[0], says)


def _placed(h: Held, names: Mapping[str, Name], before: Mapping[tuple, str], says: dict[str, str]) -> None:
    """Each doubt's place. One at a point of the plan keeps the name the run with no answers gave it: words with a number in them count anew when another goes.
    `says`: the words asked at each place. A doubt there in other words has a place of its own: no answer settles what its question did not say."""
    for n, d in enumerate(h.doubts):
        if d.waits is None and not d.place:
            place, words = before.get((d.asks, d.storey, d.at)) or qs.place(d, lambda i: names[i][1] if i in names else i), qs.bare(d.text)
            if says.setdefault(place, words) != words:
                place = f"{place}|{words}"
            h.doubts[n] = replace(d, place=place)


def _settle(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> None:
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


def _taken_out(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> list[list[tuple[tuple[str, str], Doubt]]]:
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
    base = tuple(hold(r, asks) for r in pair)                 # with no answers: what names every element and place
    lasting, says = _names(base), {}
    names = _called(base, lasting)
    _place_all(base, names, ({}, {}), says)
    spots = [_spots(h) for h in base]

    def run(without: Sequence[Iterable[Name]] = ((), ())) -> tuple[tuple[Held, Held], tuple[dict[str, Name], dict[str, Name]]]:
        both = tuple(hold(r, asks, x) for r, x in zip(pair, without, strict=True))
        names = _called(both, lasting)
        _place_all(both, names, spots, says)
        return both, names
    both, own = base, {k.removeprefix(ASK): v for k, v in said.items() if k.startswith(ASK)}
    if own:
        asks = ak.answered(asks, own)
        both, names = run()
    chosen = _chosen(both, said)
    if any(gone := _taken_out(both, names, chosen)):
        both, names = run([[i for i, _ in x] for x in gone])
        for h, x in zip(both, gone, strict=True):
            h.doubts += dict.fromkeys(d for _, d in x)
    _settle(both, names, chosen)

    def put(d: Doubt) -> tuple[Doubt, bool]:
        d, c = _put(d, chosen, said)
        return d, c is not None and c.does == qs.OTHER
    lines, rows, extra = compare(*map(li.lines, both), pair_rooms(both[0].model, both[1].model), put, lambda i: names[0][i][1] if i in names[0] else i)
    for x in seen:
        lines = _looked(both[0], names[0], lines, x, said)
    return Work(both, asks, said, tuple(seen), names, lines, rows, extra)


def _looked(h: Held, names: Mapping[str, Name], lines: Sequence[li.Line], x: Seen, said: Mapping[str, str]) -> list[li.Line]:
    on = _held(names, x.storey, x.elements)
    d = Doubt("looked", x.storey, x.cause, on, place=x.place, size=h.size_of(on))
    c = told_from(x.place, x.choices or qs.choices(d), said)
    items = (*x.items, *(AREAS if li.INSIDE_WALL in x.items else ()))                  # a wall's areas go with its length
    hit = {y.key for y in lines if y.storey == x.storey and y.what != li.TOTAL and y.item in items and set(on) & set(y.elements)}
    out, less = [], _held(names, x.storey, c.less) if c else ()
    for y in lines:
        off = [i for i in less if i in y.elements] if c and y.key in hit else []
        whole = y.item == li.OUTSIDE_WALL and h.model.is_closed(x.storey)      # measured round the ring: no wall can come off it alone
        out.append(y if not off or whole else replace(y, quantity=y.quantity - _much(h, y, off), elements=tuple(e for e in y.elements if e not in off)))
        if off and whole:
            c = replace(c, does=qs.KEPT)
    d = told(d, c.words, c.does != qs.KEPT) if c else d
    return li.doubted(out, lambda y: [d] if y.key in hit else ())


def _much(h: Held, y: li.Line, walls: Sequence[str]) -> float:
    """What these walls add to the line."""
    if y.item not in AREAS or not walls:
        return sum(h.model.walls[i].length for i in walls)
    x = li.inside_walls(h.model, walls)
    return x.gross - (x.off if y.item == li.WALL_NET else 0.0)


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
    """The list with no answers, and again after each one, in the order they were given. An answer to nothing that was ever asked stops the run."""
    first = work(pair, asks, seen)
    said, steps, works = {}, [], [first]
    for n, a in enumerate(answers, 1):
        words = in_words(a, works, n)
        said = said | dict(a.spots)
        was, now = works[-1], work(pair, asks, seen, said)
        steps.append(Step(a, now, changed(was.lines, now.lines, _rooms(was, now), clear=True), *words))
        works.append(now)
    return first, steps


def in_words(a: Answer, works: Sequence[Work], n: int = 1) -> tuple[str, tuple[str, ...]]:
    """The question of an answer and what was chosen, as they stood in the last run that offered them. One that names no question, no place or no choice is an error."""
    asked = [w.offered[a.question] for w in reversed(works) if a.question in w.offered]
    if not asked:
        raise ValueError(f"answer {n}: there is no question {a.question!r}")
    if not a.spots:
        raise ValueError(f"answer {n}, to {a.question!r}, names no place")
    out = []
    for place, key in a.spots.items():
        choices = next((of[place] for _, of in asked if place in of), None)
        if choices is None:
            raise ValueError(f"answer {n}: question {a.question!r} has no place {place!r}")
        out.append(qs.pick(choices, key).words)
    return asked[0][0], tuple(dict.fromkeys(out))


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


__all__ = ["ASK", "BANDS", "Answer", "Question", "Seen", "Spot", "Step", "Stop", "Work", "in_words", "own_ids", "play", "replay", "stop", "work"]
