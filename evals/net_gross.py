"""The table by house: how far our floor areas are off, net and gross, and how much of that the draft warned of (W1.551; design: architecture/design/evals-by-house.md,
"The table by house"). It compares two plain files and measures nothing; the only part of the product it reads is the table of questions, `KINDS`.

    uv run python -m evals.net_gross plain OURS.json P-009=RUN [P-010=RUN ...]
    uv run python -m evals.net_gross MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

The first makes our file out of the folders of runs that are done. The second, with new files alone, tells each as a blind set is told: did it run, and how right is
it where it ran. With both sides it gives the verdict: better, worse or not proven. `--saved`: the answers of the AI were played back, so one reading a side is enough.
What is printed holds house ids, floors by number and m2."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields
from pathlib import Path

from evals.our_doors import DOORS, doors_of
from evals.our_walls import INSIDE_WALL, said_of, walls_of

Pt = tuple[float, float]
FLOOR = "Floor area"                      # as the list calls it (`bim/joblist/doubts.py`)
TRUTH, OURS = "w1475-truth-1", "w1551-ours-3"
TOUCHES, COVERS = 0.10, 0.50              # less of a space of ours on a room than this only touches it; a room covered by this much is in that space's row
SMALL, SMALL_M2 = 0.05, 1.0               # a row off by no more than this share, and by less than this, is small: not silent, and not warned of
STILL_M2 = 0.1                            # of saved answers, less than this on a house is no move
NO_MORE = "{} ran and does not run any more"
GOOD = 0.10                               # a house under this gross may not go over it by a change (ADR 0270)
EPS = 1e-6
NEAR_M = 0.5                              # a question at a place no further than this from a missed room is about that room
# Questions that would stand there even if our number were right (the architect, ticket 482): put on every job or floor, or about scope and taste. Every kind that
# begins with "ask " is one too. `ring_bodies` is about the lengths outside; `no_stair` names no place
SAYS_NOTHING = ("level", "status", "some_there", "finish", "type", "units", "ceiling", "wall_head", "ring_bodies", "no_stair")
TOTAL = "All rooms listed"
# Why a floor did not run, by how the run's own reason begins (`bim/run/run.py`). Never its words: they may hold the name of a file, and so of a client
REASONS = {"Nobody knows its scale": "no scale was found, and nobody gave one", "Nobody answered": "nobody answered whether its scale and outline are right",
           "A person left this floor out": "a person left it out", "A person said at the second stop that its outline is wrong": "a person said that its outline is wrong",
           "Not supported": (REFUSED := "our tool does not support it")}
NOT_READ, BROKE_OFF = "it could not be read", "the run broke off"


class Stopped(ValueError):
    """The sums do not close, or a file holds what this tool does not know. No table is better than a wrong one."""


class NoScore(Stopped):
    """One of our files is from before this was counted: then it has no score, and never a 0."""


@dataclass
class Sums:
    """Of one floor, one house or all, in m2."""
    true: float = 0.0
    ours: float = 0.0
    over: float = 0.0
    under: float = 0.0
    missed: float = 0.0
    warned: float = 0.0
    vague: float = 0.0                    # of it, what rests on `reader` alone: a question of the reading that we have no kind for
    small: float = 0.0
    silent: float = 0.0
    unknown: int = 0                      # floors whose list does not hold the amounts: what of their missed rooms was warned of is not known
    aside: float = 0.0                    # ours on ground that nobody measured: in no sum
    joined: int = 0                       # rows where true rooms are run together
    asked_though_right: int = 0           # rows that are right, or off by a little, with a question that warns

    @property
    def net(self) -> float:
        return self.over - self.under - self.missed

    @property
    def gross(self) -> float:
        return self.over + self.under + self.missed

    def __add__(self, x: Sums) -> Sums:
        """The sums alone of two: never a house or a floor. Of walls they are more (`net_gross_walls.Metres`)."""
        kind = self.sums()
        return kind(**{f.name: getattr(self, f.name) + getattr(x, f.name) for f in fields(kind)})

    def sums(self) -> type[Sums]:
        return Sums


@dataclass
class Floor(Sums):
    house: str = ""
    name: str = ""
    ran: bool = True                      # we gave a draft for it. One that was read badly has run
    number: int = 1                       # in its house, the lowest first: what is printed in place of its name
    why: str = ""                         # it did not run: one of `REASONS`


# ---- a question that warns ---------------------------------------------------------------------------------------------------------------------------

def warns(kind: str, missing: bool, item: str = FLOOR) -> bool:
    """Whether an open question of this kind is a warning about an item of the list, such as a floor area: of a thing we hold, that it may be too large or too small; or,
    `missing`, that one is not in it."""
    from bim.joblist.doubts import KINDS                      # our own table: the one thing of the product that this tool knows
    if kind not in KINDS:
        raise Stopped(f"{kind!r} is no kind of question that `KINDS` has: whether it warns is not known")
    k = KINDS[kind]
    return item in (k.adds if missing else k.changes) and k.guess and kind not in SAYS_NOTHING and not kind.startswith("ask ")


# ---- one floor ---------------------------------------------------------------------------------------------------------------------------------------

def _area(shapes: Sequence, wanted: Callable[[tuple[bool, ...]], bool] = all) -> float:
    """The area that lies in the shapes as `wanted` says; with none, in all of them."""
    from bim.bimmodel import geometry
    return geometry.area_where(shapes, wanted)[0]


def _shape(x: Mapping) -> list[list[Pt]]:
    return [[tuple(p) for p in loop] for loop in (x["outline_mm"], *x.get("holes_mm", ()))]


def _floor(house: str, name: str, spaces: Sequence[Mapping], got: Mapping) -> Floor:
    out, rooms = Floor(house=house, name=name), {x["id"]: x for x in spaces if x["kind"] == "floor"}
    lines = {x["id"]: x for x in got.get("lines", ())}
    if other := {x["kind"] for x in spaces} - {"floor", "no_floor", "not_measured"}:
        raise Stopped(f"{house}, {name}: the measure has a space of the kind {sorted(other)[0]!r}, which is not known here")
    for what, of, n in (("measure", spaces, {x["id"] for x in spaces}), ("list", got.get("lines", ()), lines)):
        if len(n) < len(of):
            raise Stopped(f"{house}, {name}: an id stands twice in the {what}")
    true, mine = ({i: _shape(x) for i, x in of.items()} for of in (rooms, lines))
    nobody = [_shape(x) for x in spaces if x["kind"] == "not_measured"]
    m2 = {}
    for i, x in lines.items():
        aside = _on_no_ground(mine[i], nobody, [*true.values()]) * x["m2"]
        m2[i], out.aside = x["m2"] - aside, out.aside + aside
    warned = {i: {k for k in x["asks"] if warns(k, False)} for i, x in lines.items()}
    missed, had = [], []
    for of_ours, of_true in _rows(mine, true):
        a, b = sum(m2[i] for i in of_ours), sum(rooms[i]["m2"] for i in of_true)
        out.true, out.ours, off = out.true + b, out.ours + a, abs(a - b)
        if not of_ours:
            out.missed += b
            missed.append((b, true[of_true[0]]))
            continue
        had += [true[i] for i in of_true]
        out.over, out.under, out.joined = out.over + max(a - b, 0.0), out.under + max(b - a, 0.0), out.joined + (len(of_true) > 1)
        small, told = off <= SMALL * b + EPS and off < SMALL_M2, set().union(*(warned[i] for i in of_ours))
        out.asked_though_right += small and bool(told)
        out.vague += off if told == {"reader"} else 0.0
        part = "warned" if told else "small" if small else "silent"
        setattr(out, part, getattr(out, part) + off)
    told = _told(missed, had, got)
    out.unknown = int(bool(missed and got.get("no_amounts") and not got.get("told")))
    out.warned, out.silent = out.warned + told, out.silent + out.missed - told
    _closes(out, sum(x["m2"] for x in rooms.values()), sum(x["m2"] for x in lines.values()))
    return out


def _on_no_ground(shape: Sequence, nobody: Sequence, true: Sequence) -> float:
    """What share of a space of ours lies on ground that nobody measured, and on no measured room."""
    if not nobody:
        return 0.0
    n = 1 + len(nobody)
    return _area([shape, *nobody, *true], lambda on: on[0] and any(on[1:n]) and not any(on[n:])) / _area([shape])


def _rows(mine: Mapping[str, Sequence], true: Mapping[str, Sequence]) -> Iterator[tuple[list[str], list[str]]]:
    """Which of ours stand beside which true rooms, by place alone. A space of ours goes to the one room it shares most with; a room covered by half joins the space
    that covers it; what hangs together is one row."""
    shared = {(i, j): _area([a, b]) for i, a in mine.items() for j, b in true.items()}
    with_ = {("ours", i): {("ours", i)} for i in mine} | {("true", j): {("true", j)} for j in true}

    def join(i: str, j: str) -> None:
        both = with_["ours", i] | with_["true", j]
        with_.update(dict.fromkeys(both, both))
    for i, a in mine.items():
        if true and shared[i, j := max(true, key=lambda j: shared[i, j])] >= TOUCHES * _area([a]) - EPS:
            join(i, j)
    for j, b in true.items():
        if mine and shared[i := max(mine, key=lambda i: shared[i, j]), j] >= COVERS * _area([b]) - EPS:
            join(i, j)
    for row in {id(x): x for x in with_.values()}.values():
        yield tuple(sorted(i for side, i in row if side == which) for which in ("ours", "true"))


def _told(missed: Sequence[tuple[float, Sequence]], had: Sequence, got: Mapping) -> float:
    """How much of the missed rooms the draft speaks of: all of the floor where it says that it was not measured; a room where it names a space as not counted there; of
    each other room what is asked at its place; and what is asked there above the room itself may speak of the rest of the floor, as one open space may hold several
    rooms. So may an amount with no place. `had`: the true rooms that are not missed. What is not filled on a floor (`unfilled`) holds all those too, so it is never added to them."""
    if got.get("told"):
        return sum(m2 for m2, _ in missed)
    named = [_shape(x) for x in got.get("left_out", ())]
    held = [any(_area([x, at]) >= COVERS * _area([at]) - EPS for x in named) for _, at in missed]
    asked: dict[int, Counter] = defaultdict(Counter)          # by room: two spaces of ours are two pieces of floor, and two kinds of question may be about one.
    # No space stands here twice: what the list copies onto several lines is of the kind `second`, and `warns` has that of no missed room
    gap = loose = 0.0
    for x in (x for x in (*got.get("points", ()), *got.get("amounts", ())) if warns(x["kind"], True)):
        if x["kind"] == "unfilled":
            gap += x["m2"] or 0.0
        elif not x.get("at_mm"):
            loose += x["m2"] or 0.0
        elif (n := _room_at(x["at_mm"], [at for _, at in missed], had, NEAR_M * 1000 / got["scale"])) is not None and not held[n]:
            if x.get("m2") is None:
                asked[n]["no amount"] = missed[n][0]          # then it is about the whole room
            else:
                asked[n][x["kind"]] += x["m2"]
    most = {n: max(of.values()) for n, of in asked.items()}
    by_name, by_place = sum(m2 for on, (m2, _) in zip(held, missed, strict=True) if on), sum(min(x, missed[n][0]) for n, x in most.items())
    above = sum(max(x - missed[n][0], 0.0) for n, x in most.items())
    left = sum(m2 for m2, _ in missed) - by_name - by_place
    return by_name + by_place + min(max(above + loose, gap - by_place, 0.0), left)


def _room_at(p: Sequence[float], rooms: Sequence[Sequence], others: Sequence[Sequence], near: float) -> int | None:
    """The room that a place lies in; or, where it is in none of the others too, the nearest that is no further off: the middle of an open space may fall on a wall
    between two rooms."""
    from bim.bimmodel import geometry
    if inside := [n for n, x in enumerate(rooms) if geometry.point_in(tuple(p), x)]:
        return inside[0]
    if any(geometry.point_in(tuple(p), x) for x in others):
        return None
    off = {n: min(geometry.distance_to_segment(tuple(p), e) for loop in x for e in zip(loop, [*loop[1:], loop[0]], strict=True)) for n, x in enumerate(rooms)}
    return min(off, key=off.__getitem__) if off and min(off.values()) <= near + EPS else None


def _closes(x: Floor, true: float, ours: float) -> None:
    for what, a, b in (("the rows and the measure", x.true, true), ("the rows and our list", x.ours + x.aside, ours), ("net", x.net, x.ours - x.true),
                       ("warned, small and silent, and the gross", x.warned + x.small + x.silent, x.gross)):
        if abs(a - b) > 1e-4:
            raise Stopped(f"{x.house}, {x.name}: {what} do not add up: {a:.3f} and {b:.3f}")


def score(measure: Mapping, ours: Mapping) -> list[Floor]:
    """Each floor of the measure, beside what we have of it. One we do not have is missed whole."""
    return floors(measure, ours, TRUTH, lambda house, f, got: _floor(house, f["floor"], f["spaces"], got))


def floors(measure: Mapping, ours: Mapping, truth: str, one: Callable[[str, Mapping, Mapping], Floor | None]) -> list[Floor]:
    """Each floor of the measure by `one`, which is given the floor as measured and as we have it; None where nobody measured what it counts."""
    for x, form in ((measure, truth), (ours, OURS)):
        if x.get("form") != form or "houses" not in x:
            raise Stopped(f"a file is in the form {x.get('form')!r}, and {form!r} is read here")
        for house, h in x["houses"].items():
            if twice := {f["floor"] for n, f in enumerate(h["floors"]) if f["floor"] in {y["floor"] for y in h["floors"][:n]}}:
                raise Stopped(f"{house}: a floor stands twice in a file: {', '.join(sorted(twice))}")
    if more := set(ours["houses"]) - set(measure["houses"]):
        raise Stopped(f"the measure has no house {', '.join(sorted(more))}")
    out = []
    for house, h in measure["houses"].items():
        we = ours["houses"].get(house, {"floors": ()})
        mine, why = {f["floor"]: f for f in we["floors"]}, we.get("why", {})
        if more := set(mine) - {f["floor"] for f in h["floors"]}:
            raise Stopped(f"{house}: the measure has no floor {', '.join(sorted(more))}")
        for n, f in enumerate(h["floors"], 1):
            got = mine.get(f["floor"], {"ran": False})
            if "ran" not in got:
                raise Stopped(f"{house}, {f['floor']}: our file does not say whether the floor ran")
            if x := one(house, f, got):
                x.ran, x.number, x.why = got["ran"], n, why.get(f["floor"]) or why.get("", "")
                out.append(x)
    return out


def nobody_looked(measure: Mapping, what: str, kind: str, kinds: Collection[str], vague: Collection[str]) -> set[tuple[str, str]]:
    """The floors, by house and name, where nobody measured the walls or doors (`what`) of this kind, though others there are in the measure. A floor says it,
    `"not_measured": [kind]`, and that wins over what stands there, as it is not whole; or no floor of the house has one, and none says `"looked_for": [kind]`.
    `kinds`: those that can be measured; `vague`: what nobody can tell, as "either way": it does not show that somebody looked."""
    out = set()
    for house, h in measure["houses"].items():
        of = {f["floor"]: f for f in h["floors"] if f[what] is not None}
        for st, f in of.items():
            if lost := [x for k in ("not_measured", "looked_for") for x in f.get(k, ()) if x not in kinds]:
                raise Stopped(f"{house}, {st}: {lost[0]!r} is no kind of {what} that can be measured or not: {', '.join(kinds)}")
            if lost := [x["kind"] for x in f[what] if x["kind"] not in (*kinds, *vague)] if isinstance(f[what], list) else []:
                raise Stopped(f"{house}, {st}: {lost[0]!r} is a kind of {what} that is not known here")
        has = any(kind in f.get("looked_for", ()) or _has(f[what], kind) for f in of.values())
        out |= {(house, st) for st, f in of.items() if kind in f.get("not_measured", ()) or not has and isinstance(f[what], list)}
    return out


def _has(of: object, kind: str) -> bool:
    return of.get(kind) is not None if isinstance(of, Mapping) else isinstance(of, list) and any(x["kind"] == kind for x in of)


def by_house(floors: Sequence[Floor]) -> dict[str, Sums]:
    out: dict[str, Sums] = {}
    for x in floors:
        out[x.house] = out.get(x.house, x.sums()()) + x
    return out


# ---- better, worse, or not proven --------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    word: str
    why: str
    noise: dict[str, float] = field(default_factory=dict)


def verdict(old: Sequence[Mapping[str, Sums]], new: Sequence[Mapping[str, Sums]], saved: bool, unit: str = "m2", stopped: Sequence[str] = (), unproved: str = "") -> Verdict:
    """Of a change that is meant to move numbers, by the table "Is a change better?" of architecture/design/evals-standard.md: by the gain of all houses together, also if
    one of them loses (ADR 0270). A side is its readings, each by house; of two the mean counts, and the larger difference between two of one side is the noise.
    `stopped`: the floors that ran and do not run any more, in words: the one thing that is told whatever the amounts can prove. `unproved`: why they prove nothing."""
    if unproved := unproved or ("fresh answers need two readings a side" if not saved and min(len(old), len(new)) < 2 else ""):
        return Verdict("worse" if stopped else "not proven", "; ".join([*map(NO_MORE.format, stopped), unproved]))

    def of(side: Sequence[Mapping[str, Sums]], what: str, *houses: str) -> list[float]:
        return [sum(getattr(x, what) for h, x in r.items() if h in houses) for r in side]

    def mean(side: Sequence[Mapping[str, Sums]], what: str, *houses: str) -> float:
        return sum(x := of(side, what, *houses)) / len(x)

    def moved(what: str, *houses: str) -> tuple[float, float]:
        """Of these houses together: by how much, and how much is noise."""
        return (mean(new, what, *houses) - mean(old, what, *houses),
                max([STILL_M2, *([] if saved else [max(x) - min(x) for x in (of(old, what, *houses), of(new, what, *houses))])]))
    every = {h: moved("gross", h) for h in old[0]}
    noise = {h: n for h, (_, n) in every.items()}
    up, down = [h for h, (x, n) in every.items() if x > n + EPS], [h for h, (x, n) in every.items() if x < -n - EPS]
    dark = [h for h in old[0] if any(of(side, "unknown", h) != [0] * len(side) for side in (old, new))]
    but = f" but {', '.join(dark)}" if dark else ""
    known = [h for h in old[0] if h not in dark]              # a silent rise on these stops, whatever the others hide
    (all_, still), (silent, quiet) = moved("gross", *old[0]), moved("silent", *known)

    def off(side: Sequence[Mapping[str, Sums]], h: str) -> float:
        return _off(mean(side, "gross", h), mean(side, "true", h))
    spoilt = [h for h in up if off(old, h) < GOOD <= off(new, h) - EPS]
    stops = [*([f"all together up by {all_:.1f} {unit}"] if all_ > still + EPS else []), *([f"what is wrong with no word went up by {silent:.1f} {unit} over all{but}"] if silent > quiet + EPS else []),
             *(f"{h} was under {GOOD:.0%} gross and is over it" for h in spoilt), *map(NO_MORE.format, stopped)]
    both = f"{len(down)} {'house' if len(down) == 1 else 'houses'} better and {len(up)} worse"
    apart = all_ < -still - EPS and len(up) > len(down) or all_ > still + EPS and len(down) > len(up)
    told = [both, *(["the two ways do not agree, so the architect decides"] if apart else []), *(f"{h} got worse by {every[h][0]:.1f} {unit}" for h in up),
            *(f"on {h} more is wrong with no word, by {x:.1f} {unit}" for h in known if (x := moved("silent", h)[0]) > moved("silent", h)[1] + EPS),
            *([f"the silent part of {', '.join(dark)} is not compared"] if dark else [])]
    if stops:
        return Verdict("worse", "; ".join([*stops, *([f"all together down by {-all_:.1f} {unit}"] if all_ < -still - EPS else []), *told]), noise)
    gain = f"all together down by {-all_:.1f} {unit}"
    if all_ < -still - EPS and len(down) >= 2 and not dark:
        return Verdict("better", "; ".join([gain, *told]), noise)
    why = ("nothing moved" if not up and not down else "all together it did not go down by more than the noise" if all_ >= -still - EPS else
           "one house only" if len(down) < 2 else "what is wrong with no word may have gone up")
    return Verdict("not proven", "; ".join([why, *([gain] if all_ < -still - EPS else []), *told]), noise)


def _off(gross: float, true: float) -> float:
    """What part of the true amount is wrong. Where there truly is none: nothing, or wrong whole where we made some up."""
    return gross / true if true > EPS else math.inf if gross > EPS else 0.0


def everywhere(measure: Mapping, ours: Mapping) -> list[Floor]:
    """Every floor of a measure, and whether we gave a draft for it. Nothing is counted."""
    return floors(measure, ours, measure.get("form", ""), lambda house, f, _: Floor(house=house, name=f["floor"]))


def no_longer(old: Sequence[Sequence[Floor]], new: Sequence[Sequence[Floor]]) -> list[str]:
    """The floors that ran in every old reading, and not in every new one."""
    def ran(side: Sequence[Sequence[Floor]]) -> set[tuple[str, int]]:
        return set.intersection(*({(x.house, x.number) for x in r if x.ran} for r in side))
    return [f"{h}, floor {n}," for h, n in sorted(ran(old) - ran(new))]


def refused(old: Sequence[Sequence[Floor]], new: Sequence[Sequence[Floor]], unit: str = "m2", is_known: bool = True) -> list[str]:
    """Of a change that is meant to refuse (W1.579): which floors that ran before it refuses, the bad and the good by name, and how right the rest is. Empty: it refuses
    none. Of two readings the mean counts; a floor that one of the new ones refuses is refused, and that is told. `is_known`: False where we
    have numbers alone: then nobody knows the gross of a floor, and the refused ones are named and not judged."""
    sides = [[{(x.house, x.number): x for x in r} for r in side] for side in (old, new)]

    def mean(side: Sequence[Mapping[tuple[str, int], Floor]], at: tuple[str, int], what: str) -> float:
        return sum(getattr(r[at], what) for r in side) / len(side)

    def ran(side: Sequence[Mapping[tuple[str, int], Floor]]) -> list[tuple[str, int]]:
        return [at for at in side[0] if all(at in r and r[at].ran for r in side)]
    no = {at: n for at in ran(sides[0]) if (n := sum(at in r and r[at].why == REFUSED for r in sides[1]))}
    if not no:
        return []
    if not is_known:
        return [f"Refused as not supported, of the floors that ran: {', '.join(f'{h} floor {n}' for h, n in no)}. Nobody knows their gross, nor that of the rest."]
    off = {at: _off(mean(sides[0], at, "gross"), mean(sides[0], at, "true")) for at in no}

    def named(of: Sequence[tuple[str, int]]) -> str:
        return ": " * bool(of) + ", ".join(f"{h} floor {n} ({f'{off[h, n]:.0%}' if off[h, n] < math.inf else 'nothing true'}"
                                           f"{f', in {no[h, n]} of {len(new)} readings' if no[h, n] < len(new) else ''})" for h, n in of)
    bad, good = [at for at in no if off[at] >= GOOD], [at for at in no if off[at] < GOOD]
    left = ran(sides[1])
    true, was = sum(mean(sides[1], at, "true") for at in left), sum(mean(sides[0], at, "true") for at in ran(sides[0]))
    return [f"Refused as not supported, of the floors that ran: {len(bad)} that had {GOOD:.0%} gross or more{named(bad)}.",
            f"Lost with them: {len(good)} under {GOOD:.0%} gross{named(good)}.",
            f"What still runs: {len(left)} floors, {true:.1f} {unit}{f', {true / was:.0%} of what ran before' if was > EPS else ''}; "
            f"net {share(sum(mean(sides[1], at, 'net') for at in left), true, '+')}, gross {share(sum(mean(sides[1], at, 'gross') for at in left), true)}."]


# ---- out of our own list -----------------------------------------------------------------------------------------------------------------------------

def plain(got: Mapping, scales: Mapping[str, float], told: Mapping[str, str] | None = None, shared: Mapping[str, object] | None = None) -> list[dict]:
    """The floors of our file, out of `list.json`. `scales`: every floor of the house. `told`: why a floor was not measured, as the draft says it. `shared`: of a
    floor, which sides a person said are shared (`our_walls.said_of`). The questions are
    taken from the list's `doubts`, which are data (`doubts.as_data`): nothing is read out of words."""
    if "doubts" not in got:
        raise Stopped("the list was made before W1.551, and its questions are words: play it again")
    if more := {x["storey"] for x in (*got["lines"], *got["rooms"].values())} - {*scales, "Whole house"}:
        raise Stopped(f"no scale is given for {', '.join(sorted(more))}, which the list has")
    return [_plain(got, st, scale, (told or {}).get(st, ""), (shared or {}).get(st)) for st, scale in scales.items()]


def _plain(got: Mapping, st: str, scale: float, told: str, shared: object) -> dict:
    def mm(loop: Sequence[Sequence[float]]) -> list[list[float]]:
        return [[round(x * 1000 / scale, 3) + 0.0, round(-y * 1000 / scale, 3) + 0.0] for x, y in loop]
    asked = [d for d in got["doubts"] if d["storey"] == st and not d["settled"]]

    def line(x: Mapping) -> dict:
        i, *cut = x["elements"]
        outline, *inner = got["rooms"][i]["loops"]
        return {"id": i, "m2": x["quantity"], "outline_mm": mm(outline), "holes_mm": [mm(h) for h in (*inner, *(got["holes"][h]["outline"] for h in cut))],
                "asks": list(dict.fromkeys(d["kind"] for d in asked if i in d["names"]))}
    lines = [x for x in got["lines"] if (x["storey"], x["item"]) == (st, FLOOR)]
    rooms, total = [x for x in lines if x["what"] != TOTAL and not x["apart"]], sum(x["quantity"] for x in lines if x["what"] == TOTAL)
    if lines and abs(sum(x["quantity"] for x in rooms) - total) > 0.005:
        raise Stopped(f"{st}: the rooms of our list do not add up to its own total")
    walls = walls_of(got, st, asked, shared)
    long = sum(x["quantity"] for x in got["lines"] if (x["storey"], x["item"]) == (st, INSIDE_WALL))
    if abs(sum(math.dist(*w["line"]) for w in walls["walls"] if w["kind"] == "inside") - long) > 0.005:
        raise Stopped(f"{st}: the inside walls of our list do not add up to its own lines")
    try:
        doors = doors_of(got, st, asked, [k for k in {d["kind"] for d in asked} if any(warns(k, True, item) for item in DOORS.values())])
    except ValueError as e:
        raise Stopped(e) from e
    counted, missing = {x["elements"][0] for x in rooms}, [d for d in asked if warns(d["kind"], True)]
    ran = not told
    told = told or ("no room is held there" if any(d["kind"] == "no_rooms" for d in asked) else "")
    return {"floor": st, "lines": [line(x) for x in rooms],
            "left_out": [{"id": i, "outline_mm": mm(r["loops"][0])} for i, r in got["rooms"].items() if r["storey"] == st and i not in counted],
            "points": [{"kind": d["kind"], "at_mm": mm([d["at"]])[0], "m2": d["m2"]} for d in missing if d["at"]],
            "amounts": [{"kind": d["kind"], "m2": d["m2"]} for d in missing if not d["at"] and d["m2"] is not None], **walls, **doors, "ran": ran,
            "scale": scale, **({"told": told} if told else {}),
            **({"no_amounts": True} if any(d["kind"] == "space" and d["m2"] is None for d in missing) else {})}


def last_facts(run: Path) -> dict[tuple[str, str], Mapping]:
    """What the last start of a run said last of each step and floor, out of its status file (run.md, "The status file")."""
    from bim.run.run import RUN, STATUS
    from bim.run.status import STARTED
    last: dict[tuple[str, str], Mapping] = {}
    for line in (run / STATUS).read_text(encoding="utf-8").splitlines() if (run / STATUS).exists() else ():
        try:
            x = json.loads(line)
        except ValueError:                                    # cut short when a run was stopped
            continue
        if (x["step"], x["state"]) == (RUN, STARTED):         # what an earlier start said counts no more
            last = {}
        last[x["step"], x["floor"]] = x
    return last


def _whys(run: Path) -> dict[str, str]:
    """Why a floor was not read, and under "" that the run broke off."""
    from bim.run.run import READING, RUN
    from bim.run.status import FAILED
    return {st: BROKE_OFF if step == RUN else next((r for of, r in REASONS.items() if x.get("why", "").startswith(of)), NOT_READ)
            for (step, st), x in last_facts(run).items() if step in (RUN, READING) and x["state"] == FAILED}


def of_run(run: Path) -> dict:
    """A house out of the folder of a run that is done, as `proto/w1451/run.py` leaves it: the floors of its first stop, each out of the list that has it. One on no list was
    not measured, and the draft names every such floor. A run that broke off has no floor, and says why."""
    why, draft = _whys(run), list((run / "draft").glob("*.xlsx"))                # the draft is written last
    if "" in why and not draft:
        return {"floors": [], "why": why}
    first = run / "gate1" / "answer.json"
    if not first.exists():
        raise Stopped("there is no run in a folder that was given: its first stop has no answer")
    if not draft:                                             # what is no list yet is not "not measured"
        raise Stopped("a run that was given has no draft: it waits at a stop, or broke off")
    made, shared = {}, said_of(run)
    for at in sorted((run / "list").rglob("list.json")):      # more than one where a floor between two was not measured
        storeys = json.loads(at.with_name("house.json").read_text(encoding="utf-8"))["storeys"]
        made |= {f["floor"]: f for f in plain(json.loads(at.read_text(encoding="utf-8")), {s["name"]: s["scale"] for s in storeys}, shared=shared)}
    none = {"lines": [], "left_out": [], "points": [], "amounts": [], "walls": [], "lost_walls": [], "doors": [], "lost_doors": [], "ran": False, "told": "the draft says that it was not measured"}
    names = [f["name"].strip() for f in json.loads(first.read_text(encoding="utf-8"))["floors"]]            # the run strips them too
    if more := set(made) - set(names):
        raise Stopped(f"a list has the floor {sorted(more)[0]}, and the first stop does not")
    return {"floors": [made.get(n, {"floor": n, **none}) for n in names], "why": {st: x for st, x in why.items() if st}}


def _write(to: Path, houses: Sequence[str]) -> int:
    runs = [x.partition("=")[::2] for x in houses]
    if any(not re.fullmatch(r"[A-Z]-\d{3}", h) for h, _ in runs) or len(dict(runs)) < len(runs):
        raise Stopped("a house has no id like P-009, or stands twice: an id is printed, so it is never a name")
    if any((p / ".git").exists() for p in to.resolve().parents):
        raise Stopped("our file must be outside every checkout: it will hold outlines of real drawings")
    to.write_text(json.dumps({"form": OURS, "houses": {h: of_run(Path(run)) for h, run in runs}}), encoding="utf-8")
    print(f"{len(runs)} houses written")
    return 0


# ---- what is printed ---------------------------------------------------------------------------------------------------------------------------------

def _mean(side: Sequence[Mapping[str, Sums]]) -> dict[str, Sums]:
    """The mean of the readings of one side. What is no number, as the stretches of walls named one by one, is the first reading's."""
    def mean(h: str, name: str) -> object:
        of = [getattr(r[h], name) for r in side]
        if isinstance(of[0], Counter):
            return Counter({k: m / len(of) for k, m in sum(of, Counter()).items()})
        return of[0] if isinstance(of[0], list) else sum(of) / len(of)
    return {h: x.sums()(**{f.name: mean(h, f.name) for f in fields(x.sums())}) for h, x in side[0].items()}


def share(x: float, of: float, sign: str = "") -> str:
    """An amount, and what part of the true one it is."""
    return f"{x:{sign}.1f} ({f'{100 * x / of:{sign}.0f}%' if of else 'nothing true'})"


def table(title: str, houses: Mapping[str, Sums]) -> list[str]:
    out = [f"{title}: floor of rooms, m2", "| House | True | Ours | NET | GROSS | over | under | missed | warned of | of it by `reader` alone | small | SILENT |", "|" + "---|" * 12]
    for name, x in (*houses.items(), ("all", sum(houses.values(), Sums()))):
        out.append(f"| {name} | {x.true:.1f} | {x.ours:.1f} | {share(x.net, x.true, '+')} | {share(x.gross, x.true)} | " + " | ".join(f"{v:.1f}" for v in (x.over, x.under, x.missed))
                   + (f" | ? | ? | {x.small:.1f} | ? |" if x.unknown else f" | {x.warned:.1f} | {x.vague:.1f} | {x.small:.1f} | {share(x.silent, x.true)} |"))
    x = sum(houses.values(), Sums())
    return [*out, f"Beside it: {x.joined:g} rows with true rooms run together; {x.asked_though_right:g} rows that are right or nearly so, and asked about; {x.aside:.1f} m2 of ours on ground nobody measured.",
            *([f"The silent part is not comparable: the list does not hold the amounts ({', '.join(h for h, x in houses.items() if x.unknown)})."] if x.unknown else [])]


def blind(title: str, floors: Sequence[Floor], printed: Callable[[str, Mapping[str, Sums]], list[str]] = table, unit: str = "m2",
          every: Sequence[Floor] | None = None, whose: str = "") -> list[str]:
    """Houses that the tool had never read, told as two things and never as one number (Florin, ticket 482): did it run, and how right is it where it ran."""
    here, floors = [x for x in floors if x.ran], sorted(every, key=lambda x: (x.house, x.number)) if every else floors
    ran, houses = [x for x in floors if x.ran], dict.fromkeys(x.house for x in floors)
    whole = [h for h in houses if all(x.ran for x in floors if x.house == h)]
    not_ = "; ".join(f"{x.house}, floor {x.number}: {x.true:.1f} {unit}, why: {x.why or 'not written down'}" for x in floors if not x.ran)
    return [f"1. Did it run? {len(ran)} of {len(floors)} floors{whose or f', and {len(whole)} of {len(houses)} houses whole'}.{f' Not: {not_}.' if not_ else ''}",
            "2. How right is it where it ran?", *printed(title, by_house(here))]


def main(argv: Sequence[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["plain"] and len(argv) > 2:
        try:
            return _write(Path(argv[1]), argv[2:])
        except Stopped as e:
            raise SystemExit(f"Stopped: {e}") from e
    return compared(argv, score, table, "the floor of rooms", "m2")


def compared(argv: Sequence[str], count: Callable[[Mapping, Mapping], list[Floor]], printed: Callable[[str, Mapping[str, Sums]], list[str]], what: str, unit: str,
             unmeasured: Callable[[Mapping], list[str]] = lambda _: [], unproved: str = "",
             every: Callable[[Mapping, Mapping], list[Floor]] | None = None, whose: str = "") -> int:
    """New files alone, each as a blind set; or old beside new, with the verdict. `count`: a measure and a file of ours to floors; `printed`: their table; `unmeasured`:
    the floors with no such measure, which are named; `unproved`: why the amounts give no verdict: then only a floor that stopped running does; `every`: all the
    floors, where `count` gives a part of them: whether a house ran is told of all; `whose`: which
    floors those are, where some are not in it: then no house is called whole."""
    ap = argparse.ArgumentParser(description=f"Net and gross of {what} by house, and what of it the draft warned of.")
    ap.add_argument("measure", type=Path)
    ap.add_argument("--new", type=Path, nargs="+", required=True)
    ap.add_argument("--old", type=Path, nargs="+", default=[])
    ap.add_argument("--saved", action="store_true", help="the AI's answers were played back: no reading differs from another")
    a = ap.parse_args(argv)
    measure = json.loads(a.measure.read_text(encoding="utf-8"))
    try:
        ours = {p: json.loads(p.read_text(encoding="utf-8")) for p in (*a.old, *a.new)}
        floors = {p: count(measure, x) for p, x in ours.items()}
    except NoScore as e:
        print(f"No score of {what}: {e}.")
        return 0
    except Stopped as e:
        raise SystemExit(f"Stopped: {e}") from e
    none = unmeasured(measure)
    if not any(floors.values()):                              # no floor at all: a row of 0.0 would read as right
        if none:
            print(f"No score of {what}: nobody measured it, {'; '.join(none)}.")
        return 0
    if none:
        print(f"Not measured by us, so with no score: {'; '.join(none)}.\n")
    if not a.old:
        for n, p in enumerate(a.new, 1):
            print("\n".join(blind(f"Ours, reading {n}" if len(a.new) > 1 else "Ours", floors[p], printed, unit, every(measure, ours[p]) if every else None, whose)) + "\n")
        return 0
    old, new = ([by_house(floors[p]) for p in side] for side in (a.old, a.new))         # two versions: a floor that did not run is missed (ADR 0262)
    for title, side in (("Old", old), ("New", new)):
        print("\n".join(printed(title + (f", the mean of {len(side)} readings" if len(side) > 1 else ""), _mean(side))) + "\n")
    # of every floor of the measure, whatever was measured on it: one that is in no table of this quantity would else stop unseen
    all_ = {p: everywhere(measure, x) for p, x in ours.items()}
    stopped = no_longer([all_[p] for p in a.old], [all_[p] for p in a.new])
    got = verdict(old, new, a.saved, unit, stopped, unproved)
    print(f"Verdict on {what}: {got.word}. {got.why[0].upper()}{got.why[1:]}.")
    print("That is for a change meant to move numbers. One meant to move nothing may differ nowhere: the replay says it.")
    if no := refused([floors[p] for p in a.old], [floors[p] for p in a.new], unit, not unproved):
        print("\n".join(["One meant to refuse is judged by this, and not by the verdict:", *no]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
