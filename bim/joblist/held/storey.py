"""Saved readings of a house's storeys to one BIM model, storey by storey, each in the order of its parts
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace

from bim.bimmodel import Basis, Source, StoreyIn, Value, rules
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.regions import Pier
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import floor_said as fs
from bim.joblist import height_said as hs
from bim.joblist import no_floor as nf
from bim.joblist import old_walls as ow
from bim.joblist import openings as op
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.joblist.held.doors import hold_doors, hold_lone_doors
from bim.joblist.held.heights import heights_again, heights_given, with_drops
from bim.joblist.held.holes import (
    ask_open_above,
    ask_open_spaces,
    hold_hole,
    hold_stairs,
)
from bim.joblist.held.outside import ask_roof_behind, is_closed
from bim.joblist.held.reading import (
    SAID_SLOPES,
    Reading,
    RoomSaid,
    Taken,
    texts_printed,
)
from bim.joblist.held.rooms import (
    as_changed,
    ask_of_held_room,
    check_names,
    hold_printed,
    hold_rooms,
)
from bim.joblist.held.state import NEAR_M, SCRAP_M2, Held, NotFinished, is_listed
from bim.joblist.held.walls import ask_of_uneven, hold_walls, tell_walls_lost
from bim.joblist.walked_into import with_rooms
from bim.reader.job.second_space import CROSS

FILL = 0.02                               # of the space inside the outside walls: how far off it the rooms and walls held may be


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
        h.old[r.storey] = r.old                               # the floor is closed: no wall moves any more
        ow.hold(h.model, r.storey, r.old)
    ask_open_above(h, done)
    nf.under(h, done)
    fs.under_open_floor(h)
    for r in list(h.model.rooms.values()):                    # last: a hole in the floor above may leave a room no ceiling
        if is_listed(r):
            ask_of_held_room(h, r)
    return h


def _storey_high(readings: Sequence[Reading], r: Reading) -> float:
    """From this floor to the next, where a sheet prints both levels; else the most that any storey is (`rules.STOREY_H_M`)."""
    levels = [next((x.number for x in y.seen if isinstance(x, eye.Level)), None) for y in readings]
    here, up = next(((a, b) for y, a, b in zip(readings, levels, levels[1:], strict=False) if y is r), (None, None))
    lo, hi = rules.STOREY_H_M
    return up - here if here is not None and up is not None and lo <= up - here <= hi else hi


def _said_to_slope(h: Held, st: str) -> dict[str, str]:
    return {i: SAID_SLOPES[x.does] for x in h.rooms_said if x.storey == st and x.does in SAID_SLOPES for i in x.rooms}


def _storey(h: Held, r: Reading, low: Reading | None, stacked: bool, top: bool, tallest: float) -> Reading:
    """One storey: the reading as the answers leave it, then each kind of thing in this order, as one stands on another, and last whether it is whole."""
    st = r.storey
    r, highs, own, lost, into = as_answered(h, r)
    none = add_storey(h, r)
    status = h.note(st, "status")
    if r.nearly:
        h.note(st, "nearly", r.nearly.rstrip("."), about=(st,))
    gone = hold_walls(h, r, hs.for_walls(h, st, highs), own, none, status, tallest)
    hold_rooms(h, r, highs, none)
    ask_of_uneven(h, st)
    h.into |= {(st, w): tuple(got for (s, k), got in h.ids.items() if s == st and any(k == i or k.startswith(f"{i}/") for i in on)) for w, on in into.items()}       # parted since or not
    ask_of_levels(h, st)
    tell_walls_lost(h, r, gone)
    tell_not_held(h, r, lost)
    hold_doors(h, r, none, status)
    hold_lone_doors(h, r)
    if r.openings is not None:
        op.hold(h, r, none, status)
    hold_openings_in_floors(h, r, low, stacked, top)
    check_whole(h, r)
    return r


def as_answered(h: Held, r: Reading) -> tuple[Reading, dict[str, eye.Height], eye.Height | None, list[tuple[str, str]], dict[str, list[str]]]:
    """The reading with what the answers took out or put in; the heights given for its rooms and for its inside walls; what it lost by that, in words;
    and by a wall taken out, the spaces it went into."""
    crosses = [tuple(v["at"]) for v in r.answers.get("voids", ()) if v["what"] == CROSS]
    left = [d for d in r.doors["doors"] if (r.storey, d["id"]) not in h.without]
    r = replace(r, answers={**r.answers, "rooms": with_rooms(r.answers["rooms"], left, r.stairs, texts_printed(r), crosses, SCRAP_M2)},
                slopes=_said_to_slope(h, r.storey))
    check_names(r, h.asks)
    highs, own = heights_given(h, r)
    r = with_drops(r, h.asks, highs)
    a, lost, into = as_changed(r, h)
    return replace(r, answers=a), highs | heights_again(a, highs), own, lost, into


def add_storey(h: Held, r: Reading) -> Value:
    """The storey with the level a sheet prints, and the answers that are to stand on it. Returns what a height is that nobody read."""
    st, m = r.storey, h.model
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
    return none


def ask_of_levels(h: Held, st: str) -> None:
    """The storey's heights, where a listed room has none, or there is no such room."""
    rooms = [x for x in h.model.rooms.values() if x.storey == st and is_listed(x)]
    if (unknown := [x.id for x in rooms if x.height.number is None]) or not rooms:
        h.note(st, "level", about=unknown)


def tell_not_held(h: Held, r: Reading, lost: Iterable[tuple[str, str]]) -> None:
    """What the reading itself could not hold, what went with an answer (`lost`), and each glass screen."""
    st, a = r.storey, r.answers
    regions = {x["region"] for i, x in a["rooms"].items() if (st, i) in h.ids}
    for d in (d for d in a["not_held"] if d["id"] not in regions):       # one that is: held after all, with the reading's own question on it
        if d["what"] == "room":
            stand = [r.up(n["at"]) for n in a["names_read"] if n["name"] in d.get("names", ())]          # a reading saves no place for it: where its name is printed, if it is once
            at = tuple(d["at"]) if d.get("at") else stand[0] if len(stand) == 1 else None
            h.lost_room(st, d.get("names") or (), d.get("outline_m2"), d.get("rule"), d.get("message") or d["rule"], at)
        else:
            near, at = (), tuple(d["at"]) if d.get("at") else None
            if "length_m" in d:                               # one our code could not finish: only that says where it stands, and whether it is outside
                near = pl.rooms_along(h.model, st, *d["line"], NEAR_M)
                h.not_finished.append(NotFinished(st, d["external"], d["length_m"], at, d["line"], near))
            h.lost(st, "outside_wall_lost" if d.get("external") else "inside_wall_lost", d.get("message") or d.get("rule"), about=near, at=at)
    for what, said in lost:
        h.lost(st, what, said)
    for x in (x for x in a.get("glass", ()) if x["what"] == "glass screen"):
        h.screens.add((st, x["id"]))
        if x.get("start") and x.get("end"):
            h.screen_at[st, x["id"]] = tuple(x["start"]), tuple(x["end"])
        h.lost(st, "screen")


def hold_openings_in_floors(h: Held, r: Reading, low: Reading | None, stacked: bool, top: bool) -> None:
    """Holes read by eye, spaces open to above, stairs, and floor that a person gave; then what the sheet prints and nothing of that took."""
    for x in (x for x in r.seen if isinstance(x, eye.Hole)):
        hold_hole(h, x, r, low)
    whole = fs.whole(h, r)
    if low:
        ask_open_spaces(h, r, low, top, whole)
        ask_roof_behind(h, r, low)
    hold_stairs(h, r, low, top)
    fs.hold(h, r)
    hold_printed(h, r, stacked, whole)


def check_whole(h: Held, r: Reading) -> None:
    """Whether the outside walls close, and then whether the rooms and walls held fill what lies inside them; and whether there is a room at all."""
    st, m = r.storey, h.model
    if is_closed(h, st):
        c = floor_check(m, st, piers=[Pier(x["id"], tuple(map(tuple, x["corners"]))) for x in r.answers["piers"]])
        if abs(c.space - c.rooms - c.bodies) > FILL * c.space:
            h.note(st, "unfilled", st, f"{c.space:.1f}", f"{c.rooms + c.bodies:.1f}", m2=max(c.space - c.rooms - c.bodies, 0.0))
    if not any(is_listed(x) for x in m.rooms.values() if x.storey == st):
        h.note(st, "no_rooms")
