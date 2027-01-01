"""Saved readings of a house's storeys to one BIM model, through the validator, and the table of what is in doubt (design:
architecture/design/quantities.md, "The picture" and "Doubts"). Each doubt is a question in the BIM model too. Nothing found is dropped."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    HoleIn,
    LeafSize,
    LoneDoorIn,
    OpeningIn,
    Room,
    RoomIn,
    Source,
    StoreyIn,
    Told,
    Under,
    Value,
    WallIn,
    rules,
)
from bim.bimmodel import geometry as g
from bim.bimmodel.leaf import FRAME_M
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.hole_rules import bad_hole_geometry, hole_in_storey
from bim.bimmodel.regions import Pier
from bim.bimmodel.room_rules import AREA_PCT, FIT_M, OVERLAP_M2, ROOM_H_M
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import door_said as ds
from bim.joblist import floor_said as fs
from bim.joblist import height_said as hs
from bim.joblist import wall_types as wt
from bim.joblist import no_floor as nf
from bim.joblist import openings as op
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist import scope
from bim.joblist import stairs as sr
from bim.joblist.doubts import FLOOR, Doubt, of_reader, text
from bim.joblist.looks_out import named
from bim.joblist.no_wall import without as without_walls
from bim.joblist.scope import PartSaid
from bim.joblist.walked_into import with_rooms
from bim.reader.job.open_lines import along_walls
from bim.reader.job.second_space import CROSS

SCRAP_M2 = 0.25
FILL = 0.02                               # of the space inside the outside walls: how far off it the rooms and walls held may be
TAG_M, NEAR_M = 1.2, 0.4                  # a door's tag stands this near its wall, as `door_tags.REACH_M`; a room this near a place found is beside it
ASKED_M = 0.75                            # a lost door asked about this near a swing is asked about there
WORDS = ((re.compile(r"\blift\b", re.IGNORECASE), "lift_in"), (re.compile(r"\bstair(s|case|well)?\b", re.IGNORECASE), "stair_in"), (re.compile(r"\bvoid\b", re.IGNORECASE), "void_in"))
HALL = re.compile(r"\b(hall(way)?|landing|corridor)\b", re.IGNORECASE)
FLAT = ("flat", "not said")               # not said: taken as flat, with a question
CHECKS = {"the wall is drawn right through": "the plan draws the wall running on where the door stands",
          "no size is printed for it": "we read no printed size for it"}
NOT_PRINTED = ["no size is printed for it"]                # of an inside door with its width scaled off the plan: no doubt, if nothing else is said (W1.532)
TOO_TALL = "it is taller than the height given for its wall, so its size comes off no wall"
SLOPES, BY_ANSWER, IN_PART = "sloping or stepped", "you said that it slopes or steps", "you said that a part of it slopes or steps"
SAID_SLOPES = {qs.SLOPES: BY_ANSWER, qs.SLOPES_IN_PART: IN_PART}
WHY = {                                   # why a room is not held, in plain words, by the BIM model's rule; the others say it in their own
    "room-edge": "A side of it does not stand on the wall we hold there.", "room-closed": "The line round it is broken, or crosses itself.", "room-hides-wall": "A wall we hold stands inside it.",
    "rooms-overlap": "It lies over another room we hold."}
MAY_BE_OUTSIDE = "One side of it is an outside wall that we could not hold, and no name is printed in it, so it may be outside the house."
LEFT_OUT = " Not in that length, as no part of the way round: outside walls of {}."
COUNTED = ("A shut space of {:.1f} m2 stands beside the house. The walls round it alone are in no outside length, but we hold it as a room "
           "and count it: {}. Is it outside, such as an open porch, and not a space under the roof that is part of the house?")
FACES_OUT = "a part of these walls may be outside wall: the question on the outside walls says where"
NO_FLOOR = "A space with no floor stood beside this one, and with the wall between them out they are one. Is there floor and ceiling all over it?"
NOT_SURE = "Our reading was not sure of the size of this room. Does it look right?"
LOOSE = "its tag stands by the outside wall, but we could not tell its exact place. Its size is as the schedule prints"


@dataclass(frozen=True)
class Taken:
    """A door an answer took out of a reading, by itself or with its wall, as it was held (architecture/design/questions.md#does-not-come-back)."""
    storey: str
    tag: str | None
    at: tuple[float, float]
    wall_m: float = 0.0                   # it went with its wall, this thick; 0: by itself


@dataclass(frozen=True)
class RoomSaid:
    """What an answer says of rooms of a reading, by the reading's own ids: that they are one space, or that their ceiling slopes (W1.478)."""
    storey: str
    does: str                             # `questions.ONE_SPACE`, one of `SLOPING`, `NO_FLOOR` or `ADDS`
    rooms: tuple[str, ...]
    m2: tuple[nf.Part, ...] = ()          # NO_FLOOR: how many m2 have none, by room (`no_floor.by_room`)
    asks: str = ""                        # and the kind of question it answers, with its words, the answer's and its place
    text: str = ""
    words: str = ""
    place: str = ""
    door: LoneDoorIn | None = None        # ADDS: the door, as the reading that asked has it


@dataclass(frozen=True)
class Reading:
    """One storey as read: `answers` and `doors` as `proto/w1232` saves them. `scale` turns their paper mm into metres."""
    storey: str
    answers: dict
    doors: dict
    scale: float
    sheet: str
    page: int = 1
    stairs: tuple[sr.Seen, ...] | None = None                 # what the stairs step found on this plan; None: it did not run
    seen: tuple = ()                                          # what a look at other sheets adds: `by_eye.Level`, `Ceiling`, `Height`, `Hole`, `Bay`
    openings: dict | None = None                              # as `proto/w1232/openings.py` saves them; None: nobody looked for windows
    floor_said: tuple[fs.FloorAnswer, ...] = ()               # what a person said at gate 2 of its spaces on no floor line
    slopes: dict[str, str] = field(default_factory=dict)      # the rooms whose ceiling a person said slopes, and the words: `SAID_SLOPES`
    types: wt.TypesSaid | None = None                         # the types a person gave its inside walls
    part: PartSaid | None = None                              # which of its rooms are their work, and for which of the two parts the list is made

    def up(self, p: Sequence[float]) -> tuple[float, float]:
        return p[0] * self.scale / 1000, -p[1] * self.scale / 1000


@dataclass
class Held:
    model: BimModel = field(default_factory=BimModel)
    asks: tuple[ak.Ask, ...] = ()                             # by number, with their answers
    doubts: list[Doubt] = field(default_factory=list)         # the one table
    refused: list[str] = field(default_factory=list)          # one sentence each
    ids: dict[tuple[str, str], str] = field(default_factory=dict)                    # (storey, the reading's id): the id held
    asked: dict[int, tuple[set[str], set[str]]] = field(default_factory=dict)        # a question's number: its rooms held, and those with units
    screens: set[tuple[str, str]] = field(default_factory=set)                       # (storey, id) of each glass screen read
    high: dict[str, tuple[Source, ...]] = field(default_factory=dict)                # a room or an inside wall held: the sheets its height was read on
    given: set[Source] = field(default_factory=set)           # of those, the ones a person gave
    door_by: dict[str, str] = field(default_factory=dict)     # an inside door held with a height that a person gave: how a line says it
    names: dict[str, str] = field(default_factory=dict)       # a room held: the name an answer gave it
    as_drawn: set[str] = field(default_factory=set)           # the inside doors held in no doubt whose width is the drawing's, as no size is printed (W1.532)
    two: set[str] = field(default_factory=set)                # the openings held that are two doors side by side, by an answer (W1.495)
    bare: set[str] = field(default_factory=set)               # the rooms with no skirting beside the hole in their floor, by an answer
    without: frozenset[tuple[str, str]] = frozenset()         # (storey, the reading's id) of each door and wall an answer took out
    taken: tuple[Taken, ...] = ()                             # the doors that went with them: no step that compares the readings asks about one again
    rooms_said: tuple[RoomSaid, ...] = ()                     # what answers say of rooms
    into: dict[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)       # such a wall, or rooms said to be one ("R1+R2"): the rooms held that stand there now
    less: dict[str, tuple[str, float]] = field(default_factory=dict)                 # a room held: the question answered with m2, and how many
    in_front: dict[tuple[str, str], LoneDoorIn] = field(default_factory=dict)        # a door drawn in front of an opening held, not counted: by that and `Doubt.who`
    windows: dict[str, tuple[float, float]] = field(default_factory=dict)            # each window held: its place, as the one look has it
    printed: dict[str, Value] = field(default_factory=dict)   # a window taller than its wall, held without a height: the height it has
    open_rings: frozenset[str] = frozenset()                  # the places of `ring_bodies` where a person said that the outside walls do not meet
    looked: set[str] = field(default_factory=set)             # the storeys whose windows were looked for
    roof_lights: dict[str, tuple[str, ...]] = field(default_factory=dict)            # by storey, their tags
    other_openings: dict[str, int] = field(default_factory=dict)                     # by storey: the outside doors and open ways that look found
    lost_rooms: dict[tuple[str, str], tuple[str, float | None]] = field(default_factory=dict)             # (storey, the doubt's words) of each room found and not held: what it is called, with its m2, and that m2
    no_floor: dict[str, str] = field(default_factory=dict)    # a space held with no floor: why we took it for that
    walked: dict[str, set[str]] = field(default_factory=dict)                        # a room held that the AI labelled a stair, a void or a lift: the word kinds its one question stands for (W1.462)
    open_up: list[tuple] = field(default_factory=list)        # where a storey's floor may be open: (storey, room held or None, place or None)
    stair_parts: list[tuple[str, str]] = field(default_factory=list)                 # (storey, room held) a stair ran into when a wall was taken out, not asked about yet
    stair_told: set[str] = field(default_factory=set)         # the rooms held whose stair `_stairs` took off or asked about
    others: set[str] = field(default_factory=set)             # the rooms held that a person said are not their work
    rest: bool = False                                        # the list is made for those, and not for their own
    stair_not: set[str] = field(default_factory=set)          # those where all it found is, the AI says, no stair: asked about, and no sign of where the storey's stair is (W1.452)

    def note(self, st: str, kind: str, *words: object, about: Iterable[str] = (), said: str | None = None, waits: int | None = None, at: tuple[float, float] | None = None, who: str = "", m2: float | None = None) -> str:
        """A doubt into the table and the BIM model: its question's id. `said`: its words, when they are not the table's. `m2`: how much may be missing.
        Over several things that an answer to it may take off or change, it is one doubt a thing: such an answer is for one (W1.388)."""
        about = tuple(dict.fromkeys(about))
        held = getattr(self.model, t) if (t := qs.touches(kind)) and waits is None else {}
        if len(things := [i for i in about if i in held]) > 1:
            others = [i for i in about if i not in held]
            return [self.note(st, kind, about=(i, *(x for x in others if t != "openings" or x in pl.doorway(self.model, held[i]))), said=said or text(kind, *words), at=at, who=who) for i in things][0]
        lost = kind == "open_end" and not set(about) & set(self.model.walls)          # its wall was not found again: any may be the one (W1.540)
        d = Doubt("end_lost" if lost else kind, st, said or text(kind, *words), about, waits, of=kind if lost else "", at=at, who=who, m2=m2)
        self.doubts.append(d)
        return self.question(d.text, st, *d.about)

    def note_below(self, low: str, kind: str, below: Sequence[str], known: bool) -> None:
        """What a floor above may take off the ceilings of these rooms and spaces: of a room of the list, or of a space whose ceiling a person gave.
        The one place that chooses. Not `known` where it lies, as where the two floors do not line up: off any ceiling there."""
        have = [i for i in below if self.is_listed(i) or fs.has_ceiling(self, i)]
        if have or not known:
            self.note(low, kind, about=have)

    def lost(self, st: str, kind: str, *words: object, about: Iterable[str] = (), at: tuple[float, float] | None = None, who: str = "",
             m2: float | None = None) -> str:
        """Something found and not held: the doubt's words. Two lost in the same words, but for a room's size, are two."""
        first = said = text(kind, *words)
        n = 1
        while any((d.storey, re.sub(qs.SIZE, "", d.text)) == (st, re.sub(qs.SIZE, "", said)) for d in self.doubts):
            n += 1
            said = f"{first} (Number {n} like this.)"
        self.note(st, kind, about=about, said=said, at=at, who=who, m2=m2)
        return said

    def lost_room(self, st: str, names: Sequence[str], m2: float | None, rule: str | None, why: str, at: tuple[float, float] | None = None) -> None:
        """A room found and not held, whoever refused it: asked about by its name, its size as read and why (W1.417)."""
        called = f"{' + '.join(names) or 'a space with no name read'}{f', {m2:.2f} m2 as read' if m2 else ''}"
        self.lost_rooms[st, self.lost(st, "room_lost", f"{called}. {WHY.get(rule or '', why)}", at=at, m2=m2)] = called, m2

    def question(self, words: str, st: str, *on: str) -> str:
        return self.model.ask(words, st, on or (st,)).id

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


def _why_no_floor(is_: str, printed: Sequence[str]) -> str:
    """Why a space is held with no floor: by a word in it, or by the AI's label alone."""
    what = is_ if is_ in ("stair", "lift", "void", "shaft") else "space"
    said = [t for t in printed if _hole_word(t) or what != "space" and what in t.casefold()]
    took = f"We took it for a {what}{' with no floor' if what == 'space' else ''}, and count no floor and no ceiling in it"
    if said:
        return f'{took}: the sheet prints "{", ".join(said)}" there.'
    return f"{took}, though {'only ' + chr(34) + ', '.join(printed) + chr(34) + ' is printed there' if printed else 'no word is printed there'}. It may be a hall, a landing or a room with floor."


def hold(readings: Sequence[Reading], asks: Sequence[ak.Ask] = (), without: Iterable[tuple[str, str]] = (), taken: Sequence[Taken] = (),
         rooms_said: Sequence[RoomSaid] = (), open_rings: Iterable[str] = ()) -> Held:
    """One BIM model of all the storeys, lowest first. `without`: the doors and walls an answer took out; `taken`: the doors that went, as they were held; `rooms_said`: what answers say of rooms.
    `open_rings`: the places where an answer says that the outside walls do not meet, so that only their touching closes no floor there."""
    h = Held(open_rings=frozenset(open_rings),
             asks=tuple(sorted(asks, key=lambda x: x.number)), without=frozenset(without), taken=tuple(taken), rooms_said=tuple(rooms_said))
    for x in h.asks:
        if lost := sorted({st for st, _ in (*x.rooms, *x.units)} - {r.storey for r in readings}):
            raise ValueError(f"question {x.number}: no storey {', '.join(lost)}")
        h.asked[x.number] = set(), set()
    done: list[Reading] = []                                  # as held, bays and splits put in
    for r in readings:
        done.append(_storey(h, r, done[-1] if done else None, len(readings) > 1, r is readings[-1], _storey_high(readings, r)))
    _open_above(h, done)
    nf.under(h, done)
    fs.under_open_floor(h)
    h.rest = any(r.part.rest for r in readings if r.part)
    for r in (r for r in readings if r.part):
        h.others |= scope.others([x for x in h.model.rooms.values() if x.storey == r.storey and is_listed(x)], r.part)
    for r in list(h.model.rooms.values()):                    # last: a hole in the floor above may leave a room no ceiling
        if is_listed(r):
            _room_as_held(h, r)
    return h


def _storey_high(readings: Sequence[Reading], r: Reading) -> float:
    """From this floor to the next, where a sheet prints both levels; else the most that any storey is (`rules.STOREY_H_M`)."""
    levels = [next((x.number for x in y.seen if isinstance(x, eye.Level)), None) for y in readings]
    here, up = next(((a, b) for y, a, b in zip(readings, levels, levels[1:], strict=False) if y is r), (None, None))
    lo, hi = rules.STOREY_H_M
    return up - here if here is not None and up is not None and lo <= up - here <= hi else hi


def _room_as_held(h: Held, r: Room) -> None:
    m, on = h.model, {"about": (r.id,)}
    if qty.floor_area(m, r.id).number < SCRAP_M2 and not nf.is_told(h, r.id):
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
        for _, room, at in dict.fromkeys(x for x in h.open_up if x[0] == r.storey):
            below = pl.under(h.model, shift, low.storey, h.model.rooms.get(room), at)
            h.note_below(low.storey, "open_above", below, shift is not None and (room, at) != (None, None))


def _said_to_slope(h: Held, st: str) -> dict[str, str]:
    return {i: SAID_SLOPES[x.does] for x in h.rooms_said if x.storey == st and x.does in SAID_SLOPES for i in x.rooms}


def _storey(h: Held, r: Reading, low: Reading | None, stacked: bool, top: bool, tallest: float) -> Reading:
    st, m = r.storey, h.model
    crosses = [tuple(v["at"]) for v in r.answers.get("voids", ()) if v["what"] == CROSS]
    left = [d for d in r.doors["doors"] if (st, d["id"]) not in h.without]
    r = replace(r, answers={**r.answers, "rooms": with_rooms(r.answers["rooms"], left, r.stairs, _texts(r), crosses, SCRAP_M2)},
                slopes=_said_to_slope(h, st))
    _one_room_a_name(r, h.asks)
    highs, own = _heights(h, r)
    r = _drops(r, h.asks, highs)
    a, lost, into = _changed(r, h)
    highs |= _heights_again(a, highs)
    r = replace(r, answers=a)
    none = Value(None, Basis.MISSING, h.question(text("level"), st))
    for x in h.asks:                                          # held on the storey first, so that an answer can stand on it
        if any(s == st for s, _ in (*x.rooms, *x.units)):
            q = h.question(x.text, st)
            if x.said:
                m.answer(q, x.said)
    level = next((x for x in r.seen if isinstance(x, eye.Level)), None)
    at = (Value(level.number, Basis.BY_EYE), level.source) if level else (none, Source(r.sheet, r.page, "the plan's title"))
    held = m.add_storey(StoreyIn(st, at[0], none, at[1]))
    if not held.accepted:
        raise ValueError(held.message)
    status, gone, (high, head, sides) = h.note(st, "status"), [], _wall_heights(h, r, hs.for_walls(h, st, highs), own, none, tallest)
    causes = {x["id"]: x["cause"] for x in a["questions"] if x["cause"] != rules.UNEVEN}       # an uneven wall the BIM model marks itself
    for i, w in a["walls"].items():
        taken = None if w.get("by_eye") else causes.get(w.get("question"))                       # W1.356: a wall taken to run on through an opening
        got = m.add_wall(WallIn(st, *(tuple(map(tuple, w[f])) for f in ("face_a", "face_b")), w["external"], w.get("by_eye") or Source(r.sheet, r.page, w["source"]),
                                Basis.BY_EYE if w.get("by_eye") else Basis.ASSUMED if taken else Basis.SCALED, question=h.question(of_reader(_named(taken, r))[1], st) if taken else None, height=none if w["external"] else high[i][0], status_question=status,
                                type_question=None if w["external"] else h.question(text("type"), st), own_wall=True,
                                grid_step=w.get("grid_step_m")))
        if (now := h.answer(got, st, i)) is None:
            gone.append((i, w, got.message))
            continue
        if not w["external"]:
            h.high[now] = high[i][1]
        if (thick := m.walls[now].thickness) > rules.new_range(w["external"])[1] + rules.EPS:
            h.note(st, "not_new", f"{thick:.3f}", about=(now,))
    if inside := [w.id for w in m.walls.values() if w.storey == st and not w.external]:
        wt.hold(h, r, inside)
        if head:
            h.note(st, head, about=inside)
        for (kind, words), walls in sides.items():
            if on := [h.ids[st, i] for i in walls if (st, i) in h.ids]:
                h.note(st, kind, words, about=on)
    _rooms(h, r, highs, none)
    if uneven := [w.id for w in m.walls.values() if w.storey == st and w.question in m.questions and m.questions[w.question].cause == rules.UNEVEN]:       # W1.346, W1.354: assumed, and so is each room beside one
        beside = [x.id for x in m.rooms.values() if x.storey == st and any(e.id in uneven for loop in x.loops for e in loop)]
        h.note(st, "reader", about=(*uneven, *beside), said=rules.UNEVEN)
    h.into |= {(st, w): tuple(got for (s, k), got in h.ids.items() if s == st and any(k == i or k.startswith(f"{i}/") for i in on)) for w, on in into.items()}       # parted since or not
    rooms = [x for x in m.rooms.values() if x.storey == st and is_listed(x)]
    if (unknown := [x.id for x in rooms if x.height.number is None]) or not rooms:
        h.note(st, "level", about=unknown)
    for i, w, why in gone:
        middle = g.midpoint(g.midpoint(*map(tuple, w["face_a"])), g.midpoint(*map(tuple, w["face_b"])))
        h.lost(st, "outside_wall_lost" if w["external"] else "inside_wall_lost", why, about=(*pl.rooms_near(m, st, middle, NEAR_M), *(h.ids[st, k] for k, x in a["rooms"].items() if (st, k) in h.ids and i in _sides(x))), at=middle)
    regions = {x["region"] for i, x in a["rooms"].items() if (st, i) in h.ids}
    for d in (d for d in a["not_held"] if d["id"] not in regions):       # one that is: held after all, with the reading's own question on it
        if d["what"] == "room":
            stand = [r.up(n["at"]) for n in a["names_read"] if n["name"] in d.get("names", ())]          # a reading saves no place for it: where its name is printed, if it is once
            h.lost_room(st, d.get("names") or (), d.get("outline_m2"), d.get("rule"), d.get("message") or d["rule"], tuple(d["at"]) if d.get("at") else stand[0] if len(stand) == 1 else None)
        else:
            h.lost(st, "inside_wall_lost", d.get("message") or d.get("rule"), at=d.get("at"))
    for what, said in lost:
        h.lost(st, what, said)
    for x in (x for x in a.get("glass", ()) if x["what"] == "glass screen"):
        h.screens.add((st, x["id"]))
        h.lost(st, "screen")
    _doors(h, r, none, status)
    _lone_doors(h, r)
    if r.openings is not None:
        op.hold(h, r, none, status)
    for x in (x for x in r.seen if isinstance(x, eye.Hole)):
        _hole(h, x, r, low)
    whole = fs.whole(h, r)
    if low:
        _open_spaces(h, r, low, top, whole)
        _roof_behind(h, r, low)
    _stairs(h, r, low, top)
    fs.hold(h, r)
    _printed(h, r, stacked, whole)
    if _closed(h, st):
        c = floor_check(m, st, piers=[Pier(x["id"], tuple(map(tuple, x["corners"]))) for x in a["piers"]])
        if abs(c.space - c.rooms - c.bodies) > FILL * c.space:
            h.note(st, "unfilled", st, f"{c.space:.1f}", f"{c.rooms + c.bodies:.1f}", m2=max(c.space - c.rooms - c.bodies, 0.0))
    if not any(is_listed(x) for x in m.rooms.values() if x.storey == st):
        h.note(st, "no_rooms")
    return r


def _closed(h: Held, st: str) -> bool:
    """The storey closed: by its outside walls' ends; else by their bodies, under one question that marks each place where only the bodies meet and names
    every outside wall that is no part of the way round (W1.505). A person who says that they do not meet there leaves it open."""
    m = h.model
    if m.close_storey(st).accepted:
        return True
    ring = m.ring_by_bodies(st)
    if isinstance(ring, str):
        _open_ring(h, st)
        return False
    who = " and ".join(sorted(f"{round(x, 1) + 0.0:.1f};{round(y, 1) + 0.0:.1f}" for x, y in ring.joins)) or "end to end"
    if qs.place(Doubt("ring_bodies", st, "", who=who), str) in h.open_rings:
        _open_ring(h, st, of="ring_bodies", who=who)
        return False
    out = [m.walls[i] for i in ring.left_out]
    said = text("ring_bodies") + (LEFT_OUT.format(" and ".join(f"{w.length:.2f} m" for w in out)) if out else "")
    had = len(h.doubts)
    for at in ring.joins or [g.midpoint(w.start, w.end) for w in out] or (None,):
        asked = h.note(st, "ring_bodies", about=[w.id for w in m.walls.values() if w.storey == st and w.external], at=at, said=said, who=who)
    if not m.close_storey(st, by_bodies=asked).accepted:      # a ring, and no house: its area cannot be
        del h.doubts[had:]
        _open_ring(h, st)
        return False
    far = " and ".join(f"{x:.2f} m" for _, x in ring.runs_in)     # all in each: two of one length in the same words would pass for one
    for i, _ in ring.runs_in:
        h.note(st, "runs_in", far, about=(i,), at=g.midpoint(m.walls[i].start, m.walls[i].end))
    for x in ring.beside:
        rooms = [r for r in m.rooms.values() if r.storey == st and h.is_listed(r.id) and g.area_where([r.points, x.outline], all)[0] > OVERLAP_M2]
        said = COUNTED.format(x.area, " and ".join(fs.called(r) for r in rooms)) if rooms else None
        h.note(st, "beside", f"{x.area:.1f} m2", about=(*x.walls, *(r.id for r in rooms)), at=x.at, said=said)
    return True


def _open_ring(h: Held, st: str, of: str = "", who: str = "") -> None:
    """The outside walls do not close: one question, with each end that meets no other marked on the plan (W1.516), and the inside walls that look out of
    the house named in it, whose lines are in doubt by it (W1.511); and no floor check.
    `of`: the question that a person answered so that it is open: then nothing more is asked."""
    around, out = [w.id for w in h.model.walls.values() if w.storey == st and w.external], named(h.model, st)
    said = text("no_ring") + out.words
    for at in [p for p, _ in rules.loose_ends([h.model.walls[i] for i in around])] or (None,):
        h.note(st, "no_ring", about=around, at=at, said=said, who=who)
        h.doubts[-1] = replace(h.doubts[-1], of=of)
    if out.walls:
        h.doubts.append(Doubt("faces_out", st, said, out.walls, of=of or "no_ring", found=FACES_OUT, who=who))
    h.note(st, "unfilled", said=f"The floor check did not run on the {st}: its outside walls do not close. So nothing shows that its rooms and walls fill it, "
                                "and a room may be missing.")


def _roof_behind(h: Held, r: Reading, low: Reading) -> None:
    """One question for a storey whose side walls may have the roof space behind them: a ceiling seen or said to slope, whatever it is held as, or a storey
    smaller than the one below both ways. It moves no number (W1.400, ADR 0189)."""
    m, st = h.model, r.storey
    walls = [w.id for w in m.walls.values() if w.storey == st and w.external]
    def slopes(y: Reading, i: str) -> bool:                   # a space found again without a wall: any part of it
        parts = y.answers["rooms"][i].get("parts")
        return any(slopes(replace(y, answers={**y.answers, "rooms": parts}), p) for p in parts) if parts else _as_seen(y, h.asks, i)[0] == SLOPES
    seen = any(slopes(r, i) for i in r.answers["rooms"] if (now := h.ids.get((st, i))) and h.is_listed(now))
    if walls and (seen or pl.smaller_both_ways(m, st, low.storey)):
        h.note(st, "roof_behind", about=walls)


def _texts(r: Reading) -> list[tuple[str, tuple[float, float]]]:
    return [(t["text"], r.up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2))) for t in r.answers["unsure_texts"]]


def _shape(room: dict) -> list:
    return [[tuple(e["from"]) for e in loop] for loop in room["loops"]]


def _find(r: Reading, ref: eye.Ref) -> list[str]:
    """The reading's rooms a name or a place means. A room with no name read goes by any text printed in it."""
    return [i for i, x in r.answers["rooms"].items() if eye.is_room(ref, x["names"] or [t for t, p in _texts(r) if g.point_in(p, _shape(x))], _shape(x))]


def _one_room_a_name(r: Reading, asks: Sequence[ak.Ask]) -> None:
    rooms_of = {eye.Ceiling: lambda y: y.rooms, eye.Height: lambda y: y.rooms, eye.Level: lambda _: (), eye.DoorHeight: lambda _: ()}
    for ref in (*(x for y in r.seen for x in rooms_of.get(type(y), lambda y: (y.room,))(y)),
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
    now = without_walls(a, {i for s, i in h.without if s == r.storey}, r.up, [x.rooms for x in h.rooms_said if (x.storey, x.does) == (r.storey, qs.ONE_SPACE)])
    a = now.answers
    for x in h.asks:
        if x.kind == ak.SPLIT and x.choice == "two" and x.rooms[0][0] == r.storey:
            new = ak.split(a, x, r.up)
            a = new or a
            lost += [] if new else [("no_effect", f"We could not part this space where question {x.number} says: it is still one line.")]
    return a, lost, now.into


def _heights_again(a: dict, highs: dict[str, eye.Height]) -> dict[str, eye.Height]:
    """The height of each space found again without a wall: its parts' where they all have the same, and else none; the storey's where no room stood."""
    whole, out = next((x for x in highs.values() if not x.rooms), None), {}
    for x in (x for x in a["rooms"].values() if "parts" in x):
        of = [highs.get(p["region"]) for p in x["parts"].values()] or [whole]
        if all(of) and len({y.number for y in of}) == 1:
            out[_region(x)] = of[0]
    return out


def _heights(h: Held, r: Reading) -> tuple[dict[str, eye.Height], eye.Height | None]:
    """The floor to ceiling height given for each region of the reading, its own before its storey's; and the inside walls' own. By region, which stays when
    an answer parts a room. Two for one thing stop the run."""
    given, (lo, hi) = [], ROOM_H_M
    for x in (x for x in r.seen if isinstance(x, eye.Height)):
        where = f"{x.source.drawing}, page {x.source.page}"
        if x.number is not None and not lo <= x.number <= hi:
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
        return dict.fromkeys(walls, (Value(own.number, Basis.BY_EYE), (own.source,))), "", sides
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


def _ceiling(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | str | None]:
    """What a room's ceiling goes as, and what says so. Flat where one printed height stands against the drop or slope seen (`_drops`), in each part of a space found
    again; a drop joined to a slope, or to another height, is as seen."""
    word, says = _as_seen(r, asks, i)
    drops = {p.get("drop") for p in r.answers["rooms"][i].get("parts", {}).values() or [r.answers["rooms"][i]]}
    return ("flat", None) if says is None and len(drops) == 1 and drops != {None} else (word, says)


def _as_seen(r: Reading, asks: Sequence[ak.Ask], i: str) -> tuple[str, ak.Ask | eye.Ceiling | str | None]:
    """An answer, before a section, before the look at the rooms. A slope said of one part of a space is one of the whole, in a part."""
    def about(refs) -> bool:
        return any(i in _find(r, ref) for ref in refs)
    if parts := r.answers["rooms"][i].get("parts"):           # found again without a wall: what is said of one part is not said of the whole
        got = [_as_seen(replace(r, answers={**r.answers, "rooms": parts}), asks, p) for p in parts]
        if any(by in SAID_SLOPES.values() for _, by in got):
            return SLOPES, BY_ANSWER if all(by == BY_ANSWER for _, by in got) else IN_PART
        return got[0] if all(x == got[0] for x in got) else ("not said", None)
    word = r.answers["rooms"][i]["ceiling"]
    if word == "none":
        return word, None
    if i.split("/")[0] in r.slopes:                           # said of a space, and so of the parts another answer parts it in
        return SLOPES, r.slopes[i.split("/")[0]]
    if over := next((y for y in asks if y.kind == ak.CEILING and about(ref for s, ref in y.rooms if s == r.storey)), None):
        return "flat" if over.choice == "flat" else "sloping or stepped", over
    drawn = next((x for x in r.seen if isinstance(x, eye.Ceiling) and about(x.rooms)), None)
    return (drawn.word if drawn else word), drawn


def _rooms(h: Held, r: Reading, highs: dict[str, eye.Height], none: Value) -> None:
    st, a = r.storey, r.answers
    names = [r.up(n["at"]) for n in a["names_read"]]
    asks = {x.number: x for x in h.asks}
    rooms_of = {x.number: tuple({i for s, ref in refs if s == st for i in _find(r, ref)} for refs in (x.rooms, x.units)) for x in h.asks}
    voids = {v["space"] for v in a.get("voids", ())}
    region = {i: _region(x) for i, x in a["rooms"].items()}   # as the reading's questions call it, parted since or not
    ends = {x["id"]: tuple(x["start"]) for x in a["gaps"] if x.get("start") and x.get("to") is None}       # a wall's end that stands open
    mine = [(*of_reader(_named(q["cause"], r)), q["elements"], _place(q["cause"]) or next((ends[e] for e in q["elements"] if e in ends), None)) for q in a["questions"]]
    for c in (x for x in r.seen if isinstance(x, eye.Ceiling)):
        for ref in (ref for ref in c.rooms if not _find(r, ref)):
            h.note(st, "no_effect", said=f"A ceiling was read by eye on {c.source.drawing}, page {c.source.page}, and no room for it was found: {ref}.")
    for i, x in a["rooms"].items():
        if not x["names"] and any(long > FIT_M and (st, w) not in h.ids and a["walls"].get(w, {}).get("external") for w, long in _sides(x).items()):
            h.refused.append(f"{st} {i}: outside-wall-lost: {MAY_BE_OUTSIDE}")
            h.lost_room(st, (), x["outline_m2"], None, MAY_BE_OUTSIDE, _within(x))
            continue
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
            if unsure is None:                                # the void's own question stands in for no other, and there no line of ours need stand
                void = voids & {region[i], *(p["region"] for p in x.get("parts", {}).values())}
                about.append(("reader", unsure := NOT_SURE) if void else ("side", unsure := text("side")))
        (word, says), told, high = _ceiling(r, h.asks, i), None, highs.get(region[i])
        if isinstance(says, ak.Ask):
            told = Told(Basis.ASSUMED if says.waits else Basis.SAID, Source(r.sheet, r.page, f"question {says.number}"), h.question(says.text, st))
        elif says in SAID_SLOPES.values():
            h.model.answer(q := h.question(text("slope_said"), st), BY_ANSWER)
            told = Told(Basis.SAID, Source(r.sheet, r.page, says), q)
        elif says:
            told = Told(Basis.BY_EYE, says.source)
        drop = None
        if high and high.number and says is None and word in FLAT and any(p.get("drop") for p in (x, *x.get("parts", {}).values())):
            drop = text("drop", f"{high.number:.3f}")
            word, told = "flat", Told(Basis.ASSUMED, high.source, h.question(drop, st))
        named = None if len(x["names"]) == 1 else h.question(split.text if split and not what else text(*(what[0], *what[1])), st)
        got = h.answer(h.model.add_room(RoomIn(
            st, Source(r.sheet, r.page, f"the space between the walls held, scaled at 1:{r.scale:g}" + (f"; parted where the answer to question {by.number} says" if by else "")),
            _loops(h, st, x), known, none if not high or not high.number else Value(high.number, Basis.ASSUMED, told.question) if drop else hs.value(h, st, high), names=tuple(x["names"]),
            label_at=tuple(p for p in names if g.point_in(p, _shape(x))) if x["names"] else (), names_question=named, outline_question=h.question(unsure, st) if unsure else None,
            ceiling=word, ceiling_told=told, printed_area=Value(x["printed_m2"], Basis.DIMENSIONED) if x["printed_m2"] else None)), st, i)
        if got is None:
            h.lost_room(st, x["names"], x["outline_m2"], *h.refused[-1].split(": ", 2)[1:], _within(x))
            continue
        if high and high.number:
            h.high[got] = (high.source,)
        if drop:                                              # and the walls beside it that were taken to that ceiling
            beside = [i for i in dict.fromkeys(e.id for loop in h.model.rooms[got].loops for e in loop if e.kind == "wall") if h.model.walls[i].height.basis is Basis.ASSUMED]
            h.note(st, "drop", about=(got, *beside), said=drop)
        for kind, said in about:
            h.note(st, kind, about=(got,), said=said)
        if stair:
            if not scrap:
                h.no_floor[got] = _why_no_floor(x["is"], [*x["names"], *inside])
            h.open_up.append((st, got, None))
        else:
            for label, why in dict.fromkeys(p["walked"] for p in (x.get("parts") or {"": x}).values() if "walked" in p):
                h.note(st, "walked", label, why, about=(got,))
                h.walked.setdefault(got, set()).add(f"{label}_in")
                h.open_up.append((st, got, None))
            # a stair, a lift or a void that ran into this space when a wall was taken out
            for p in (p for p in x.get("parts", {}).values() if p["ceiling"] == "none"):
                if p["is"] == "stair" and r.stairs is not None:
                    h.stair_parts.append((st, got))           # `_stairs` asks, or takes it off
                else:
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


def _printed(h: Held, r: Reading, stacked: bool, whole: Collection[str]) -> None:
    """The texts with no place in a room's name, and the stair that must be somewhere. A word inside a hole held is taken off already."""
    st, m, words = r.storey, h.model, {}
    rooms = [x for x in m.rooms.values() if x.storey == st]
    texts = _texts(r)                                         # and each void the reading asks about: its word may stand in a name, or it is a crossed box
    voids = [tuple(v["at"]) for v in r.answers.get("voids", ())]
    texts += [("void", p) for p in voids if not any(math.dist(p, q) < 0.01 and _hole_word(t) in ("void_in", "lift_in") for t, q in texts)]       # another word in its middle asks nothing of it (W1.452)
    for t, p in texts:
        room = next((x for x in rooms if g.point_in(p, x.points)), None)
        kind = _hole_word(t)
        if kind == "stair_in" and room:
            h.stair_not.discard(room.id)                      # its word says so
        if kind is None and not (room and not room.names):
            words.setdefault(t, []).append(room.id if room else None)
        elif kind and room is None:
            h.lost(st, "hole_lost", f'"{t}"')
        elif kind in h.walked.get(room.id, ()):
            continue                                          # asked about once, as a whole (W1.462)
        elif kind and is_listed(room) and not (kind == "stair_in" and room.id in h.stair_told) and not any(
                x.storey == st and g.point_in(p, [list(x.outline)]) and (kind == "stair_in" or x.source.how != sr.DRAWN) for x in m.holes.values()):       # a void may reach past the steps drawn on it (W1.452)
            h.note(st, kind, about=(room.id,))
        else:
            continue
        if kind:
            h.open_up.append((st, None, p))
    if words:
        h.note(st, "words", ", ".join(f'"{t}"' for t in words), about=[i for on in words.values() for i in on if i])
    is_ = {h.ids.get((st, y)): x["is"] for y, x in r.answers["rooms"].items()}
    if stacked and not any(is_.get(x.id) == "stair" and x.ceiling == "none" and x.outline_area >= SCRAP_M2 and x.id not in whole for x in rooms):
        known, listed = h.stair_told | {i for i, kinds in h.walked.items() if "stair_in" in kinds} | {i for d in h.doubts if d.kind == "stair_in" and d.storey == st for i in d.about}, [x for x in rooms if is_listed(x)]
        where = [x.id for x in listed if x.id in known - h.stair_not or is_.get(x.id) == "stair" or any(WORDS[1][0].search(n) for n in x.names)] or [x.id for x in listed if is_.get(x.id) == "corridor" or any(HALL.search(n) for n in x.names)]
        if listed and not where:
            h.note(st, "no_stair")
            h.open_up.append((st, None, None))
        for i in (i for i in where if i not in known and not qty.holes_in_floor(m, i)):
            h.note(st, "stair_in", about=(i,))
            h.open_up.append((st, i, None))
    nf.hold(h, st)                                            # last, when all is asked that such an answer may be about


def _hole_word(t: str) -> str | None:
    """The doubt that a printed word raises by itself: a lift, a stair or a void."""
    return next((k for find, k in WORDS if find.search(t)), None)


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


def _open_spaces(h: Held, r: Reading, low: Reading, top: bool, whole: Collection[str]) -> None:
    """A space with no floor is a hole over the storey below, by its own outline: a lift, a void, or a stair on the top storey, where the sheet prints that word in it. The label
    alone will not do: it calls a dead space between two walls a void too. A stair with a storey above may only go up, and a shaft may start here: those, one with no known place
    below, and one whose outline is a guess, stay a question. `whole`: said to be all floor, so no hole."""
    m, shift = h.model, pl.shift_down(h.model, r.storey, low.storey)
    for i, x in r.answers["rooms"].items():
        room = m.rooms.get(h.ids.get((r.storey, i), ""))
        if shift is None or room is None or room.id in whole or room.ceiling != "none" or room.outline_basis is Basis.ASSUMED or (x["is"] == "stair" and not top):
            continue
        printed = [*x["names"], *(t for t, p in _texts(r) if g.point_in(p, room.points))]
        if not any(kind == f"{x['is']}_in" and find.search(t) for find, kind in WORDS for t in printed):
            continue
        if m.add_hole(HoleIn(r.storey, tuple(room.points[0]), room.source, room.outline_basis, room.outline_question, Under(low.storey, shift, Basis.CALCULATED))).accepted:
            h.open_up.remove((r.storey, room.id, None))


def tag_id(d: dict, twice: bool) -> str:
    """The id of a door the sheet names by its tag alone. `twice`: that tag stands at another place of the storey too, so its own place says which."""
    return f"tag {d['mark']}" + (" at {:.2f};{:.2f}".format(*d["at"]) if twice else "")


def _stairs(h: Held, r: Reading, low: Reading | None, top: bool) -> None:
    """Each stair comes off the floor of the room it is drawn in, on whatever storey: a hole, assumed and asked about. One not sure takes nothing off. Rooms and stairs that touch are
    one group with one question, so no room is in two. A stair in its own walls stands in no room of the list, so nothing comes off for it."""
    st, m = r.storey, h.model
    here = [x for x in m.rooms.values() if x.storey == st]
    listed, own = {x.id: x.points for x in here if is_listed(x)}, [x.points for x in here if x.ceiling == "none"]
    taken: list[HoleIn] = [x for x in m.holes.values() if x.storey == st]
    found, stood = [], set()                                  # `stood`: the rooms a real stair stands in
    for s in sorted((sr.where_it_starts(s, low is None, top) for s in r.stairs or ()), key=lambda s: (not s.sure, -s.area)):          # the sure and large first, so that a part of one is not taken in its place
        about = sr.rooms_of(s, listed)
        if not about or sr.in_its_own(s, listed, own):
            continue
        (stood if s.is_stair else h.stair_not).update(about)
        over = [(x, n) for x in taken if (n := g.shared_area([list(s.outline)], [list(x.outline)])) >= OVERLAP_M2 - rules.EPS]
        if same := [x for x, n in over if (x.basis is Basis.BY_EYE or x.source.how == sr.DRAWN) and n >= sr.SAME * s.area]:
            off = {i for x in same for i in sr.rooms_of(sr.Seen(x.outline, True, True), listed)}
            h.stair_told.update(i for i in about if i in off)                    # read by eye with its two printed sizes, or drawn twice: off already
            if not (about := tuple(i for i in about if i not in off)):
                continue                                      # else nothing is off in the other rooms it stands in: asked there (W1.452)
        why = "a part of it is off already, with another hole" if over else sr.why_not(s, {i: listed[i] for i in about}, low is None, top)
        if not why:
            hole = _stair_hole(st, r, s)
            if no := bad_hole_geometry(hole) or hole_in_storey(hole, here, [w for w in m.walls.values() if w.storey == st]):
                why = f"its outline could not be held: {no.message}"                 # asked here first: the BIM model keeps no question about a hole it refuses
            else:
                taken.append(hole)
        found.append((s, about, why))
    for x in sr.groups(found):
        off, kept = sr.said_of(x, own)
        if off:
            asked = h.note(st, "stair_more" if kept else "stair_off", off, *([kept] if kept else []), about=x.rooms)
            for s in x.off:
                h.answer(m.add_hole(replace(_stair_hole(st, r, s), question=asked)), st, "stair")
        else:
            h.note(st, "stair_in", about=x.rooms, said=f"This area may hold a stair, and we did not take it off, so the area may be too big: {kept}.")
        h.stair_told.update(x.rooms)
        h.open_up.extend((st, i, None) for i in x.rooms)
    h.stair_not -= stood | {i for x, i in h.stair_parts if x == st}
    for i in (i for x, i in h.stair_parts if x == st and i not in h.stair_told):
        h.note(st, "stair_in", about=(i,))


def _stair_hole(st: str, r: Reading, s: sr.Seen) -> HoleIn:
    return HoleIn(st, s.outline, Source(r.sheet, r.page, sr.DRAWN), Basis.ASSUMED)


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
        kind, why = _not_sure(d, kind, cause, sizes, not m.walls[wall].external)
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
        got = _added(h, r, d, door)
        if not got.accepted and got.rule == "opening-in-height":                     # the heights given and the door do not fit: neither is dropped
            got, (kind, why) = m.add_opening(replace(door, height=none)), _not_sure(d, kind, cause, sizes, False, TOO_TALL)
        held = h.answer(got, st, d["id"])
        if held is None:
            lost(gone, f"{name} was found and could not be held, so it is not counted: {got.message}", d)
            continue
        _noted(h, st, kind, held, why, d["doubts"] and not cause)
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


def _noted(h: Held, st: str, kind: str, held: str, why: Sequence[str], more: bool) -> None:
    """Each question at a door or an open way held. None, and `more` was said of it: its width is as drawn, and no size is printed."""
    if more and not why:
        h.as_drawn.add(held)
    for x in why:
        h.note(st, kind, about=(held, *pl.doorway(h.model, h.model.openings[held])), said=x)


def _added(h: Held, r: Reading, d: dict, door: OpeningIn):
    """A door into the BIM model, with the height a person gave where none was read and it fits (`Held.door_by`)."""
    if given := hs.door_value(h, r.storey, r.seen, d, h.model.walls[door.wall]):
        if (got := h.model.add_opening(replace(door, height=given[0]))).accepted:
            h.door_by[got.id] = given[1]
            return got
    return h.model.add_opening(door)


def _not_sure(d: dict, kind: str, cause: Sequence[str], sizes: Sequence, inside: bool, *more: str) -> tuple[str, list[str]]:
    """The kind of question at a door or an open way, and the words of each: all that is in doubt there but the `cause` it shares with other doors.
    One that may be two doors side by side is one question, which says all of it (W1.495)."""
    if kind == "door" and inside and d["doubts"] == NOT_PRINTED and [x[1] for x in sizes] == ["scaled"]:
        return kind, []
    said = [CHECKS.get(x, x) for x in d["doubts"] if x not in cause and x != d.get("two_doors")]
    if two := d.get("two_doors"):
        return "two_doors", [text("two_doors", "; ".join((two[0].upper() + two[1:], *said, *more)))]
    if not d["doubts"] and any(x[0] is not None and x[1] == "assumed" for x in sizes):
        said = ["its size is our guess"]
    return kind, [text(kind, x) for x in (*said, *more)]


def _lone_doors(h: Held, r: Reading) -> None:
    """The doors drawn where no wall is held (W1.377): an inside one is held by itself and counted, always in question. No room is named by it: nothing of theirs changes."""
    st, who = r.storey, ds.names(r)
    source = Source(r.sheet, r.page, "place and width from its leaf as drawn; no wall held")
    for d in (d for d in r.doors.get("alone", ()) if (st, d["id"]) not in h.without):
        at = tuple(d["at"])
        door = LoneDoorIn(st, tuple(map(tuple, d["shut"])), Value(d["width_m"], Basis.ASSUMED), source, d["leaf"], d["mark"])
        if d["held"]:
            q = h.question(text("lone_door"), st)
            held = h.answer(h.model.add_lone_door(replace(door, width=replace(door.width, question=q))), st, d["id"])
            if held:
                h.note(st, "lone_door", about=(held,))
                continue
        if d.get("faces") and (behind := h.model.openings.get(h.ids.get((st, d["faces"]["id"]), ""))):
            h.note(st, "door_in_front" if behind.kind == "door" else "door_before_way", "A pair of doors" if d["leaf"] == "pair" else "A door", f"{d['faces']['far_m']:.2f}", about=(behind.id,), who=who[d["id"]])
            h.in_front[behind.id, who[d["id"]]] = door
            continue
        said = {"outside door": ("outside_door_lost", "What looks like an outside door is drawn here, and we hold no wall. It is not counted."),
                "screen or shower door": ("screen_door", None), "not a door": None}.get(
                    d["what"], ("inside_door_lost", "What may be a door is drawn here, and we hold no wall it can stand in. Is there a door here? It is not counted."))
        if said is None:
            continue
        kind, words = said
        if kind == "screen_door":
            h.lost(st, kind, at=at)
        elif all(math.dist(x.at, at) > ASKED_M for x in h.doubts if x.storey == st and x.kind.endswith("door_lost") and x.at):
            h.lost(st, kind, words, about=pl.rooms_near(h.model, st, at, NEAR_M), at=at)
    ds.hold(h, st)


def _named(cause: str, r: Reading) -> str:
    """The reading's question with its own ids said in words: they mean nothing beside ours."""
    rooms = {k: x["names"][0] if x["names"] else "a space with no name" for i, x in r.answers["rooms"].items() for k in (i, x["region"], x.get("was"))}
    parts = {k: x["names"][0] if x["names"] else "a space with no name" for y in r.answers["rooms"].values() for i, x in y.get("parts", {}).items() for k in (i, x["region"], x.get("was"))}
    rooms = parts | rooms                                     # a space that is one now: its parts keep their names in the words, so that the question stays the same
    walls = {k for i, x in r.answers["walls"].items() for k in (i, x["id"])}
    return re.sub(r"\b[A-Z]{1,2}\d+(?:/\d+)?\b", lambda x: rooms.get(x[0]) or ("a wall" if x[0] in walls else "a place on the plan"), cause)


def _within(room: dict) -> tuple[float, float] | None:
    """A place inside the room."""
    return g.area_where([_shape(room)], all)[1]


def _sides(room: dict) -> dict[str, float]:
    """The reading's walls a room stands on, by their ids there, and along how many metres of each."""
    out: dict[str, float] = {}
    for e in (e for loop in room["loops"] for e in loop if e["kind"] in ("wall", "end")):
        out[e["id"]] = out.get(e["id"], 0.0) + math.dist(e["from"], e["to"])
    return out


def _loops(h: Held, st: str, room: dict) -> tuple[tuple[Edge, ...], ...]:
    """A room's sides, each on the wall held for it. The reading's id of a wall that is not held may be another wall's in the BIM model, so it never names one (W1.417):
    that side is `other`, a thing drawn there, but for what of it lies along a wall held, which is named by its place."""
    def side(e: dict) -> Edge:
        at = tuple(e["from"]), tuple(e["to"])
        if e["kind"] not in ("wall", "end"):
            return Edge(*at, e["kind"], e["id"], e["face"])
        held = h.ids.get((st, e["id"]))
        return Edge(*at, e["kind"], held, e["face"]) if held else Edge(*at, "other", f"not held: {e['id']}")
    loops = tuple(tuple(map(side, loop)) for loop in room["loops"])
    if all((st, i) in h.ids for i in _sides(room)):
        return loops
    return along_walls(loops, [w for w in h.model.walls.values() if w.storey == st])


__all__ = ["FILL", "NOT_SURE", "SCRAP_M2", "Held", "Reading", "RoomSaid", "Taken", "hold", "is_listed"]
