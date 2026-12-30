"""Saved readings of a house's storeys to one BIM model, through the validator, and the table of what is in doubt (design:
architecture/design/quantities.md, "The picture" and "Doubts"). Each doubt is a question in the BIM model too. Nothing found is dropped."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    HoleIn,
    LeafSize,
    OpeningIn,
    Room,
    RoomIn,
    Source,
    StoreyIn,
    Told,
    Under,
    Value,
    WallIn,
)
from bim.bimmodel import geometry as g
from bim.bimmodel.leaf import FRAME_M
from bim.bimmodel import quantities as qty
from bim.bimmodel import rules
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.hole_rules import hole_in_storey
from bim.bimmodel.regions import Pier
from bim.bimmodel.room_rules import AREA_PCT, ROOM_H_M
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist import printed as pr
from bim.joblist import questions as qs
from bim.joblist.doubts import FLOOR, KINDS, NONE_OVER, Doubt, of_reader, text
from bim.joblist.no_wall import without as without_walls

SCRAP_M2 = 0.25
FILL = 0.02                               # of the space inside the outside walls: how far off it the rooms and walls held may be
TAG_M, NEAR_M = 1.2, 0.4                  # a door's tag stands this near its wall, as `door_tags.REACH_M`; a room this near a place found is beside it
ASKED_M = 0.75                            # a lost door asked about this near a swing is asked about there
WORDS = ((re.compile(r"\blift\b", re.IGNORECASE), "lift_in"), (re.compile(r"\bstair(s|case|well)?\b", re.IGNORECASE), "stair_in"), (re.compile(r"\bvoid\b", re.IGNORECASE), "void_in"))
HALL = re.compile(r"\b(hall(way)?|landing|corridor)\b", re.IGNORECASE)
FLAT = ("flat", "not said")               # not said: taken as flat, with a question
CHECKS = {"the wall is drawn right through": "the plan draws the wall running on where the door stands",
          "no size is printed for it": "we read no printed size for it"}
NO_FLOOR = "A space with no floor stood beside this one, and with the wall between them out they are one. Is there floor and ceiling all over it?"
NO_LEVEL = "What heights does this storey have? What is named here has none, so its walls have no area. The section drawings may print them."      # why the BIM model's storey has no level or height
OF_HEIGHT = ("height_unsure", "height_two", "height_none", "height_parts", "level")      # the questions that name what has no height
FROM_CEILING, FROM_FLOOR, FROM_TOP = "from floor to ceiling", "from floor to floor", "up to their own top"
LOOSE = "its tag stands by the outside wall, but we could not tell its exact place. Its size is as the schedule prints"


@dataclass(frozen=True)
class Reading:
    """One storey as read: `answers` and `doors` as `proto/w1232` saves them. `scale` turns their paper mm into metres."""
    storey: str
    answers: dict
    doors: dict
    scale: float
    sheet: str
    page: int = 1
    seen: tuple = ()                                          # what a look at other sheets adds: `by_eye.Level`, `Ceiling`, `Height`, `Hole`, `Bay`
    printed: pr.Storey = pr.Storey()                          # what the heights step found for it

    def up(self, p: Sequence[float]) -> tuple[float, float]:
        return p[0] * self.scale / 1000, -p[1] * self.scale / 1000


@dataclass(frozen=True)
class High:
    """How high an outside wall goes, the sheets that say so, and where it is from as its lines say it. `step`: the stretch of it that stops lower."""
    value: Value
    sources: tuple[Source, ...]
    says: str
    step: qty.Step | None = None


@dataclass
class Held:
    model: BimModel = field(default_factory=BimModel)
    asks: tuple[ak.Ask, ...] = ()                             # by number, with their answers
    doubts: list[Doubt] = field(default_factory=list)         # the one table
    refused: list[str] = field(default_factory=list)          # one sentence each
    ids: dict[tuple[str, str], str] = field(default_factory=dict)                    # (storey, the reading's id): the id held
    asked: dict[int, tuple[set[str], set[str]]] = field(default_factory=dict)        # a question's number: its rooms held, and those with units
    screens: set[tuple[str, str]] = field(default_factory=set)                       # (storey, id) of each glass screen read
    high: dict[str, tuple[Source, ...]] = field(default_factory=dict)                # a room or a wall held: the sheets its height was read on
    names: dict[str, str] = field(default_factory=dict)       # a room held: the name an answer gave it
    bare: set[str] = field(default_factory=set)               # the rooms with no skirting beside the hole in their floor, by an answer
    without: frozenset[tuple[str, str]] = frozenset()         # (storey, the reading's id) of each door and wall an answer took out
    told: Mapping[tuple[str, str], eye.Said] = field(default_factory=dict)           # (storey, the reading's id) of each room whose height an answer gave; no id: the storey's, from floor to floor
    into: dict[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)       # such a wall: the rooms held that stand there now
    tops: dict[str, str] = field(default_factory=dict)        # an outside wall held: where its height is from, as its lines say it
    steps: dict[str, qty.Step] = field(default_factory=dict)  # one of which a stretch has no storey over it: what stops lower
    open_up: list[tuple] = field(default_factory=list)        # where a storey's floor may be open: (storey, room held or None, place or None)

    def note(self, st: str, kind: str, *words: object, about: Iterable[str] = (), said: str | None = None, waits: int | None = None, at: tuple[float, float] | None = None) -> str:
        """A doubt into the table and the BIM model: its question's id. `said`: its words, when they are not the table's.
        Over several things that an answer to it may take off or change, it is one doubt a thing: such an answer is for one (W1.388)."""
        about = tuple(dict.fromkeys(about))
        held = getattr(self.model, t) if (t := qs.touches(kind)) and waits is None else {}
        if len(things := [i for i in about if i in held]) > 1:
            others = [i for i in about if i not in held]
            return [self.note(st, kind, about=(i, *(x for x in others if t != "openings" or x in pl.doorway(self.model, held[i]))), said=said or text(kind, *words), at=at) for i in things][0]
        d = Doubt(kind, st, said or text(kind, *words), about, waits, at=at)
        self.doubts.append(d)
        return self.question(d.text, st, *d.about)

    def lost(self, st: str, kind: str, *words: object, about: Iterable[str] = (), at: tuple[float, float] | None = None) -> None:
        """Something found and not held. Two lost in the same words are two."""
        first = said = text(kind, *words)
        n = 1
        while any((d.storey, d.text) == (st, said) for d in self.doubts):
            n += 1
            said = f"{first} (Number {n} like this.)"
        self.note(st, kind, about=about, said=said, at=at)

    def question(self, words: str, st: str, *on: str) -> str:
        return self.model.ask(words, st, on or (st,)).id

    def height(self, x: eye.Height | eye.Rise, st: str) -> Value:
        """Its number for the validator, with its question: what is assumed waits for one, what a person said holds the answer."""
        q = self.question(x.asked, st) if x.basis in (Basis.ASSUMED, Basis.SAID) else None
        if x.basis is Basis.SAID and self.model.questions[q].answer is None:
            self.model.answer(q, x.source.how.removeprefix(f"{eye.SAID}: "))
        return Value(x.number, x.basis, q)

    def answer(self, result, st: str, i: str) -> str | None:
        if result.accepted:
            self.ids[st, i] = result.id
            return result.id
        self.refused.append(f"{st} {i}: {result.rule}: {result.message}")
        return None

    def is_listed(self, i: str) -> bool:
        return is_listed(self.model.rooms[i])


def is_listed(r: Room) -> bool:
    """A stair or void has no floor; a scrap under 0.25 m2 is no room. Both are questions."""
    return r.ceiling != "none" and (r.outline_area or 0.0) >= SCRAP_M2


def hold(readings: Sequence[Reading], asks: Sequence[ak.Ask] = (), without: Iterable[tuple[str, str]] = (), told: Mapping[tuple[str, str], eye.Said] | None = None) -> Held:
    """One BIM model of all the storeys, lowest first. `without`: the doors and walls an answer took out; `told`: the heights answers gave."""
    h = Held(asks=tuple(sorted(asks, key=lambda x: x.number)), without=frozenset(without), told=dict(told or {}))
    for x in h.asks:
        if lost := sorted({st for st, _ in (*x.rooms, *x.units)} - {r.storey for r in readings}):
            raise ValueError(f"question {x.number}: no storey {', '.join(lost)}")
        h.asked[x.number] = set(), set()
    done: list[Reading] = []                                  # as held, bays and splits put in
    for n, r in enumerate(readings):
        done.append(_storey(h, r, done[-1] if done else None, len(readings) > 1, readings[n + 1] if n + 1 < len(readings) else None))
    _open_above(h, done)
    for r in list(h.model.rooms.values()):                    # last: a hole in the floor above may leave a room no ceiling
        if is_listed(r):
            _room_as_held(h, r)
    return h


def _storey_high(r: Reading, up: Reading | None) -> float:
    """From this floor to the next, as a sheet prints it or both levels, by hand before the heights step's; else the most that any storey is (`rules.STOREY_H_M`)."""
    lo, hi = rules.STOREY_H_M
    for hand in (True, False):
        rise = next((x for x in r.seen if isinstance(x, eye.Rise)), None) if hand else r.printed.rise
        rise = rise or next(iter(_apart(r, up, hand) or ()), None)
        if rise and lo <= rise.number <= hi:
            return rise.number
    return hi


def _room_as_held(h: Held, r: Room) -> None:
    m, on = h.model, {"about": (r.id,)}
    if qty.floor_area(m, r.id).number < SCRAP_M2:
        h.note(r.storey, "all_hole", **on)
    if qty.ceiling_area(m, r.id).number < SCRAP_M2:
        h.note(r.storey, "all_open", **on)
    elif r.ceiling not in ("flat", "not said"):
        h.note(r.storey, "slopes", **on)
    elif r.ceiling_told is None:
        h.note(r.storey, "ceiling", **on)
    if beside := pl.along_holes(m, r, qty.holes_in_floor(m, r.id)):
        h.note(r.storey, "at_hole", f"{beside:.1f}", **on)
    if glass := sum(g.length((e.start, e.end)) for loop in r.loops for e in loop if (r.storey, e.id) in h.screens):
        h.note(r.storey, "at_screen", f"{glass:.1f}", **on)
    h.note(r.storey, "finish", **on)


def _open_above(h: Held, done: Sequence[Reading]) -> None:
    """What a stair, a lift or a void on one storey may take off the ceilings of the storey below."""
    for low, r in pairwise(done):
        shift = pl.shift_down(h.model, r.storey, low.storey)
        for _, room, at in (x for x in h.open_up if x[0] == r.storey):
            below = [i for i in pl.under(h.model, shift, low.storey, h.model.rooms.get(room), at) if h.is_listed(i)]
            if below or shift is None or (room, at) == (None, None):
                h.note(low.storey, "open_above", about=below)


def _storey(h: Held, r: Reading, low: Reading | None, stacked: bool, up: Reading | None) -> Reading:
    st, m = r.storey, h.model
    _one_room_a_name(r, h.asks)
    said = {i: eye.Height(x.number, x.source(r.sheet, r.page), basis=Basis.SAID, asked=x.asked) for (s, i), x in h.told.items() if s == st and i}
    code, plain = (pr.join(r.printed, r.seen, lambda ref: _find(r, ref), {i: x["names"] for i, x in r.answers["rooms"].items()}, Source(r.sheet, r.page, ""), of) for of in (said, ()))
    highs, own = _heights(h, r)
    read = bool(plain.heights) or any(x.number for x in highs.values())         # whether anything but an answer gives this storey a height
    highs |= {k: x for i, x in code.heights.items() if (k := r.answers["rooms"][i]["region"]) not in highs or highs[k].number is None}       # by hand before the step's
    highs |= {r.answers["rooms"][i]["region"]: x for i, x in said.items()}      # an answer before both
    if up_to := h.told.get((st, "")):
        r = replace(r, seen=(eye.Rise(up_to.number, up_to.source(r.sheet, r.page), Basis.SAID, up_to.asked), *r.seen))
    r = _drops(replace(r, seen=(*r.seen, *code.ceilings)), h.asks, highs)
    a, lost, into = _changed(r, h)
    highs |= _heights_again(a, highs)
    r = replace(r, answers=a)
    none = Value(None, Basis.MISSING, h.question(NO_LEVEL, st))
    for x in h.asks:                                          # held on the storey first, so that an answer can stand on it
        if any(s == st for s, _ in (*x.rooms, *x.units)):
            q = h.question(x.text, st)
            if x.said:
                m.answer(q, x.said)
    level = _level(r)
    at = (Value(level.number, level.basis), level.source) if level else (none, Source(r.sheet, r.page, "the plan's title"))
    held = m.add_storey(StoreyIn(st, at[0], none, at[1]))
    if not held.accepted:
        raise ValueError(held.message)
    status, gone, (high, head, sides) = h.note(st, "status"), [], _wall_heights(h, r, highs, own, none, _storey_high(r, up))
    causes = {x["id"]: x["cause"] for x in a["questions"] if x["cause"] != rules.UNEVEN}       # an uneven wall the BIM model marks itself
    tall, low_why = _outside_heights(h, r, up, highs, none)
    for i, w in a["walls"].items():
        taken = None if w.get("by_eye") else causes.get(w.get("question"))                       # W1.356: a wall taken to run on through an opening
        got = m.add_wall(WallIn(st, *(tuple(map(tuple, w[f])) for f in ("face_a", "face_b")), w["external"], w.get("by_eye") or Source(r.sheet, r.page, w["source"]),
                                Basis.BY_EYE if w.get("by_eye") else Basis.ASSUMED if taken else Basis.SCALED, question=h.question(of_reader(_named(taken, r))[1], st) if taken else None, height=tall[i].value if w["external"] else high[i][0], status_question=status,
                                type_question=None if w["external"] else h.question(text("type"), st), own_wall=True,
                                grid_step=w.get("grid_step_m")))
        if (now := h.answer(got, st, i)) is None:
            gone.append((w, got.message))
            continue
        h.high[now] = tall[i].sources if w["external"] else high[i][1]
        if w["external"]:
            h.tops[now] = tall[i].says
            h.steps |= {now: tall[i].step} if tall[i].step else {}
        if (thick := m.walls[now].thickness) > rules.new_range(w["external"])[1] + rules.EPS:
            h.note(st, "not_new", f"{thick:.3f}", about=(now,))
    if inside := [w.id for w in m.walls.values() if w.storey == st and not w.external]:
        h.note(st, "type", about=inside)
        if head:
            h.note(st, head, about=inside)
        for (kind, words), walls in sides.items():
            if on := [h.ids[st, i] for i in walls if (st, i) in h.ids]:
                h.note(st, kind, words, about=on)
    if some := [w.id for w in m.walls.values() if w.storey == st and w.external and w.height.number is not None]:
        h.note(st, "outside_windows", about=some)
        if wait := [w.id for w in m.walls.values() if w.storey == st and w.external and w.height.number is None]:
            h.note(st, "outside_wait", about=(*some, *wait))
        if short := [i for i in some if h.tops[i] == FROM_CEILING or i in h.steps]:
            long = sum(sum(h.steps[i].bare) / 2 if i in h.steps else m.walls[i].length for i in short)
            h.note(st, "outside_top", f"About {long:.1f} m of them are taken to stop at the ceiling. {low_why}.", about=short)
    _rooms(h, r, highs, none)
    asked = set()                                             # the rooms whose height the heights step asks about
    late = [w.id for w in m.walls.values() if w.storey == st and w.height.number is None and not (some if w.external else head)]      # no other question names them
    for x in code.said:
        if x.kind == "height_none" and not read:
            continue                                          # the storey has none at all: one question for all of it, below
        on = [got for (s, k), got in h.ids.items() if s == st and got in m.rooms and set(x.rooms) & set(k.split("/")[0].split("+"))]
        if KINDS[x.kind].by_room or x.kind == "height_parts":
            asked |= set(on)
        if KINDS[x.kind].by_room:
            on += walls_by(h, st, [i for i in on if m.rooms[i].height.basis is Basis.ASSUMED])
        h.note(st, x.kind, about=on, said=x.words)
        h.doubts[-1] = replace(h.doubts[-1], place=x.place and f"{x.kind}|{st}|{x.place}")
    if r.printed.levels_unsure and not any(d.kind == "outside_top" and d.storey == st for d in h.doubts) and not any(h.tops[i] in (FROM_FLOOR, FROM_TOP) for i, w in m.walls.items() if i in h.tops and w.storey == st):
        h.note(st, "level_unsure", about=(st,), said=None if up else f"{text('level_unsure')} {NONE_OVER}")
    if level and r.printed.level not in (None, level):
        h.note(st, "two_levels", about=(st,), said=pr.two_levels(f"the floor at {level.number:.3f} m", level.source, f"at {r.printed.level.number:.3f} m", r.printed.level.source))
    if uneven := [w.id for w in m.walls.values() if w.storey == st and w.question in m.questions and m.questions[w.question].cause == rules.UNEVEN]:       # W1.346, W1.354: assumed, and so is each room beside one
        beside = [x.id for x in m.rooms.values() if x.storey == st and any(e.id in uneven for loop in x.loops for e in loop)]
        h.note(st, "reader", about=(*uneven, *beside), said=rules.UNEVEN)
    h.into |= {(st, w): tuple(got for (s, k), got in h.ids.items() if s == st and any(k == i or k.startswith(f"{i}/") for i in on)) for w, on in into.items()}       # parted since or not
    rooms = [x for x in m.rooms.values() if x.storey == st and is_listed(x)]
    ask = [n for n, x in enumerate(h.doubts) if x.storey == st and x.kind in OF_HEIGHT and asked & set(x.about)]
    if (unknown := [x.id for x in rooms if x.height.number is None and x.id not in asked]) or not rooms or (late and not ask):
        h.note(st, "level", about=(*unknown, *late))
    elif late:                                                # every room that waits is in a question of the step: so are its walls
        beside = {n: [i for i in late if any(e.id == i for r in h.doubts[n].about if r in m.rooms for loop in m.rooms[r].loops for e in loop)] for n in ask}
        for n, on in beside.items():                          # the wall is in the places of the rooms beside it; one beside none of them is in the first
            loose = [i for i in late if not any(i in x for x in beside.values())] if n == ask[0] else []
            h.doubts[n] = replace(h.doubts[n], about=tuple(dict.fromkeys((*h.doubts[n].about, *on, *loose))))
    for w, why in gone:
        middle = g.midpoint(g.midpoint(*map(tuple, w["face_a"])), g.midpoint(*map(tuple, w["face_b"])))
        h.lost(st, "outside_wall_lost" if w["external"] else "inside_wall_lost", why, about=pl.rooms_near(m, st, middle, NEAR_M), at=middle)
    regions = {x["region"] for i, x in a["rooms"].items() if (st, i) in h.ids}
    for d in (d for d in a["not_held"] if d["id"] not in regions):       # one that is: held after all, with the reading's own question on it
        h.lost(st, "room_lost" if d["what"] == "room" else "inside_wall_lost", d.get("message") or d.get("rule"), at=d.get("at"))
    for what, said in lost:
        h.lost(st, what, said)
    for x in (x for x in a.get("glass", ()) if x["what"] == "glass screen"):
        h.screens.add((st, x["id"]))
        h.lost(st, "screen")
    _doors(h, r, none, status)
    for x in (x for x in r.seen if isinstance(x, eye.Hole)):
        _hole(h, x, r, low)
    if low:
        _open_spaces(h, r, low, up is None)
    _printed(h, r, stacked)
    if not m.close_storey(st).accepted:
        h.note(st, "no_ring", about=[w.id for w in m.walls.values() if w.storey == st and w.external])
        h.note(st, "unfilled", said=f"The floor check did not run on the {st}: its outside walls do not close. So nothing shows that its rooms and walls fill it, and a room may be missing.")
    else:
        c = floor_check(m, st, piers=[Pier(x["id"], tuple(map(tuple, x["corners"]))) for x in a["piers"]])
        if abs(c.space - c.rooms - c.bodies) > FILL * c.space:
            h.note(st, "unfilled", st, f"{c.space:.1f}", f"{c.rooms + c.bodies:.1f}")
    if not any(is_listed(x) for x in m.rooms.values() if x.storey == st):
        h.note(st, "no_rooms")
    return r


def _texts(r: Reading) -> list[tuple[str, tuple[float, float]]]:
    return [(t["text"], r.up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2))) for t in r.answers["unsure_texts"]]


def _shape(room: dict) -> list:
    return [[tuple(e["from"]) for e in loop] for loop in room["loops"]]


def _find(r: Reading, ref: eye.Ref) -> list[str]:
    """The reading's rooms a name or a place means. A room with no name read goes by any text printed in it."""
    return [i for i, x in r.answers["rooms"].items() if eye.is_room(ref, x["names"] or [t for t, p in _texts(r) if g.point_in(p, _shape(x))], _shape(x))]


def _one_room_a_name(r: Reading, asks: Sequence[ak.Ask]) -> None:
    for ref in (*(x for y in r.seen for x in (y.rooms if isinstance(y, (eye.Ceiling, eye.Height)) else () if isinstance(y, (eye.Level, eye.Rise, eye.Top)) else (y.room,))),
                *(ref for x in asks for st, ref in (*x.rooms, *x.units) if st == r.storey)):
        if len(both := _find(r, ref)) > 1:
            where = " or ".join("({:.1f}, {:.1f})".format(*r.up(n["at"])) for n in r.answers["names_read"] if n["name"] == ref)
            raise ValueError(f"{r.storey}: {len(both)} rooms go by the name {ref!r}. Say which by a place in it: {where}")


def _changed(r: Reading, h: Held) -> tuple[dict, list[tuple[str, str]], dict[str, tuple[str, ...]]]:
    """The reading with its bays put in, the walls an answer took out gone, and an open space parted where the estimator said; what could not be; and the
    rooms that stand where each such wall did."""
    a, lost = r.answers, []
    for b in (x for x in r.seen if isinstance(x, eye.Bay)):
        new = eye.with_bay(a, b)
        a = new or a
        lost += [] if new else [("outside_wall_lost", f"a bay seen by eye on {b.source.drawing}, and no room and wall for it was found.")]
    now = without_walls(a, {i for s, i in h.without if s == r.storey}, r.up)
    a = now.answers
    for x in h.asks:
        if x.kind == ak.SPLIT and x.choice == "two" and x.rooms[0][0] == r.storey:
            new = ak.split(a, x, r.up)
            a = new or a
            lost += [] if new else [("no_effect", f"We could not part this space where question {x.number} says: it is still one line.")]
    return a, lost, now.into


def walls_by(h: Held, st: str, rooms: Collection[str]) -> list[str]:
    """The walls that go by the height of one of these rooms: beside it and on its source. A wall beside no listed room goes by them all."""
    how, near = {s for i in rooms for s in h.high.get(i, ())}, {}
    for r in (r for r in h.model.rooms.values() if r.storey == st and is_listed(r)):
        for e in (e for loop in r.loops for e in loop if e.kind == "wall"):
            near.setdefault(e.id, set()).add(r.id)
    return [i for i, w in h.model.walls.items() if w.storey == st and how & set(h.high.get(i, ())) and not (i in near and near[i].isdisjoint(rooms))]


def _heights_again(a: dict, highs: dict[str, eye.Height]) -> dict[str, eye.Height]:
    """The height of each space found again without a wall: its parts' where they all have the same, and else none; the storey's where no room stood."""
    whole, out = next((x for x in highs.values() if not x.rooms), None), {}
    for x in (x for x in a["rooms"].values() if "parts" in x):
        of = [highs.get(p["region"]) for p in x["parts"].values()] or [whole]
        if all(of) and len({y.number for y in of}) == 1:
            out[_region(x)] = min(of, key=lambda y: (y.basis is not Basis.ASSUMED, y.basis is Basis.SAID))       # no better than its least sure part
    return out


def _heights(h: Held, r: Reading) -> tuple[dict[str, eye.Height], eye.Height | None]:
    """The floor to ceiling height given for each region of the reading, its own before its storey's; and the inside walls' own. By region, which stays when
    an answer parts a room. Two for one thing stop the run."""
    given, (lo, hi) = [], ROOM_H_M
    for x in (x for x in r.seen if isinstance(x, eye.Height)):
        where = f"{x.source.drawing}, page {x.source.page}"
        if not lo <= x.number <= hi:
            h.note(r.storey, "no_effect", said=f"A height of {x.number:.3f} m was read by eye on {where}, and is not used: a room is {lo} to {hi} m high.")
            x = replace(x, number=None)
        for ref in (ref for ref in x.rooms if not _find(r, ref)):
            h.note(r.storey, "no_effect", said=f"A height was read by eye on {where}, and no room for it was found: {ref}.")
        given.append(x)
    walls, whole = [x for x in given if x.of_walls], [x for x in given if not x.of_walls and not x.rooms]
    each = [(r.answers["rooms"][i]["region"], x) for x in given for i in {i for ref in x.rooms for i in _find(r, ref)}]
    if len(whole) > 1 or len(walls) > 1 or len(dict(each)) < len(each) or any(x.rooms for x in walls):
        raise ValueError(f"{r.storey}: more than one height is given for the storey, for one room or for its walls, or a wall height names rooms. Give one.")
    return {x["region"]: y for x in r.answers["rooms"].values() for y in whole} | dict(each), next(iter(walls), None)


def _room_height(h: Held, st: str, high: eye.Height | None, drop: str | None, none: Value) -> Value:
    """`drop`: the question about a drop seen in a ceiling whose height is printed. Else the height as it is, with its own question."""
    if not high or not high.number:
        return none
    return Value(high.number, Basis.ASSUMED, drop) if drop else h.height(high, st)


def _region(x: dict) -> str:
    """The region of a room as first read, parted since or not."""
    return x.get("was", x["region"])


def _wall_heights(h: Held, r: Reading, highs: dict[str, eye.Height], own: eye.Height | None, none: Value, tallest: float) -> tuple[dict[str, tuple[Value, tuple[Source, ...]]], str, dict[tuple[str, str], list[str]]]:
    """The height of each inside wall of the reading with its sheets, the kind of question the storey's raise, and the walls with a question of their own, by its kind and words.
    Their own where a sheet prints it; else that of the listed rooms on its two sides, assumed, where they have one and are flat; or of one side, where nothing is
    known of the other (ADR 0164); or the highest flat ceiling beside it, where two heights or a slope stand there (ADR 0188); else none. With no listed room on either
    side: that of all the storey's, where it is one. Such a wall goes up to the head of a taller door printed in it
    (ADR 0177), and has none where that is over the storey, `tallest`."""
    walls, sides = [i for i, w in r.answers["walls"].items() if not w["external"]], {}
    if own and own.number:
        return dict.fromkeys(walls, (Value(own.number, own.basis), (own.source,))), "", sides
    if not walls or not any(x.number for x in highs.values()):
        return dict.fromkeys(walls, (none, ())), "", sides
    rooms = [(x, _ceiling(r, h.asks, i)[0] in FLAT, y if (y := highs.get(_region(x))) and y.number else None)
             for i, x in r.answers["rooms"].items() if x["ceiling"] != "none" and x["outline_m2"] >= SCRAP_M2]
    doors: dict[str, list[dict]] = {}                         # by the wall they stand in
    for d in (d for d in r.doors["doors"] if (r.storey, d["id"]) not in h.without):
        doors.setdefault(d["wall"], []).append(d)
    lifted: dict[str, str] = {}                               # a wall with a door taller than its ceiling: that door, in words
    least: dict[str, str] = {}                                # a wall beside two heights or a slope, with a flat height: what stands there, in words
    out: dict[str, tuple[float, tuple[Source, ...], str] | None] = {}
    for i, w in ((i, r.answers["walls"][i]) for i in walls):
        touch = [(e["face"], *room) for room in rooms for loop in room[0]["loops"] for e in loop if (e["kind"], e["id"]) == ("wall", i)]
        beside = touch or [(None, *room) for room in rooms]
        known, blank, flat = [x for x in beside if x[3]], [x for x in beside if not x[3]], all(x[2] for x in beside)
        heights = {y.number for *_, y in known}
        out[i], one = None, next(iter(heights)) if flat and len(heights) == 1 else None
        if one and blank:                                     # one side must be known whole
            whole = {x[0] for x in known} - {x[0] for x in blank}
            other = any(word not in (*FLAT, "none") or n not in (None, one) for x in beside for word, n in _parts(r, h.asks, highs, x[1]))
            one = one if whole and not other else None
        tops = sorted({y.number for *_, level, y in known if level}) if touch else []
        if mixed := bool(tops) and (len(tops) > 1 or not flat):   # it closes each of those rooms, so it goes up to the highest at least
            one = tops[-1]
        door, head = max(((x, _door_head(x, one)) for x in doors.get(i, ())), key=lambda x: x[1], default=(None, 0.0)) if one else (None, 0.0)
        if head:
            over = head > tallest + rules.EPS
            then = f", and higher than the storey, {tallest:.3f} m: the wall has no area yet" if over else ": the wall goes up to the door for now"
            lifted[i] = f"door {door['mark'] or 'with no tag'}, {head:.3f} m, under a ceiling of {one:.3f} m{', the highest beside it' if mixed else ' read on one side only' if blank else ''}{then}"
            one = None if over else head
        if one:
            words = f"{pl.wall_group(_thick(w))}, between {_called(blank)} with no height, and {_called(known)}, {one:.3f} m" if blank and not head and not mixed else ""
            out[i] = one, tuple(dict.fromkeys(y.source for *_, y in known)), words
            if words:
                sides.setdefault(("wall_side", words), []).append(i)
            if mixed and not head:
                least[i] = f"{pl.wall_group(_thick(w))}, beside {' and '.join(f'{x:.3f}' for x in tops)} m{'' if flat else ' and a slope'}, up to {one:.3f} m"
    kind = "wall_head" if all(out.values()) else "wall_wait"
    q = h.question(text(kind), r.storey)
    if lifted:                                                # one question a storey, whatever the number of doors
        sides["wall_door", "; ".join(lifted.values())] = list(lifted)
    if least:
        sides["wall_two", "; ".join(dict.fromkeys(least.values()))] = list(least)
    own_q = {i: h.question(text(*of), r.storey) for of, on in sides.items() for i in on}
    return {i: (Value(x[0], Basis.ASSUMED, own_q.get(i, q)), x[1]) if x else (Value(None, Basis.MISSING, own_q.get(i, q)), ()) for i, x in out.items()}, kind, sides


def _door_head(d: dict, ceiling: float) -> float:
    """How high a door goes that is printed taller than the ceiling, also under a doubt (then its basis is `assumed`): its hole's head. 0: none is printed taller. A hole's
    height we worked out, the leaf's and the frame, is no print: there the leaf says whether it is taller."""
    hole, leaf = ((d.get(k) or [None])[0] or 0.0 for k in ("hole_h", "leaf_h"))
    worked_out = hole and leaf and d["hole_h"][1] == Basis.ASSUMED.value and abs(hole - leaf - FRAME_M) <= rules.EPS
    return max(hole, leaf) if (leaf if worked_out else hole or leaf) > ceiling + rules.EPS else 0.0


def _thick(w: dict) -> float:
    a, b = (tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))
    return (g.distance_to_line(b[0], a) + g.distance_to_line(b[1], a)) / 2


def _called(beside: Iterable[Sequence]) -> str:
    """The rooms on a side of a wall, by the names read."""
    return " and ".join(dict.fromkeys(" + ".join(x["names"]) or "a space with no name" for _, x, *_ in beside))


def _parts(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height], room: dict) -> list[tuple[str, float | None]]:
    """The ceiling and the height of each room that a space found again without a wall is made of; the space itself does not say where they differ."""
    old = replace(r, answers={**r.answers, "rooms": room.get("parts", {})})
    return [(_ceiling(old, asks, p)[0], y.number if (y := highs.get(_region(x))) else None) for p, x in room.get("parts", {}).items()]


def _drops(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height]) -> Reading:
    """The reading with that height as the `drop` of each room whose ceiling only the look at the rooms calls not flat, where two blind looks at the sheets both picked one
    printed height for it (ADR 0178). It goes as flat, assumed and asked; the word seen is kept. What an answer or a section says of it stands."""
    def is_drop(i: str, x: dict) -> bool:
        word, says = _ceiling(r, asks, i)
        return word not in (*FLAT, "none") and says is None and (y := highs.get(_region(x))) is not None and bool(y.number) and any(i in _find(r, ref) for ref in y.printed)
    return replace(r, answers={**r.answers, "rooms": {i: {**x, "drop": highs[_region(x)].number} if is_drop(i, x) else x for i, x in r.answers["rooms"].items()}})


def _outside_heights(h: Held, r: Reading, up: Reading | None, highs: dict[str, eye.Height], none: Value) -> tuple[dict[str, High], str]:
    """The height of each outside wall of the reading: the first that is there of their own top, floor to floor where the storey above stands over it, and the highest ceiling
    beside it, assumed. And why some go to the ceiling. A door taller than that says it is wrong for its wall: none."""
    def there(i: str) -> bool:                                # not taken out by an answer
        return (r.storey, i) not in h.without
    a, doors = r.answers, [(x["wall"], x["at"], x["hole_h"][0]) for x in r.doors["doors"] if "wall" in x and x.get("hole_h") and there(x["id"])]
    doors += [(x["wall"], x["at"], x["hole"][1]) for x in r.doors["outside"] if x.get("mark") and x.get("hole") and there(f"tag {x['mark']}")]
    parted, loose = a.get("parted", {}), [x["hole"][1] for x in r.doors.get("loose_tags", ()) if x.get("hole") and there(f"tag {x['mark']}")]
    own, rise = next((x for x in r.seen if isinstance(x, eye.Top)), None), _rise(h, r, up)
    over = _over(h, a, up) if rise and up and not own else None
    why = ("The sheets print levels, and we could not tell which are this storey's" if r.printed.levels_unsure else "No height up to a floor above was read") if not rise else "No storey stands over them" if over or not up else "We could not lay the storey above over this one"
    rooms = [({e["id"] for loop in x["loops"] for e in loop if e["kind"] == "wall"}, highs.get(_region(x)) if _ceiling(r, h.asks, i)[0] in FLAT else None)
             for i, x in a["rooms"].items() if x["ceiling"] != "none" and x["outline_m2"] >= SCRAP_M2]
    q, out = h.question(text("outside_top"), r.storey) if not own and any(x and x.number for _, x in rooms) else None, {}
    for i, w in ((i, w) for i, w in a["walls"].items() if w["external"]):
        beside = [x for x in [x for sides, x in rooms if i in sides] or [x for _, x in rooms] if x and x.number]
        most = max((x.number for x in beside), default=None)
        low = Value(most, Basis.ASSUMED, q) if most else none, tuple(dict.fromkeys(x.source for x in beside if x.number == most))
        faces = [[tuple(p) for p in w[f]] for f in ("face_a", "face_b")]
        thick, long = g.distance_to_segment(g.midpoint(*faces[0]), faces[1]), [math.dist(*f) for f in faces]
        off = [pl.bare(f, over, thick) for f in faces] if over else long
        if own:
            got = High(Value(own.number, Basis.BY_EYE), (own.source,), FROM_TOP)
        elif rise and not any(off):
            got = High(rise[0], rise[1], FROM_FLOOR)
        elif rise and max(x - y for x, y in zip(long, off, strict=True)) > thick:
            got = High(rise[0], (*rise[1], *low[1]), FROM_FLOOR, qty.Step((off[0], off[1]), low[0]))
        else:
            got = High(*low, FROM_CEILING)
        tallest = max((x for x in (*loose, *(m for on, at, m in doors if eye.wall_at(parted, on, at) == i)) if x), default=0.0)
        least = min((x.number for x in (got.value, got.step and got.step.height) if x and x.number), default=0.0)
        out[i] = High(none, (), "") if not least or tallest > least + rules.OPENING_FIT_M or (got.step and not got.step.height.number) else got
    return out, why


def _over(h: Held, a: dict, up: Reading) -> list[list[list[tuple[float, float]]]] | None:
    """The outlines of the walls and rooms of the storey above, laid over this one. None: we cannot tell where it stands."""
    b = _changed(up, h)[0]
    shift = pl.lay(*([p for w in x["walls"].values() if w["external"] for f in ("face_a", "face_b") for p in w[f]] for x in (b, a)))
    if shift is None:
        return None
    bodies = []
    for w in b["walls"].values():
        (p, q), other = w["face_a"], w["face_b"]
        s, t = other if math.dist(p, other[0]) <= math.dist(p, other[1]) else other[::-1]
        bodies.append([[p, q, t, s]])
    return [[[(x + shift[0], y + shift[1]) for x, y in loop] for loop in body] for body in (*bodies, *(_shape(x) for x in b["rooms"].values()))]


def _level(r: Reading, hand: bool = False) -> eye.Level | None:
    """The storey's floor level: by hand before the heights step's; `hand`: by hand alone."""
    return next((x for x in r.seen if isinstance(x, eye.Level)), None if hand else r.printed.level)


def _apart(r: Reading, up: Reading | None, hand: bool) -> tuple[eye.Rise, Source] | None:
    """This storey's floor level from the next one's, where one sheet prints both, with the source of the upper one."""
    here, above = _level(r, hand), _level(up, hand) if up else None
    if not (here and above) or (here.source.drawing, here.source.page) != (above.source.drawing, above.source.page):
        return None
    return eye.Rise(round(above.number - here.number, 6), here.source, Basis.BY_EYE if Basis.BY_EYE in (here.basis, above.basis) else Basis.CALCULATED), above.source


def _rise(h: Held, r: Reading, up: Reading | None) -> tuple[Value, tuple[Source, ...]] | None:
    """Floor to floor: as printed, else this storey's level from the next one's, where one sheet prints both. By hand before the heights step's, and then both are said."""
    (lo, hi), step = rules.STOREY_H_M, r.printed.rise
    hand = next(((x, x.source) for x in r.seen if isinstance(x, eye.Rise)), None) or _apart(r, up, True)
    for rise, last in (x for x in (hand, (step, step.source) if step else _apart(r, up, False)) if x):
        if lo <= rise.number <= hi:
            if step and rise is not step:
                h.note(r.storey, "two_levels", about=(r.storey,), said=pr.two_levels(f"{rise.number:.3f} m from floor to floor", rise.source, f"{step.number:.3f} m", step.source))
            return h.height(rise, r.storey), tuple(dict.fromkeys((rise.source, last)))
        h.note(r.storey, "no_effect", said=f"A height of {rise.number:.3f} m from floor to floor was {eye.by_whom((rise.source, last))} on {rise.source.drawing}, page {rise.source.page}, and is not used: a storey is {lo} to {hi} m high.")
    return None


def _by_ceiling(h: Held, wall: str, high: float) -> bool:
    """Whether a wall held beside a room of this height goes by its ceiling. An outside one may go by the higher ceiling of another room, and by a ceiling along a stretch only."""
    w = h.model.walls[wall]
    of = [w.height, *([h.steps[wall].height] if wall in h.steps else [])]
    return any(x.basis is Basis.ASSUMED and (not w.external or x.number == high) for x in of)


def _ceiling(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | None]:
    """What a room's ceiling goes as, and what says so. Flat where one printed height stands against the drop or slope seen (`_drops`), in each part of a space found
    again; a drop joined to a slope, or to another height, is as seen."""
    word, says = _as_seen(r, asks, i)
    drops = {p.get("drop") for p in r.answers["rooms"][i].get("parts", {}).values() or [r.answers["rooms"][i]]}
    return ("flat", None) if says is None and len(drops) == 1 and drops != {None} else (word, says)


def _as_seen(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | None]:
    """An answer, before a section, before the look at the rooms."""
    def about(refs) -> bool:
        return any(i in _find(r, ref) for ref in refs)
    if parts := r.answers["rooms"][i].get("parts"):           # found again without a wall: what is said of one part is not said of the whole
        got = [_as_seen(replace(r, answers={**r.answers, "rooms": parts}), asks, p) for p in parts]
        return got[0] if all(x == got[0] for x in got) else ("not said", None)
    word = r.answers["rooms"][i]["ceiling"]
    if word == "none":
        return word, None
    if over := next((y for y in asks if y.kind == ak.CEILING and about(ref for s, ref in y.rooms if s == r.storey)), None):
        return "flat" if over.choice == "flat" else "sloping or stepped", over
    drawn = next((x for x in r.seen if isinstance(x, eye.Ceiling) and about(x.rooms)), None)
    return (drawn.word if drawn else word), drawn


def _rooms(h: Held, r: Reading, highs: dict[str, eye.Height], none: Value) -> None:
    st, a = r.storey, r.answers
    names = [r.up(n["at"]) for n in a["names_read"]]
    asks = {x.number: x for x in h.asks}
    rooms_of = {x.number: tuple({i for s, ref in refs if s == st for i in _find(r, ref)} for refs in (x.rooms, x.units)) for x in h.asks}
    region = {i: _region(x) for i, x in a["rooms"].items()}   # as the reading's questions call it, parted since or not
    ends = {x["id"]: tuple(x["start"]) for x in a["gaps"] if x.get("start") and x.get("to") is None}       # a wall's end that stands open
    mine = [(*of_reader(_named(q["cause"], r)), q["elements"], _place(q["cause"]) or next((ends[e] for e in q["elements"] if e in ends), None)) for q in a["questions"]]
    for c in (x for x in r.seen if isinstance(x, eye.Ceiling)):
        for ref in (ref for ref in c.rooms if not _find(r, ref)):
            h.note(st, "no_effect", said=f"A ceiling was read by eye on {c.source.drawing}, page {c.source.page}, and no room for it was found: {ref}.")
    for i, x in a["rooms"].items():
        stair, scrap, by = x["ceiling"] == "none", x["outline_m2"] < SCRAP_M2, asks.get(x.get("asked"))
        split = next((y for y in h.asks if y.kind == ak.SPLIT and i in rooms_of[y.number][0]), None)
        inside = [t for t, p in _texts(r) if g.point_in(p, _shape(x))]
        what = ("stair", ()) if stair and not scrap else ("scrap", ()) if scrap else ("no_name", (f' The sheet prints "{", ".join(inside)}" there.' if inside else "",)) if not x["names"] else None if (
            len(x["names"]) == 1) else None if split else ("open_plan", ())
        about = [(what[0], text(what[0], *what[1]))] if what else []
        if any(e["kind"] == "assumed" for loop in x["loops"] for e in loop):
            about.append(("side", text("side")))
        both = x.get("printed_whole", (None, 0))
        if both[0] and abs(both[1] - both[0]) / both[0] * 100 > AREA_PCT:
            about.append(("two_parts", text("two_parts", *(f"{v:.2f}" for v in both))))
        known = Basis.ASSUMED if any(kind == "side" for kind, _ in about) else Basis(x["outline_basis"])
        unsure = by.text if by else None
        if known is Basis.ASSUMED and not (by and by.waits):
            unsure = next((said for kind, said, on, _ in mine if kind and Doubt(kind, st, said).moves(FLOOR) and region[i] in on), next((said for kind, said in about if kind != "no_name" and kind != "open_plan"), None))
            if unsure is None:
                about.append(("side", unsure := text("side")))
        (word, says), told, high = _ceiling(r, h.asks, i), None, highs.get(region[i])
        if isinstance(says, ak.Ask):
            told = Told(Basis.ASSUMED if says.waits else Basis.SAID, Source(r.sheet, r.page, f"question {says.number}"), h.question(says.text, st))
        elif says:
            told = Told(Basis.BY_EYE, says.source)
        drop = None
        if high and high.number and says is None and word in FLAT and any(p.get("drop") for p in (x, *x.get("parts", {}).values())):
            drop = text("drop", f"{high.number:.3f}")
            word, told = "flat", Told(Basis.ASSUMED, high.source, h.question(drop, st))
        named = None if len(x["names"]) == 1 else h.question(split.text if split and not what else text(*(what[0], *what[1])), st)
        got = h.answer(h.model.add_room(RoomIn(
            st, Source(r.sheet, r.page, f"the space between the walls held, scaled at 1:{r.scale:g}" + (f"; parted where the answer to question {by.number} says" if by else "")),
            tuple(tuple(_edge(e, st, h.ids) for e in loop) for loop in x["loops"]), known, _room_height(h, st, high, told.question if drop else None, none), names=tuple(x["names"]),
            label_at=tuple(p for p in names if g.point_in(p, _shape(x))) if x["names"] else (), names_question=named, outline_question=h.question(unsure, st) if unsure else None,
            ceiling=word, ceiling_told=told, printed_area=Value(x["printed_m2"], Basis.DIMENSIONED) if x["printed_m2"] else None)), st, i)
        if got is None:
            h.lost(st, "room_lost", h.refused[-1].split(": ", 2)[2])
            continue
        if high and high.number:
            h.high[got] = (high.source,)
        if drop:                                              # and the walls beside it that were taken to that ceiling
            beside = [i for i in dict.fromkeys(e.id for loop in h.model.rooms[got].loops for e in loop if e.kind == "wall") if _by_ceiling(h, i, high.number)]
            h.note(st, "drop", about=(got, *beside), said=drop)
        for kind, said in about:
            h.note(st, kind, about=(got,), said=said)
        if stair:
            h.open_up.append((st, got, None))
        else:                                                 # a stair, a lift or a void that ran into this space when a wall was taken out
            for p in (p for p in x.get("parts", {}).values() if p["ceiling"] == "none"):
                h.note(st, *(("stair_in",) if p["is"] == "stair" else ("reader",)), about=(got,), said=None if p["is"] == "stair" else NO_FLOOR)
                h.open_up.append((st, got, None))
        for n, sets in rooms_of.items():
            for k in (0, 1):
                if i in sets[k] or (k == 0 and by is asks[n]):
                    h.asked[n][k].add(got)
    for x in h.asks:
        _asked(h, r, x)
    held = {**{i: h.ids.get((st, i)) for i in a["walls"]}, **{x["id"]: h.ids.get((st, i)) for i, x in a["walls"].items()}, }
    at_gap = {x["id"]: [i for i, w in h.model.walls.items() if w.storey == st and min(math.dist(x["start"], w.start), math.dist(x["start"], w.end)) <= w.thickness]
              for x in a["gaps"] if x.get("start")}                # by its place: the name it gives its wall is from before the last numbering
    for kind, said, on, at in mine:
        if kind == "open_end" and any(_corner(h, at_gap.get(e, ())) for e in on):
            continue                                          # the walls held meet there: nothing stands open, and nothing is asked
        if kind:
            about = [y for e in on for y in (held.get(e), *at_gap.get(e, ()), *(h.ids.get((st, i)) for i, was in region.items() if e in (i, was))) if y]
            h.note(st, kind, about=about, said=said, at=at)
            if kind == "joined" and any(i in h.model.rooms and h.model.rooms[i].ceiling == "none" for i in about):
                h.note(st, "stair_beside", about=[i for i in about if i in h.model.rooms and h.is_listed(i)])


def _corner(h: Held, walls: Sequence[str]) -> bool:
    """Do two of these walls end on one point?"""
    ends = [{tuple(round(c, 2) for c in p) for p in (h.model.walls[i].start, h.model.walls[i].end)} for i in walls]
    return any(a & b for n, a in enumerate(ends) for b in ends[:n])


def _place(cause: str) -> tuple[float, float] | None:
    """The place in metres a question of the reading names."""
    m = re.search(r" at \((-?[\d.]+), (-?[\d.]+)\)", cause)
    return (float(m[1]), float(m[2])) if m else None


def _asked(h: Held, r: Reading, x: ak.Ask) -> None:
    """A question to the estimator, on the rooms it is about: they wait for it, or it says that it changes nothing."""
    st, here = r.storey, [ref for s, ref in (*x.rooms, *x.units) if s == r.storey]
    for ref in here:
        got = [i for y in _find(r, ref) if (i := h.ids.get((st, y)))]
        if not any(map(h.is_listed, got)):
            why = "it is a stair, a void or a scrap, which is in no total" if got else "no such room was read here"
            h.note(st, "no_effect", said=f"Question {x.number} is about {ref if isinstance(ref, str) else f'the place {ref}'}, and {why}: an answer changes nothing for it.", about=got)
    rooms, units = ([i for i, z in h.model.rooms.items() if i in y and z.storey == st and h.is_listed(i)] for y in h.asked[x.number])
    if rooms or units:
        h.question(x.text, st, *rooms, *units)
    if x.waits and (rooms or units):
        h.note(st, "ask parted" if x.kind == ak.SPLIT and x.choice == "two" else f"ask {x.kind}", about=(*rooms, *units), said=x.text, waits=x.number)
    if units and x.choice == ak.CHOICES[ak.SKIRTING][2]:
        h.note(st, "units", about=units)


def _printed(h: Held, r: Reading, stacked: bool) -> None:
    """The texts with no place in a room's name, and the stair that must be somewhere. A word inside a hole held is taken off already."""
    st, m, words = r.storey, h.model, {}
    rooms = [x for x in m.rooms.values() if x.storey == st]
    for t, p in _texts(r):
        room = next((x for x in rooms if g.point_in(p, x.points)), None)
        kind = next((k for find, k in WORDS if find.search(t)), None)
        if kind is None and not (room and not room.names):
            words.setdefault(t, []).append(room.id if room else None)
        elif kind and room is None:
            h.lost(st, "hole_lost", f'"{t}"')
        elif kind and is_listed(room) and not any(x.storey == st and g.point_in(p, [list(x.outline)]) for x in m.holes.values()):
            h.note(st, kind, about=(room.id,))
        else:
            continue
        if kind:
            h.open_up.append((st, None, p))
    if words:
        h.note(st, "words", ", ".join(f'"{t}"' for t in words), about=[i for on in words.values() for i in on if i])
    is_ = {h.ids.get((st, y)): x["is"] for y, x in r.answers["rooms"].items()}
    if stacked and not any(is_.get(x.id) == "stair" and x.ceiling == "none" and x.outline_area >= SCRAP_M2 for x in rooms):
        known, listed = {i for d in h.doubts if d.kind == "stair_in" and d.storey == st for i in d.about}, [x for x in rooms if is_listed(x)]
        where = [x.id for x in listed if x.id in known or is_.get(x.id) == "stair" or any(WORDS[1][0].search(n) for n in x.names)] or [x.id for x in listed if is_.get(x.id) == "corridor" or any(HALL.search(n) for n in x.names)]
        if listed and not where:
            h.note(st, "no_stair")
            h.open_up.append((st, None, None))
        for i in (i for i in where if i not in known and not qty.holes_in_floor(m, i)):
            h.note(st, "stair_in", about=(i,))
            h.open_up.append((st, i, None))


def _hole(h: Held, x: eye.Hole, r: Reading, low: Reading | None) -> None:
    """A hole read by eye into the BIM model. What cannot be held, or not placed over the storey below, is a question on the rooms it cuts."""
    st, m = r.storey, h.model
    here = [i for i in _find(r, x.room) if (st, i) in h.ids]
    shape = eye.outline(x, _shape(r.answers["rooms"][here[0]])[0]) if here else None
    shift = pl.shift_down(m, st, low.storey) if low else None
    size = f"{x.source.drawing}, page {x.source.page}, prints an opening {x.sides[0] * 1000:.0f} x {x.sides[1] * 1000:.0f} mm ({x.sides[0] * x.sides[1]:.2f} m2) in the floor "
    hole = HoleIn(st, shape, x.source, Basis.BY_EYE, under=Under(low.storey, shift, Basis.CALCULATED) if shift else None) if shape else None
    walls = [w for w in m.walls.values() if w.storey == st]
    out = hole_in_storey(hole, [m.rooms[h.ids[st, here[0]]]], walls) if hole else None      # the validator lets it lie in any room; this one is named for one
    got = m.add_hole(hole) if hole and not out else None
    held = got is not None and h.answer(got, st, "hole")
    if not held:
        why = f"it does not lie in that room: {out.numbers['outside']:.2f} m2 of it is beyond the walls round it" if out else "we could not place it in the room" if got is None else f"it could not be held: {got.message}"
        h.note(st, "floor_hole", f"{size}here, read by eye, and {why}", about=[h.ids[st, i] for i in here])
    if low and not (held and shift):
        h.note(low.storey, "ceiling_hole", f"{size}above this space, read by eye. The part under it has no ceiling.",
               about=[h.ids[low.storey, i] for ref in x.below for i in _find(low, ref) if (low.storey, i) in h.ids])


def _open_spaces(h: Held, r: Reading, low: Reading, top: bool) -> None:
    """A space with no floor is a hole over the storey below, by its own outline: a lift, a void, or a stair on the top storey, where the sheet prints that word in it. The label
    alone will not do: it calls a dead space between two walls a void too. A stair with a storey above may only go up, and a shaft may start here: those, one with no known place
    below, and one whose outline is a guess, stay a question."""
    m, shift = h.model, pl.shift_down(h.model, r.storey, low.storey)
    for i, x in r.answers["rooms"].items():
        room = m.rooms.get(h.ids.get((r.storey, i), ""))
        if shift is None or room is None or room.ceiling != "none" or room.outline_basis is Basis.ASSUMED or (x["is"] == "stair" and not top):
            continue
        printed = [*x["names"], *(t for t, p in _texts(r) if g.point_in(p, room.points))]
        if not any(kind == f"{x['is']}_in" and find.search(t) for find, kind in WORDS for t in printed):
            continue
        if m.add_hole(HoleIn(r.storey, tuple(room.points[0]), room.source, room.outline_basis, room.outline_question, Under(low.storey, shift, Basis.CALCULATED))).accepted:
            h.open_up.remove((r.storey, room.id, None))


def tag_id(d: dict, twice: bool) -> str:
    """The id of a door the sheet names by its tag alone. `twice`: that tag stands at another place of the storey too, so its own place says which."""
    return f"tag {d['mark']}" + (" at {:.2f};{:.2f}".format(*d["at"]) if twice else "")


def _doors(h: Held, r: Reading, none: Value, status: str) -> None:
    st, m, doors = r.storey, h.model, r.doors
    parted = r.answers.get("parted", {})

    def wall_of(d: dict) -> str | None:
        return h.ids.get((st, eye.wall_at(parted, d["wall"], d["at"]))) if "wall" in d and "at" in d else None

    def lost(kind: str, said: str, d: dict, reach: float = NEAR_M) -> None:
        """A door found, or possibly there, and not held: the rooms on both sides of it may lose skirting to it."""
        wall, at = wall_of(d), d.get("at")
        along = g.dot(g.sub(tuple(at), m.walls[wall].start), g.sub(m.walls[wall].end, m.walls[wall].start)) / m.walls[wall].length if wall else 0.0
        h.lost(st, kind, *([said] if said else []), about=pl.faced(m, m.walls[wall], along - 0.1, along + 0.1) if wall else pl.rooms_near(m, st, at, reach) if at else (), at=tuple(at) if at else None)

    tags = Counter(d.get("mark") for d in (*doors["outside"], *doors.get("loose_tags", ())))

    def printed(d: dict, wall: str, **more) -> dict:
        """An outside door, in the shape of an inside one: the schedule prints its hole, and nothing says its leaf."""
        why = d.get("by_schedule", [])
        basis = "assumed" if why else "schedule"
        return {"id": tag_id(d, tags[d["mark"]] > 1), "kind": "door", "wall": wall, "at": d["at"], "hole_w": [d["hole"][0], basis], "hole_h": [d["hole"][1], basis], "leaf": "not said", "leaf_w": None,
                "mark": d["mark"], "source": "place from the plan; size of the hole from the door schedule by its tag", **more, "by_schedule": why, "doubts": [*more.get("doubts", []), *why]}
    found = [*doors["doors"], *(printed(d, d["wall"], outside=True) for d in doors["outside"] if d.get("mark"))]
    for d in doors.get("loose_tags", ()):                     # tagged, and at no one place: held by the outside wall it stands at, as a question
        near = min(((i, w) for (s, i), k in h.ids.items() if s == st and (w := m.walls.get(k))), key=lambda x: g.distance_to_segment(tuple(d["at"]), (x[1].start, x[1].end)), default=None)
        if near and near[1].external and g.distance_to_segment(tuple(d["at"]), (near[1].start, near[1].end)) <= TAG_M:
            found.append(printed(d, near[0], doubts=[LOOSE]))
        else:
            lost("door_lost", f"The plan prints a tag for door {d['mark']} and no door was found by it. Where is it?", d, TAG_M)
    times = Counter(x for d in found for x in dict.fromkeys(d.get("by_schedule", ())))
    shared: dict[str, list[str]] = {x: [] for x, n in times.items() if n > 1}          # one cause on many doors is one question, also when an answer takes a door out
    for d in found:
        if (st, d["id"]) in h.without:
            continue                                          # said by whoever took it out: `answers.work`
        wall, name = wall_of(d), f"{'Outside door' if d.get('outside') else 'Door'} {d['mark'] or 'with no tag'}"
        gone = "outside_door_lost" if d.get("outside") or (wall and m.walls[wall].external) else "inside_door_lost"
        if wall is None:
            lost(gone, f"{name} stands on the plan in {'what you said is no wall' if (st, d.get('wall')) in h.without else 'a wall that could not be held'}, so it is not counted.", d)
            continue
        sizes = [x for x in (d["hole_w"], d["leaf_w"]) if x]
        kind = "door" if d["kind"] == "door" else "way"
        cause = [x for x in d["doubts"] if x in shared and x in d.get("by_schedule", ())]
        why = [text(kind, CHECKS.get(x, x)) for x in d["doubts"] if x not in cause]
        if not d["doubts"] and any(x[0] is not None and x[1] == "assumed" for x in sizes):
            why = [text(kind, "its size is our guess")]
        asked = [h.question(x, st) for x in (*why, *(text("schedule", x) for x in cause))]

        def value(pair, q=asked[0] if asked else none.question) -> Value:
            return none if pair is None or pair[0] is None else Value(pair[0], Basis(pair[1]), q if pair[1] == "assumed" else None)
        width, w = value(d["hole_w"]), m.walls[wall]
        start = g.dot(g.sub(tuple(d["at"]), w.start), g.sub(w.end, w.start)) / w.length - (width.number or 0) / 2
        fits = max(0.0, min(w.length - (width.number or 0), start))                  # moved up to 150 mm to stay in its wall
        door = OpeningIn(
            wall, d["kind"], Value(fits if abs(fits - start) <= 0.15 else start, *((Basis.ASSUMED, asked[0]) if LOOSE in d["doubts"] else (Basis.SCALED,))),
            Value(0.0, Basis.ASSUMED, none.question), width, value(d["hole_h"]), Source(r.sheet, r.page, d.get("source") or "place from the plan; size from the door schedule by its tag"),
            mark=d["mark"], leaf=d["leaf"], leaf_size=LeafSize(value(d["leaf_w"]), value(d.get("leaf_h"))) if d["leaf_w"] else None, fire=d.get("fire") or "not said", status_question=status)
        got = m.add_opening(door)
        if not got.accepted and got.rule == "opening-in-height":                     # the heights given and the door do not fit: neither is dropped
            got, why = m.add_opening(replace(door, height=none)), [*why, text(kind, "it is taller than the height given for its wall, so its size comes off no wall")]
        held = h.answer(got, st, d["id"])
        if held is None:
            lost(gone, f"{name} was found and could not be held, so it is not counted: {got.message}", d)
            continue
        for x in why:
            h.note(st, kind, about=(held, *pl.doorway(m, m.openings[held])), said=x)
        for x in cause:
            shared[x] += held, *pl.doorway(m, m.openings[held])
        if d["hole_w"] is None or any(x[0] is None for x in sizes):
            h.note(st, "no_width", about=(held, *pl.doorway(m, m.openings[held])))
    for x, about in shared.items():
        if about:
            h.note(st, "schedule", x, about=about)
    for d in doors.get("not_held", ()):
        lost("inside_door_lost", f"Door {d['mark'] or 'with no tag'} was found and could not be held, so it is not counted: {d.get('message') or d.get('rule')}", d)
    for d in doors["outside"]:                                # a break with no tag and no swing is a window: "not measured" says windows are not read
        if not d.get("mark") and doors.get("places", {}).get(d["id"], {}).get("leaves"):
            lost("outside_door_lost", "What may be a door's swing is drawn at an outside wall, with no door tag by it. Is there an outside door? It is not counted.", d)
    for i, what in doors.get("said", {}).items():             # what the AI saw in an inside wall that is no inside door
        if what == "lift door":
            lost("lift_door", "", doors.get("places", {}).get(i, {}))
        elif what == "outside door or window":
            lost("door_lost", "What may be an outside door or a window stands in a wall with rooms on both sides. It is not counted. What is it?", doors.get("places", {}).get(i, {}))
    for d in doors.get("loose_swings", ()):                   # the AI says its door is not in the wall code gave it, and no other place has it
        asked = [*(x.at for x in h.doubts if x.storey == st and x.kind.endswith("door_lost") and x.at), *(t["at"] for t in doors.get("loose_tags", ()))]
        if all(math.dist(p, d["at"]) > ASKED_M for p in asked):
            lost("inside_door_lost", "A door's swing is drawn here, and it does not shut in the wall we tried. Is there a door here? It is not counted.", d)
    for mark in (x for x in doors.get("tags_with_no_door", ()) if x not in {d["mark"] for d in doors.get("loose_tags", ())}):       # it has no place on this sheet
        lost("door_lost", f"Another sheet prints a tag for door {mark} and no door was found by it. Where is it?", {})


def _named(cause: str, r: Reading) -> str:
    """The reading's question with its own ids said in words: they mean nothing beside ours."""
    rooms = {k: x["names"][0] if x["names"] else "a space with no name" for i, x in r.answers["rooms"].items() for k in (i, x["region"], x.get("was"))}
    walls = {k for i, x in r.answers["walls"].items() for k in (i, x["id"])}
    return re.sub(r"\b[A-Z]{1,2}\d+(?:/\d+)?\b", lambda x: rooms.get(x[0]) or ("a wall" if x[0] in walls else "a place on the plan"), cause)


def _edge(e: dict, st: str, ids: dict) -> Edge:
    held = e["kind"] in ("wall", "end")
    return Edge(tuple(e["from"]), tuple(e["to"]), e["kind"], ids.get((st, e["id"]), e["id"]) if held else e["id"], e["face"])


__all__ = ["FILL", "SCRAP_M2", "Held", "Reading", "hold", "is_listed", "walls_by"]
