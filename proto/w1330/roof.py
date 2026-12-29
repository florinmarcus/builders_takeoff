"""Scratch (W1.330): a roof read by one AI session from pictures with line ids, then checked and measured by code.

    python proto/w1330/roof.py look  JOB.json OUT_DIR            # the pictures and lists the session sees
    python proto/w1330/roof.py check JOB.json ANSWER.json        # what to pick again; never a number of the building it can copy
    python proto/w1330/roof.py read  JOB.json ANSWER.json OUT    # what the BIM model then holds, as JSON
    python proto/w1330/roof.py show  JOB.json ANSWER.json OUT_DIR  # the picks on the plan, for the person asked "is this the roof?"

JOB.json: {"plan": {"pdf", "page", "box": [x0, y0, x1, y1] paper mm, "name", and where the sheet does not say "scale" or "scale_id", and "scale_sure": true to stay with it}, "sheets": [{"pdf", "page", "box" or null, "name"}]}. It, the pictures,
the answers and the numbers are a job's: outside git. Design: architecture/design/bim-reader-job.md, "Roofs". Scored by score.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bim.bimmodel import BimModel, Source  # noqa: E402
from bim.bimmodel import roof_quantities as qty  # noqa: E402
from bim.reader.job.level_sheet import LevelSheet, read_level_sheet  # noqa: E402
from bim.reader.job.pitches import Printed, SlopeLine, printed_pitches, read_pitch, slope_lines  # noqa: E402
from bim.reader.job.roof_lines import RoofLine, roof_lines  # noqa: E402
from bim.reader.job.roof_offer import IS_THIS, offer_roof  # noqa: E402
from bim.reader.job.roof_sides import loose_lines, read_picks  # noqa: E402
from bim.reader.job.scale_check import ROOF, drawing_scale  # noqa: E402

MM = 72 / 25.4
COLOURS = [(0.85, 0, 0), (0, 0.3, 0.9), (0, 0.5, 0.1), (0.7, 0, 0.7), (0.8, 0.4, 0)]


class Job:
    def __init__(self, path: Path) -> None:
        said = json.loads(path.read_text())
        self.said, plan = said, said["plan"]
        sheet = read_level_sheet(Path(plan["pdf"]), plan["page"], None, None, plan["name"])
        known = drawing_scale(plan["pdf"], plan["page"], tuple(plan["box"]), plan.get("scale"), plan.get("scale_id"), ROOF, plan.get("scale_sure") is True)
        self.scale, self.scale_how = known.scale, known.how
        self.plan = read_level_sheet(Path(plan["pdf"]), plan["page"], tuple(plan["box"]), None, plan["name"])
        self.lines: list[RoofLine] = roof_lines(self.plan.segments)
        self.sheets: list[LevelSheet] = [read_level_sheet(Path(s["pdf"]), s["page"], s.get("box") and tuple(s["box"]), None, s["name"]) for s in said["sheets"]]
        self.printed: list[Printed] = printed_pitches([sheet, *self.sheets])
        self.measured: list[SlopeLine] = slope_lines(self.sheets)
        if self.scale is None:
            raise SystemExit(f"the roof plan has no scale: {self.scale_how}")

    def read(self, answer: dict):
        picks = read_picks(answer, self.lines, self.scale)
        pitches = {p.name: read_pitch(p.pitch_ids, self.printed, self.measured) for p in picks.parts}
        model = BimModel()
        report = offer_roof(model, "roof", picks, pitches, Source(self.plan.drawing, self.plan.page, "the AI picked lines by id, code measured"))
        known = {x.id for x in (*self.printed, *self.measured)}
        wrong = [f"{p.name}: there is no pitch {i}" for p in picks.parts for i in p.pitch_ids if i not in known]
        return model, report, pitches, wrong, loose_lines(picks, self.lines, self.scale)


# ---- pictures ---------------------------------------------------------------------------------------------------

def draw(pdf: str, page: int, box, marks, out: Path, tiles: int, faint: float = 0.55) -> list[str]:
    """The sheet, faint, with each mark's line and id; whole, and cut in tiles."""
    import pymupdf
    pg = pymupdf.open(pdf)[page]
    doc = pymupdf.open()
    q = doc.new_page(width=pg.rect.width, height=pg.rect.height)
    q.insert_image(q.rect, pixmap=pg.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY))
    if marks:
        q.draw_rect(q.rect, color=None, fill=(1, 1, 1), fill_opacity=faint)
    for i, (label, a, b) in enumerate(marks):
        c, t = COLOURS[i % 5], 0.5 + ((i % 5) - 2) * 0.1
        p1, p2 = pymupdf.Point(a[0] * MM, a[1] * MM), pymupdf.Point(b[0] * MM, b[1] * MM)
        q.draw_line(p1, p2, color=c, width=0.9)
        at = p1 + (p2 - p1) * t
        wide = pymupdf.get_text_length(label, fontsize=6.5)
        q.draw_rect(pymupdf.Rect(at.x - 1, at.y - 6, at.x + wide + 1, at.y + 1.5), color=None, fill=(1, 1, 1), fill_opacity=0.75)
        q.insert_text(at, label, fontsize=6.5, color=c)
    x0, y0, x1, y1 = (v * MM for v in box)
    names = []

    def save(clip, name: str) -> None:
        q.get_pixmap(dpi=min(300, int(1800 * 72 / max(clip.width, clip.height))), clip=clip).save(out / name)
        names.append(name)
    stem = "ids" if marks else "clean"
    save(pymupdf.Rect(x0, y0, x1, y1), f"{stem}-whole.png")
    w, h = (x1 - x0) / tiles, (y1 - y0) / tiles
    for r in range(tiles if tiles > 1 else 0):
        for c in range(tiles):
            save(pymupdf.Rect(x0 + (c - 0.08) * w, y0 + (r - 0.08) * h, x0 + (c + 1.08) * w, y0 + (r + 1.08) * h) & q.rect, f"{stem}-row{r + 1}-col{c + 1}.png")
    return names


def look(job: Job, out: Path) -> None:
    def folder(name: str) -> Path:
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        return d
    def words(s: LevelSheet, box) -> list:
        return [(p.id, (p.item.box[0], p.item.box[3]), (p.item.box[2], p.item.box[3])) for p in job.printed
                if (p.sheet, p.page) == (s.drawing, s.page) and box[0] <= p.item.centre[0] <= box[2] and box[1] <= p.item.centre[1] <= box[3]]
    plan, d = job.said["plan"], folder("plan")
    draw(plan["pdf"], plan["page"], plan["box"], [], d, 1)
    draw(plan["pdf"], plan["page"], plan["box"], [(ln.id, ln.a, ln.b) for ln in job.lines if not ln.course] + words(job.plan, plan["box"]), d, 3)
    c = folder("plan-courses")
    draw(plan["pdf"], plan["page"], plan["box"], [(ln.id, ln.a, ln.b) for ln in job.lines if ln.course], c, 2)
    for said, s in zip(job.said["sheets"], job.sheets, strict=True):
        d = folder(f"sheet-{s.drawing}")
        draw(said["pdf"], said["page"], s.box, [], d, 2)
        draw(said["pdf"], said["page"], s.box, [(v.id, v.line.a, v.line.b) for v in job.measured if (v.sheet, v.page) == (s.drawing, s.page)] + words(s, s.box), d, 3)
    (out / "pitches.txt").write_text("\n".join(
        [f"{p.id}: {p.pitch:g} degrees, printed \"{p.item.text}\" on {p.sheet}, at {p.item.centre[0]:.0f}, {p.item.centre[1]:.0f} mm from the top left" for p in job.printed]
        + [f"{v.id}: a sloping line on {v.sheet}, {v.pitch:.1f} degrees, {v.line.length:.0f} mm long on paper" for v in job.measured]) + "\n")
    (out / "lines.txt").write_text("\n".join(
        f"{ln.id}: ({ln.a[0]:.0f}, {ln.a[1]:.0f}) to ({ln.b[0]:.0f}, {ln.b[1]:.0f}) mm from the top left of the sheet{', in a row of tiles' if ln.course else ''}" for ln in job.lines) + "\n")


# ---- numbers ----------------------------------------------------------------------------------------------------

def held(job: Job, answer: dict) -> dict:
    model, report, _, wrong, loose = job.read(answer)
    parts = {n: model.roof_parts[i] for n, i in report.held.items()}
    closed = "roof" in model.roofs and model.roofs["roof"].closed
    totals = qty.roof_totals(model, "roof") if closed else None

    def value(v) -> dict:
        return {"number": v.number, "basis": v.basis.value, "question": v.question}
    return {"problems": [*report.problems, *wrong], "loose": loose, "tiles": [ln.id for ln in job.lines if ln.course], "questions": {q.id: [q.cause, list(q.elements)] for q in model.questions.values()},
            "parts": {n: {"kind": p.kind, "on": p.on, "plan_m2": qty.slope_plan_area(model, p.id).number,
                          "true_m2": qty.slope_area(model, p.id).number if p.kind == "slope" else None, "pitch": value(p.pitch) if p.pitch else None,
                          "how": p.source.how, "corners": p.points} for n, p in parts.items()},
            "totals": totals and {"slope": value(totals.slope_area), "plan": value(totals.plan_area), "flat": value(totals.flat_area),
                                  "sides": {k: value(v) for k, v in totals.sides.items()}}}


def check(job: Job, answer: dict) -> None:
    """Rules broken and doubts, in words. No total is shown, so nobody tunes to one."""
    got = held(job, answer)
    for p in got["problems"]:
        print("PICK AGAIN:", p)
    asked = [(cause, ids) for cause, ids in got["questions"].values() if not cause.startswith(IS_THIS) or len(ids) > 1]      # a person is always asked, and what it says of gaps and refused parts is said above
    for cause, ids in asked:
        print("QUESTION:", IS_THIS if cause.startswith(IS_THIS) else cause, ", ".join(ids))
    for name, ids in got["loose"].items():
        print(f"LOOK: inside {name}, in no part: {', '.join(ids)}")
    if not got["problems"] and not asked:
        print("Nothing wrong found.")


def show(job: Job, answer: dict, out: Path) -> None:
    """Each held part's sides on the plan, with the part's name and the side's kind."""
    model, report, *_ = job.read(answer)
    plan, k = job.said["plan"], 1000 / job.scale
    marks = [(f"{n} {s.kind}", (s.start[0] * k, -s.start[1] * k), (s.end[0] * k, -s.end[1] * k)) for n, i in report.held.items() for s in model.roof_parts[i].sides]
    out.mkdir(parents=True, exist_ok=True)
    draw(plan["pdf"], plan["page"], plan["box"], marks, out, 2)


def main() -> None:
    if len(sys.argv) < 4 or sys.argv[1] not in ("look", "check", "read", "show") or (sys.argv[1] in ("read", "show") and len(sys.argv) < 5):
        raise SystemExit(__doc__)
    job = Job(Path(sys.argv[2]))
    if sys.argv[1] == "look":
        look(job, Path(sys.argv[3]))
        return
    answer = json.loads(Path(sys.argv[3]).read_text())
    if sys.argv[1] == "check":
        check(job, answer)
    elif sys.argv[1] == "show":
        show(job, answer, Path(sys.argv[4]))
    else:
        Path(sys.argv[4]).write_text(json.dumps(held(job, answer), indent=1))


if __name__ == "__main__":
    main()
