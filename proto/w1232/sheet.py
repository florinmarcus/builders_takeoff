"""Scratch (W1.232): floor and ceiling area by room as a spreadsheet and a coloured plan, for an estimator.

    python proto/w1232/sheet.py CONFIG.json RUN_DIR OUT_DIR      (needs openpyxl)

Every area is copied from answers.json, which build.py read from the BIM model.
"""
from __future__ import annotations

import colorsys
import importlib.util
import json
import sys
from pathlib import Path

import pymupdf
from openpyxl import Workbook
from openpyxl.drawing.image import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bim.bimmodel import geometry as g

spec = importlib.util.spec_from_file_location("sheet_w1228", ROOT / "proto" / "w1228" / "sheet.py")
styles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(styles)
table, title, widths = styles.table, styles.title, styles.widths

MM = 25.4 / 72


def main(config: Path, run: Path, out: Path) -> None:
    cfg, a = json.loads(config.read_text(encoding="utf-8")), json.loads((run / "answers.json").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    picture(cfg, a, json.loads((run / "found.json").read_text(encoding="utf-8"))["scale"] / 1000, out)
    t = a["totals"][0]
    floor, ceil = t["floor"], t["ceiling"]
    named = [r for i, r in a["rooms"].items() if r["names"] and i not in t["no_floor"]]
    m = {n: sum(w["length_m"] for w in a["walls"].values() if w["how_found"] == n) for n in ("found", "traced")}
    share = f"{100 * m['traced'] / sum(m.values()):.0f}%"
    banner = (f"ROUGH DRAFT for an estimator to check. Not a price. One plan only: {cfg['plan_number']}. Areas run to the "
              f"faces of the walls, but where a side is assumed the sheet's own area stands (see Source). LININGS ARE LEFT OUT: a lining moves a wall's face by about 0.1 m, so a lined room is a "
              f"little smaller than shown. Floor under fitted units is included. {share} of the wall length round these "
              "rooms was traced by AI and measured by our program on the drawing's lines; the rest our program found.")
    wb = Workbook()
    ws = wb.active
    ws.title = "Rooms"
    title(ws, "Floor and ceiling area by room", banner, 10, 62)
    why = {x["id"]: x["why"] for x in ceil["left_out"]}
    body = []
    for i, r in a["rooms"].items():
        nofloor = i in t["no_floor"]
        c = (r["floor_m2"] if i in ceil["covers"] else "none" if r["ceiling"] == "none" else
             f"not in total: {why.get(i, 'not said')}")
        body.append([i, ", ".join(r["names"]) or f"no name printed ({r['is'] or 'not said'}?)",
                     "none (stair or shaft)" if nofloor else round(r["floor_m2"], 2),
                     round(c, 2) if isinstance(c, float) else c,
                     r["height_m"] or "not printed", round(r["printed_m2"], 2) if r["printed_m2"] else "NOT CHECKED: nothing to check against",
                     r["printed_from"] or "",
                     f"{100 * (r['outline_m2'] / r['printed_m2'] - 1):+.1f}%" if r["printed_m2"] else "",
                     r["floor_basis"], f"{cfg['plan_number']}, page 1: {r['floor_from']}."
                     + (f" Ceiling: {cfg['ceilings_number']}." if r["ceiling"] in ("flat", "sloping or stepped") else "")])
    row = table(ws, 4, ["Room (see Plan)", "Name as printed", "Floor, m2", "Ceiling, m2", "Ceiling height, m",
                        "Area the sheet gives, m2", "Where that area comes from", "Ours against it", "Basis", "Source"], body,
                (None, None, "0.00", "0.00", "0.00", "0.0"))
    table(ws, row, ["Total", "", "Floor, m2", "Ceiling, m2", "What it covers"], [[
        "All rooms", "", said(floor),
        said(ceil),
        f"Floor: {len(floor['covers'])} rooms. Ceiling: {len(ceil['covers'])} rooms, flat ceilings only."], [
        "Named rooms", "", f"{sum(r['floor_m2'] for r in named):.2f}", "", f"{len(named)} rooms"]])
    widths(ws, [16, 34, 20, 30, 16, 18, 30, 14, 13, 66])

    ws = wb.create_sheet("Questions")
    f = a["floor_check"]
    title(ws, "What the floor check asks, and what to settle", (
        f"The floor check compares rooms with walls. {f['held']} rooms held: {f['with_area']} were checked against "
        f"an area the sheet gives, {len(f['not_checked'])} NOT CHECKED (the sheet gives none for them); "
        f"{f['with_name']} have a printed name, {f['with_dimension']} a printed room size. "
        + ("The whole floor was compared." if f["space_checked"] else f"Whole floor not compared: {f['why_not']}.")), 3, 34)
    asks = [["Floor check", x["cause"], ", ".join(x["ids"])] for x in f["asks"]] or [
        ["Floor check", ("Asks nothing: no name runs out between the walls, no room holds two names, no area is more "
                         "than 5% off the one the sheet gives."), ""]]
    table(ws, 4, ["From", "Question", "Rooms and walls"], asks + [
        ["Reading", x["cause"], ", ".join(x["elements"])] for x in a["questions"]
        if x["cause"] not in {y["cause"] for y in f["asks"]}] + [
        ["Area read, no name", f"{x['id']}  {x['text']}", "{} the plan, at {:.0f}, {:.0f} mm on the sheet".format(
            "on" if x["on_plan"] else "off", *x["box"][:2])] for x in a["area_read_no_name"]])
    widths(ws, [16, 100, 60])

    ws = wb.create_sheet("Walls")
    title(ws, "Every wall round the rooms", "Heights are not on this plan. Found: by our program. Traced: by AI, measured by "
          "our program on drawn lines.", 7)
    row = table(ws, 4, ["Wall", "Status", "Outside wall", "Length, m", "Thickness, mm", "Found or traced", "Source"], [[
        i, w["status"], "yes" if w["external"] else "", round(w["length_m"], 2), round(w["thickness_m"] * 1000),
        w["how_found"], w["source"]] for i, w in a["walls"].items()], (None, None, None, "0.00", "0"))
    table(ws, row, ["Not held", "What", "", "", "", "", "Why"], [[x["id"], x["what"], "", "", "", "", x["message"]]
                                                                 for x in a["not_held"]])
    widths(ws, [10, 12, 13, 11, 14, 16, 100])

    ws = wb.create_sheet("Not covered")
    title(ws, "What this list leaves out", "Nothing below is in any total.", 2)
    table(ws, 4, ["Not covered", "Note"], [[n["what"], n["note"]] for n in cfg["not_covered"]])
    widths(ws, [44, 110])

    ws = wb.create_sheet("Plan")
    title(ws, "The rooms on the plan", "Room ids match the Rooms sheet. Red lines: glazed screen or open side.", 12)
    img = Image(str(out / "rooms.png"))
    img.width, img.height = 1400, round(1400 * img.height / img.width)
    ws.add_image(img, "A4")
    widths(ws, [14] * 12)
    wb.save(out / "rooms-floor-and-ceiling.xlsx")
    print("saved", out)


def said(total) -> str:
    if total["m2"] is None:
        return "not measured"
    return ("" if total["whole"] else "at least ") + f"{total['m2']:.2f}"


def picture(cfg, a, k, out: Path) -> None:
    page = pymupdf.open(cfg["plan"])[0]
    un = page.derotation_matrix

    def at(p):
        return pymupdf.Point(p[0] / k / MM, -p[1] / k / MM) * un
    for n, (i, r) in enumerate(a["rooms"].items()):
        colour = colorsys.hsv_to_rgb((n * 0.618) % 1, 0.55, 0.95)
        shape = page.new_shape()
        for loop in r["loops"]:
            shape.draw_polyline([at(e["from"]) for e in loop] + [at(loop[0]["from"])])
        shape.finish(color=colour, fill=colour, fill_opacity=0.45, width=1.5, even_odd=True)
        shape.commit()
        for loop in r["loops"]:
            for e in loop:
                if e["kind"] in ("open", "assumed") or (e["id"] or "").startswith("G"):
                    page.draw_line(at(e["from"]), at(e["to"]), color=(0.9, 0, 0), width=2.5)
        x, y = g.area_where([[[e["from"] for e in lp] for lp in r["loops"]]], all)[1]
        at_name = [n["at"] for n in a["names_read"] if r["names"] == [n["name"]] and n["area"] == r["printed_m2"]]
        p = pymupdf.Point(at_name[0][0] / MM - 22, at_name[0][1] / MM + 30) if at_name else pymupdf.Point(
            x / k / MM, -y / k / MM)
        text = f"{i}  {r['floor_m2']:.1f}" if i not in a["totals"][0]["no_floor"] else i
        page.draw_rect(pymupdf.Rect(p.x - 3, p.y - 12, p.x + 6.4 * len(text) + 4, p.y + 4) * un, color=(0.2, 0.2, 0.2),
                       fill=(1, 1, 1), width=0.6)
        page.insert_text(p * un, text, fontsize=11, rotate=page.rotation, fontname="hebo")
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    page.get_pixmap(dpi=130, clip=pymupdf.Rect(x0 / MM, y0 / MM, x1 / MM, y1 / MM)).save(out / "rooms.png")


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:4]))
