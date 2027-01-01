"""What makes a space of the floor unsure, each cause asked about once, before any space is offered as a room
(design: architecture/design/bim-reader-job.md, questions.md)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import Region, body_of
from bim.bimmodel.room_rules import AREA_PCT
from bim.reader.floor import names
from bim.reader.floor.gaps import word_at
from bim.reader.floor.lines import END_MM
from bim.reader.floor.names import NamesRead
from bim.reader.floor.spaces import Closing, Spaces
from bim.reader.floor.walls import FloorBuild, WallsRead
from bim.reader.job import second_space
from bim.reader.job.doors import Host
from bim.reader.job.ends import CLOSED
from bim.reader.job.left_open import end_at, in_a_corner, left_open, refused_at, thicker
from bim.reader.job.open_lines import fits, splits
from bim.reader.job.room_names import RoomName, Text, area_to_check
from bim.reader.job.screens import one_side_unnamed

Asked = dict[int, str]                                        # a question's id, by the place of its space in the list


@dataclass(frozen=True)
class OpenEnds:
    """The walls' ends that the AI calls closed. `first`: the question of each space that one stands open into."""
    at_refused: dict[str, str]                                # by gap: the wall that was read, is not held, and stands there
    at_corner: list[str]                                      # the gaps that a held corner closes: nothing is asked
    still_open: dict[str, list[str]]                          # by gap: the spaces it is open into
    first: Asked


@dataclass(frozen=True)
class Doubts:
    unproven: Asked                                           # W1.245: a room that rests on something not proven, and its first question
    code_drew: list[bool]                                     # by space: whether code drew a side of it
    not_sure: Asked                                           # a room's name that the AI cannot tell
    print_asked: Asked                                        # a printed area that does not fit
    ends: OpenEnds
    second: list
    voids: list[dict]


def doubts(b: FloorBuild, w: WallsRead, closed: Closing, read: NamesRead, s: Spaces) -> Doubts:
    """The causes, in this order: the questions get their ids in it, and the first question on a space stands."""
    first = on_open_lines(b, s)
    first = as_one_space(b, s) | first
    kept_apart(b, s)
    first |= beside_glass(b, s, closed.glass, first)
    ends = ends_left_open(b, w, closed, s)
    first = ends.first | first
    corners = {f"RG{i + 1}": [[e.start for e in loop] for loop in r.loops] for i, r in enumerate(s.regions)}
    second, asked = second_spaces(b, s, corners)
    first = asked | first
    voids, asked = void_inside(b, read, s, corners)
    first = asked | first
    also, asked = beside_a_name(b, read, s)
    first = asked | first
    code_drew = [any(e.kind == "assumed" or (e.kind in ("wall", "end") and e.id in w.over.values()) for e in sum(loops, ())) for loops in s.outlines]
    not_sure = names_not_sure(b, s)
    names_left(b, read, {t for n in (*(s.names.inside(s.regions[i])[0] for i in not_sure), *(n for of in also.values() for n in of)) for t in n.lines} | {
        t for _, t in read.sheet.unsure if second_space.VOID.search(t.text) and any(g.point_in(names.place(b, t), corners[v["space"]]) for v in voids)})
    not_its = prints_not_its_own(b, s)
    return Doubts(first, code_drew, not_sure, prints_larger(b, s, code_drew, first) | not_its, ends, second, voids)


def on_open_lines(b: FloorBuild, s: Spaces) -> Asked:
    """W1.245: a room that rests on an open line which nothing printed checks."""
    out: Asked = {}
    for x in splits(s.regions, s.outlines, list(b.model.walls.values()), s.names.printed):
        who = {i: called(s, i) for i in x.whole}
        q = b.ask(f"{x.line}, an open line: where does it stand? Nothing printed checks {' or '.join(who[i] for i in x.marked)}. Beside it: "
                  f"{', '.join(who[i] for i in x.sides)}. " + (
                      f"Sure: {', '.join(who.values())} together, {x.area:.2f} m2; only the split is assumed" if x.area else
                      "No area is sure: another side is open or assumed too, or a printed area disagrees"), *(f"RG{i + 1}" for i in x.sides))
        for i in x.marked:
            out.setdefault(i, q)
    return out


def called(s: Spaces, i: int) -> str:
    return f"RG{i + 1} ({', '.join(n.name for n in s.names.rooms(s.regions[i])) or 'no name'})"


def as_one_space(b: FloorBuild, s: Spaces) -> Asked:
    """W1.336, W1.349: one space by its walls, where a line of ours stood."""
    out: Asked = {}
    for i, r in enumerate(s.regions):
        if stood := [x for x in s.opened.joined if g.point_in(g.midpoint(*x), r.points)]:
            given = s.names.printed(r).area                   # the sum, where every name in it has an area or a size
            out[i] = b.ask(f"{called(s, i)}, {r.area:.2f} m2, is held as one space: no wall is read "
                           f"where a line of ours stood ({len(stood)} place(s)). " + (
                               "Not every name in it prints an area, so none is compared" if given is None else
                               f"The areas printed in it come to {given:g} m2, which {'agrees' if fits(r.area, given) else 'does not agree'}")
                           + ". Is it one room?", f"RG{i + 1}")
    return out


def kept_apart(b: FloorBuild, s: Spaces) -> None:
    for why, sides in {(x.why, x.sides): None for x in s.opened.kept}:
        ids = [f"RG{i + 1}" for i in sides]
        b.ask(f"{' and '.join(ids)}: no wall is held between them, but {why}. Is it open there, or do they stay two?", *ids)


def unproved(s: Spaces, r: Region) -> bool:
    """No printed area says that the space is right."""
    return not fits(r.area, s.names.printed(r).area)


def beside_glass(b: FloorBuild, s: Spaces, glass: list[dict], known: Mapping[int, str]) -> Asked:
    """`known`: the spaces already asked about, which are not asked about here."""
    out: Asked = {}
    for i, x in one_side_unnamed(s.regions, [len(s.names.rooms(r)) > 0 for r in s.regions], {x["id"] for x in glass}).items():
        if i not in known and unproved(s, s.regions[i]):
            out[i] = b.ask(f"{x}, a glass screen: no room is named on one side of it, and no printed area says so. Does it stand inside a room?", f"RG{i + 1}")
    return out


def ends_left_open(b: FloorBuild, w: WallsRead, closed: Closing, s: Spaces) -> OpenEnds:
    """W1.250: "already closed", said of a gap that still stands open: asked by its id, and no room it touches is sure.
    W1.395: where a wall that was seen and refused touches the end, the question is about that wall, once; at a corner that is held there is none."""
    walls, reach, out = b.model.walls, END_MM * b.k, OpenEnds({}, [], {}, {})
    whys = {n["id"]: n["message"].rstrip(".") for n in b.not_held if n["what"] == "wall"}
    not_in = {i: f for i, f in s.was_seen.items() if i in whys and (i in s.unheld or thicker(f, [(x.face_a, x.face_b) for x in walls.values()]))}
    solids = [*(body_of(x) for x in walls.values()), *(p.corners for p in w.piers)]
    for gap in w.ends.gaps:
        if gap["id"] in closed.shut or word_at(b.words["G"], gap["id"], gap["start"]).get("what") != CLOSED:
            continue
        there = left_open((gap["start"], gap["end"]), s.regions, solids)
        if there is None:
            continue
        end = end_at(gap["start"], {i: (x.face_a, x.face_b) for i, x in walls.items()}, reach)
        wall = end and refused_at((walls[end[0]].face_a, walls[end[0]].face_b), end[1], not_in, reach)
        if end and not wall and not there and in_a_corner(end[2], [*(body_of(x) for i, x in walls.items() if i != end[0])]):
            out.at_corner.append(gap["id"])
            continue
        into = out.still_open[gap["id"]] = [f"RG{i + 1}" for i in there]
        if wall:
            out.at_refused[gap["id"]] = wall
            q = b.ask(f"{wall}, a wall that was read and is not held ({whys[wall]}): the next wall's end stands open at it. Is it a wall, and how thick?",
                      wall, *into)
        else:
            wide = f"{gap['length_m'] * 1000:.0f} mm to the next wall" if gap["end"] else "no wall ahead"
            q = b.ask(f"{gap['id']}, a wall's end that stands open, {wide}: the AI calls it already closed, and nothing held closes it. What stands there?",
                      gap["id"], *into)
        for i in there:
            if unproved(s, s.regions[i]):
                out.first.setdefault(i, q)
    return out


def second_spaces(b: FloorBuild, s: Spaces, corners: dict[str, list]) -> tuple[list, Asked]:
    """W1.265: a sign that a second space stands inside a room held under one name. A printed area that fits does not clear it: it says how
    large the whole is, not that it is one room. No name, or two, is a question already."""
    second, asked = second_space.ask(corners, {f"RG{i + 1}": [n.name for n in s.names.rooms(r)] for i, r in enumerate(s.regions)},
                                     [Host(x.id, x.face_a, x.face_b) for x in b.model.walls.values()], s.drawn, s.leaves, b.sheet.ink(b.found["scale"]), b.ask)
    return second, {i: asked[f"RG{i + 1}"] for i in range(len(s.regions)) if f"RG{i + 1}" in asked}


def void_inside(b: FloorBuild, read: NamesRead, s: Spaces, corners: dict[str, list]) -> tuple[list[dict], Asked]:
    """W1.336: a void inside a room: its floor is not all of the space. Not asked of a space that is the void itself."""
    voids, out = [], {}
    for v in second_space.voids(corners, [(t.text, names.place(b, t)) for t in read.texts], s.drawn):
        r = s.regions[i := int(v.space[2:]) - 1]
        said = [n.name for n in s.names.rooms(r) if n.at not in s.doubtful]      # a text the AI cannot tell does not say that the space is a void
        if all(second_space.VOID.fullmatch(n) for n in said) and (said or b.words["RG"].get(v.space, {}).get("is") == "void"):
            continue
        out[i] = b.ask(f"{v.space} ({', '.join(said) or 'no name'}), {r.area:.2f} m2: {v.what}. Part of this space looks like a void: is there floor there?",
                       v.space)
        voids.append(vars(v))
    return voids, out


def beside_a_name(b: FloorBuild, read: NamesRead, s: Spaces) -> tuple[dict[int, list[RoomName]], Asked]:
    """W1.337: beside a room's name, a text that may be a second one: the AI cannot tell, or denies what code reads. One room or two?"""
    also = {i: of for i, r in enumerate(s.regions) if (mine := s.names.inside(r)) and (of := [
        n for n in (*read.sheet.maybe, *read.sheet.denied) if n.at not in {m.at for m in mine} and g.point_in(b.up(n.at), r.points)])}
    return also, ask_of(b, "beside the room's name the sheet prints a text that may name a second room: is a wall missed there?", {
        i: ", ".join(n.name for n in of) for i, of in also.items()})


def ask_of(b: FloorBuild, cause: str, each: Mapping[int, str]) -> Asked:
    """One question a storey for its cause, whatever the number of rooms. `each`: what it says of each space."""
    q = b.ask(f"{cause} " + "; ".join(f"RG{i + 1} {what}" for i, what in each.items()), *(f"RG{i + 1}" for i in each)) if each else ""
    return dict.fromkeys(each, q)


def names_not_sure(b: FloorBuild, s: Spaces) -> Asked:
    return ask_of(b, "is this text its space's name? The AI cannot tell:", {
        i: mine[0].name for i, r in enumerate(s.regions) if (mine := s.names.inside(r)) and mine[0].at in s.doubtful and len(s.names.rooms(r)) == 1})


def names_left(b: FloorBuild, read: NamesRead, placed: set[Text]) -> None:
    """`placed`: the texts asked about at their space, which are not asked about again."""
    if left := [f"{i} {t.text}" for i, t in read.sheet.unsure if t not in placed]:
        b.ask("which of these printed texts is a room's name? " + "; ".join(left), b.st)


def prints_not_its_own(b: FloorBuild, s: Spaces) -> Asked:
    return ask_of(b, "the sheet prints an area here that is not this space's own: whose is it, or is a wall here none?", {
        i: f"prints {' and '.join(f'{n.name} {n.area:g} m2' for n in ns)}, the space is {s.regions[i].area:.2f} m2" for i, ns in s.too_large.items()})


def prints_larger(b: FloorBuild, s: Spaces, code_drew: list[bool], first: Asked) -> Asked:
    """Asked of a space in doubt alone: another is refused by the BIM model, which says so."""
    return ask_of(b, "the sheet gives more area than the space has: which is right?", {
        i: f"{own[0]:g} m2 ({own[1]}), the space is {r.area:.2f} m2" for i, r in enumerate(s.regions)
        if i not in s.too_large and (code_drew[i] or i in first) and (own := area_to_check(s.names.rooms(r))) and own[0] > r.area * (1 + AREA_PCT / 100)})


__all__ = ["Doubts", "OpenEnds", "doubts"]
