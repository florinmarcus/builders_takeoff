"""The rooms of a storey into the BIM model, and what the sheet prints of them
(design: architecture/design/quantities.md, "The picture" and "Doubts"). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

import math
import re
from collections.abc import Collection, Sequence

from bim.faults import BadAnswer
from bim.bimmodel import Basis, Edge, Room, RoomIn, Source, Told, Value
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.room_rules import AREA_PCT, FIT_M
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import height_said as hs
from bim.joblist import no_floor as nf
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist import stairs as sr
from bim.joblist.doubts import FLOOR, Doubt, missing_m2, of_reader, text
from bim.joblist.held.holes import WORDS, _hole_word
from bim.joblist.held.reading import (
    BY_ANSWER,
    FLAT,
    SAID_SLOPES,
    Reading,
    _ceiling,
    _find,
    _named,
    _region,
    _shape,
    _texts,
)
from bim.joblist.held.state import SCRAP_M2, Held, is_listed
from bim.joblist.no_wall import without as without_walls
from bim.reader.job.open_lines import along_walls

HALL = re.compile(r"\b(hall(way)?|landing|corridor)\b", re.IGNORECASE)
MAY_BE_OUTSIDE = "One side of it is an outside wall that we could not hold, and no name is printed in it, so it may be outside the house."
NO_FLOOR = "A space with no floor stood beside this one, and with the wall between them out they are one. Is there floor and ceiling all over it?"
NOT_SURE = "Our reading was not sure of the size of this room. Does it look right?"


def _why_no_floor(is_: str, printed: Sequence[str]) -> str:
    """Why a space is held with no floor: by a word in it, or by the AI's label alone."""
    what = is_ if is_ in ("stair", "lift", "void", "shaft") else "space"
    said = [t for t in printed if _hole_word(t) or what != "space" and what in t.casefold()]
    took = f"We took it for a {what}{' with no floor' if what == 'space' else ''}, and count no floor and no ceiling in it"
    if said:
        return f'{took}: the sheet prints "{", ".join(said)}" there.'
    return f"{took}, though {'only ' + chr(34) + ', '.join(printed) + chr(34) + ' is printed there' if printed else 'no word is printed there'}. It may be a hall, a landing or a room with floor."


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


def _one_room_a_name(r: Reading, asks: Sequence[ak.Ask]) -> None:
    rooms_of = {eye.Ceiling: lambda y: y.rooms, eye.Height: lambda y: y.rooms, eye.Level: lambda _: (), eye.DoorHeight: lambda _: ()}
    for ref in (*(x for y in r.seen for x in rooms_of.get(type(y), lambda y: (y.room,))(y)),
                *(ref for x in asks for st, ref in (*x.rooms, *x.units) if st == r.storey)):
        if len(both := _find(r, ref)) > 1:
            where = " or ".join("({:.1f}, {:.1f})".format(*r.up(n["at"])) for n in r.answers["names_read"] if n["name"] == ref)
            raise BadAnswer(f"{r.storey}: {len(both)} rooms go by the name {ref!r}. Say which by a place in it: {where}")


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


def _rooms(h: Held, r: Reading, highs: dict[str, eye.Height], none: Value) -> None:
    st, a = r.storey, r.answers
    names = [r.up(n["at"]) for n in a["names_read"]]
    asks = {x.number: x for x in h.asks}
    rooms_of = {x.number: tuple({i for s, ref in refs if s == st for i in _find(r, ref)} for refs in (x.rooms, x.units)) for x in h.asks}
    voids = {v["space"] for v in a.get("voids", ())}
    region = {i: _region(x) for i, x in a["rooms"].items()}   # as the reading's questions call it, parted since or not
    ends = {x["id"]: tuple(x["start"]) for x in a["gaps"] if x.get("start") and x.get("to") is None}       # a wall's end that stands open
    mine = [(*of_reader(_named(q["cause"], r)), q["elements"], _place(q["cause"]) or next((ends[e] for e in q["elements"] if e in ends), None), missing_m2(q["cause"])) for q in a["questions"]]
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
            unsure = next((said for kind, said, on, *_ in mine if kind and Doubt(kind, st, said).moves(FLOOR) and region[i] in on), next((said for kind, said in about if kind != "no_name" and kind != "open_plan"), None))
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
    for kind, said, on, at, m2 in mine:
        if kind == "open_end" and any(_corner(h, at_gap.get(e, ())) for e in on):
            continue                                          # the walls held meet there: nothing stands open, and nothing is asked
        if kind:
            about = [y for e in on for y in (held.get(e), *at_gap.get(e, ()), *(h.ids.get((st, i)) for i, was in region.items() if e in (i, was))) if y]
            h.note(st, kind, about=about, said=said, at=at, m2=m2)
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
