"""Whether the outside walls of a storey close, and what may lie behind them
(design: architecture/design/quantities.md, "The picture" and "Doubts"). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from dataclasses import replace

from bim.bimmodel import geometry as g
from bim.bimmodel import rules
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import floor_said as fs
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.doubts import Doubt, text
from bim.joblist.held.reading import SLOPES, Reading, _as_seen
from bim.joblist.held.state import Held
from bim.joblist.looks_out import named

LEFT_OUT = " Not in that length, as no part of the way round: outside walls of {}."
COUNTED = ("A shut space of {:.1f} m2 stands beside the house. The walls round it alone are in no outside length, but we hold it as a room "
           "and count it: {}. Is it outside, such as an open porch, and not a space under the roof that is part of the house?")
FACES_OUT = "a part of these walls may be outside wall: the question on the outside walls says where"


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
