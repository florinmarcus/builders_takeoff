"""The code around the drawing expert (design: architecture/design/bim-reader.md, "The drawing expert labels every
candidate"): tiles and the candidate list before it answers; checks, the checker's ids and the measuring after.

Our code calls no model API (rule 5): the drawing expert and the checker run inside a Claude session, read the tiles
this module writes (outside git) and give back an answer as JSON; `apply_answers` reads it. Needs PyMuPDF.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path

from bim.bimmodel import BimModel
from bim.reader.labels import (
    OUTSIDE,
    check_answer,
    disagreements,
    doubtful,
    questions_of,
    sample_ids,
)
from bim.reader.offer import Trace, offer_found
from bim.reader.outline import BuildingOutline
from bim.reader.scale import scale_of
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors
from bim.reader.wall_faces import candidates_of

TILE_MM, OVERLAP_MM, MARGIN_MM = 160.0, 40.0, 20.0
DPI = 150
PT_PER_MM = 72 / 25.4
COLOURS = ((0.85, 0.1, 0.1), (0.1, 0.45, 0.9), (0.1, 0.65, 0.2), (0.85, 0.45, 0.0), (0.6, 0.1, 0.75), (0.0, 0.6, 0.6))
LINE_PT, TEXT_PT = 0.6, 5.0
SETTLE_MAX = 4                         # disagreements code tries in all combinations (2^4 = 16 measurements)


@dataclass
class Prepared:
    ids: list[str]
    tiles: list[dict]
    check_ids: list[str]               # the sample (every fifth id); doubtful ones are added after the expert answers
    problem: str | None = None


@dataclass
class ExpertResult:
    problems: list[str] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)
    outside: list[str] = field(default_factory=list)
    disagree: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)
    questions: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    settled_by_code: list[str] = field(default_factory=list)   # disagreements only one label could close
    accepted: int = 0
    closed: bool = False
    ask_again: dict | None = None      # the refused close, to ask the drawing expert again
    ask_expert: dict | None = None     # disagreements code could not settle: ids, the checker's labels, why
    model: BimModel | None = None      # the BIM model the outside walls were offered to (walls, questions)


def _paper(p: tuple[float, float], scale: int) -> tuple[float, float]:
    return (p[0] * 1000.0 / scale, -p[1] * 1000.0 / scale)


def prepare_sheet(pdf: Path, storey: str, out: Path, outline: BuildingOutline | None = None) -> Prepared:
    """Write the candidate list, a marked copy of the page and the tile pairs (left untouched, right numbered), one
    candidate per side of the given `outline` (kept beside them as outline.json, for `apply_answers`)."""
    import pymupdf
    out = Path(out)
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    vec = read_vectors(Path(pdf))
    if outline is not None:
        (out / "outline.json").write_text(json.dumps({"points": [list(p) for p in outline.points],
                                                      "source": outline.source}, indent=1) + "\n")
    found = candidates_of(vec, storey, pixels=read_pixels(Path(pdf), scale=scale_of(vec.texts)[0]), outline=outline)
    (out / "habits.json").write_text(json.dumps({"habits": [e.trace() for e in found.habits],
                                                 "hashes": found.hashes}, indent=1, sort_keys=True) + "\n")
    if found.problem:
        (out / "candidates.json").write_text("[]\n")
        (out / "tiles.json").write_text("[]\n")
        return Prepared([], [], [], found.problem)
    scale = found.scale
    cands = []
    faces = {c.id: c for c in found.candidates}
    for cid, e in found.externals:
        b, c = e.band, faces[cid]
        mid = [((o[0] + i[0]) / 2, (o[1] + i[1]) / 2) for o, i in zip(c.outer, c.inner)]   # this side's own stretch
        axis = [_paper(q, scale) for q in mid]
        poly = [c.outer[0], c.outer[1], c.inner[1], c.inner[0]]
        cands.append({"id": cid, "axis_mm": [[round(v, 3) for v in q] for q in axis],
                      "thickness": round(b.thickness, 4), "finders": len(b.finders),
                      "poly": [[round(v, 4) for v in q] for q in poly]})
    (out / "candidates.json").write_text(json.dumps(cands, indent=1) + "\n")
    src = pymupdf.open(pdf)
    turn = src[0].rotation_matrix          # the page's own frame (where its lines are) to the frame it is shown in
    rect = src[0].cropbox                  # the page's own frame: a turned page's lines come back unturned
    w_mm, h_mm = rect.width / PT_PER_MM, rect.height / PT_PER_MM
    xs = [q[0] for c in cands for q in c["axis_mm"]]
    ys = [q[1] for c in cands for q in c["axis_mm"]]
    bx0, by0 = max(0.0, min(xs) - MARGIN_MM), max(0.0, min(ys) - MARGIN_MM)
    bx1, by1 = min(w_mm, max(xs) + MARGIN_MM), min(h_mm, max(ys) + MARGIN_MM)
    boxes = [(x, y, min(x + TILE_MM, w_mm), min(y + TILE_MM, h_mm))
             for y in _starts(by0, by1) for x in _starts(bx0, bx1)]
    marked = pymupdf.open(pdf)
    page = marked[0]
    colour = {c["id"]: COLOURS[k % len(COLOURS)] for k, c in enumerate(cands)}
    for c in cands:
        (x0, y0), (x1, y1) = c["axis_mm"]
        page.draw_line(pymupdf.Point(x0 * PT_PER_MM, y0 * PT_PER_MM), pymupdf.Point(x1 * PT_PER_MM, y1 * PT_PER_MM),
                       color=colour[c["id"]], width=LINE_PT)
    tiles = []
    for n, box in enumerate(boxes, start=1):
        ids = []
        for c in cands:
            part = _inside_part(c["axis_mm"], box)
            if part is None:
                continue
            ids.append(c["id"])
            at = pymupdf.Point(part[0] * PT_PER_MM + 1.5, part[1] * PT_PER_MM - 1.5)
            page.insert_text(at, c["id"][1:], fontsize=TEXT_PT, color=colour[c["id"]], rotate=page.rotation)
        tid = f"t{n:02d}"
        tiles.append({"id": tid, "box_mm": [round(v, 3) for v in box], "ids": ids,
                      "left": f"tiles/{tid}_left.png", "right": f"tiles/{tid}_right.png"})
    marked.save(out / "marked.pdf")
    marked = pymupdf.open(out / "marked.pdf")
    for t in tiles:
        clip = pymupdf.Rect(*(v * PT_PER_MM for v in t["box_mm"])) * turn   # cut where the lines are, as shown
        src[0].get_pixmap(dpi=DPI, clip=clip).save(out / t["left"])
        marked[0].get_pixmap(dpi=DPI, clip=clip).save(out / t["right"])
    (out / "tiles.json").write_text(json.dumps(tiles, indent=1) + "\n")
    ids = [c["id"] for c in cands]
    return Prepared(ids, tiles, sample_ids(ids))


def _starts(lo: float, hi: float) -> list[float]:
    """Tile starts from lo, a step of the tile less its overlap, until a tile reaches hi."""
    out = [lo]
    while out[-1] + TILE_MM < hi:
        out.append(out[-1] + TILE_MM - OVERLAP_MM)
    return out


def _inside_part(axis: list, box: tuple, n: int = 100) -> tuple[float, float] | None:
    """The middle of the part of the axis inside the box (n + 1 points along it), or None when no point is."""
    (x0, y0), (x1, y1) = axis
    pts = [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
    inside = [p for p in pts if box[0] + 2 <= p[0] <= box[2] - 2 and box[1] + 2 <= p[1] <= box[3] - 2]
    if not inside:
        return None
    a, b = inside[0], inside[-1]
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def _load(out: Path) -> tuple[list[dict], list[str]]:
    cands = json.loads((Path(out) / "candidates.json").read_text())
    tiles = [t["id"] for t in json.loads((Path(out) / "tiles.json").read_text())]
    return cands, tiles


def check_ids_for(out: Path, expert_answer) -> tuple[list[str], list[str]]:
    """(ids the fresh checker must label, problems): the sample and every doubtful id, once the expert answered."""
    cands, tiles = _load(out)
    ids = [c["id"] for c in cands]
    got = check_answer(expert_answer, ids, tiles)
    if got.problems:
        return [], got.problems
    info = {c["id"]: c for c in cands}
    need = set(sample_ids(ids)) | doubtful(got.labels, info)
    return sorted(need, key=lambda i: int(i[1:])), []


def _measure(page, storey: str, outside: set[str], trace: Trace, model: BimModel | None = None
             ) -> tuple[int, bool, dict | None]:
    """Measure and offer only `outside`: (walls accepted, storey closed, the close's refusal or None)."""
    model = model or BimModel()
    vec, pixels, outline = page
    found = candidates_of(vec, storey, only=outside, pixels=pixels, outline=outline)
    outcomes, _, closed = offer_found(model, found, storey, trace)
    close = next((x["answer"] for x in reversed(trace.lines) if x["step"] == "close"), None)
    return sum(o.id is not None for o in outcomes), closed, (None if closed else close)


def checker_tiles(out: Path, need: list[str]) -> dict[str, list[str]]:
    """{tile id: the ids the drawing checker labels on it}: each id in the first tile that shows it."""
    tiles = json.loads((Path(out) / "tiles.json").read_text())
    got: dict[str, list[str]] = {}
    for i in need:
        t = next((t for t in tiles if i in t["ids"]), None)
        if t is None:                   # fail closed: an id the checker cannot see must never pass unchecked
            raise ValueError(f"{i}: no tile shows this id, so the drawing checker cannot label it")
        got.setdefault(t["id"], []).append(i)
    return got


def apply_answers(pdf: Path, storey: str, out: Path, expert_answer, checker, trace_path: Path | None = None,
                  run: str = "expert", final_round: bool = True) -> ExpertResult:
    """Check the answers; settle each disagreement in order (code tries both labels; else the drawing expert looks
    again, returned in `ask_expert`; else, in the final round, a question); measure and offer the outside walls."""
    cands, tiles = _load(out)
    ids = [c["id"] for c in cands]
    res = ExpertResult()
    got = check_answer(expert_answer, ids, tiles)
    if got.problems:
        res.problems = got.problems
        return res
    need, _ = check_ids_for(out, expert_answer)
    if isinstance(checker, str):
        try:
            checker = json.loads(checker)
        except ValueError:
            pass                        # check_answer refuses it with the reason
    if isinstance(checker, dict) and isinstance(checker.get("labels"), dict):
        # an id checked in an earlier round may no longer be doubtful once the expert changes a label: keep only the
        # ids needed now; an id the job does not have is still refused
        lab = checker["labels"]
        unknown = [i for i in lab if i not in ids]
        checker = {**checker, "labels": {i: v for i, v in lab.items() if i in need or i in unknown}}
    chk = check_answer(checker, need, tiles)
    if chk.problems:
        res.problems = [f"checker: {p}" for p in chk.problems]
        return res
    res.labels, res.missed = got.labels, got.missed
    res.disagree = disagreements(got.labels, chk.labels)
    vec = read_vectors(Path(pdf))
    given = Path(out) / "outline.json"
    outline = BuildingOutline.load(given) if given.exists() else None
    page = (vec, read_pixels(Path(pdf), scale=scale_of(vec.texts)[0]), outline)   # vectors, pictures, the outline
    base = {i for i in ids if got.labels.get(i) == OUTSIDE and i not in res.disagree}
    unsettled = list(res.disagree)
    if 0 < len(unsettled) <= SETTLE_MAX:
        closing = []
        for combo in product(*[(got.labels[i], chk.labels[i]) for i in unsettled]):
            pick = base | {i for i, v in zip(unsettled, combo) if v == OUTSIDE}
            if _measure(page, storey, pick, Trace("try"))[1]:
                closing.append(dict(zip(unsettled, combo)))
        if len(closing) == 1:
            res.settled_by_code = list(unsettled)
            for i, v in closing[0].items():
                res.labels[i] = v
                if v == OUTSIDE:
                    base.add(i)
            unsettled = []
    res.outside = sorted(base, key=lambda i: int(i[1:]))
    if unsettled and not final_round:
        res.ask_expert = {"ids": unsettled, "checker": {i: chk.labels[i] for i in unsettled},
                          "why": "the checker labels these differently, and code could not tell which label lets "
                                 "the storey close"}
    trace = Trace(run)
    trace.add("labels", labels=res.labels, missed=got.missed, checked=chk.labels, disagree=res.disagree,
              settled_by_code=res.settled_by_code, unsettled=unsettled)
    model_q = questions_of(unsettled if final_round else [], res.missed)
    model = res.model = BimModel()
    for cause, qids in model_q:
        model.ask(cause, storey, qids)
        trace.add("question", cause=cause, storey=storey, elements=list(qids))
        res.questions.append((cause, qids))
    if res.outside:
        res.accepted, res.closed, close = _measure(page, storey, set(res.outside), trace, model)
        if not res.closed and close is not None:
            res.ask_again = close
    if trace_path is not None:
        trace.write(Path(trace_path))
    return res


__all__ = ["ExpertResult", "Prepared", "apply_answers", "check_ids_for", "prepare_sheet"]
