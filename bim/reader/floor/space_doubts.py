"""What makes a space of the floor unsure, each cause asked about once, before any space is offered as a room
(design: architecture/design/bim-reader-job.md, questions.md)."""
from __future__ import annotations

from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.regions import body_of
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
from bim.reader.job.room_names import area_to_check
from bim.reader.job.screens import one_side_unnamed


@dataclass(frozen=True)
class Doubts:
    unproven: dict
    code_drew: list
    not_sure: dict
    print_asked: dict
    at_refused: dict
    at_corner: list
    still_open: dict
    second: list
    voids: list


def doubts(b: FloorBuild, w: WallsRead, closed: Closing, read: NamesRead, s: Spaces) -> Doubts:
    found, words, k, st, sheet, ask, up, not_held, walls = b.found, b.words, b.k, b.st, b.sheet, b.ask, b.up, b.not_held, b.model.walls
    gaps, over, piers, shut, glass, texts, printed = w.ends.gaps, w.over, w.piers, closed.shut, closed.glass, read.texts, read.sheet
    named, doubtful, too_large, opened, regions, outlines = s.names, s.doubtful, s.too_large, s.opened, s.regions, s.outlines
    drawn, leaves, was_seen, unheld = s.drawn, s.leaves, s.was_seen, s.unheld
    unproven = {}                                             # W1.245: a room that rests on an open line, and its first question
    for s in splits(regions, outlines, list(walls.values()), named.printed):
        who = {i: f"RG{i + 1} ({', '.join(n.name for n in named.rooms(regions[i])) or 'no name'})" for i in s.whole}
        q = ask(f"{s.line}, an open line: where does it stand? Nothing printed checks {' or '.join(who[i] for i in s.marked)}. Beside it: "
                f"{', '.join(who[i] for i in s.sides)}. " + (
                    f"Sure: {', '.join(who.values())} together, {s.area:.2f} m2; only the split is assumed" if s.area else
                    "No area is sure: another side is open or assumed too, or a printed area disagrees"), *(f"RG{i + 1}" for i in s.sides))
        for i in s.marked:
            unproven.setdefault(i, q)
    for i, r in enumerate(regions):                           # W1.336, W1.349: one space by its walls, where a line of ours stood
        if stood := [s for s in opened.joined if g.point_in(g.midpoint(*s), r.points)]:
            given = named.printed(r).area                              # the sum, where every name in it has an area or a size
            q = ask(f"RG{i + 1} ({', '.join(n.name for n in named.rooms(r)) or 'no name'}), {r.area:.2f} m2, is held as one space: no wall is read "
                    f"where a line of ours stood ({len(stood)} place(s)). " + (
                        "Not every name in it prints an area, so none is compared" if given is None else
                        f"The areas printed in it come to {given:g} m2, which {'agrees' if fits(r.area, given) else 'does not agree'}")
                    + ". Is it one room?", f"RG{i + 1}")
            unproven.setdefault(i, q)
    for why, sides in {(x.why, x.sides): None for x in opened.kept}:
        ids = [f"RG{i + 1}" for i in sides]
        ask(f"{' and '.join(ids)}: no wall is held between them, but {why}. Is it open there, or do they stay two?", *ids)
    for i, s in one_side_unnamed(regions, [len(named.rooms(r)) > 0 for r in regions], {x["id"] for x in glass}).items():
        if i not in unproven and not fits(regions[i].area, named.printed(regions[i]).area):
            unproven[i] = ask(f"{s}, a glass screen: no room is named on one side of it, and no printed area says so. Does it stand inside a room?", f"RG{i + 1}")
    # W1.250: "already closed", said of a gap that still stands open: asked by its id, and no room it touches is sure
    # W1.395: where a wall that was seen and refused touches the end, the question is about that wall, once; at a corner that is held there is none
    whys = {n["id"]: n["message"].rstrip(".") for n in not_held if n["what"] == "wall"}
    not_in = {i: f for i, f in was_seen.items() if i in whys and (i in unheld or thicker(f, [(w.face_a, w.face_b) for w in walls.values()]))}
    at_refused, at_corner_ = {}, []
    still_open, solids = {}, [*(body_of(w) for w in walls.values()), *(p.corners for p in piers)]
    for gap in gaps:
        if gap["id"] in shut or word_at(words["G"], gap["id"], gap["start"]).get("what") != CLOSED:
            continue
        there = left_open((gap["start"], gap["end"]), regions, solids)
        if there is None:
            continue
        end = end_at(gap["start"], {i: (w.face_a, w.face_b) for i, w in walls.items()}, END_MM * k)
        seen_ = end and refused_at((walls[end[0]].face_a, walls[end[0]].face_b), end[1], not_in, END_MM * k)
        if end and not seen_ and not there and in_a_corner(end[2], [*(body_of(w) for i, w in walls.items() if i != end[0])]):
            at_corner_.append(gap["id"])
            continue
        still_open[gap["id"]] = [f"RG{i + 1}" for i in there]
        wide = f"{gap['length_m'] * 1000:.0f} mm to the next wall" if gap["end"] else "no wall ahead"
        if seen_:
            at_refused[gap["id"]] = seen_
            q = ask(f"{seen_}, a wall that was read and is not held ({whys[seen_]}): the next wall's end stands open at it. Is it a wall, and how thick?",
                    seen_, *still_open[gap["id"]])
        else:
            q = ask(f"{gap['id']}, a wall's end that stands open, {wide}: the AI calls it already closed, and nothing held closes it. What stands there?",
                    gap["id"], *still_open[gap["id"]])
        for i in there:
            if not fits(regions[i].area, named.printed(regions[i]).area):
                unproven.setdefault(i, q)
    # W1.265: a sign that a second space stands inside a room held under one name. A printed area that fits does not clear it: it says how
    # large the whole is, not that it is one room. No name, or two, is a question already
    corners = {f"RG{i + 1}": [[e.start for e in loop] for loop in r.loops] for i, r in enumerate(regions)}
    second, asked = second_space.ask(corners,
                                     {f"RG{i + 1}": [n.name for n in named.rooms(r)] for i, r in enumerate(regions)},
                                     [Host(w.id, w.face_a, w.face_b) for w in walls.values()], drawn, leaves, sheet.ink(found["scale"]), ask)
    for i in range(len(regions)):
        if f"RG{i + 1}" in asked:
            unproven.setdefault(i, asked[f"RG{i + 1}"])
    # W1.336: a void inside a room: its floor is not all of the space. Not asked of a space that is the void itself
    voids = []
    for v in second_space.voids(corners, [(t.text, names.place(b, t)) for t in texts], drawn):
        r = regions[i := int(v.space[2:]) - 1]
        called = [n.name for n in named.rooms(r) if n.at not in doubtful]      # a text the AI cannot tell does not say that the space is a void
        if all(second_space.VOID.fullmatch(n) for n in called) and (called or words["RG"].get(v.space, {}).get("is") == "void"):
            continue
        q = ask(f"{v.space} ({', '.join(called) or 'no name'}), {r.area:.2f} m2: {v.what}. Part of this space looks like a void: is there floor there?", v.space)
        voids.append(vars(v))
        unproven.setdefault(i, q)
    # W1.337: beside a room's name, a text that may be a second one: the AI cannot tell, or denies what code reads. As above, one room or two?
    beside = {i: also for i, r in enumerate(regions) if (mine := named.inside(r)) and (also := [
        n for n in (*printed.maybe, *printed.denied) if n.at not in {m.at for m in mine} and g.point_in(up(n.at), r.points)])}
    if beside:
        q = ask("beside the room's name the sheet prints a text that may name a second room: is a wall missed there? " + "; ".join(
            f"RG{i + 1} {', '.join(n.name for n in also)}" for i, also in beside.items()), *(f"RG{i + 1}" for i in beside))
        for i in beside:
            unproven.setdefault(i, q)
    # one question a storey for each of these causes, whatever the number of rooms
    def ask_of(cause: str, each: dict[int, str]) -> dict[int, str]:
        q = ask(f"{cause} " + "; ".join(f"RG{i + 1} {what}" for i, what in each.items()), *(f"RG{i + 1}" for i in each)) if each else None
        return dict.fromkeys(each, q)
    code_drew = [any(e.kind == "assumed" or (e.kind in ("wall", "end") and e.id in over.values()) for loop in loops for e in loop) for loops in outlines]
    not_sure = ask_of("is this text its space's name? The AI cannot tell:", {
        i: mine[0].name for i, r in enumerate(regions) if (mine := named.inside(r)) and mine[0].at in doubtful and len(named.rooms(r)) == 1})
    placed = {t for n in (*(named.inside(regions[i])[0] for i in not_sure), *(n for also in beside.values() for n in also)) for t in n.lines}
    placed |= {t for _, t in printed.unsure if second_space.VOID.search(t.text) and any(g.point_in(names.place(b, t), corners[v["space"]]) for v in voids)}
    if left := [f"{i} {t.text}" for i, t in printed.unsure if t not in placed]:        # those asked about at their space are not asked again
        ask("which of these printed texts is a room's name? " + "; ".join(left), st)
    not_its = ask_of("the sheet prints an area here that is not this space's own: whose is it, or is a wall here none?", {
        i: f"prints {' and '.join(f'{n.name} {n.area:g} m2' for n in ns)}, the space is {regions[i].area:.2f} m2" for i, ns in too_large.items()})
    larger = ask_of("the sheet gives more area than the space has: which is right?", {
        i: f"{own[0]:g} m2 ({own[1]}), the space is {r.area:.2f} m2" for i, r in enumerate(regions)
        if i not in too_large and (code_drew[i] or i in unproven) and (own := area_to_check(named.rooms(r))) and own[0] > r.area * (1 + AREA_PCT / 100)})
    print_asked = larger | not_its
    return Doubts(unproven, code_drew, not_sure, print_asked, at_refused, at_corner_, still_open, second, voids)
