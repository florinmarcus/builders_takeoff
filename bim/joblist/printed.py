"""The heights the heights step found, put on the list's own storeys and rooms by name (design: architecture/design/quantities.md, "From the heights step").

The AI picked each number by its id in two blind looks, and code read it. One that finds no storey or no one room by its name is a question; it stands on no other.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace

from bim.bimmodel import Basis, Source
from bim.bimmodel.room_rules import ROOM_H_M
from bim.joblist import by_eye as eye

SURE = (Basis.DIMENSIONED, Basis.CALCULATED)                  # what the step hands on as found; an assumed one stands in a list of its own
SLOPES = "sloping or stepped"
WORDS = {                                 # what the step asks, by its cause (`settle.CAUSES`): the kind of doubt here, and its words. {}: the rooms
    "not sure": ("height_unsure", "We could not tell which printed number is the height from floor to ceiling of {}"),
    "sheets disagree": ("height_two", "The sheets print two heights from floor to ceiling for {}"),
    "not printed": ("height_none", "No height from floor to ceiling is printed for {}"),
}


@dataclass(frozen=True)
class At:
    """A room as the step names it: its printed name, and a place in it where two rooms have that name."""
    name: str
    place: tuple[float, float] | None = None


@dataclass(frozen=True)
class Asked:
    """A question of the step: its cause, the rooms, and what the sheets say. No rooms: the storey's own levels."""
    cause: str
    rooms: tuple[At, ...]
    says: str


@dataclass(frozen=True)
class Storey:
    """What the step found for one storey of the list. `strays`: storeys of its file that are none of the list's by name."""
    heights: tuple[tuple[eye.Height, tuple[At, ...], tuple[At, ...]], ...] = ()       # its rooms, none named: the rest of the storey; and those both looks gave it as one printed number
    ceilings: tuple[At, ...] = ()                             # sloping or stepped, by both looks
    level: eye.Level | None = None
    rise: eye.Rise | None = None
    strays: tuple[str, ...] = ()
    asked: tuple[Asked, ...] = ()

    @property
    def levels_unsure(self) -> bool:
        return any(not q.rooms for q in self.asked)


@dataclass(frozen=True)
class Said:
    """A doubt: its kind, its words and the rooms it is about. `place`: what every run and both readings call it, where the rooms held cannot say it."""
    kind: str
    words: str
    rooms: tuple[str, ...] = ()
    place: str = ""


@dataclass(frozen=True)
class Joined:
    """The same on the rooms of one reading, by the reading's ids. An assumed height is always about a room with a doubt in `said`."""
    heights: Mapping[str, eye.Height]
    ceilings: tuple[eye.Ceiling, ...]
    said: tuple[Said, ...]


def storeys(file: Mapping, names: Sequence[str]) -> dict[str, Storey]:
    """The step's file by the list's own storeys. A file that the step cannot have written is an error."""
    ours, theirs = {_plain(n): n for n in names}, {_plain(x["name"]): x for x in file["storeys"]}
    if len(ours) < len(names) or len(theirs) < len(file["storeys"]):
        raise ValueError("two storeys go by one name, so no height can be put on either")
    out = {name: _storey(theirs[k]) if k in theirs else Storey() for k, name in ours.items()}
    if strays := tuple(x["name"] for k, x in theirs.items() if k not in ours and _holds(x)):
        first = next((n for k, n in ours.items() if k not in theirs), names[0])
        out[first] = replace(out[first], strays=strays)
    return out


def _plain(name: str) -> str:
    return " ".join(name.casefold().split())


def _holds(x: Mapping) -> bool:
    return bool(x["by_eye"] or x["assumed"] or x["asked"] or x["ceilings"] or any(x["levels"].values()))


def _storey(x: Mapping) -> Storey:
    if "asked" not in x:
        raise ValueError(f"{x['name']}: this file of the heights step is from before W1.378 and does not say which rooms it asks about; settle it again (`--only settle`, no AI)")
    floor, up = x["levels"]["floor_level"], x["levels"]["floor_to_floor"]
    return Storey((*((_height(i), _rooms(i), _rooms(i, "printed", "printed_called")) for i in x["by_eye"]), *((_height(i, (Basis.ASSUMED,)), _rooms(i), ()) for i in x["assumed"])),
                  tuple(a for i in x["ceilings"] for a in _rooms(i)),
                  eye.Level(floor["number"], *_known(floor)) if floor else None, eye.Rise(up["number"], *_known(up)) if up else None,
                  asked=tuple(Asked(q["cause"], _rooms(q), q["says"]) for q in x["asked"]))


def _height(i: Mapping, may: Sequence[Basis] = SURE) -> eye.Height:
    if not ROOM_H_M[0] <= i["number"] <= ROOM_H_M[1]:
        raise ValueError(f"the heights step gives a room {i['number']} m, which it never does")
    source, basis = _known(i, may)
    return eye.Height(i["number"], source, basis=basis)


def _known(i: Mapping, may: Sequence[Basis] = SURE) -> tuple[Source, Basis]:
    word, _, how = i["how"].partition(": ") if "basis" not in i else (i["basis"], "", i["how"].removeprefix(f"{i['basis']}: "))      # a file saved before W1.376 has it in `how` alone
    basis = Basis(word)
    if basis not in may:
        raise ValueError(f"the heights step hands on a height as {word!r}: here it can only be {' or '.join(b.value for b in may)}")
    return Source(i["sheet"], i["page"], f"{eye.CODE}: {word}: {how}"), basis


def _rooms(i: Mapping, key: str = "rooms", names: str = "called") -> tuple[At, ...]:
    """A place with no name beside it cannot be checked by name, so it goes on as a room with none."""
    refs = i.get(key, ())
    return tuple(At(x) if isinstance(x, str) else At(name, tuple(x)) for x, name in zip(refs, i.get(names) or [""] * len(refs), strict=True))


def join(s: Storey, given: Sequence, find: Callable[[eye.Ref], list[str]], names: Mapping[str, Sequence[str]], plan: Source, said: Collection[str] = ()) -> Joined:
    """`given`: what a person gave by hand, which wins; `find`: the reading's rooms a name or a place means; `names`: those printed in each room.
    `plan`: the storey's own sheet, for a ceiling whose sheet the looks do not name. `said`: the rooms whose height an answer gave: nothing here is about it."""
    whole, own = None, {}
    for x in (x for x in given if isinstance(x, eye.Height) and not x.of_walls and ROOM_H_M[0] <= x.number <= ROOM_H_M[1]):
        whole = whole if x.rooms else x
        own |= {i: x for ref in x.rooms for i in find(ref)}
    out = _Rooms(s, find, names, set(names) if whole else {*own, *said})
    heights = out.heights()
    twice: dict[tuple[eye.Height, eye.Height], list[str]] = {}
    for i in list(heights):
        if hand := own.get(i, whole):
            twice.setdefault((hand, replace(heights.pop(i), rooms=(), printed=())), []).append(i)
    out.said += [Said("two_heights", _both(f"{hand.number:.3f} m", hand.source, f"{code.number:.3f} m", code.source), tuple(on)) for (hand, code), on in twice.items()]
    ceilings, by_hand = [], {i: x for x in reversed(given) if isinstance(x, eye.Ceiling) for ref in x.rooms for i in find(ref)}
    source = Source(plan.drawing, plan.page, f"{eye.EYE}: two looks at the job's sheets both call it {SLOPES}; they do not say on which sheet")
    for a in s.ceilings:
        if (i := out.one(a, f"The sheets show a ceiling that is {SLOPES}")) is None:
            continue
        if i in by_hand and by_hand[i].word != SLOPES:
            out.said.append(Said("two_heights", _both(f"a {by_hand[i].word} ceiling", by_hand[i].source, f"one that is {SLOPES}", source), (i,)))
        elif i not in by_hand:
            ceilings.append(eye.Ceiling((a.place or a.name,), SLOPES, source))
    strays = [Said("height_lost", f"The sheets give heights for a storey called {x}, and we have none of that name, so they are used nowhere. Which storey is it?") for x in s.strays]
    return Joined(heights, tuple(ceilings), (*strays, *out.said))


def two_levels(a: str, by_hand: Source, b: str, by_code: Source) -> str:
    return _both(a, by_hand, b, by_code)


def _both(a: str, by_hand: Source, b: str, by_code: Source) -> str:
    return f"Two heights were given for one thing. By hand: {a} ({by_hand.drawing}, page {by_hand.page}). By our heights step: {b} ({by_code.drawing}, page {by_code.page}). The one by hand is used."


@dataclass
class _Rooms:
    s: Storey
    find: Callable[[eye.Ref], list[str]]
    names: Mapping[str, Sequence[str]]
    by_hand: set[str]                                         # the rooms whose height a person gave: nothing is asked about it
    said: list[Said] = field(default_factory=list)
    missed: bool = False                                      # a room of the step that is none of ours by name: it may be one with no name
    unsure: set[str] = field(default_factory=set)             # ours that go by the name of another
    lost: set[At] = field(default_factory=set)                # the step's rooms already asked about as not found

    def _of(self, a: At) -> tuple[list[str], list[str]]:
        """Our rooms of that name, and those of them it can be."""
        by_name = self.find(a.name) if a.name else []
        return by_name, [i for i in by_name if i in self.find(a.place)] if a.place else by_name

    def one(self, a: At, gives: str) -> str | None:
        """The one room the step means; else a question."""
        by_name, got = self._of(a)
        if len(got) == 1:
            return got[0]
        self.lost.add(a)
        if by_name:
            self.unsure |= set(by_name)
            self.said.append(Said("height_lost", f"{gives} for {_called(a)}, and we cannot tell which of our rooms of that name it is for, so it is not used. Which one is it?", tuple(by_name)))
        else:
            self.missed = True
            self.said.append(Said("height_lost", f"{gives} for {_called(a)}, and we hold no room of that name on this storey, so it is not used. Which room is it?", tuple(i for i, n in self.names.items() if not n)))
        return None

    def heights(self) -> dict[str, eye.Height]:
        """Each room's height: the one that all the names printed in it have. The rest of the storey's goes to no room that may be one the step gave another."""
        on: dict[str, dict[At, eye.Height]] = {}
        rest = next((x for x, rooms, _ in self.s.heights if not rooms), None)
        shown = [(got[0], x.number, a.place or a.name) for x, _, of in self.s.heights for a in of if len(got := self._of(a)[1]) == 1]
        for x, rooms, _ in self.s.heights:
            for a in rooms:
                if i := self.one(a, f"The sheets give {x.number:.3f} m from floor to ceiling ({x.source.drawing}, page {x.source.page}){', assumed,' if x.basis is Basis.ASSUMED else ''}"):
                    on.setdefault(i, {})[a] = x
        asked = self._asked()
        out = {}
        for i, printed in self.names.items():
            of, some = list(on.get(i, {}).values()), i in on
            whole = len(of) >= len(printed) and some
            if rest and not whole and i not in self.unsure and (some or printed or not self.missed):
                of.append(rest)
                whole = True
            if not of:
                continue
            if whole and len({x.number for x in of}) == 1:
                x = next((x for x in of if x.basis is Basis.ASSUMED), of[0])          # no better than the weakest
                out[i] = replace(x, rooms=() if x is rest and not self.missed and not self.unsure else (i,), printed=tuple(ref for k, n, ref in shown if (k, n) == (i, x.number)))
            elif i not in self.by_hand:
                tall = "; ".join(dict.fromkeys(f"{x.number:.3f} m for {'the rest of the storey' if x is rest else ' and '.join(a.name for a, y in on[i].items() if y is x)} ({x.source.drawing}, page {x.source.page})" for x in of))
                more = "".join(f" {_words(q, rooms)}." for q, rooms in asked.pop(i, {}).items())      # one question a room
                self.said.append(Said("height_parts", f"We hold {' + '.join(printed)} as one space, and the sheets give {'its parts different heights' if whole else 'a height for part of it only'}: {tall}. None is used.{more} How high is it?", (i,)))
        words = self._ask(asked)
        if bare := [i for i, x in out.items() if x.basis is Basis.ASSUMED and i not in self.by_hand and i not in words]:
            raise ValueError(f"the heights step assumes a height for {', '.join(' + '.join(self.names[i]) for i in bare)} and asks nothing about it")
        return {i: replace(x, asked=words.get(i, "")) if x.basis is Basis.ASSUMED else x for i, x in out.items()}

    def _asked(self) -> dict[str, dict[Asked, tuple[At, ...]]]:
        """What the step asks, by our rooms. Its rooms that are none of ours, and are not asked about yet, are one question."""
        out: dict[str, dict[Asked, tuple[At, ...]]] = {}
        none = []
        for q in self.s.asked:
            for a in q.rooms:
                if len(got := self._of(a)[1]) == 1:
                    of = out.setdefault(got[0], {})
                    of[q] = (*of.get(q, ()), a)
                elif a not in self.lost:
                    none.append(a)
        if none:
            self.lost |= set(none)
            self.said.append(Said("height_lost", f"The sheets give no sure height from floor to ceiling for {_all(none)}, and we do not hold one room of that name on this storey. Which room is it?"))
        return out

    def _ask(self, asked: Mapping[str, Mapping[Asked, tuple[At, ...]]]) -> dict[str, str]:
        """One place a room, under one question a cause; rooms of one cause and one reason have the same words, which name the parts of a space only where one of them
        is not like the others. The words, by room."""
        out: dict[str, str] = {}
        for i, of in asked.items():
            if i in self.by_hand:
                continue
            (q, rooms), *more = of.items()
            alone = not more and len(rooms) >= len(self.names[i])
            out[i] = ". ".join(_words(x, () if alone else on) for x, on in of.items()) + ". What is it?"
            self.said.append(Said(WORDS[q.cause][0], out[i], (i,), f"{'+'.join(map(_lasting, dict.fromkeys(a for on in of.values() for a in on)))}|{'; '.join(x.says for x in of)}"))
        return out


def _lasting(a: At) -> str:
    return _called(a) + (f" at {a.place[0]:.2f};{a.place[1]:.2f}" if a.place else "")


def _called(a: At) -> str:
    return a.name or "a room with no name"


def _all(rooms: Sequence[At]) -> str:
    return ", ".join(_called(a) for a in rooms)


def _words(q: Asked, rooms: Sequence[At]) -> str:
    return WORDS[q.cause][1].format(_all(rooms) if rooms else "this room") + (f": {q.says}" if q.says else "")


__all__ = ["Asked", "At", "Joined", "Said", "Storey", "join", "storeys", "two_levels"]
