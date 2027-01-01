"""The list worked out again with answers, the questions still open, what each answer changed, and the job as if we had stopped asking sooner
(design: architecture/design/questions.md). An answer changes the list by a run of the same code, never by hand."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise

from bim.bimmodel import quantities as qty
from bim.bimmodel.regions import body_of
from bim.joblist import asks as ak
from bim.joblist import door_said as ds
from bim.joblist import lines as li
from bim.joblist import no_floor as nf
from bim.joblist import nrm
from bim.joblist import places as pl
from bim.joblist import openings as op
from bim.joblist import questions as qs
from bim.joblist import scope
from bim.joblist.compare import (
    Row,
    changed,
    compare,
    differ_place,
    doors_apart,
    doorways_apart,
    pair_rooms,
    same_shape,
)
from bim.joblist.doubts import (
    ANY_WALL,
    AREAS,
    KINDS,
    US,
    Doubt,
    on_the_outside,
    spares_the_walls,
    text,
    told,
)
from bim.joblist.held import Held, Reading, RoomSaid, Taken, hold

ASK = "ask "                              # the questions a person wrote for this one job go by their number
WALL_M = 0.3                              # two walls this near each other, end for end, are one
SAME = 0.005
OUTLINED = dict.fromkeys(("stair_in", "lift_in", "void_in"), qty.holes_in_floor) | {"open_above": qty.holes_in_ceiling}      # what a hole with a known outline settles
BANDS = (10, 25, 50)                      # percent
NEEDLESS = "Not used any more: another answer of yours changed what it was about. What is still open there is asked by itself."
TOLD = (qs.NO_FLOOR, qs.ADDS)             # `no_floor.hold` and `door_said.hold` say themselves what came of the answer
NO_SLOPE = "We write it down. We could not hold that ceiling so, and it stays in doubt."
NO_LINE = "We write it down. We found no line of ours between them that could go, so they stay lines of their own."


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
    answer: str = ""
    settled: bool = False                 # the answer leaves nothing to doubt here
    most_m2: float | None = None          # where a choice takes m2 (`Choice.takes_m2`): the most there is. None: none can be given here
    ask_m2: str = ""                      # and the words that ask for them
    rooms_m2: tuple[nf.RoomAsk, ...] = ()                     # both by room, where the place is of several


@dataclass(frozen=True)
class Question:
    id: str
    who: str
    text: str
    spots: tuple[Spot, ...]
    weight: float                         # of the lines it touches, each as a share of its item in the whole house
    ranks: tuple[int, int]                # how many lines it can change, and how many it touches, as the order counts them

    @property
    def lines(self) -> tuple[int, ...]:
        return tuple(sorted({n for s in self.spots for n in s.lines}))

    @property
    def order(self) -> tuple:
        """What sorts the questions: the lines it can change, what is in doubt on them, and the lines that only name it."""
        return -self.ranks[0], -round(self.weight, 6), -self.ranks[1], self.id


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
    m2: Mapping[str, nf.M2] = field(default_factory=dict)     # what `work` was given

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
        def ranked(of: Iterable[int]) -> set[int]:
            """A door's floor goes with the door, so it moves no question up; it counts where it is all there is."""
            return {n for n in of if self.lines[n - 1].item != li.DOORWAY} or set(of)

        def much(of: Iterable[int]) -> float:
            return sum(self._share(self.lines[n - 1]) for n in ranked(of))
        spots = tuple(sorted(spots, key=lambda s: (-round(much(s.moves), 6), -len(ranked(s.moves)))))          # the place with most in doubt first
        moves, touches = {n for s in spots for n in s.moves}, {n for s in spots for n in s.lines}
        return Question(i, who, words, spots, much(moves), (len(ranked(moves)), len(ranked(touches))))

    def _key(self, d: Doubt) -> str:
        return ASK + str(d.waits) if d.waits else d.place or qs.place(d, self._last)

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
        return Spot(k, d.storey, d.text, options, (about[0], about[1]), tuple(dict.fromkeys(x.at for x in (first or second or [d]) if x.at)), lines, moves,
                    said.words if said else d.answer, d.settled if d.answer else said is not None and said.does != qs.KEPT,
                    *nf.asked_at(self.both, self.names, about, options, li.called))


def told_from(place: str, options: Sequence[qs.Choice], said: Mapping[str, str]) -> qs.Choice | None:
    return qs.pick(options, said[place]) if place in said and options else None


def _every_part(place: str, said: Mapping[str, str]) -> bool:
    """Whether each part of the one space a place names has an answer of its own."""
    kind, st, on = place.split("|")[:3]
    return all(f"{kind}|{st}|{p}" in said for p in on.split("+"))


def _put(d: Doubt, chosen: Mapping[str, qs.Choice], said: Mapping[str, str]) -> tuple[Doubt, qs.Choice | None]:
    c = chosen.get(d.place) or (told_from(d.place, qs.choices(d), said) if d.asks in qs.ASKED and qs.is_asked(d) else None)
    return (_told(d, c), c) if c else (d, None)


def _told(d: Doubt, c: qs.Choice) -> Doubt:
    return told(d, c.words, c.does != qs.KEPT, c.then)


def _chosen(both: Sequence[Held], said: Mapping[str, str], m2: Mapping[str, nf.M2]) -> dict[str, qs.Choice]:
    """The choice at each place, out of those offered there: the first reading's, if it doubts the place too. One place, one answer, in both readings."""
    out: dict[str, qs.Choice] = {}
    for h in both:
        for d in h.doubts:
            if d.waits is None and d.place not in out and qs.is_asked(d) and (c := told_from(d.place, qs.choices(d), said)):
                out[d.place] = nf.with_m2(c, m2.get(d.place))
    return out


def _needless(both: Sequence[Held], said: Mapping[str, str], asked: Mapping[str, Doubt]) -> list[Doubt]:
    """The answers whose question another answer took away, as the name of a room that is part of another now, and that no question of today took over: said, never lost in silence.
    `said`: with those carried; `asked`: every doubt there was, by its place."""
    now = {d.place for h in both for d in h.doubts}
    used = {x for p in now if p in said for x in qs.asked_before(p, said)}
    out = []
    for place, d in asked.items():
        if place in said and place not in now | used and d.asks in qs.ASKED and qs.is_asked(d) and (c := qs.pick(qs.choices(d), said[place])).then and c.does not in (qs.DROPS, qs.NO_WALL):
            out.append(told(Doubt("no_effect", d.storey, d.text, of=d.asks, place=place), c.words, True, NEEDLESS))
    return out


def _walls_needless(both: Sequence[Held], names: Sequence[Mapping[str, Name]], said: Mapping[str, str], reached: Sequence[Mapping[str, set[Name]]]) -> None:
    """What was said of the walls beside a part of a space that is one now, where no question on them is left, in either reading, that took it over. A "no" stays on the walls it was
    about (`reached`): that two spaces are one is no word on them. A yes has nothing left to settle: told as not used. A look at the marked plans has walls of its own (`_looked`)."""
    now = {d.place: d for h in both for d in h.doubts if d.asks == "size_walls"}
    used = {x for p, d in now.items() if d.answer for x in qs.asked_before(p, said) if qs.pick(qs.ASKED["size_walls"][1], said[x]).words == d.answer}
    for place, key in said.items():
        if not place.startswith("size_walls|") or place.startswith("size_walls|looked|") or place in now or place in used or not (c := qs.pick(qs.ASKED["size_walls"][1], key)).then:
            continue
        st, left = place.split("|")[1], False
        for h, n, of in zip(both, names, reached, strict=True):
            on = _held(n, st, {x for _, x in of.get(place, ())})
            if c.does == qs.KEPT and set(on) & set(h.model.walls):
                h.question(text("size_walls"), st, *on)
                h.doubts.append(_told(Doubt("size_walls", st, text("size_walls"), on, place=place), c))
                left = True
        if not left:
            both[0].doubts.append(told(Doubt("no_effect", st, text("size_walls"), of="size_walls", place=place), c.words, True, NEEDLESS))


Name = tuple[str, str]                    # a storey, and what one of its elements is called in every run and in both readings


def _names(both: Sequence[Held]) -> tuple[dict[Name, Name], dict[Name, Name]]:
    """Each reading's own ids, as (storey, id), to lasting names, from the run with no answers. The id held is no name: it moves when another element is
    left out. The second reading's go by the first's in the same place."""
    a, b = both
    pairs = pair_rooms(a.model, b.model, listed=False) | _pair_walls(a, b) | op.pair_windows(a, b)
    own = own_ids(a)
    return {k: k for k in own.values()}, {_raw(k): own.get(pairs.get(i, ""), _second(_raw(k), b)) for k, i in b.ids.items()}


def own_ids(h: Held) -> dict[str, Name]:
    """Each id held to the reading's own, under which a question seen by eye keeps it."""
    return {i: _raw(k) for k, i in h.ids.items()}


def _held(names: Mapping[str, Name], storey: str, of: Iterable[str]) -> tuple[str, ...]:
    """The ids held of these names. A space found again without a wall answers for each of its parts."""
    want = set(of)
    return tuple(i for i, (st, x) in names.items() if st == storey and (x in want or want & set(x.split("+"))))


def _raw(k: Name) -> Name:
    return k[0], k[1].split("/")[0] if k[1].startswith("R") else k[1]            # the parts of a space an answer parts keep its name


def _second(k: Name, h: Held) -> Name:
    """What only the second reading has, marked as its own; but for a window, whose name is the one look's, given to both."""
    return k if k in op.names(h) else (k[0], f"2:{k[1]}")


def _called(both: Sequence[Held], names: Sequence[Mapping[Name, Name]]) -> tuple[dict[str, Name], dict[str, Name]]:
    """Each id held in this run to its lasting name. The one way from an element in a doubt or an answer to the same element in another run."""
    (one, two), (a, b) = map(own_ids, both), (h.model for h in both)
    first, second = {i: names[0].get(k, k) for i, k in one.items()}, {i: names[1].get(k, _second(k, both[1])) for i, k in two.items()}
    if any(h.into for h in both):                             # a room found again without a wall: named by the first reading's in the same place, too
        second |= {i: first[of] for i, of in pair_rooms(a, b, listed=False).items() if i in b.rooms and (two[i] not in names[1] or one[of] not in names[0])}
    return first, second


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
    op.windows_apart(*both)
    _placed(both[0], names[0], before[0], says)


def _placed(h: Held, names: Mapping[str, Name], before: Mapping[tuple, str], says: dict[str, str]) -> None:
    """Each doubt's place. One at a point of the plan keeps the name the run with no answers gave it: words with a number in them count anew when another goes.
    `says`: the words asked at each place. A doubt there in other words has a place of its own: no answer settles what its question did not say."""
    for n, d in enumerate(h.doubts):
        if d.waits is None and not d.place:
            place, words = before.get((d.asks, d.storey, d.at)) or qs.place(d, lambda i: names[i][1] if i in names else i), qs.bare(d)
            if says.setdefault(place, words) != words:
                place = f"{place}|{words}"
            h.doubts[n] = replace(d, place=place)


def _naming(h: Held, d: Doubt) -> Doubt:
    """An answer only written down about a room with no line of its own, as its ceiling is all open: the total says which room it is of (W1.540)."""
    of = {"all_open": "ceiling", "all_hole": "floor"}.get(d.kind)
    rooms = [li.called(h, h.model.rooms[i]) for i in d.about if i in h.model.rooms] if of and d.is_kept else []
    return replace(d, found=f"of the {of} of {', '.join(rooms)} {d.found}") if rooms else d


def _settle(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice], said: Mapping[str, str] | None = None) -> None:
    """The answers onto the doubts of both readings, and what they change: in both, whichever of them had the doubt."""
    bare, more, pairs = set(), [], _said_two(both, names, chosen)
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            c, on = chosen.get(d.place) if d.waits is None else None, {n[i] for i in d.about if i in n}
            if c and c.does == qs.NAMES:
                h.names.update(dict.fromkeys(d.about, c.name))
            if c and c.does == qs.SHORTER:
                bare |= on
            more += [(c, on)] if c and c.settles and not d.answer else []             # spaces that are one now have the names of both, and need no more
    for h, n in zip(both, names, strict=True):
        h.bare |= {i for i in h.model.rooms if n.get(i) in bare}
        h.two |= {i for i in h.model.openings if n.get(i) in pairs}
        out = [d if d.waits or d.answer else _naming(h, _put(d, chosen, {})[0]) for d in h.doubts]
        out = [next((told(d, c.words, True, c.then) for c, rooms in more if d.asks in c.settles and rooms & {n.get(i) for i in d.about} and not d.answer), d) for d in out]
        h.doubts = _walls_left_open(h, n, [*out, *_widths_left_open(h, n)], said or {})


def _said_two(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> set[Name]:
    """The doors that a person said are two side by side (W1.495)."""
    return {n[i] for h, n in zip(both, names, strict=True) for d in h.doubts if d.place in chosen and chosen[d.place].does == qs.TWO
            for i in d.about if i in n and i in h.model.openings}


def _widths_left_open(h: Held, names: Mapping[str, Name]) -> list[Doubt]:
    """Two doors side by side, by an answer: the count is settled, and how wide each is nobody has read (W1.495)."""
    out = []
    for o in (h.model.openings[i] for i in sorted(h.two)):
        about = o.id, *pl.doorway(h.model, o)
        h.question(text("two_wide"), o.storey, *about)
        out.append(Doubt("two_wide", o.storey, text("two_wide"), about, place=f"two_wide|{o.storey}|{names[o.id][1]}"))
    return out


def _walls_place(h: Held, names: Mapping[str, Name], d: Doubt) -> str:
    """The place of the question on the walls that a yes to this doubt leaves open."""
    rooms = sorted({names[i][1] for i in d.about if i in names and i in h.model.rooms} or {names[i][1] for i in d.about if i in names})
    return f"size_walls|{d.storey}|{','.join(rooms)}"


def _walls_reached(h: Held, names: Mapping[str, Name], had: Mapping[str, set[Name]]) -> dict[str, set[Name]]:
    """By that place, what each such doubt names, beside what is known already: a space found again may ask no more of it."""
    out = dict(had)
    for d in h.doubts:
        if spares_the_walls(d, h.model.walls):
            place = _walls_place(h, names, d)
            out[place] = out.get(place, set()) | {names[i] for i in d.about if i in names}
    return out


def _walls_left_open(h: Held, names: Mapping[str, Name], doubts: Sequence[Doubt], said: Mapping[str, str]) -> list[Doubt]:
    """A yes settles the walls only where the question is about one (`doubts.ABOUT_A_WALL`). Any other the question reached stay in doubt, in words of their own: nobody was asked about them (W1.474)."""
    out, left, outside = [], {}, set()
    for d in doubts:
        if not (d.settled and spares_the_walls(d, h.model.walls)):
            out.append(d)
            continue
        out.append(replace(d, kind="room_right", of=d.asks))
        left.setdefault((d.storey, _walls_place(h, names, d)), {}).update(dict.fromkeys(d.about))
        outside |= {(d.storey, _walls_place(h, names, d))} if on_the_outside(d, h.model.walls) else set()
    for (st, place), about in left.items():                   # two wordings of one room: one doubt on its walls
        h.question(text("size_walls"), st, *about)
        d = Doubt("size_walls", st, text("size_walls"), tuple(about), place=place)
        if place not in said and (of := {said[x]: x for x in qs.asked_before(place, said)}):                 # said of the walls of a part: a "no" holds for the whole, a yes only where every part has one
            key = next((k for k in of if k not in ("yes", qs.UNKNOWN)), None) or ("yes" if set(of) == {"yes"} and _every_part(place, said) else None)
            said = said | {place: key} if key else said
        # a length round the house that was in no doubt is in none by a yes; a "no" is a person's word on these walls
        d = _put(d, {}, said)[0]
        out.append(d if (st, place) in outside or d.is_kept else replace(d, kind="size_inside", of=d.asks))
    return out


@dataclass(frozen=True)
class Gone:
    """A door or a wall an answer took out of a reading."""
    key: Name                             # the reading's own id
    does: str
    text: str
    words: str                            # the answer
    place: str = ""                       # a wall: under one name in both readings, so that a line says it once
    rooms: tuple[Name, ...] = ()          # a door: the rooms beside it, by their lasting names
    kind: str = ""                        # the doubt that says so, where it is not the usual one

    def said(self, h: Held, names: Mapping[str, Name]) -> Doubt:
        """What the rooms beside it say, once the reading is held again without it."""
        about = h.into.get(self.key, ()) if self.does == qs.NO_WALL else tuple(i for st, x in self.rooms for i in _held(names, st, (x,)))
        return told(Doubt(self.kind or ("wall_out" if self.does == qs.NO_WALL else "door_out"), self.key[0], self.text, tuple(dict.fromkeys(about)), place=self.place), self.words, True, qs.THEN[self.does])


def _said_of_rooms(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice],
                   m2: Mapping[str, nf.M2]) -> dict[str, tuple[qs.Choice, str, str, list[RoomSaid]]]:
    """What the answers say of rooms, by place: the choice, the kind of question, the storey, and the same rooms in each reading, by its own ids."""
    out = {}
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            if d.waits is not None or d.answer or not (c := chosen.get(d.place)) or d.place in out:
                continue
            if c.does == qs.ADDS and (both_ := ds.said(h, d, c, RoomSaid)):
                out[d.place] = c, d.asks, d.storey, both_
            if c.does in (qs.ONE_SPACE, *qs.SLOPING, qs.NO_FLOOR):
                about, said = {n[i] for i in d.about if i in n and i in h.model.rooms}, []
                for x, of in zip(both, names, strict=True):
                    said.append(RoomSaid(d.storey, c.does, nf.read_as(x, of, about),
                                         *((nf.by_room(x, of, about, m2[d.place]), d.asks, d.text, c.words, d.place) if c.does == qs.NO_FLOOR else ())))
                out[d.place] = c, d.asks, d.storey, said
    return out


def _room_told(h: Held, names: Mapping[str, Name], place: str, c: qs.Choice, asks: str, x: RoomSaid) -> Doubt | None:
    """What the rooms say once the reading is held again with that answer in it. None: it could not be worked in.
    Nor of m2, or a door that is there: the doubt itself says it (`TOLD`)."""
    if c.does in TOLD:
        return None
    kind, own = "one_space" if c.does == qs.ONE_SPACE else "slope_said", own_ids(h)
    here = h.into.get((x.storey, "+".join(x.rooms)), ()) if c.does == qs.ONE_SPACE else tuple(i for i in h.model.rooms if own[i][0] == x.storey and set(own[i][1].split("+")) & set(x.rooms))
    return _told(Doubt(kind, x.storey, text(kind), here, of=asks, place=place), c) if here else None


def _carried(both: Sequence[Held], said: Mapping[str, str], known: Iterable[str]) -> dict[str, str]:
    """The answers with those that hold in other words too: a space that is one now has the answers of its parts, where each part that was asked has one. If they
    are not the same, the one that settles least goes first, so that nothing is said to be right that a person said is not. `known`: every place asked about so far."""
    out, now = dict(said), {d.place for h in both for d in h.doubts}
    before = [x for x in known if x not in now]
    for d in (d for h in both for d in h.doubts if d.waits is None and d.asks in qs.ASKED and qs.is_asked(d) and d.place not in said):
        of, options = qs.asked_before(d.place, before), qs.choices(d)
        if of and all(x in said for x in of) and all(said[x] in {qs.UNKNOWN, *(c.key for c in options)} for x in of):
            out[d.place] = min((qs.pick(options, said[x]) for x in of), key=lambda c: (c.does == qs.SETTLES, c.key == qs.UNKNOWN)).key
    return out


def _taken_out(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> list[list[Gone]]:
    """The doors and the walls an answer took out, in each reading, whichever of them had the doubt. A wall of another shape at the same place, as a thin one
    where the other reading has a thick one, is not what was asked about: it stays, and the two readings differ there."""
    gone = {n[i]: c for h, n in zip(both, names, strict=True) for d in h.doubts if d.waits is None and (c := chosen.get(d.place)) and c.does in (qs.DROPS, qs.NO_WALL)
            for i in d.about if i in ({**h.model.openings, **h.model.lone_doors} if c.does == qs.DROPS else h.model.walls)}
    shapes = [(n[i], body_of(h.model.walls[i])) for h, n in zip(both, names, strict=True) for d in h.doubts if d.kind == "not_new" for i in d.about]
    out = []
    for h, n in zip(both, names, strict=True):
        ids, mine = {i: k for k, i in h.ids.items()}, []
        for o in (o for o in h.model.openings.values() if n.get(o.id) in gone):
            mark = f"door {o.mark}" if o.mark else "a door with no tag" if o.kind == "door" else "the open way"
            mine.append(Gone(ids[o.id], qs.DROPS, text("door_out", mark), gone[n[o.id]].words, rooms=tuple(n[r] for r in pl.doorway(h.model, o))))
        for x in (x for x in h.model.lone_doors.values() if n.get(x.id) in gone):
            mine.append(Gone(ids[x.id], qs.DROPS, text("lone_door_out", f"door {x.mark}" if x.mark else "a door with no tag"), gone[n[x.id]].words, kind="lone_door_out"))
        for w in (w for w in h.model.walls.values() if n.get(w.id) in gone and any(k == n[w.id] and same_shape(body_of(w), x) for k, x in shapes)):
            mine.append(Gone(ids[w.id], qs.NO_WALL, text("wall_out", f"what we read as a wall {w.thickness:.3f} m thick"), gone[n[w.id]].words, "|".join(("wall_out", *n[w.id]))))
        out.append(mine)
    return out


def _doors_out(h: Held, of: Sequence[Gone]) -> list[Taken]:
    """The doors that go with what an answer took out of a reading: those said not to be there, and those in a wall that is none. Told while they are still held."""
    ids, out = {h.ids[x.key] for x in of}, []
    for o in (o for o in h.model.openings.values() if o.kind == "door" and ids & {o.id, o.wall}):
        out.append(Taken(o.storey, o.mark, pl.middle(h.model, o), 0.0 if o.id in ids else h.model.walls[o.wall].thickness))
    return out + [Taken(x.storey, x.mark, x.middle) for x in h.model.lone_doors.values() if x.id in ids]


def _written_down(both: Sequence[Held], of_rooms: Mapping[str, tuple]) -> dict[str, qs.Choice]:
    """The answers about rooms that changed nothing in the first reading, whose numbers the list shows, though that asks them: by place, as they are written down."""
    out = {}
    for place, (c, *_) in of_rooms.items():
        if c.does in TOLD:
            continue
        first, second = ([d for d in h.doubts if d.place == place] for h in both)
        if not any(d.answer for d in first or second):
            both[1].doubts = [d for d in both[1].doubts if not (d.place == place and d.answer)]
            out[place] = replace(c, does=qs.KEPT, did=NO_LINE if c.does == qs.ONE_SPACE else NO_SLOPE, settles=())
    return out


def _do_not_meet(said: Mapping[str, str]) -> frozenset[str]:
    """The floors whose outside walls only touch, by the places that were shown, of which a person said that they do not meet: held again, open (W1.505)."""
    return frozenset(place for place, key in said.items() if place.startswith("ring_bodies|") and key == "no")


def work(pair: Sequence[Sequence[Reading]], asks: Sequence[ak.Ask] = (), seen: Sequence[Seen] = (), said: Mapping[str, str] | None = None,
         m2: Mapping[str, nf.M2] | None = None) -> Work:
    """The list, start to end, with these answers: `said` holds a choice for each place, and for each question by number ("ask 3").
    `m2`: by place, how many m2 have no floor; of several rooms by room, as `Spot.rooms_m2` names them."""
    said, m2 = dict(said or {}), dict(m2 or {})
    if any(a.storey == b.storey and a.openings != b.openings for a, b in zip(*pair, strict=False)):
        raise ValueError("two looks at the openings of one storey: only one, given to both readings, can be used (P892)")
    base = tuple(hold(r, asks) for r in pair)                 # with no answers: what names every element and place
    lasting, says = _names(base), {}
    names = _called(base, lasting)
    _place_all(base, names, ({}, {}), says)
    spots = [_spots(h) for h in base]
    apart = _do_not_meet(said)

    def run(without: Sequence[Iterable[Name]] = ((), ()), taken: Sequence[Sequence[Taken]] = ((), ()), rooms: Sequence[Sequence[RoomSaid]] = ((), ())) -> tuple[tuple[Held, Held], tuple[dict[str, Name], dict[str, Name]]]:
        both = tuple(hold(r, asks, x, t, s, apart) for r, x, t, s in zip(pair, without, taken, rooms, strict=True))
        names = _called(both, lasting)
        _place_all(both, names, spots, says)
        return both, names
    both, own = base, {k.removeprefix(ASK): v for k, v in said.items() if k.startswith(ASK)}
    if any((own, apart)):
        asks = ak.answered(asks, own)
        both, names = run()
    gone, taken, of_rooms = ([], []), ([], []), {}
    chosen, asked = _chosen(both, said, m2), {d.place: d for h in both for d in h.doubts}
    reached = [_walls_reached(h, n, {}) for h, n in zip(both, names, strict=True)]
    while True:                                               # a space found again has questions of its own, and they may be answered already
        new = [[x for x in of if x.key not in {y.key for y in had}] for of, had in zip(_taken_out(both, names, chosen), gone, strict=True)]
        rooms = {k: v for k, v in _said_of_rooms(both, names, chosen, m2).items() if k not in of_rooms}
        if not any(new) and not rooms:
            break
        for h, of, had, out in zip(both, new, gone, taken, strict=True):
            out += _doors_out(h, of)
            had += of
        of_rooms |= rooms
        both, names = run([[x.key for x in of] for of in gone], taken, [[v[3][n] for v in of_rooms.values()] for n in (0, 1)])
        asked = {d.place: d for h in both for d in h.doubts} | asked
        reached = [_walls_reached(h, n, had) for h, n, had in zip(both, names, reached, strict=True)]
        said = _carried(both, said, says)
        chosen = _chosen(both, said, m2) | chosen
    for n, (h, of) in enumerate(zip(both, gone, strict=True)):
        h.doubts += dict.fromkeys(x.said(h, names[n]) for x in of)
        for place, (c, asks_, _, x) in of_rooms.items():
            if d := _room_told(h, names[n], place, c, asks_, x[n]):          # a line says it once, though each reading may call the rooms otherwise
                h.doubts.append(replace(d, found="") if any((y.kind, y.about) == (d.kind, d.about) for y in h.doubts) else d)
    chosen |= _written_down(both, of_rooms)
    if gone[0] or gone[1] or of_rooms:
        both[0].doubts += _needless(both, said, asked)
    _settle(both, names, chosen, said)
    if gone[0] or gone[1] or of_rooms:
        _walls_needless(both, names, said, reached)

    def put(d: Doubt) -> tuple[Doubt, bool]:
        d, c = _put(d, chosen, said)
        return d, c is not None and c.does == qs.OTHER
    lines, rows, extra = compare(*(li.lines(h, nrm.HOLES) for h in both), pairs := pair_rooms(*(h.model for h in both)) | op.pair_windows(*both), put, lambda i: names[0][i][1] if i in names[0] else i,
                                doorways_apart(*(h.model for h in both), pairs))
    for x in seen:
        lines = _looked(both[0], names[0], lines, x, said)
    return Work(both, asks, said, tuple(seen), names, lines, rows, extra, m2)


def _looked(h: Held, names: Mapping[str, Name], lines: Sequence[li.Line], x: Seen, said: Mapping[str, str]) -> list[li.Line]:
    on = _held(names, x.storey, x.elements)
    d = Doubt("looked", x.storey, x.cause, on, place=x.place)
    c = told_from(x.place, x.choices or qs.choices(d), said)
    items = (*x.items, *(AREAS if li.INSIDE_WALL in x.items else ()), *((li.DOORWAY,) if li.INSIDE_DOOR in x.items else ()))      # a wall's areas go with its length, a door's floor with its count
    hit = {y.key for y in lines if y.storey == x.storey and y.what != li.TOTAL and y.item in items and set(on) & set(y.elements)}
    out, less = [], _held(names, x.storey, c.less) if c else ()
    for y in lines:
        off = [i for i in less if i in y.elements] if c and y.key in hit and y.item != li.DOORWAY else []
        whole = y.item == li.OUTSIDE_WALL and h.model.is_closed(x.storey)      # measured round the ring: no wall can come off it alone
        out.append(y if not off or whole else replace(y, quantity=y.quantity - _much(h, y, off), elements=tuple(e for e in y.elements if e not in off)))
        if off and whole:
            c = replace(c, does=qs.KEPT)
    d = _told(d, c) if c else d
    apart = {}
    if d.settled and not x.choices and any(i in h.model.rooms for i in on) and any(i in h.model.walls for i in on) and spares_the_walls(d, h.model.walls):          # a room and its walls marked together
        left = _put(Doubt("size_walls", x.storey, text("size_walls"), on, place=f"size_walls|{x.place}"), {}, said)[0]
        apart = {y.key: left for y in lines if y.key in hit and y.item in (*ANY_WALL, li.DOORWAY)}
    return li.doubted(out, lambda y: [apart.get(y.key, d)] if y.key in hit else ())


def _much(h: Held, y: li.Line, walls: Sequence[str]) -> float:
    """What these walls add to the line: of a part of the job only the stretches that it counts (W1.543)."""
    if y.item not in AREAS or not walls:
        return sum(scope.of_wall(h, w).long if y.item == li.INSIDE_WALL else w.length for w in (h.model.walls[i] for i in walls))
    x = li.walls_of_list(h, walls)
    return x.gross - (x.off if y.item == li.WALL_NET else 0.0)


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
            raise ValueError(f"answer {n}: m2 for a place it gives no answer at: {', '.join(other)}")
        if why := next((y for p, x in a.m2.items() if p in at and (y := nf.refused(at[p], a.spots[p], x))), ""):
            raise ValueError(f"answer {n}: {why}")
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
        raise ValueError(f"answer {n}: there is no question {a.question!r}")
    if not a.spots:
        raise ValueError(f"answer {n}, to {a.question!r}, names no place")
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
            raise ValueError(f"answer {n}: question {a.question!r} has no place {place!r}")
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


__all__ = ["ASK", "BANDS", "Answer", "Question", "Seen", "Spot", "Step", "Stop", "Work", "in_words", "own_ids", "play", "replay", "stop", "work"]
