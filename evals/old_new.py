"""A try, no product code (W1.521, issue 372): does the plan of a floor as it is now, laid over the new plan, tell the walls that stand from the new ones?
Design: architecture/design/evals.md, "Old or new". Code alone finds and measures; the AI is not asked.
The rule is the product's own since W1.529 (`bim/reader/job/old_plan.py`): here is only what a try needs beside it, the files of a run, what was taken out, and the counts.

    uv run --group bim python -m evals.old_new P-036=RUN ... --old OLD.json --out FOLDER

RUN: a run that is done, as `proto/w1451/run.py` leaves it; it is only read. OLD.json: {"P-036": {"Ground floor": {"file": PDF, "page": 1, "box_mm": [left, top,
right, bottom], "scale": 100}}}; the page may be left out only where the file has one; the scale only where it is the new plan's. What is printed holds ids,
floors, counts and metres. rows.json under --out holds the layout of real drawings: outside every checkout."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bim.bimmodel import elements
    from bim.bimmodel.elements import Line, Pt
    from bim.reader.job.old_plan import Fit
    from bim.reader.job.plan_lines import Lines

ROOT = Path(__file__).resolve().parents[1]
STANDS, NEW, UNCLEAR = "stands", "new", "not clear"                      # the words of `bim/bimmodel/wall_parts.py`; a test holds them together
MANY = 0.05                               # a floor is named where more of its called metres took their state from a neighbour
@dataclass(frozen=True)
class Wall:
    id: str
    faces: tuple[Line, Line]
    external: bool = False

    @property
    def length(self) -> float:
        return sum(math.dist(*f) for f in self.faces) / 2

    def held(self) -> elements.Wall:
        """As the BIM model holds it: both faces run one way, and the middle between them."""
        from bim.bimmodel import Basis, Source
        from bim.bimmodel.elements import Wall as Held
        (a, b), (c, d) = self.faces
        if math.dist(a, c) + math.dist(b, d) > math.dist(a, d) + math.dist(b, c):
            c, d = d, c
        ends = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in ((a, c), (b, d))]
        return Held(self.id, "", *ends, 0.0, self.external, Source("a run", 1, ""), Basis.SCALED, None, face_a=(a, b), face_b=(c, d))

    def places(self) -> Iterator[tuple[float, tuple[Pt, Pt]]]:
        """Along the wall: how many metres each place stands for, and its point on either face."""
        from bim.reader.job import old_plan as rule
        for share, both in rule.along_wall(w := self.held(), rule.STEP_M):
            yield share * w.length, tuple(p for p, _ in both)


# ---- what each wall is ---------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Piece:
    wall: str
    external: bool
    state: str
    metres: float
    lent: float                           # of them, those that took the state from a neighbour
    line: Line                            # along its middle, on the new plan, metres


def judge(wall: Wall, at: Fit, new: Lines, old: Lines) -> list[Piece]:
    """Piece by piece along the wall, by the product's own rule. `lent`: where the place itself says another thing than the piece it is in, as an opening does."""
    from bim.reader.job import old_plan as rule
    w = wall.held()
    each, far = [], 0.0
    for share, both in rule.along_wall(w, rule.STEP_M):
        each.append((far + share * w.length / 2, share * w.length, rule.state_at(both, at, new, old)))
        far += share * w.length

    def on(x: float) -> Pt:
        return tuple(a + (b - a) * x / w.length for a, b in zip(w.start, w.end, strict=True))
    out = []
    for x in rule.judge(w, at, new, old):
        its = [(m, state) for mid, m, state in each if x.start <= mid < x.end]
        lent = sum(m for m, state in its if state != x.state) if x.state != UNCLEAR or any(state == UNCLEAR for _, state in its) else 0.0          # a door between old and new took nothing
        out.append(Piece(wall.id, wall.external, x.state, round(x.end - x.start, 3), round(lent, 3), (on(x.start), on(x.end))))
    return out


def taken_out(strips: Sequence[Wall], at: Fit, new: Lines, old: Lines) -> float:
    """Metres of what may be a wall on the old plan, where the new one draws neither face. Not proved: nobody was asked whether it is a wall."""
    from bim.reader.job.plan_lines import unit, way
    u, total, counted = unit(-at.turn), 0.0, []
    for w in sorted(strips, key=lambda w: -w.length):         # one wall may be found twice, as a leaf and as a whole: the longest counts
        for n, pts in w.places():
            back = [(x * u[0] - y * u[1], x * u[1] + y * u[0]) for x, y in ((p[0] - at.move[0], p[1] - at.move[1]) for p in pts)]
            is_drawn = all(old.off(p, way(*f)) is not None for p, f in zip(pts, w.faces, strict=True))          # no door stood there
            if is_drawn and not any(_covers(c, pts) for c in counted) and all(new.off(p, way(*f) - at.turn) is None for p, f in zip(back, w.faces, strict=True)):
                total += n
        counted.append(w)
    return total


def _covers(w: Wall, pts: tuple[Pt, Pt]) -> bool:
    """Whether this strip lies over a place of another one that runs the same way: the two are one wall."""
    from bim.reader.job.plan_lines import TURNED, across, along, apart, unit, way
    (a, b), (c, _) = w.faces
    u, its_way = unit(way(a, b)), (way(*pts) - 90) % 180
    t, sides, its = sorted((along(u, a), along(u, b))), sorted((across(u, a), across(u, c))), sorted(across(u, p) for p in pts)
    return apart(way(a, b), its_way) <= TURNED and t[0] <= along(u, pts[0]) <= t[1] and min(sides[1], its[1]) > max(sides[0], its[0])


# ---- the files -----------------------------------------------------------------------------------------------------------------------------------

@dataclass
class Floor:
    house: str
    floor: str
    why_not: str = ""
    fit: Fit | None = None
    held_m: float = 0.0
    out_m: float = 0.0
    tried: bool = True
    pieces: list[Piece] = field(default_factory=list)

    @property
    def lent(self) -> float:
        return sum(p.lent for p in self.pieces)

    def metres(self, state: str) -> float:
        return sum(p.metres for p in self.pieces if p.state == state) if not self.why_not else self.held_m if state == UNCLEAR else 0.0


def sheet(pdf: Path, page: int, box: Sequence[float], scale: float) -> tuple[Lines, list[Wall]]:
    """All lines in a plan's box, in metres with y up, as the list has its walls; and what the finders take for walls there."""
    import pymupdf

    from bim.reader.floor.find import candidates
    from bim.reader.floor.texts import displayed
    from bim.reader.job.plan_lines import Lines, inside
    from bim.reader.sheet_vectors import read_vectors
    # the page as a file of its own, as the finders look at a file's first page; in the machine's folder for passing files, and gone after
    with tempfile.TemporaryDirectory(prefix="bt-old-") as tmp, pymupdf.open(pdf) as whole:
        whole.select([page - 1])
        whole.save(one := Path(tmp) / "page.pdf")
        vec = read_vectors(one, 0)
        with pymupdf.open(one) as doc:
            show = displayed(doc[0])
        found = candidates(one, vec, scale)
        k = scale / 1000

        def line(a: Pt, b: Pt) -> Line | None:
            part = inside(show(a), show(b), box)
            return ((part[0][0] * k, -part[0][1] * k), (part[1][0] * k, -part[1][1] * k)) if part else None
        edges = [(s.a, s.b) for s in vec.segments] + [x for o in vec.outlines for x in pairwise((*o.corners, o.corners[0]))]
        strips = [(line(*c.face_a), line(*c.face_b)) for c in found]
        return Lines([x for e in edges if (x := line(*e))]), [Wall("", (a, b)) for a, b in strips if a and b]


def slug(name: str) -> str:
    """As `bim/run/run.py` names a floor's folder."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "floor"


def held(run: Path, floor: str) -> list[Wall]:
    return [Wall(i, tuple(tuple(map(tuple, f)) for f in w["faces"]), w["external"]) for p in sorted((run / "list").rglob("list.json"))
            for i, w in json.loads(p.read_text(encoding="utf-8"))["walls"].items() if w["storey"] == floor]


def lay(house: str, run: Path, floor: str, old: dict | None) -> Floor:
    out = Floor(house, floor)
    if not list((run / "list").rglob("list.json")):
        out.why_not, out.tried = f"stopped: {house}'s run holds no list", False
        return out
    walls = held(run, floor)
    out.held_m = sum(w.length for w in walls)
    readings = [p.parent for p in (run / "floors" / slug(floor)).glob("*/config.json")]
    out.why_not = "no wall is held on it" if not walls else "no old sheet was named for it" if not old else f"{len(readings)} readings of it stand in the run" if len(readings) != 1 else ""
    if out.why_not:
        out.tried = not walls
        return out
    cfg, scale = json.loads((readings[0] / "config.json").read_text(encoding="utf-8")), json.loads((readings[0] / "steps.json").read_text(encoding="utf-8"))["scale"]
    new, _ = sheet(readings[0] / "plan.pdf", 1, cfg["plan_box_mm"], scale)
    was, strips = sheet(Path(old["file"]), old["page"], old["box_mm"], old.get("scale") or scale)
    return laid(out, walls, new, was, strips)


def laid(out: Floor, walls: Sequence[Wall], new: Lines, was: Lines, strips: Sequence[Wall]) -> Floor:
    from bim.reader.job import old_plan as rule
    got = rule.lay([w.held() for w in walls], new, was)
    out.fit, out.why_not = got.fit, got.why_not
    if out.fit and not out.why_not:
        out.pieces = [p for w in walls for p in judge(w, out.fit, new, was)]
        out.out_m = taken_out(strips, out.fit, new, was)
    return out


# ---- what is said --------------------------------------------------------------------------------------------------------------------------------

def report(floors: Sequence[Floor]) -> list[str]:
    """Ids, floors, counts and metres, no place. A floor that does not fit has all its metres "not clear"."""
    out = ["| House | Floor | Fits | Walls on it | Off, mm | Held, m | Stands | New | Not clear | From a neighbour | Taken out, not proved |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    number: dict[str, int] = defaultdict(int)
    many = []
    for x in floors:
        number[x.house] += 1
        told = f"{x.fit.share:.0%} | {x.fit.off_m * 1000:.0f}" if x.fit else "- | -"
        out.append(f"| {x.house} | floor {number[x.house]} | {'no: ' + x.why_not if x.why_not else 'yes'} | {told} | {x.held_m:.1f} | {x.metres(STANDS):.1f} | {x.metres(NEW):.1f} | {x.metres(UNCLEAR):.1f} | "
                   f"{x.lent:.1f} | {'-' if x.why_not else f'{x.out_m:.1f}'} |")
        if sum(p.lent for p in x.pieces if p.state != UNCLEAR) > MANY * (x.metres(STANDS) + x.metres(NEW)):
            many.append(f"{x.house} floor {number[x.house]}")
    tried = [x for x in floors if x.tried]
    every, unclear, fits = sum(x.held_m for x in tried), sum(x.metres(UNCLEAR) for x in tried), sum(not x.why_not for x in tried)
    share = f"{unclear:.1f} of {every:.1f} m held, {unclear / every if every else 1:.0%}"
    out += ["", f"{len(tried)} of {len(floors)} floors tried."]
    if len(tried) == len(floors):
        out += [f"The old plan fits on {fits} of {len(floors)} floors (mark: 9 of 11).", f"Not clear: {share} (mark: 25% at most).",
                "Whether what it calls \"stands\" or \"new\" is right, the scorer says (mark: 90%)."]
    else:
        out.append(f"Over fewer floors no mark is worked out. Of those tried it fits on {fits}, and not clear are {share}.")
    return out + ([f"More than {MANY:.0%} of what is called took its state from a neighbour: {', '.join(many)}."] if many else []) + ["It proves nothing for a new job."]


def _paged(floor: str, old: dict) -> dict:
    """The old sheet with its page. One of several has to be named: another floor of the same house fits as well, and nothing would tell."""
    import pymupdf
    with pymupdf.open(old["file"]) as pdf:
        n = len(pdf)
    page = old.get("page", 1 if n == 1 else None)
    if page not in range(1, n + 1):
        raise SystemExit(f"Stopped: {floor}: its old sheet has {n} pages, and {'none is named' if page is None else f'{page} is none of them'}. Add \"page\" in --old.")
    return {**old, "page": page}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lays the plan of a floor as it is now over the new one, and says which held walls are on both.")
    ap.add_argument("houses", nargs="+", metavar="ID=RUN")
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    out = a.out.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        raise SystemExit("Stopped: --out must be outside every checkout. It will hold the layout of real drawings.")
    if (out / "rows.json").exists():
        raise SystemExit("Stopped: there are rows in --out already, and every run is kept. Give a new folder.")
    houses, old = dict(x.partition("=")[::2] for x in a.houses), json.loads(a.old.read_text(encoding="utf-8"))
    if len(houses) < len(a.houses):
        raise SystemExit("Stopped: a house is named twice, and only one of the two would be tried.")
    if bad := [h for h in houses if not re.fullmatch(r"[A-Z]-\d{3}", h)]:
        raise SystemExit(f"Stopped: {len(bad)} houses have no id like P-036. An id is printed, so it is never a name.")
    named = []
    for h, run in houses.items():
        names = [f["name"] for f in json.loads((Path(run) / "gate1" / "answer.json").read_text(encoding="utf-8"))["floors"]]
        if lost := set(old.get(h, {})) - set(names):
            raise SystemExit(f"Stopped: {len(lost)} floors of {h} in --old are no floors of its run.")
        named += [(h, run, n, _paged(f"{h}, floor {k}", old[h][n]) if old.get(h, {}).get(n) else None) for k, n in enumerate(names, 1)]
    floors = [lay(h, Path(run), n, sheet_) for h, run, n, sheet_ in named]
    out.mkdir(parents=True, exist_ok=True)
    (out / "rows.json").write_text(json.dumps([asdict(x) for x in floors], indent=1), encoding="utf-8")
    print("\n".join(report(floors)))
    return int(not all(x.tried for x in floors))


if __name__ == "__main__":
    sys.exit(main())
