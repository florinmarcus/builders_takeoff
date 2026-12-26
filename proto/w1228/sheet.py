"""Scratch (W1.228): the list as review-file lines and as a spreadsheet for an estimator.

    python3 proto/w1228/sheet.py CONFIG.json RUN_DIR OUT_DIR      (needs openpyxl)

Every length, height and area is copied from answers.json, which build.py read from the BIM model. The words (where a
run is, the questions, what is not covered) come from the config, outside git.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from takeoff.review import SECTIONS, validate

THIN = Border(*[Side(style="thin", color="BFBFBF")] * 4)
HEAD = PatternFill("solid", fgColor="1F3864")
WARN = PatternFill("solid", fgColor="FFF2CC")


def table(ws, row, heads, body, formats=()):
    for c, h in enumerate(heads, 1):
        x = ws.cell(row, c, h)
        x.font, x.fill, x.border = Font(bold=True, color="FFFFFF"), HEAD, THIN
        x.alignment = Alignment(wrap_text=True, vertical="center")
    for r, line in enumerate(body, row + 1):
        for c, v in enumerate(line, 1):
            x = ws.cell(r, c, v)
            x.border, x.alignment = THIN, Alignment(wrap_text=True, vertical="top")
            if c <= len(formats) and formats[c - 1] and isinstance(v, (int, float)):
                x.number_format = formats[c - 1]
    return row + len(body) + 2


def title(ws, text, sub, width, tall=20):
    ws["A1"], ws["A2"] = text, sub
    ws["A1"].font = Font(bold=True, size=15)
    ws["A2"].fill = WARN
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width)
    ws.row_dimensions[2].height = tall
    ws.sheet_view.showGridLines = False


def widths(ws, ws_widths):
    for i, w in enumerate(ws_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", 8
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def main(config: Path, run: Path, out: Path) -> None:
    cfg, a = json.loads(config.read_text()), json.loads((run / "answers.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    marks = sorted(t for t in a["types"])
    new = sorted((w for w in a["walls"].values() if not w["existing"]), key=lambda w: (w["type"], int(
        "".join(ch for ch in w["id"] if ch.isdigit())), w["id"]))
    names = {w["id"]: f"P{i}" for i, w in enumerate(new, 1)}
    (out / "names.json").write_text(json.dumps(names, indent=1))
    totals = {t["type"]: t for t in a["totals"] if t["status"] == "new"}
    by_wid = {k: w for k, w in a["walls"].items()}
    all_m = sum(w["length_m"] for w in new)
    found = a["share"]["found"]
    share = (f"{100 * found / all_m:.0f}% of the length was found by our program in the drawing's own lines, "
             f"{100 * a['share']['traced, measured on drawn lines'] / all_m:.0f}% was traced by AI and measured by the "
             f"program, {100 * a['share']['assumed'] / all_m:.0f}% was assumed. AI said what each piece is.")
    banner = (f"ROUGH DRAFT for an estimator to check. Not a price. One plan only: {cfg['plan_number']}. Lengths are "
              f"scaled at 1:50 and run straight through door openings. Areas are one side, door openings NOT taken off, "
              f"and only where the drawings print a height. {share}")

    wb = Workbook()
    ws = wb.active
    ws.title = "List"
    title(ws, "New partitions by type", banner, 9, 48)
    body, line_rows = [], []
    for mk in marks:
        t = totals.get(mk)
        if not t:
            continue
        cov = [by_wid[w] for w in t["gross_covers"]] if t["gross_m2"] is not None else []
        left = [by_wid[w] for w in t["gross_left_out"]]
        area = "no height printed" if t["gross_m2"] is None else round(t["gross_m2"], 2)
        note = ("Length only." if t["gross_m2"] is None else
                f"At least: covers {len(cov)} of {len(t['walls'])} runs ({', '.join(names[w['id']] for w in cov)})."
                if left else "All runs.")
        body.append([mk, a["types"][mk]["legend"], round(a["types"][mk]["thickness_m"] * 1000), len(t["walls"]),
                     round(t["length_m"], 2), area, note])
        line_rows.append((mk, t, cov, left))
    row = table(ws, 4, ["Type (as printed)", "Build-up (as printed)", "Thickness from the build-up, mm", "Runs",
                        "Length, m", "Gross area one side, m2", "What the area covers"], body,
                (None, None, "0", "0", "0.00", "0.00"))
    for r, (_, t, _, _) in enumerate(line_rows, 5):
        if t["gross_m2"] is not None and not t["gross_whole"]:
            ws.cell(r, 6).number_format = '"at least "0.00'
    ws.cell(row, 1, "Each run (see the Plan sheet for the P numbers)").font = Font(bold=True, size=12)
    body = []
    for w in new:
        body.append([names[w["id"]], w["type"], cfg["where"].get(w["id"], ""), round(w["length_m"], 2),
                     ", ".join(f"{d:.2f}" for d in w["doors"]) or "none",
                     round(w["height_m"], 2) if w["height_m"] else "not printed",
                     round(w["gross_m2"], 2) if w["gross_m2"] else "",
                     w["how_found"].capitalize(),
                     f"{cfg['plan_number']}, page 1: scaled between the ends of the coloured wall"
                     + (f". Height: {cfg['sections_number']}, {w['height_how']}" if w["height_how"] else "")])
    table(ws, row + 1, ["Run", "Type", "Where", "Length, m", "Door openings inside it, m wide", "Height, m",
                        "Gross area one side, m2", "Found or traced", "Source"], body,
          (None, None, None, "0.00", None, "0.00", "0.00"))
    widths(ws, [12, 44, 34, 12, 16, 14, 22, 13, 62])
    ws.freeze_panes = "A4"

    ws = wb.create_sheet("Questions")
    title(ws, "Questions to settle", "Each answer changes the list. Heights matter most: without them there is no area.", 4)
    subst = {"runs_no_height": ", ".join(names[w["id"]] for w in new if not w["height_m"]),
             **{k: names[k] for k in names}}
    qs = [[i, q["about"].format(**subst), q["question"].format(**subst), q["why"].format(**subst)]
          for i, q in enumerate(cfg["questions"], 1)]
    table(ws, 4, ["No.", "About", "Question", "Why we ask, where it is drawn"], qs)
    widths(ws, [6, 30, 70, 80])

    ws = wb.create_sheet("Not covered")
    title(ws, "What this list leaves out", "Nothing below is in any total.", 4)
    nh = [[x.get("type", ""), cfg["where"].get(x["id"], x["id"]),
           "It reads as a lining in front of an existing wall, not a partition: "
           f"{x['numbers']['length']:.2f} m long, {x['numbers']['gap'] * 1000:.0f} mm in front of it." if x["rule"] == "lining-is-wall"
           else x.get("message", ""), x["rule"]] for x in a["not_held"]]
    row = table(ws, 4, ["Type", "Found, not held: where", "Why it is not in the list", "Check that refused it"], nh)
    table(ws, row, ["", "Not covered", "Note", ""], [["", n["what"], n["note"], ""] for n in cfg["not_covered"]])
    widths(ws, [12, 48, 80, 24])

    ws = wb.create_sheet("Plan")
    title(ws, "Where each run is", "The P numbers match the List. Part of " + cfg["plan_number"] + ".", 12)
    pic = out / "plan.png"                                   # drawn by plan_picture.py from the same answers
    if pic.exists():
        img = Image(str(pic))
        img.width, img.height = 1300, round(1300 * img.height / img.width)
        ws.add_image(img, "A4")
    widths(ws, [14] * 12)
    wb.save(out / "partitions-by-type.xlsx")
    review(cfg, a, line_rows, names, qs, share, out)


def review(cfg, a, rows, names, qs, share, out):
    """The same totals as review-file lines (takeoff/, v0); the file is checked by takeoff.review.validate."""
    def drawing(i, key, number, name, scale, check):
        f = Path(cfg[key])
        no, rev = number.split(" rev ")
        return {"id": i, "file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "pages": 1,
                "number": no, "title": name, "revision": rev, "scale": scale, "scale_check": check}
    lines, questions = [], [{"id": f"Q{n}", "section": "internal_walls_stairs", "text": f"{ab}: {q} ({why})",
                      "asked_in_version": 1, "answers": []} for n, ab, q, why in qs]
    n = 0
    for mk, t, cov, left in rows:
        n += 1
        lines.append({"ref": f"9.{n}", "description": f"New partition {mk}: {a['types'][mk]['legend']}. Length, through "
                      "door openings", "quantity": round(t["length_m"], 2), "unit": "m", "source": {
                          "drawing": "D1", "page": 1, "how_measured": f"{len(t['walls'])} runs scaled at 1:50: " + ", ".join(
                              f"{names[w['id']]} {w['length_m']:.2f}" for w in a["walls"].values() if w["type"] == mk),
                          "basis": "scaled"}, "origin": "step1", "added_in_version": 1, "changes": []})
        if t["gross_m2"] is not None:
            n += 1
            lines.append({"ref": f"9.{n}", "description": f"New partition {mk}: gross area one side, door openings not "
                          f"taken off. AT LEAST: only {len(cov)} of {len(t['walls'])} runs have a printed height",
                          "quantity": round(t["gross_m2"], 2), "unit": "m2", "source": {
                              "drawing": "D1", "page": 1, "how_measured": " + ".join(
                                  f"{names[w['id']]} {w['length_m']:.2f} x {w['height_m']:.2f}" for w in cov)
                              + "; heights printed on D2", "basis": "scaled", "also": [{"drawing": "D2", "page": 1}]},
                          "origin": "step1", "added_in_version": 1, "changes": []})
    first = cfg["review"]
    sections = []
    for sid, name in SECTIONS:
        s = {"id": sid, "title": name, "status": "not_applicable", "reason": "Not read: this list is new partitions "
             "on one plan only.", "lines": [], "notes": []}
        if sid == "internal_walls_stairs":
            s = {"id": sid, "title": name, "status": "applies", "confidence": first["confidence"], "lines": lines,
                 "notes": [{"text": "Rough draft. " + share, "added_in_version": 1}]}
        sections.append(s)
    doc = {"schema": "review.v0", "version": 1, "saved_at": cfg["date"], "made_by": "step1",
           "header": {"job": {"id": cfg["job"], "title": "New partitions by type, one plan (rough)"}, "drawings": [
               drawing("D1", "plan", cfg["plan_number"], first["plan_title"], "1:50 at A1", first["plan_check"]),
               drawing("D2", "sections", cfg["sections_number"], first["sections_title"], "1:100 at A3",
                       first["sections_check"])]},
           "sections": sections, "questions": questions}
    problems = validate(doc)
    (out / "review.v1.json").write_text(json.dumps(doc, indent=1))
    print("review file:", "ok" if not problems else problems)


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:4]))
