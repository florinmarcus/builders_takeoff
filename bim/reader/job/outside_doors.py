"""One set of outside doors from two looks (W1.447; design: architecture/design/bim-reader-job.md, "One set of outside doors"). The windows' step finds a door by its jambs, the doors'
step by its swing and its tag. Overlapping in one wall they are one door; near and apart, both are told and asked. Plain geometry in metres, no AI."""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.doors import Host, point_on

KINDS = ("outside door", "garage door")     # what the windows' step calls a door in an outside wall
TOUCH_M = 0.05                               # two openings that share less only touch
NEAR_M = 0.5                                 # a door of one look alone, this near one of the other's, may be the same one
HAIR_M = 0.005                               # two openings of one step that share a jamb
REACH_M = 1.5                                # a tag stands by a door within this
OFF_M = 0.05                                 # a place this far off a wall's body is still in it: as the list has it

TAGGED, DOOR, WAY, BREAK, SAID, REFUSED = "tagged", "door", "open way", "break", "said", "refused"
HELD = (TAGGED, DOOR, WAY)                   # what the list holds already


@dataclass(frozen=True)
class Stand:
    """A place of the doors' step: the stretch of its wall, metres along the axis, and what became of it. `words`: what its look said, why it was refused, or what its schedule puts in doubt."""
    id: str
    kind: str
    wall: str
    start: float
    end: float
    mark: str | None = None
    wide: bool = True                        # its width is known
    words: str = ""
    high: float | None = None                # the height its schedule prints
    swings: int = 0                          # 1 where a door's swing is drawn, one leaf or a pair


@dataclass
class Joined:
    rows: list[dict] = field(default_factory=list)                   # to hand on beside the doors' step's own, in the shape of its rows
    gone: set[str] = field(default_factory=set)                      # its places that a row now stands for
    lines: list[Line] = field(default_factory=list)                  # where the doors added run, in their walls
    tags: set[int] = field(default_factory=set)                      # its tags at no door that a row now has, by their number in `loose`
    doubts: dict[str, list[str]] = field(default_factory=dict)       # more to ask about its own doors


def key(mark: str | None) -> str:
    """A tag without its signs: D-07 is D07."""
    return re.sub(r"[^A-Z0-9]", "", (mark or "").upper())


def join(look: Sequence[Mapping], hosts: Mapping[str, Host], outside: set[str], stands: Sequence[Stand], loose: Sequence[tuple[str, Pt, float | None]] = (), lone: Mapping[str, Pt] | None = None,
         prints: Mapping[str, int] | None = None) -> Joined:
    """`look`: the openings the windows' step saved. `outside`: the outside walls held. `loose`: the doors' step's tags at no door, with the width printed for each. `lone`: the doors it holds with no wall.
    `prints`: how often the plan prints each tag, by `key`."""
    out, rows, prints, at = Joined(), [], prints or {}, []
    for o in ({"width": [None, "missing"], "height": [None, "missing"], **o} for o in look if o["what"] in KINDS):          # one it could not hold has no size
        host = _wall(o, hosts, outside)
        span = _span(host, o) if host else (0.0, 0.0)
        here = [s for s in stands if _shared(host, span, hosts[s.wall], s) > TOUCH_M] if host else []
        blocked = host and "opening" not in o and not any(s.kind in HELD for s in here) and any(_over(host, o, x) > HAIR_M for x in look if "opening" in x)
        if host is None or blocked:                                  # refused there: never in the place of what that step holds, a window
            out.rows.append(_row(o, None, []))                       # the list tells it as lost; its own wall's number may be another wall here
            continue
        at.append((o, host, span, here))
    met = Counter(s.id for *_, here in at for s in here if s.kind in HELD)          # how many openings each door held stands under
    for o, host, span, here in at:
        held, why, mark, high = [s for s in here if s.kind in HELD], [], o["mark"], o["height"]
        if held and not (len(held) == 1 and met[held[0].id] == 1 and not held[0].wide):
            for s in held:                                           # theirs stands, with its tag and size
                if len(held) > 1:
                    _doubt(out, s.id, "our look at the outside walls sees one opening where two are held")
                if met[s.id] > 1:
                    _doubt(out, s.id, "our look at the outside walls sees more than one opening here")
                if s.kind == WAY:
                    _doubt(out, s.id, "our look at the outside walls sees a door here, not an open way")
            if mark and key(mark) not in {key(s.mark) for s in held}:
                _doubt(out, held[0].id, f"our look at the outside walls reads the tag {mark} here")
                out.tags |= {_print(host, span, mark, loose, prints, out.tags)} - {None}          # named there: the list must not hold it as a second door
            continue
        for s in here:
            if s.kind == SAID:
                why.append(f'our other look says "{s.words}"')
            elif s.kind == REFUSED:
                why.append(f"as our other look measures it, it could not be held: {s.words}")
            out.gone.add(s.id)
        if (n := sum(s.swings for s in here)) > 1:
            why.append(f"our other look sees {n} doors' swings here: is it one door")
        for s in (*held, *(s for s in here if s.kind == REFUSED and s.mark)):        # a tag of theirs with no width, or of a door it could not hold
            if s.kind == TAGGED or not mark:
                if mark and key(mark) != key(s.mark):
                    why.append(f"our look at the outside walls reads the tag {mark} here")
                mark = s.mark
                why += [s.words] if s.kind == TAGGED and s.words else []
                high = [s.high, "assumed"] if s.high and high[0] is None else high
            elif key(s.mark) != key(mark):
                why.append(f"our other look reads the tag {s.mark} here")
        rows.append(({**o, "height": high}, host, span, why, mark))
    alone = [s for s in stands if s.kind in HELD and s.id not in met and s.wall in outside]            # an inside door near by is another door
    used: set[str] = set()                                           # the tags of the rows made so far
    kept = {key(s.mark) for s in stands if s.kind in HELD and s.id not in out.gone and s.mark}
    for o, host, span, why, mark in sorted(rows, key=lambda x: key(x[4]) != key(x[0]["mark"])):          # those with a tag of their own first
        line = point_on(host, span[0]), point_on(host, span[1])
        for s in alone:
            other = point_on(hosts[s.wall], s.start), point_on(hosts[s.wall], s.end)
            if _apart(line, other) < NEAR_M:
                why.append("another door is held close beside it, found by our other look: are they one?")
                _doubt(out, s.id, "another door is held close beside it, found by our look at the outside walls: are they one?")
        if any(g.distance_to_segment(p, line) < NEAR_M for p in (lone or {}).values()):
            why.append("another door is held close beside it with no wall: are they one?")
        near = {n: _along(host, p) for n, (_, p, _) in enumerate(loose) if g.distance_to_segment(p, line) <= REACH_M}
        there = {n for n, x in near.items() if min(span[1], x + (wide := loose[n][2] or 0.0) / 2) - max(span[0], x - wide / 2) >= (TOUCH_M if wide else 0)}        # as the list would hold it, it is this opening
        its = {_print(host, span, mark, loose, prints, out.tags), _print(host, span, o["mark"], loose, prints, out.tags)} - {None}          # its tag's print, and that of the tag its question names
        others = sorted(there - its)
        if len(others) == 1 and not mark:
            mark = loose[others[0]][0]
        why += [f"the tag {loose[n][0]} stands by it, at no door our other look found: is it this one's?" for n in others]
        out.tags |= there | its
        out.lines.append(line)
        size, own = o, key(mark) == key(o["mark"])
        if key(mark) and key(mark) in (kept if own else kept | used) and prints.get(key(mark), 1) < 2:
            why.append(f"the plan prints the tag {mark} once, and it is given to another door")
            mark, size = None, {**o, "width": [o["drawn_m"], "scaled"], "height": [None, "missing"]}
        used.add(key(mark))
        if not mark:
            why += [f"the tag {loose[n][0]} stands close by, at no door our other look found: is it this one's?" for n in near if n not in there]
        out.rows.append(_row({**size, "mark": mark}, host.id, why))
    return out


def _print(host: Host, span: tuple[float, float], mark: str | None, loose: Sequence[tuple[str, Pt, float | None]], prints: Mapping[str, int], used: set[int]) -> int | None:
    """Which tag at no door is this opening's own print of its tag: one, the nearest within reach not used yet; wherever it stands, where the plan prints it once."""
    line = point_on(host, span[0]), point_on(host, span[1])
    same = [n for n, x in enumerate(loose) if key(mark) and key(x[0]) == key(mark)]
    near = [n for n in same if g.distance_to_segment(loose[n][1], line) <= REACH_M]
    return min(near or (same if prints.get(key(mark), 1) < 2 else []), key=lambda n: (n in used, abs(_along(host, loose[n][1]) - sum(span) / 2)), default=None)


def _row(o: Mapping, wall: str | None, more: Sequence[str]) -> dict:
    """A door in the shape the doors' step saves. Its own printed size stands; a width as drawn is assumed. All that is in doubt is one question."""
    printed = o["width"][1] == "schedule" and o["width"][0] is not None
    drawn = [] if printed else ["it was found by its two sides in the outside wall, " + ("" if o["mark"] else "we read no tag for it, ")
                                + f"and it is held {o['width'][0] or o['drawn_m']:.2f} m wide" + (" by what is printed" if o["width"][1] == "assumed" else " as drawn") + ". Is it an outside door, and not a window or a glazed front?"]
    why = [c.strip() for c in dict.fromkeys([*drawn, *more, *o["why"]])]
    sure = printed and not why
    width = [o["width"][0] or o["drawn_m"], "schedule" if sure else "assumed"]
    height = [o["height"][0], "missing" if o["height"][0] is None else "schedule" if sure else "assumed"]
    return {"id": f"look {o['id']}", "wall": wall, "at": list(o["at"]), "kind": "door", "what": o["what"], "how": "jambs", "outside": True, "leaf": "not said", "leaf_w": None, "leaf_h": None, "mark": o["mark"],
            "drawn_m": o["drawn_m"], "hole_w": width, "hole_h": height, "fire": "not said", "doubts": ["; ".join(c.rstrip("?. ") for c in why)] if why else [],
            "source": "place from the plan, by its two sides; " + ("size from the schedule by its tag" if o["width"][1] != "scaled" and o["width"][0] else "width as drawn")}


def _wall(o: Mapping, hosts: Mapping[str, Host], outside: set[str]) -> Host | None:
    """The outside wall held at its place: the one it was found in if that stands there, else the nearest. By place, as another reading numbers its walls anew."""
    at = tuple(o["at"])
    off = {i: d for i in outside if (d := g.distance_to_segment(at, hosts[i].axis) - _half(hosts[i])) <= OFF_M}
    return hosts[o["wall"] if o["wall"] in off else min(off, key=off.get)] if off else None


def _half(h: Host) -> float:
    return g.distance_to_line(h.face_a[0], h.face_b) / 2


def _span(h: Host, o: Mapping) -> tuple[float, float]:
    m = _along(h, tuple(o["at"]))
    return m - o["drawn_m"] / 2, m + o["drawn_m"] / 2


def _over(h: Host, o: Mapping, x: Mapping) -> float:
    """How much of the wall two openings of the windows' step both take; none where the other stands in another wall."""
    if g.distance_to_segment(tuple(x["at"]), h.axis) - _half(h) > OFF_M:
        return 0.0
    (a, b), (c, d) = _span(h, o), _span(h, x)
    return min(b, d) - max(a, c)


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
