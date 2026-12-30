"""What is behind each stretch of a floor's outside walls: the stretches, and two saved looks at them into the BIM model (design: architecture/design/roof-space.md).
Code cuts and measures; the looks only say a word for an id; what they say is used where both agree and nothing drawn speaks against it."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.bimmodel import BackingIn, Basis, BimModel, Source, Wall
from bim.bimmodel import geometry as g
from bim.joblist import places as pl

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading

AIR, ROOF, UNSURE, NOT_SAID = "open air", "roof space", "cannot tell", "not said"
WORDS = {AIR, ROOF, UNSURE}
LEAST_M = 0.3                             # a stretch shorter than this goes with the one beside it, as the turn of a corner does
SAME_LINE_M, ALONG = 0.15, 0.05           # a wall of the other reading this near the line of a stretch, and this near its direction, is the same wall
OVER_M, IN_M, LONG_M = 0.3, 0.5, 1.0      # over an outside wall of the floor below; in from it; and how long a stretch set in must be to be asked about
STEP_M = 0.1                              # a stretch is looked at every so far along it, against the floor below
DISAGREE = "Our two looks at the plan do not agree."
NO_WORD = "The saved look says something else than our three words."
REFUSED = "Both looks say {}, and our building model did not take it: {}"
UNSEEN = "The plan does not show it."
NO_LOOK = "No look was given to this part."
WINDOW = "Both looks say the roof space, and a window stands in it."
OVER = "Both looks say the roof space, and it stands over an outside wall of the floor below."
SET_IN = "Both looks say open air, and it stands in from the outside walls of the floor below, over a room."


@dataclass(frozen=True)
class Stretch:
    """A part of an outside wall with one room beside it, or none we hold: metres along the wall's axis."""
    wall: str
    start: float
    end: float
    room: str | None


def point(w: Wall, s: float) -> tuple[float, float]:
    return tuple(p + (q - p) * s / w.length for p, q in zip(w.start, w.end, strict=True))


def _along(w: Wall, p: Sequence[float]) -> float:
    return g.dot(g.sub(tuple(p), w.start), g.sub(w.end, w.start)) / w.length


def stretches(m: BimModel, st: str) -> list[Stretch]:
    """Every outside wall of the storey, end to end, cut where the room beside it changes: at the middle of the wall between two rooms."""
    out = []
    for w in (w for w in m.walls.values() if w.storey == st and w.external):
        sides = sorted((*sorted(max(0.0, min(w.length, _along(w, p))) for p in (e.start, e.end)), r.id)
                       for r in m.rooms.values() if r.storey == st for loop in r.loops for e in loop if (e.kind, e.id) == ("wall", w.id))
        cuts, now = [], 0.0
        for a, b, room in sides:                              # a room's side, and before it what no room stands beside
            if b <= now:
                continue
            if a - now >= LEAST_M:
                cuts.append([now, a, None])
            cuts.append([max(a, now), b, room])
            now = b
        if w.length - now >= LEAST_M or not cuts:
            cuts.append([now, w.length, None])
        cuts[0][0], cuts[-1][1] = 0.0, w.length
        for x, y in pairwise(cuts):
            x[1] = y[0] = (x[1] + y[0]) / 2
        i = 0
        while i < len(cuts):                                  # one room again, or too short to stand alone: with its longer neighbour
            here = cuts[i]
            beside = [k for k in (i - 1, i + 1) if 0 <= k < len(cuts)]
            to = next((k for k in beside if cuts[k][2] == here[2]), None)
            if to is None and beside and here[1] - here[0] < LEAST_M:
                to = max(beside, key=lambda k: cuts[k][1] - cuts[k][0])
            if to is None:
                i += 1
                continue
            cuts[to][0], cuts[to][1] = min(cuts[to][0], here[0]), max(cuts[to][1], here[1])
            del cuts[i]
            i = 0
        out += [Stretch(w.id, *x) for x in cuts]
    return out


def to_look_at(m: BimModel, st: str) -> dict[str, dict]:
    """The stretches as the step saves and shows them: B1 ..., each by its two places on the plan, so that the other reading finds it too."""
    return {f"B{n}": {"from": point(m.walls[x.wall], x.start), "to": point(m.walls[x.wall], x.end)} for n, x in enumerate(stretches(m, st), 1)}


def hold(h: Held, r: Reading, low: str | None) -> None:
    """The saved looks of a storey, on the outside walls that stand there now. Every metre of them gets a word; what is not sure is `not said`, with its question,
    and so is what the BIM model does not take."""
    m, st = h.model, r.storey
    shift = pl.shift_down(m, st, low) if low else None
    if shift is not None:
        h.laid.add(st)
    rooms = {}
    for x in stretches(m, st):
        rooms.setdefault(x.wall, []).append(x)
    for w in (w for w in m.walls.values() if w.storey == st and w.external):
        for a, b, looks, name in _parts(w, r.behind.get("stretches") or {}):
            word, why = _said(m, r, w, a, b, looks, shift, low)
            room = max(rooms[w.id], key=lambda x: min(b, x.end) - max(a, x.start)).room
            saw = Source(r.sheet, r.page, "read by eye: two looks at what is behind the outside walls")
            if word != NOT_SAID:
                got = m.add_backing(BackingIn(w.id, a, b, word, saw, Basis.BY_EYE))
                if got.accepted:
                    continue
                h.refused.append(f"{st} {w.id}: {got.rule}: {got.message}")
                why = REFUSED.format(word if word == AIR else f"the {word}", got.message)
            q = h.note(st, "wall_behind", f"{b - a:.1f}", why, about=[i for i in (w.id, room) if i], who=name or "at {:.1f};{:.1f}".format(*point(w, (a + b) / 2)))
            m.add_backing(BackingIn(w.id, a, b, NOT_SAID, saw, Basis.MISSING, q))      # refused too: the question stands, and the metres stay in the outside wall


def _parts(w: Wall, saved: Mapping[str, dict]) -> list[tuple[float, float, tuple[str, ...], str]]:
    """The wall end to end in the looks' stretches: (from, to, the words, the look's name for it, which is the same in both readings). A gap or an end too short to matter goes to its neighbour; a longer one had no look."""
    met = []
    for name, x in saved.items():
        if not (x.get("from") and x.get("to")):
            continue                                          # half a stretch: its metres had no look
        line = tuple(map(tuple, (x["from"], x["to"])))
        d, u = g.sub(line[1], line[0]), g.sub(w.end, w.start)
        if abs(g.cross(d, u)) > ALONG * g.length(line) * w.length or max(g.distance_to_line(p, (w.start, w.end)) for p in line) > SAME_LINE_M:
            continue
        a, b = sorted(_along(w, p) for p in line)
        a, b = max(a, 0.0), min(b, w.length)
        if b - a > STEP_M:
            met.append((a, b, tuple(x.get("looks") or ()), name))
    out, now = [], 0.0
    for a, b, looks, name in sorted(met):
        if a - now >= LEAST_M:
            out.append([now, a, (), ""])
        elif out:
            if now - a >= LEAST_M and looks != out[-1][2]:    # two saved stretches lie over each other, in other words
                out[-1][2] = AIR, ROOF                        # as two looks that differ: asked
            out[-1][1] = a = max(now, a)
        else:
            a = 0.0
        if b > a:
            out.append([a, b, looks, name])
            now = b
    if w.length - now >= LEAST_M or not out:
        out.append([now, w.length, (), ""])
    out[-1][1] = w.length
    return [tuple(x) for x in out]


def _said(m: BimModel, r: Reading, w: Wall, a: float, b: float, looks: Sequence[str], shift, low: str) -> tuple[str, str]:
    """The word held for a stretch, and for one not said why."""
    if not looks:
        return NOT_SAID, NO_LOOK
    if len(looks) != 2 or UNSURE in looks:                    # one look is no two
        return NOT_SAID, UNSEEN if UNSURE in looks else NO_LOOK
    if not WORDS.issuperset(looks):
        return NOT_SAID, NO_WORD
    if looks[0] != looks[1]:
        return NOT_SAID, DISAGREE
    glass = _has_window(m, r, w, a, b)
    if looks[0] == ROOF:
        if glass:
            return NOT_SAID, WINDOW
        if shift and _most(m, w, a, b, lambda p: _off(m, low, p, shift, w) <= OVER_M):
            return NOT_SAID, OVER
    elif shift and not glass and b - a >= LONG_M and _most(m, w, a, b, lambda p: _off(m, low, p, shift) > IN_M and _over_room(m, w, p, shift, low)):
        return NOT_SAID, SET_IN
    return looks[0], ""


def _has_window(m: BimModel, r: Reading, w: Wall, a: float, b: float) -> bool:
    """A window held in the stretch, or found there and not held."""
    if any(o.kind == "window" and o.wall == w.id and o.offset.number < b and o.offset.number + (o.width.number or 0.0) > a for o in m.openings.values()):
        return True
    found = [x["at"] for x in ((*r.openings["openings"], *r.openings["not_held"]) if r.openings else ()) if "window" in (x.get("kind"), x.get("what"))]
    return any(a <= _along(w, p) <= b and g.distance_to_line(tuple(p), (w.start, w.end)) <= w.thickness / 2 + pl.BESIDE_M for p in found)


def _most(m: BimModel, w: Wall, a: float, b: float, is_so) -> bool:
    n = max(1, round((b - a) / STEP_M))
    return 2 * sum(is_so(point(w, a + (b - a) * (i + 0.5) / n)) for i in range(n)) > n


def _off(m: BimModel, low: str, p, shift, like: Wall | None = None) -> float:
    """How far a place stands from the nearest outside wall of the storey below, middle to middle. `like`: of those that run as this wall does."""
    at = p[0] + shift[0], p[1] + shift[1]
    return min((g.distance_to_segment(at, (x.start, x.end)) for x in m.walls.values() if x.storey == low and x.external
                and (like is None or abs(g.cross(g.sub(x.end, x.start), g.sub(like.end, like.start))) <= ALONG * x.length * like.length)), default=float("inf"))


def _over_room(m: BimModel, w: Wall, p, shift, low: str) -> bool:
    """Whether just past the wall's outer side the storey below has a room. Which side that is the rooms of its own storey say; both or none: not known."""
    u = tuple(c / w.length for c in g.sub(w.end, w.start))
    far = w.thickness / 2 + pl.BESIDE_M
    sides = [(p[0] - u[1] * k, p[1] + u[0] * k) for k in (far, -far)]
    out = [x for x in sides if not any(g.point_in(x, r.points) for r in m.rooms.values() if r.storey == w.storey)]
    return len(out) == 1 and bool(pl.under(m, shift, low, at=out[0]))


__all__ = ["AIR", "NOT_SAID", "ROOF", "UNSURE", "WORDS", "Stretch", "hold", "point", "stretches", "to_look_at"]
