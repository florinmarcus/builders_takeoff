"""The list as worked out once: its questions, each with its places
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property

from bim.joblist import asks as ak
from bim.joblist import lines as li
from bim.joblist import no_floor as nf
from bim.joblist import questions as qs
from bim.joblist.answers.names import Name, _held
from bim.joblist.compare import Row, differ_place, pair_rooms
from bim.joblist.doubts import KINDS, US, Doubt, told
from bim.joblist.held import Held

ASK = "ask "                              # the questions a person wrote for this one job go by their number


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


def _put(d: Doubt, chosen: Mapping[str, qs.Choice], said: Mapping[str, str]) -> tuple[Doubt, qs.Choice | None]:
    c = chosen.get(d.place) or (told_from(d.place, qs.choices(d), said) if d.asks in qs.ASKED and qs.is_asked(d) else None)
    return (_told(d, c), c) if c else (d, None)


def _told(d: Doubt, c: qs.Choice) -> Doubt:
    return told(d, c.words, c.does != qs.KEPT, c.then)
