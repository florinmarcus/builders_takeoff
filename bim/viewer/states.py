"""Of each metre of a wall, whether it is new (W1.591; design: architecture/design/viewer.md, "New, or there already"). Read from the finished draft's own lines
and the old plan's parts that the BIM model holds, so that the page and the draft never say two things of one wall. It measures nothing."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from bim.bimmodel import Wall
from bim.bimmodel import geometry as g
from bim.bimmodel import wall_parts as wp
from bim.draft.takeoff import Draft
from bim.joblist import lines as li
from bim.joblist import new_walls
from bim.joblist import spans as sp
from bim.joblist.doubts import NEW_WALLS
from bim.joblist.held import Held
from bim.joblist.old_walls import CLEAR_M
from bim.joblist.wall_types import SCREEN as GLAZED
from bim.joblist.wall_types import STANDS as SAID

NEW, STANDS, SCREEN, NOT_CLEAR, NOT_KNOWN = STATES = ("new", "stands already", "screen", "not clear", "not known")
OLD_PLAN = {wp.NEW: NEW, wp.STANDS: STANDS, wp.UNCLEAR: NOT_CLEAR}
BY_YOU, ALL_NEW = "by your answer", "by your answer that all is new"
SETTLED, TYPED, COUNTED = ("by your answer on what stands on this floor", "you gave it a type, so the draft counts it as new",
                           "the draft counts it as new: nobody said that it stands")
Piece = tuple[sp.Span, str, str]          # from where to where along the wall, its state, and who says so


class States:
    """Of one draft."""

    def __init__(self, held: Mapping[str, Held], d: Draft) -> None:
        self.held = held
        ours = [x.line for x in d.lines]
        self.totalled = {x.storey for x in ours if x.item == NEW_WALLS[li.INSIDE_WALL]}          # the floors whose new walls the draft adds up
        self.all_new = any(y.asks == "status" and y.settled for r in d.replies for y in r.doubts)
        settled = new_walls.settled(ours, held)
        self.said: dict[tuple[str, str], list[Piece]] = {}
        for x in (*ours, *(y.line for y in d.aside)):
            if x.item != li.INSIDE_WALL or x.what == li.TOTAL or x.storey not in held:
                continue
            word = {SAID: (STANDS, BY_YOU), GLAZED: (SCREEN, BY_YOU)}.get(x.made)
            if not word and x.storey in self.totalled and any(x is y for y in ours):
                word = NEW, SETTLED if x.storey in settled else TYPED if x.typed else COUNTED
            for i, its in sp.of_line(held[x.storey].model, x).items() if word else ():
                self.said.setdefault((x.storey, i), []).extend((s, *word) for s in its)

    def of(self, w: Wall) -> list[Piece]:
        """All of a wall, from its start to its end. What a person said of it counts first, then what the draft counts, then the old plan."""
        out = list(self.said.get((w.storey, w.id), ()))
        parts = self.held[w.storey].model.wall_parts.get(w.id)
        old = [((p.start, p.end), p.state) for p in parts.parts] if parts else []
        left = sp.rest(w, [s for s, *_ in out])
        out = [(s, state, by + self._other(s, old) * (state == NEW)) for s, state, by in out]
        if self.all_new:
            out += [(s, NEW, ALL_NEW) for s in left]
        elif old:
            out += [(s, OLD_PLAN[state], "by the old plan") for part, state in old for s in sp.common(left, [part])]
        else:
            out += [(s, NOT_KNOWN, "") for s in left]
        return sorted(out)

    @staticmethod
    def _other(s: sp.Span, old: Sequence[tuple[sp.Span, str]]) -> str:
        much = sp.long(sp.common([s], [part for part, state in old if state == wp.STANDS]))
        return f"; by the old plan {much:.2f} m of it stand already" if much > CLEAR_M else ""


def cut(w: Wall, a: float, b: float) -> list[tuple[float, float]]:
    """The wall's outline from `a` to `b` along its middle. At the wall's own ends it goes as far as the faces do."""
    ring = [*w.face_a, *reversed(w.face_b)]
    u = g.sub(w.end, w.start)
    for at, way in ((a, 1), (b, -1)):
        if sp.HAIR_M < at < w.length - sp.HAIR_M:
            ring = _half(ring, lambda p, at=at, way=way: way * (g.dot(g.sub(p, w.start), u) / w.length - at))
    return ring


def _half(ring: Sequence[tuple[float, float]], off) -> list[tuple[float, float]]:
    """The side of a line where `off` is not below nought."""
    out = []
    for p, q in zip(ring, (*ring[1:], ring[0]), strict=True):
        m, n = off(p), off(q)
        if m >= 0:
            out.append(p)
        if (m < 0) != (n < 0):
            out.append((p[0] + (q[0] - p[0]) * m / (m - n), p[1] + (q[1] - p[1]) * m / (m - n)))
    return out


__all__ = ["NEW", "NOT_CLEAR", "NOT_KNOWN", "SCREEN", "STANDS", "STATES", "States", "cut"]
