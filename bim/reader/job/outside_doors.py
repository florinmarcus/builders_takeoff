"""One set of outside doors from two looks (W1.438; design: architecture/design/bim-reader-job.md, "One set of outside doors"). The windows' step finds a door by its jambs, the doors'
step by its swing and its tag. Overlapping in one wall they are one door; near and apart, both are told and asked. Plain geometry in metres, no AI."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.doors import Host, point_on

KINDS = ("outside door", "garage door")     # what the windows' step calls a door in an outside wall
TOUCH_M = 0.05                               # two openings that share less only touch
NEAR_M = 0.5                                 # a door of one look alone, this near one of the other's, may be the same one
REACH_M = 1.5                                # a tag stands by a door within this
OFF_M = 0.05                                 # a place this far off a wall's body is still in it: as the list has it

TAGGED, DOOR, WAY, BREAK, SAID, REFUSED = "tagged", "door", "open way", "break", "said", "refused"
HELD = (TAGGED, DOOR, WAY)                   # what the list holds already


@dataclass(frozen=True)
class Stand:
    """A place of the doors' step: the stretch of its wall, metres along the axis, and what became of it. `words`: what its look said, or why it was refused."""
    id: str
    kind: str
    wall: str
    start: float
    end: float
    mark: str | None = None
    wide: bool = True                        # its width is known
    words: str = ""


@dataclass
class Joined:
    rows: list[dict] = field(default_factory=list)                   # to hand on beside the doors' step's own, in the shape of its rows
    gone: set[str] = field(default_factory=set)                      # its places that a row now stands for
    tags: set[int] = field(default_factory=set)                      # its tags at no door that a row now has, by their number in `loose`
    doubts: dict[str, list[str]] = field(default_factory=dict)       # more to ask about its own doors


def key(mark: str | None) -> str:
    """A tag without its signs: D-07 is D07."""
    return re.sub(r"[^A-Z0-9]", "", (mark or "").upper())


def join(look: Sequence[Mapping], hosts: Mapping[str, Host], outside: set[str], stands: Sequence[Stand], loose: Sequence[tuple[str, Pt]] = (), lone: Mapping[str, Pt] | None = None,
         prints: Mapping[str, int] | None = None) -> Joined:
    """`look`: the openings the windows' step saved. `outside`: the outside walls held. `loose`: the doors' step's tags at no door. `lone`: the doors it holds with no wall.
    `prints`: how often the plan prints each tag, by `key`."""
    out, met, rows = Joined(), {}, []
    prints = prints or {}
    for o in ({"width": [None, "missing"], "height": [None, "missing"], **o} for o in look if o["what"] in KINDS):          # one it could not hold has no size
        host = _wall(o, hosts, outside)
        if host is None:
            out.rows.append(_row(o, None, []))                       # the list tells it as lost; its own wall's number may be another wall here
            continue
        middle = _along(host, tuple(o["at"]))
        span = middle - o["drawn_m"] / 2, middle + o["drawn_m"] / 2
        over = {s.id: share for s in stands if (share := _shared(host, span, hosts[s.wall], s)) > TOUCH_M}
        here = [s for s in stands if s.id in over]
        held = sorted((s for s in here if s.kind in HELD), key=lambda s: (not s.wide, -over[s.id]))
        if held and held[0].wide:
            for s in held:
                met.setdefault(s.id, []).append(o["id"])
                if len(held) > 1:
                    _doubt(out, s.id, "our look at the outside walls sees one opening where two are held")
            if held[0].kind == WAY:
                _doubt(out, held[0].id, "our look at the outside walls sees a door here, not an open way")
            continue
        why, mark = [], o["mark"]
        for s in here:
            if s.kind == SAID:
                why.append(f'our other look says "{s.words}"')
            elif s.kind == REFUSED:
                why.append(f"as our other look measures it, it could not be held: {s.words}")
            elif s.kind == TAGGED:                                   # no width there, or it would stand: its tag is ours
                mark = held[0].mark
            out.gone.add(s.id)
        rows.append((o, host, span, why, mark))
    for i, by in met.items():
        if len(by) > 1:
            _doubt(out, i, "our look at the outside walls sees more than one opening here")
    alone = [s for s in stands if s.kind in HELD and s.id not in met and s.id not in out.gone]
    kept = {key(s.mark) for s in stands if s.kind in HELD and s.id not in out.gone and s.mark}
    for o, host, span, why, mark in rows:
        line = point_on(host, span[0]), point_on(host, span[1])
        for s in alone:
            other = point_on(hosts[s.wall], s.start), point_on(hosts[s.wall], s.end)
            if _apart(line, other) < NEAR_M:
                why.append("another door is held close beside it, found by our other look: are they one?")
                _doubt(out, s.id, "another door is held close beside it, found by our look at the outside walls: are they one?")
        if any(g.distance_to_segment(p, line) < NEAR_M for p in (lone or {}).values()):
            why.append("another door is held close beside it with no wall: are they one?")
        size = o
        if key(mark) and key(mark) in kept and prints.get(key(mark), 1) < 2:
            why.append(f"the plan prints the tag {mark} once, and it is given to another door")
            mark, size = None, {**o, "width": [o["drawn_m"], "scaled"], "height": [None, "missing"]}
        for n, (m, p) in enumerate(loose):
            by = g.distance_to_segment(p, line) <= REACH_M
            if key(mark) and key(m) == key(mark) and (by or prints.get(key(mark), 1) < 2):
                out.tags.add(n)
            elif by and not key(mark):
                why.append(f"the tag {m} stands close by, at no door our other look found: is it this one's?")
        out.rows.append(_row({**size, "mark": mark}, host.id, why))
    return out


def _row(o: Mapping, wall: str | None, more: Sequence[str]) -> dict:
    """A door in the shape the doors' step saves. Its own printed size stands; a width as drawn is assumed. All that is in doubt is one question."""
    printed = o["width"][1] == "schedule" and o["width"][0] is not None
    drawn = [] if printed else ["it was found by its two sides in the outside wall, " + ("" if o["mark"] else "no tag is printed for it, ")
                                + f"and it is held {o['width'][0] or o['drawn_m']:.2f} m wide" + (" by what is printed" if o["width"][1] == "assumed" else " as drawn") + ". Is it an outside door, and not a window or a glazed front?"]
    why = [c.strip() for c in dict.fromkeys([*drawn, *more, *o["why"]])]
    sure = printed and not why
    width = [o["width"][0] or o["drawn_m"], "schedule" if sure else "assumed"]
    height = [o["height"][0], "missing" if o["height"][0] is None else "schedule" if sure else "assumed"]
    return {"id": f"look {o['id']}", "wall": wall, "at": list(o["at"]), "kind": "door", "what": o["what"], "how": "jambs", "outside": True, "leaf": "not said", "leaf_w": None, "leaf_h": None, "mark": o["mark"],
            "drawn_m": o["drawn_m"], "hole_w": width, "hole_h": height, "fire": "not said", "doubts": ["; ".join(c.rstrip("?. ") if n < len(why) - 1 else c.rstrip(". ") for n, c in enumerate(why))] if why else [],
            "source": "place from the plan, by its two sides; " + ("size from the schedule by its tag" if printed else "width as drawn")}


def _wall(o: Mapping, hosts: Mapping[str, Host], outside: set[str]) -> Host | None:
    """The outside wall held at its place: the one it was found in if that stands there, else the nearest. By place, as another reading numbers its walls anew."""
    at = tuple(o["at"])
    off = {i: d for i in outside if (d := g.distance_to_segment(at, hosts[i].axis) - _half(hosts[i])) <= OFF_M}
    return hosts[o["wall"] if o["wall"] in off else min(off, key=off.get)] if off else None


def _half(h: Host) -> float:
    return g.distance_to_line(h.face_a[0], h.face_b) / 2


def _along(h: Host, p: Pt) -> float:
    a, b = h.axis
    return g.dot(g.sub(p, a), g.sub(b, a)) / g.length(h.axis)


def _shared(host: Host, span: tuple[float, float], other: Host, s: Stand) -> float:
    """How much of the wall both stand in: the same wall, or one lying on it."""
    ends = [point_on(other, s.start), point_on(other, s.end)]
    if other.id != host.id and any(g.distance_to_line(p, host.axis) > _half(host) + OFF_M for p in ends):
        return 0.0
    lo, hi = sorted(_along(host, p) for p in ends)
    return min(span[1], hi) - max(span[0], lo)


def _apart(a: Line, b: Line) -> float:
    return min(*(g.distance_to_segment(p, b) for p in a), *(g.distance_to_segment(p, a) for p in b))


def _doubt(out: Joined, i: str, words: str) -> None:
    if words not in out.doubts.setdefault(i, []):
        out.doubts[i].append(words)


__all__ = ["BREAK", "DOOR", "HELD", "KINDS", "REFUSED", "SAID", "TAGGED", "WAY", "Joined", "Stand", "join", "key"]
