"""The stops ask whether inside walls are priced by type, once, and after a yes which type each one is (W1.546; design:
architecture/design/wall-types.md). What follows from it stands in `bim/joblist/wall_types.py`."""
from __future__ import annotations

import json
import math
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import replace
from itertools import pairwise
from typing import Protocol

from bim.bimmodel.type_said import MADE, NOT_GIVEN, plain
from bim.joblist import spans as sp
from bim.joblist.wall_types import SCREEN, STANDS, WORDS, TypesSaid, runs_of
from bim.run import gates
from bim.run.gates import Floor, Refused
from bim.run.question import FloorQuestion

FIRST_ASK = " Do you price inside walls by type?"
# for the one who writes the answer file, never read out to a person
FIRST_HOW = '"by_type": true where inside walls are priced by type. Left out, nothing more is asked of it.'
ASK = (" Which type is each inside wall? We do not read types. Give each with the numbers of its walls on the second picture, and whether it is framed, or "
       "brick or block. Which are glazed screens, or none? Which stand already, or none, or all others? With all others, name every new wall: \"new\" is for "
       "one whose type you do not know. Else a wall that you leave out is listed as new, its type not given. Of a wall that changes kind on its way give each "
       "part in metres, from the end with the dot: what you leave of it has no type.")
LARGE = " There are {} inside walls on this floor, so that picture is drawn twice as large."
HOW = ('With "yes" the answer may hold "types": by the name of each type "walls": the "place" of each of its walls in the question\'s "inside_walls", not its'
       ' number; and, if it is said, "made": "framed" or "brick or block". Of a wall that changes kind on its way "parts", in place of "walls" or beside it:'
       ' by the place of the wall a list of [from, to], in metres from the end with the dot ("from" in the question); "end" for its other end. "glazed '
       'screen" and "stands already" are given as a type is, with "walls" or "parts", and are none. Where there is no screen, or '
       'none stands, that word is "none". Where all others stand, "walls" of "stands already" is "all others": each wall that no type, screen or '
       'part names. So ask for each new wall by its number, and give one whose type is not known under "new", with "walls" or "parts": it is listed as new, '
       'its type not given. Before you write "all others", say back how many walls stand and how many metres, and how many are new and how many metres. '
       'Look whether the sheet tells new walls from standing '
       'ones by colour or fill: the whole sheet, with its key, is under "gate1/pages", and "walls_as_drawn" has the numbers on the plan in its own colours. '
       'If it does, show the person that picture, say which colour you took for new and which for standing, and which walls are new by it and which stand, '
       'by their numbers, and ask if that is right: one yes for all. Go by the colours on the plan, never by the key alone. Where they are not those of the '
       'key, or two sheets disagree on a wall, say both in that same question, and which you took; on a wall where two sheets disagree the plan that is '
       'measured holds for now. Those that stand go under "stands already"; a glazed screen in a new wall is a screen. If there is no key and no colour, or '
       'one is not plain, say so, and ask wall by wall, or leave the walls out. Never write it down without the yes.')

class Looked(Protocol):
    """A floor after its second stop."""
    floor: Floor


KIND, PICTURE, AS_DRAWN, MANY = "Inside walls", "walls.png", "walls as drawn.png", 40
ALL_OTHERS = "all others"                 # which walls stand, in one word
NEW = "new"                               # a wall named as new, its type not known: as one that is left out, but never among all others
END, ROUNDED_M = "end", 0.01               # a length is told in centimetres
NOTE = "Inside walls are listed by type, floor by floor: one name may mean two walls on two floors, so no type is added up over the house."


def wanted(got: Mapping, not_yours: Collection[str]) -> bool:
    """Whether the answer of the first stop says so. Never where the inside walls are not the person's work."""
    if not isinstance(x := got.get("by_type", False), bool):
        raise Refused(f"the first stop, by_type: {x!r} is not true or false")
    return x and KIND not in not_yours


def asked(seen: Mapping, is_wanted: bool) -> dict:
    """What the question file holds for it: each straight run with its number, which goes on from those of the outside sides. Empty: it is not asked."""
    if not is_wanted or not seen.get("inside_walls"):
        return {}
    return {"inside_walls": [{"wall": n, **x} for n, x in enumerate(seen["inside_walls"], 1 + len(seen.get("sides") or ()))], "walls_picture": PICTURE,
            "walls_as_drawn": AS_DRAWN}


def words(question: Mapping) -> str:
    if not question:
        return ""
    n = len(question["inside_walls"])
    return ASK + LARGE.format(n) * (n > MANY)


def taken(got: Mapping, floor: str, question: Mapping) -> TypesSaid | None:
    """The types in an answer of the second stop. None: none was given. One that cannot be is refused, and nothing of the answer is kept. A refusal goes into
    the status file, so it never says a type's name, which is the person's own: a type goes by its place in the answer."""
    if (x := got.get("types")) is None:
        return None
    at = f"the second stop, {floor}, types"
    if not question:
        raise Refused(f"{at}: no type was asked for here. Inside walls are asked about where the first stop's answer has "
                      '"by_type": true, and the floor has any')
    runs = {w["place"]: w for w in question["inside_walls"]}
    when = gates.when(got, f"the second stop, {floor}", "with the types")
    if not isinstance(x, Mapping) or not x:
        raise Refused(f"{at}: that is no answer. It is each type by its name, with its walls")
    x, no_others = _others_named(x, at, runs)
    none_of = tuple(w for w in WORDS for name, its in x.items() if its == gates.NONE and plain(name) == plain(w))
    out: list[tuple[str, str, tuple[str, ...]]] = []
    names: dict[str, int] = {}
    whose: dict[str, int] = {}
    whole: dict[str, int] = {}
    cut: dict[str, list[tuple[float, float, str]]] = {}
    for n, (raw, its) in enumerate(x.items(), 1):
        name = " ".join(raw.split())
        if not name:
            raise Refused(f"{at}: type {n} has no name")
        if plain(name) == plain(NOT_GIVEN):
            raise Refused(f"{at}: type {n} can not have that name. The walls you leave out are called so")
        if other := names.get(plain(name)):
            raise Refused(f"{at}: the names of types {other} and {n} differ in capitals or spaces alone. "
                          "Write one type in one way, or give one of them another name")
        names[plain(name)] = n
        word = next((w for w in (*WORDS, NEW) if plain(w) == plain(name)), "")
        if word in none_of:
            continue
        made, places = _one(its, f"{at}, type {n}", runs, whose, n, bool(word))
        for p, of in _parts(its, f"{at}, type {n}", runs).items():
            cut.setdefault(p, []).extend((a, b, word or name) for a, b in of)
        if word:
            cut |= {p: [*cut.get(p, ()), (0.0, _long(runs[p]), word)] for p in places}
        else:
            out.append((name, made, tuple(i for p in places for i in runs[p]["walls"])))
            whole |= dict.fromkeys(places, n)
    for p, of in cut.items():
        _no_two(sorted(of), f"{at}, wall {runs[p]['wall']}", whole.get(p))
    none_of += _none_stands(no_others, cut, runs)
    return TypesSaid(when, tuple(out), tuple(y for p, of in cut.items() for y in _by_wall(runs[p], of)), none_of)


def _none_stands(no_others: bool, cut: Mapping[str, Sequence[tuple[float, float, str]]], runs: Mapping[str, Mapping]) -> tuple[str, ...]:
    """All others were said to stand and every wall has a name: then none stands, unless one that was given in parts has metres left with no word."""
    has_rest = any(sum(b - a for a, b, _ in of) < _long(runs[p]) - ROUNDED_M / 10 for p, of in cut.items())
    return (STANDS,) if no_others and not has_rest else ()


def _others_named(x: Mapping, at: str, runs: Iterable[str]) -> tuple[Mapping, bool]:
    """The answer with "all others" written out: every wall that no type, screen or part names; and whether there is none such."""
    def named(its: object, k: str) -> set[str]:
        of = its.get(k) if isinstance(its, Mapping) else None
        return {p for p in of if isinstance(p, str)} if isinstance(of, list | Mapping) else set()
    every = [(n, name, its) for n, (name, its) in enumerate(x.items(), 1) if isinstance(its, Mapping) and its.get("walls") == ALL_OTHERS]
    if bad := [n for n, name, _ in every if plain(name) != plain(STANDS)]:
        raise Refused(f"{at}, type {bad[0]}: only what stands already can be {json.dumps(ALL_OTHERS)}. Give its walls by their places")
    out = dict(x)
    for _, name, its in every:
        gone = {p for y in x.values() for k in ("walls", "parts") for p in named(y, k)}
        left = [p for p in runs if p not in gone]
        out[name] = {**its, "walls": left}
        if not left and not its.get("parts"):
            del out[name]
    return out, len(out) < len(x)


def _one(its: object, at: str, runs: Mapping[str, Mapping], whose: dict[str, int], n: int, is_word: bool) -> tuple[str, list[str]]:
    """What a type is made of, and the places of its walls. `whose`: the type that each place has already."""
    places = its.get("walls", []) if isinstance(its, Mapping) else None
    if not isinstance(places, list) or not places and not its.get("parts"):
        raise Refused(f"{at}: it has no walls. Give the place of each, or leave the type out")
    if set(its) - {"walls", "parts", "made"}:
        raise Refused(f"{at}: it holds no more than walls, parts and made")
    if (made := its.get("made", "")) not in ("", *MADE) or made and is_word:
        none = ". A screen, what stands already, or what is new and of no known type, has none" * is_word
        raise Refused(f"{at}: what it is made of is {' or '.join(map(repr, MADE))}, or left out{none}")
    for p in places:
        _known(p, runs, at)
        if p in whose:
            raise Refused(f"{at}: wall {runs[p]['wall']} has type {whose[p]} already")
        whose[p] = n
    return made, places


def _known(p: object, runs: Mapping[str, Mapping], at: str) -> None:
    if not isinstance(p, str) or p not in runs:
        raise Refused(f"{at}: one of its walls is no inside wall of this floor. "
                      f'A wall goes by its "place" in the question, as {next(iter(runs))!r}, not by its number')


def _long(run: Mapping) -> float:
    return run["along"][-1][2]


def _parts(its: Mapping, at: str, runs: Mapping[str, Mapping]) -> dict[str, list[sp.Span]]:
    """Its parts of walls: by place, from how many metres to how many."""
    if not isinstance(x := its.get("parts", {}), Mapping) or not all(isinstance(of, list) and of for of in x.values()):
        raise Refused(f"{at}, parts: that is no answer. It is, by the place of a wall, a list of [from, to] in metres")
    out: dict[str, list[sp.Span]] = {}
    for p, of in x.items():
        _known(p, runs, at)
        here, long = f"{at}, wall {runs[p]['wall']}", _long(runs[p])
        for y in of:
            if not isinstance(y, list) or len(y) != 2 or not _is_number(y[0]) or not (y[1] == END or _is_number(y[1])):
                raise Refused(f"{here}: a part is [from, to], two numbers of metres, or {END!r} in place of the second")
            a, b = float(y[0]), long if y[1] == END else float(y[1])
            if b > long + ROUNDED_M:
                raise Refused(f"{here}: it is {long:.2f} m long, and a part of it can not end at {b:g} m")
            if not 0 <= a < (b := long if b > long - ROUNDED_M else b):
                raise Refused(f"{here}: a part can not go from {a:g} m to {b:g} m. It is {long:.2f} m long, counted from the end with the dot")
            out.setdefault(p, []).append((a, b))
    return out


def _is_number(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x)


def _no_two(of: Sequence[tuple[float, float, str]], at: str, whole: int | None) -> None:
    """No metre of a wall has two types."""
    if whole:
        raise Refused(f"{at}: it has type {whole} as a whole, and a part of it is given too. Give all of it in parts")
    for (_, b, _), (a, _, _) in pairwise(of):
        if a < b:
            raise Refused(f"{at}: two of its parts lie over each other, from {a:g} m to {b:g} m")


def _by_wall(run: Mapping, of: Sequence[tuple[float, float, str]]) -> Iterator[tuple[str, tuple[tuple[float, float, str], ...]]]:
    """The parts of a run as parts of its walls, each from that wall's own start. One said to be new has no type: as if it was left out."""
    for i, start, stop, is_back in run["along"]:
        here = [(max(a, start), min(b, stop), name) for a, b, name in of if name != NEW and min(b, stop) - max(a, start) > sp.HAIR_M]
        if here:
            yield i, tuple(sorted((stop - b, stop - a, name) if is_back else (a - start, b - start, name) for a, b, name in here))


LEFT = "with no type given"                # what a person left of a wall that is parted


def typed(said: TypesSaid | None, question: Mapping) -> str:
    """For the draft's first sheet: what a person typed for a floor. Nothing where nothing was."""
    if said is None:
        return ""
    given, parts = {i for *_, walls in said.types for i in walls}, dict(said.parts)
    left = sum(not (given | {*parts}) & set(x["walls"]) for x in question["inside_walls"])
    of = "; ".join(f"{name}{made and f', {made}'}" for name, made, _ in said.types)
    runs = [(x, _much(x, parts)) for x in question["inside_walls"] if parts.keys() & set(x["walls"])]
    of_word = {w: [x for x, much in runs if much.get(w, 0.0) > _long(x) - ROUNDED_M / 10] for w in WORDS}            # of a whole wall, said once for all
    cut = "".join(f" Wall {x['wall']}: {_told(x, much)}." for x, much in runs if not any(x in whole for whole in of_word.values()))
    cut += "".join(_in_all(w, whole, [much for x, much in runs if x not in whole and w in much], len(question["inside_walls"])) for w, whole in of_word.items())
    at_all = " at all" if LEFT in cut else ""                 # beside what was left of a wall that is parted
    none = f" {left} of its {len(question['inside_walls'])} inside walls have no type given{at_all}." * bool(left)
    no = "".join(f" You said that none of its inside walls {'is a glazed screen' if w == SCREEN else w}." for w in said.none_of)
    return (f" You typed the types of its inside walls: {of}." if of else "") + cut + _new(question["inside_walls"], given, parts) + no + none


def _in_all(word: str, whole: Sequence[Mapping], parted: Sequence[Mapping[str, float]], n: int) -> str:
    """Of one word, as what stands already: how many walls and parts of walls have it, and their metres together: the one place that says them (W1.592)."""
    if not whole and len(parted) < 2:                         # one part alone: its wall says it
        return ""
    on = f"parts of {len(parted)} of its {n} inside walls"
    if whole:
        on = f"{len(whole)} of its {n} inside walls" + f" and parts of {len(parted)} more" * bool(parted)
    return f" {word[0].upper()}{word[1:]}, as you said: {on}, {sum(map(_long, whole)) + sum(x[word] for x in parted):.2f} m."


def _new(walls: Sequence[Mapping], given: Collection[str], parts: Mapping[str, Sequence[tuple[float, float, str]]]) -> str:
    """Beside what was said to stand, how much is new by it: so a new wall that went among all others is seen to be missing."""
    if not any(name == STANDS for of in parts.values() for *_, name in of):
        return ""
    new, untyped, on = 0.0, 0.0, 0
    for x in walls:
        much = _much(x, parts)
        here = _long(x) - sum(much.get(w, 0.0) for w in WORDS)
        new, on = new + here, on + (here >= ROUNDED_M / 10)
        untyped += 0.0 if given & {*x["walls"]} else _long(x) - sum(much.values())
    if not on:
        return " No inside wall is new by that."
    none = f", {untyped:.2f} m of it {LEFT}" * (untyped >= ROUNDED_M / 10)
    return f" New by that: {new:.2f} m, on {on} of its {len(walls)} inside walls{none}."


def _much(run: Mapping, parts: Mapping[str, Sequence[tuple[float, float, str]]]) -> dict[str, float]:
    """How many metres of a run each type or word has."""
    much: dict[str, float] = {}
    for a, b, name in (y for i in run["walls"] for y in parts.get(i, ())):
        much[name] = much.get(name, 0.0) + b - a
    return much


def _told(run: Mapping, much: Mapping[str, float]) -> str:
    """What the parts of a run are, by name, and how much of it is left."""
    left = _long(run) - sum(much.values())
    return ", ".join(f"{m:.2f} m {name}" for name, m in much.items()) + (f", {left:.2f} m {LEFT}" if left >= ROUNDED_M / 10 else "")


def notes(looked: Iterable[Looked]) -> Sequence[str]:
    """Once for the job."""
    return [NOTE] if any(x.floor.told.get("types") for x in looked) else []



def _read(x: Mapping) -> TypesSaid:
    """As `house.json` has it."""
    return TypesSaid(x["when"], tuple((name, made, tuple(walls)) for name, made, walls in x["types"]),
                     tuple((i, tuple((a, b, name) for a, b, name in of)) for i, of in x.get("parts", ())), tuple(x.get("none_of", ())))


QUESTION = FloorQuestion(
    "types", ("inside_walls",), how=HOW, seen=lambda h, st: {"inside_walls": runs_of(h, st)},
    asked=lambda seen_, at: asked(seen_, wanted(at.first, at.not_yours)), words=lambda question, _: words(question),
    taken=lambda got, question, at: taken(got, at.floor, question), typed=lambda _, said, question: typed(said, question),
    into_reading=lambda r, said: replace(r, types=said), read=_read)

__all__ = ["AS_DRAWN", "FIRST_ASK", "FIRST_HOW", "HOW", "MANY", "PICTURE", "QUESTION", "asked", "notes", "taken", "typed", "wanted", "words"]
