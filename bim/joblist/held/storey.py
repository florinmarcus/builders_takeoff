"""Saved readings of a house's storeys to one BIM model, storey by storey, each in the order of its parts
(design: architecture/design/quantities.md, "The picture" and "Doubts"). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace

from bim.bimmodel import Basis, Source, StoreyIn, Value, WallIn, rules
from bim.bimmodel import geometry as g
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
from bim.joblist import wall_types as wt
from bim.joblist.doubts import of_reader, text
from bim.joblist.held.doors import _doors, _lone_doors
from bim.joblist.held.heights import _drops, _heights, _heights_again, _wall_heights
from bim.joblist.held.holes import _hole, _open_above, _open_spaces, _stairs
from bim.joblist.held.outside import _closed, _roof_behind
from bim.joblist.held.reading import (
    SAID_SLOPES,
    Reading,
    RoomSaid,
    Taken,
    _named,
    _texts,
)
from bim.joblist.held.rooms import (
    _changed,
    _one_room_a_name,
    _printed,
    _room_as_held,
    _rooms,
    _sides,
)
from bim.joblist.held.state import NEAR_M, SCRAP_M2, Held, is_listed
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
    _open_above(h, done)
    nf.under(h, done)
    fs.under_open_floor(h)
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
