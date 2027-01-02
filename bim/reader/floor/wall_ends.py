"""The ends of the walls, for `read_walls` (walls.py): what was done to each, the stretches over openings, and the piers with what is asked of the ends
that stay as measured (design: architecture/design/reader-walls.md)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from bim.bimmodel import Basis, Value
from bim.bimmodel.regions import FLAT, Pier, body_of, no_body
from bim.reader.floor.lines import boxed, stem

if TYPE_CHECKING:
    from bim.reader.floor.walls import Ends, FloorBuild, How
    from bim.reader.job.ring import Ring
    from bim.reader.job.settle import Strip


def as_cut(ends: Ends, cut: Ring) -> dict[str, Strip]:
    """The walls that are no longer as measured, by their ids: run on at an end, run to a corner of the ring, or cut for it."""
    ring, changed = cut.outside, {c.wall for c in cut.changes}
    ran, cornered = {r.wall for r in ends.run.ran}, {i for c in ring.corners for i, _ in c.ends}
    return {s.id: s for s in (*(s for s in ends.run.walls if s.id in ran), *(s for s in ring.walls if s.id in cornered | changed),
                              *(s for s in cut.others if s.id in changed))}


def what_moved(wall: str, ends: Ends, cut: Ring) -> str:
    """What was done to a wall after it was measured, for its source."""
    said = "".join(f"; {c.what} ({c.to}, {c.length * 1000:.0f} mm)" for c in cut.changes if c.wall == wall)
    moved = sum(r.by for r in ends.run.ran if r.wall == wall)
    said += f"; an end run on {moved * 1000:.0f} mm to the wall it meets" if moved else ""
    at_corner = [by for c in cut.outside.corners for (i, _), by in zip(c.ends, c.by, strict=True) if i == wall]
    return said + (f"; run to the outside corner: {sum(at_corner) * 1000:+.0f} mm" if at_corner else "")


def over_openings(b: FloorBuild, ends: Ends, how: dict[str, How], step: float | None) -> dict[str, str]:
    """W1.356: an inside wall whose trace stopped at an opening runs on over it, as a stretch of its own: nobody drew or traced it, so it is assumed.
    The gaps so closed, and the walls held in them."""
    over, gap_at = {}, ends.gap_at
    for x in ends.run.stretches:
        q = b.ask("a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", x.wall.id)
        r = b.offer(x.wall.id, how[stem(x.of)].kind, f"{x.of} run on {x.by * 1000:.0f} mm through an opening ({gap_at[x.of, x.at]}) to {x.to}; "
                    "not drawn as a wall there",
                    basis=Basis.ASSUMED, question=q, external=False, status="existing", grid_step=step,
                    height=Value(None, Basis.MISSING, b.ask("existing wall's height not printed", x.wall.id)), face_a=x.wall.face_a, face_b=x.wall.face_b)
        if r.accepted:
            over |= dict.fromkeys({gap_at[x.of, x.at], gap_at.get((x.to, x.back)) if ends.leads.get((x.to, x.back)) == x.of else None} - {None}, r.id)
    return over


def piers_and_ends(b: FloorBuild, trace: dict, ends: Ends, cut: Ring) -> list[Pier]:
    """The piers traced, each on the drawn lines round it, and those the ring was cut to; then the ends that are not run on, each asked."""
    bodies, gap_at = [list(map(b.down, body_of(w))) for w in b.model.walls.values()], ends.gap_at
    boxes = [Pier(p["id"], tuple(map(b.up, boxed([v / 10 for v in p["box"]], b.lines, bodies)))) for p in trace["piers"]]
    piers = []
    for p in (*boxes, *(Pier(f"{p.wall}/more{n}", p.corners) for n, p in enumerate(cut.piers, 1))):
        if not (why := no_body(p.corners)):
            piers.append(p)
        elif p in boxes or why != FLAT:                       # W1.563: both sides of a box on one drawn line, say. A wall that had nothing more is none
            where = {x["id"]: x.get("where", "") for x in trace["piers"]}
            b.not_measured(p.id, f"boxed as a solid piece: {why} on the lines drawn there", where.get(p.id, ""))
    for i, x in {gap_at[x.wall, x.end]: x for x in ends.run.left if x.through}.items():
        b.ask(f"{i}, a wall line through an opening, {x.gap:.2f} m: the wall is not run on there ({x.why}). What stands there?", i)
    for x in (x for x in ends.run.left if not x.through):
        b.ask(f"a wall's end stops {x.gap * 1000:.0f} mm short of the next wall ({x.why}): do they meet?", x.wall, x.to)
    return piers


__all__ = ["as_cut", "over_openings", "piers_and_ends", "what_moved"]
