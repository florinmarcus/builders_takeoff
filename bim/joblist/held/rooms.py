"""The rooms of a storey into the BIM model, and what the sheet prints of them
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

import math
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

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
from bim.joblist.held.holes import WORDS, hole_word
from bim.joblist.held.reading import (
    BY_ANSWER,
    FLAT,
    SAID_SLOPES,
    Reading,
    ceiling_read,
    in_names,
    region_of,
    rooms_called,
    shape_of,
    texts_printed,
)
from bim.joblist.held.state import SCRAP_M2, Held, is_listed, is_thin
from bim.joblist.no_wall import without as without_walls
from bim.reader.job.open_lines import along_walls

HALL = re.compile(r"\b(hall(way)?|landing|corridor)\b", re.IGNORECASE)
MAY_BE_OUTSIDE = ("One side of it is an outside wall that we could not hold or that may be none, and no name is printed in it, "
                  "so it may be outside the house.")
NO_FLOOR = "A space with no floor stood beside this one, and with the wall between them out they are one. Is there floor and ceiling all over it?"
NOT_SURE = "Our reading was not sure of the size of this room. Does it look right?"


def _why_no_floor(is_: str, printed: Sequence[str]) -> str:
    """Why a space is held with no floor: by a word in it, or by the AI's label alone."""
    what = is_ if is_ in ("stair", "lift", "void", "shaft") else "space"
    said = [t for t in printed if hole_word(t) or what != "space" and what in t.casefold()]
    took = f"We took it for a {what}{' with no floor' if what == 'space' else ''}, and count no floor and no ceiling in it"
    if said:
        return f'{took}: the sheet prints "{", ".join(said)}" there.'
    return f"{took}, though {'only ' + chr(34) + ', '.join(printed) + chr(34) + ' is printed there' if printed else 'no word is printed there'}. It may be a hall, a landing or a room with floor."


def ask_of_held_room(h: Held, r: Room) -> None:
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


def check_names(r: Reading, asks: Sequence[ak.Ask]) -> None:
    rooms_of = {eye.Ceiling: lambda y: y.rooms, eye.Height: lambda y: y.rooms, eye.Level: lambda _: (), eye.DoorHeight: lambda _: ()}
    for ref in (*(x for y in r.seen for x in rooms_of.get(type(y), lambda y: (y.room,))(y)),
                *(ref for x in asks for st, ref in (*x.rooms, *x.units) if st == r.storey)):
        if len(both := rooms_called(r, ref)) > 1:
            where = " or ".join("({:.1f}, {:.1f})".format(*r.up(n["at"])) for n in r.answers["names_read"] if n["name"] == ref)
            raise ValueError(f"{r.storey}: {len(both)} rooms go by the name {ref!r}. Say which by a place in it: {where}")


def as_changed(r: Reading, h: Held) -> tuple[dict, list[tuple[str, str]], dict[str, tuple[str, ...]]]:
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


@dataclass(frozen=True)
class Asked:
    """A question of the reading: its kind here (none: nothing is asked), its words, what it is about as the reading calls it, its place, and the m2 that may be missing."""
    kind: str | None
    said: str
    on: Collection[str]
    at: tuple[float, float] | None
    m2: float | None


@dataclass(frozen=True)
class AsRead:
    """What the rooms of one reading share."""
    asks: dict[int, ak.Ask]                                   # the job's own questions, and
    rooms_of: dict[int, tuple[Collection[str], ...]]          # the rooms each is about, and the units in them
    region: dict[str, str]                                    # by room, what the reading's questions call it, parted since or not
    voids: set[str]
    labels: list[tuple[float, float]]                         # where a name stands
    asked: list[Asked]


def as_read(h: Held, r: Reading) -> AsRead:
    a = r.answers
    ends = {x["id"]: tuple(x["start"]) for x in a["gaps"] if x.get("start") and x.get("to") is None}       # a wall's end that stands open
    rooms_of = {x.number: tuple({i for s, ref in refs if s == r.storey for i in rooms_called(r, ref)} for refs in (x.rooms, x.units)) for x in h.asks}
    asked = [Asked(*of_reader(in_names(q["cause"], r)), q["elements"], _place(q["cause"]) or next((ends[e] for e in q["elements"] if e in ends), None), missing_m2(q["cause"]))
             for q in a["questions"]]
    return AsRead({x.number: x for x in h.asks}, rooms_of, {i: region_of(x) for i, x in a["rooms"].items()}, {v["space"] for v in a.get("voids", ())},
                  [r.up(n["at"]) for n in a["names_read"]], asked)


def hold_rooms(h: Held, r: Reading, highs: dict[str, eye.Height], none: Value) -> None:
    """Every room of the reading into the BIM model with what is not sure of it, then the questions of the job and of the reading on the rooms held."""
    of = as_read(h, r)
    for c in (x for x in r.seen if isinstance(x, eye.Ceiling)):
        for ref in (ref for ref in c.rooms if not rooms_called(r, ref)):
            h.note(r.storey, "no_effect", said=f"A ceiling was read by eye on {c.source.drawing}, page {c.source.page}, and no room for it was found: {ref}.")
    for i, x in r.answers["rooms"].items():
        if may_be_outside(h, r, x):
            h.refused.append(f"{r.storey} {i}: outside-wall-lost: {MAY_BE_OUTSIDE}")
            h.lost_room(r.storey, (), x["outline_m2"], None, MAY_BE_OUTSIDE, _within(x))
        else:
            hold_room(h, r, of, i, highs.get(of.region[i]), none)
    for x in h.asks:
        _asked(h, r, x)
    ask_as_read(h, r, of)


def may_be_outside(h: Held, r: Reading, x: dict) -> bool:
    """A space with no name and an outside wall at its side that is not held, or is so thin that it may be none."""
    beside = [w for w, long in sides_of(x).items() if long > FIT_M and r.answers["walls"].get(w, {}).get("external")]
    return not x["names"] and any((now := h.ids.get((r.storey, w))) is None or is_thin(h.model.walls[now]) for w in beside)


def hold_room(h: Held, r: Reading, of: AsRead, i: str, high: eye.Height | None, none: Value) -> None:
    """One room into the BIM model, or told as not held; then what is asked of it, and what may open it to the floor above."""
    st, x = r.storey, r.answers["rooms"][i]
    by = of.asks.get(x.get("asked"))
    split = next((y for y in h.asks if y.kind == ak.SPLIT and i in of.rooms_of[y.number][0]), None)
    inside = [t for t, p in texts_printed(r) if g.point_in(p, shape_of(x))]
    what = what_is_it(x, inside, split is not None)
    known, unsure, about = outline_of(st, of, i, x, by, what)
    word, told, drop = ceiling_of(h, r, i, x, high)
    named = None if len(x["names"]) == 1 else h.question(split.text if split and not what else what[1], st)
    how = f"the space between the walls held, scaled at 1:{r.scale:g}" + (f"; parted where the answer to question {by.number} says" if by else "")
    got = h.answer(h.model.add_room(RoomIn(
        st, Source(r.sheet, r.page, how), _loops(h, st, x), known, none if not high or not high.number else Value(high.number, Basis.ASSUMED, told.question) if drop else hs.value(h, st, high), names=tuple(x["names"]),
        label_at=tuple(p for p in of.labels if g.point_in(p, shape_of(x))) if x["names"] else (), names_question=named, outline_question=h.question(unsure, st) if unsure else None,
        ceiling=word, ceiling_told=told, printed_area=Value(x["printed_m2"], Basis.DIMENSIONED) if x["printed_m2"] else None)), st, i)
    if got is None:
        h.lost_room(st, x["names"], x["outline_m2"], *h.refused[-1].split(": ", 2)[1:], _within(x))
        return
    if high and high.number:
        h.high[got] = (high.source,)
    ask_of_room(h, st, got, about, drop)
    if x["ceiling"] != "none":
        ask_of_its_parts(h, r, got, x)
    else:
        if x["outline_m2"] >= SCRAP_M2:
            h.no_floor[got] = _why_no_floor(x["is"], [*x["names"], *inside])
        h.open_up.append((st, got, None))
    for n, sets in of.rooms_of.items():
        for k in (0, 1):
            if i in sets[k] or (k == 0 and by is of.asks[n]):
                h.asked[n][k].add(got)


def ask_of_room(h: Held, st: str, room: str, about: Sequence[tuple[str, str]], drop: str | None) -> None:
    """All that is asked of a room that is held. `drop`: the words on its ceiling, which bear on the walls beside it too that were taken to that ceiling."""
    m = h.model
    if drop:
        beside = [i for i in dict.fromkeys(e.id for loop in m.rooms[room].loops for e in loop if e.kind == "wall") if m.walls[i].height.basis is Basis.ASSUMED]
        h.note(st, "drop", about=(room, *beside), said=drop)
    for kind, said in about:
        h.note(st, kind, about=(room,), said=said)


def what_is_it(x: dict, inside: Sequence[str], is_split: bool) -> tuple[str, str] | None:
    """What is asked of a space by what it is, as the kind of question and its words. `inside`: what the sheet prints in it; `is_split`: a question of the job asks
    where it parts. None: it is one room with one name."""
    if x["outline_m2"] < SCRAP_M2:
        return "scrap", text("scrap")
    if x["ceiling"] == "none":
        return "stair", text("stair")
    if not x["names"]:
        return "no_name", text("no_name", f' The sheet prints "{", ".join(inside)}" there.' if inside else "")
    return None if len(x["names"]) == 1 or is_split else ("open_plan", text("open_plan"))


def outline_of(st: str, of: AsRead, i: str, x: dict, by: ak.Ask | None, what: tuple[str, str] | None) -> tuple[Basis, str | None, list[tuple[str, str]]]:
    """How the outline of a space is known, the words it is not sure by, and all that is asked of the space. `by`: the question of the job that parted it."""
    about = [what] if what else []
    if any(e["kind"] == "assumed" for loop in x["loops"] for e in loop):
        about.append(("side", text("side")))
    both = x.get("printed_whole", (None, 0))
    if both[0] and abs(both[1] - both[0]) / both[0] * 100 > AREA_PCT:
        about.append(("two_parts", text("two_parts", *(f"{v:.2f}" for v in both))))
    known = Basis.ASSUMED if any(kind == "side" for kind, _ in about) else Basis(x["outline_basis"])
    if known is not Basis.ASSUMED or (by and by.waits):
        return known, by.text if by else None, about
    unsure = next((q.said for q in of.asked if q.kind and Doubt(q.kind, st, q.said).moves(FLOOR) and of.region[i] in q.on), None)
    unsure = unsure if unsure is not None else next((said for kind, said in about if kind not in ("no_name", "open_plan")), None)
    if unsure is None:                                        # the void's own question stands in for no other, and there no line of ours need stand
        void = of.voids & {of.region[i], *(p["region"] for p in x.get("parts", {}).values())}
        about.append(("reader", unsure := NOT_SURE) if void else ("side", unsure := text("side")))
    return known, unsure, about


def ceiling_of(h: Held, r: Reading, i: str, x: dict, high: eye.Height | None) -> tuple[str, Told | None, str | None]:
    """What a ceiling is, who says so, and the words of its question where a drop is seen in one that is taken as flat."""
    st, (word, says) = r.storey, ceiling_read(r, h.asks, i)
    if isinstance(says, ak.Ask):
        return word, Told(Basis.ASSUMED if says.waits else Basis.SAID, Source(r.sheet, r.page, f"question {says.number}"), h.question(says.text, st)), None
    if says in SAID_SLOPES.values():
        h.model.answer(q := h.question(text("slope_said"), st), BY_ANSWER)
        return word, Told(Basis.SAID, Source(r.sheet, r.page, says), q), None
    if says:
        return word, Told(Basis.BY_EYE, says.source), None
    if high and high.number and says is None and word in FLAT and any(p.get("drop") for p in (x, *x.get("parts", {}).values())):
        drop = text("drop", f"{high.number:.3f}")
        return "flat", Told(Basis.ASSUMED, high.source, h.question(drop, st)), drop
    return word, None, None


def ask_of_its_parts(h: Held, r: Reading, got: str, x: dict) -> None:
    """A room that was read as a stair or a void; and a stair, a lift or a void that ran into it when a wall was taken out."""
    st = r.storey
    for label, why in dict.fromkeys(p["walked"] for p in (x.get("parts") or {"": x}).values() if "walked" in p):
        h.note(st, "walked", label, why, about=(got,))
        h.walked.setdefault(got, set()).add(f"{label}_in")
        h.open_up.append((st, got, None))
    for p in (p for p in x.get("parts", {}).values() if p["ceiling"] == "none"):
        if p["is"] == "stair" and r.stairs is not None:
            h.stair_parts.append((st, got))                   # `hold_stairs` asks, or takes it off
        else:
            h.note(st, *(("stair_in",) if p["is"] == "stair" else ("reader",)), about=(got,), said=None if p["is"] == "stair" else NO_FLOOR)
        h.open_up.append((st, got, None))


def ask_as_read(h: Held, r: Reading, of: AsRead) -> None:
    """The reading's own questions, each on the walls and rooms held that it is about."""
    st, a, m = r.storey, r.answers, h.model
    held = {**{i: h.ids.get((st, i)) for i in a["walls"]}, **{x["id"]: h.ids.get((st, i)) for i, x in a["walls"].items()}}
    at_gap = {x["id"]: [i for i, w in m.walls.items() if w.storey == st and min(math.dist(x["start"], w.start), math.dist(x["start"], w.end)) <= w.thickness]
              for x in a["gaps"] if x.get("start")}                # by its place: the name it gives its wall is from before the last numbering
    for q in (q for q in of.asked if q.kind):
        if q.kind == "open_end" and any(_corner(h, at_gap.get(e, ())) for e in q.on):
            continue                                          # the walls held meet there: nothing stands open, and nothing is asked
        about = [y for e in q.on for y in (held.get(e), *at_gap.get(e, ()), *(h.ids.get((st, i)) for i, was in of.region.items() if e in (i, was))) if y]
        h.note(st, q.kind, about=about, said=q.said, at=q.at, m2=q.m2)
        if q.kind == "joined" and any(i in m.rooms and m.rooms[i].ceiling == "none" for i in about):
            h.note(st, "stair_beside", about=[i for i in about if i in m.rooms and h.is_listed(i)])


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
        got = [i for y in rooms_called(r, ref) if (i := h.ids.get((st, y)))]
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


def hold_printed(h: Held, r: Reading, stacked: bool, whole: Collection[str]) -> None:
    """The texts with no place in a room's name, and the stair that must be somewhere. A word inside a hole held is taken off already."""
    st, m, words = r.storey, h.model, {}
    rooms = [x for x in m.rooms.values() if x.storey == st]
    texts = texts_printed(r)                                         # and each void the reading asks about: its word may stand in a name, or it is a crossed box
    voids = [tuple(v["at"]) for v in r.answers.get("voids", ())]
    texts += [("void", p) for p in voids if not any(math.dist(p, q) < 0.01 and hole_word(t) in ("void_in", "lift_in") for t, q in texts)]       # another word in its middle asks nothing of it (W1.452)
    for t, p in texts:
        room = next((x for x in rooms if g.point_in(p, x.points)), None)
        kind = hole_word(t)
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
    return g.area_where([shape_of(room)], all)[1]


def sides_of(room: dict) -> dict[str, float]:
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
    if all((st, i) in h.ids for i in sides_of(room)):
        return loops
    return along_walls(loops, [w for w in h.model.walls.values() if w.storey == st])
