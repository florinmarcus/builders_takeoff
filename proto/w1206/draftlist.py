"""W1.226 (scratch): the first rough draft take-off list from the BIM model. Plain code: no file of a firm, no AI.

`build` turns one BIM model of outside walls and their openings into the repo's review file (takeoff/review.py checks
it). `write_xlsx` writes the same data as a workbook for an estimator. Design: architecture/design/draft-list.md.

**Every quantity is read from the BIM model alone.** An opening that was found but that the BIM model does not hold
changes no quantity: it is named, with its area, in the text of the line it would have changed (after NOT_HELD), and
in a question. So no number here is made beside the BIM model.

Every line says how much of it code measured on the drawing's own lines and how much is still the AI's reading. A
number that rests on the AI's reading is `assumed` and has a question.

`cfg` (a JSON file kept outside git: it holds drawing numbers and titles):
    {"job": {"id", "title"}, "saved_at": "YYYY-MM-DD", "drawings": [review-file drawings],
     "plans": {"0": "D1", "1": "D2"},              the plan each storey was measured on
     "height_sheets": {"X1": "D3"},                the height reading's sheet ids
     "elevations": ["D3"],
     "wall": {"name", "outside", "inside"},        words for the wall and its two faces
     "schedule": {"drawing": "D9", "marks": {"W01": {"width", "height" (mm), "page", "roof": false}}},
     "aliases": {"mark on the plan": "mark on the schedule"},
     "questions": [{"section", "text"}],           seen while checking the drawings, not by this code
     "not_covered": ["..."]}
Every key but job, saved_at, drawings, plans and wall may be left out.
"""
from __future__ import annotations

import json
import math

from bim.bimmodel import quantities as q
from bim.bimmodel.bimmodel import BimModel
from takeoff.review import SECTIONS, ReviewError, validate

STOREY = {0: "Ground floor", 1: "First floor", 2: "Second floor", 3: "Third floor"}
ROUGH = "ROUGH DRAFT, made with the prototype reader, not the designed one"
NOT_HELD = "Found on the drawings but not held in the BIM model, so NOT in this number: "
OUT = ("Not covered by this first list (outside walls, windows and outside doors only). It does not mean there is none "
       "in the job.")
WORDS = {"scaled": "Measured", "dimensioned": "Printed", "counted": "Counted", "assumed": "Assumed"}


def _m(x: float) -> float:
    return round(x + 1e-9, 1)


def _area(sel) -> float:
    return sum(o["width"] * o["height"] for o in sel)


def _names(sel) -> str:
    return ", ".join(sorted(o.get("mark") or f"no mark ({o['id']})" for o in sel))


def _storey(s) -> str:
    return STOREY.get(s, f"Storey {s + 1}")


def _groups(f: dict) -> dict[tuple[int, bool], list[str]]:
    """Wall ids by (storey, on the main part). The main part is the one with most wall length; the rest go together."""
    out: dict[tuple[int, bool], list[str]] = {}
    for wid, w in f["walls"].items():
        out.setdefault((w["storey"], w["part"] == f["main"]), []).append(wid)
    return {k: out[k] for k in sorted(out, key=lambda k: (k[0], not k[1]))}


def shares(bm: BimModel, facts: dict) -> dict:
    """How much code measured and how much is the AI's reading: metres of wall face, openings' places and sizes."""
    ln = lambda sel: round(sum(math.dist(*bm.walls[w].face_a) for w in sel), 2)
    walls, ops = facts["walls"], facts["openings"]
    return dict(wall_m_by_code=ln(w for w in walls if not walls[w]["ai_point"]), wall_m_by_ai=ln(w for w in walls if walls[w]["ai_point"]),
                walls_by_code=sum(not w["ai_point"] for w in walls.values()), walls_by_ai=sum(w["ai_point"] for w in walls.values()),
                openings_found=len(ops), openings_held=sum(o["held"] for o in ops), openings_size_printed=sum(o["size"] == "printed" for o in ops),
                openings_place_by_code=sum(bool(o.get("place_measured")) for o in ops),
                heights={b: sum(1 for h in facts["heights"] if h["basis"] == b) for b in ("printed", "assumed", "missing")})


class _Doc:
    def __init__(self, cfg):
        self.cfg, self.lines, self.questions = cfg, {}, []

    def ask(self, section, text, ref=None):
        self.questions.append({"id": f"Q{len(self.questions) + 1}", "section": section, "text": text,
                               **({"line_ref": ref} if ref else {}), "asked_in_version": 1, "answers": []})

    def line(self, section, text, quantity, unit, basis, how, src, also=(), nrm=None, question=None):
        no = 1 + [s for s, _ in SECTIONS].index(section)
        ls = self.lines.setdefault(section, [])
        ref = f"{no}.{len(ls) + 1}"
        more = [{"drawing": d, "page": p} for d, p in dict.fromkeys(also) if (d, p) != tuple(src)]
        ls.append({"ref": ref, "description": text, "quantity": quantity, "unit": unit,
                   "source": {"drawing": src[0], "page": src[1], "how_measured": how, "basis": basis,
                              **({"also": more} if more else {})},
                   **({"nrm1_code": nrm} if nrm else {}), "origin": "step1", "added_in_version": 1, "changes": []})
        if question:
            self.ask(section, question, ref)


def _measured(f, bm, ids) -> str:
    """Which walls code measured on the plan's own lines and which keep the AI's points, in words."""
    ai = [w for w in ids if f["walls"][w]["ai_point"]]
    ln = lambda sel: _m(sum(math.dist(*bm.walls[w].face_a) for w in sel))
    code = [w for w in ids if w not in ai]
    if not ai:
        return f"The AI pointed at the walls on the plan; code then measured all {len(ids)} ({ln(ids)} m) on the plan's own drawn lines."
    return (f"The AI pointed at the walls on the plan; code then measured {len(code)} of {len(ids)} ({ln(code)} m) on the plan's own drawn "
            f"lines. For the other {len(ai)} ({ln(ai)} m) the AI's points stand.")


def _heights(f, bm, ids) -> tuple[str, str, list[str], bool]:
    """(wall lengths by height, how those heights were read, their sheet ids, every height checked by code)."""
    by: dict[float, float] = {}
    for w in ids:
        h = q.face_height(bm, w).number
        by[round(h, 3)] = by.get(round(h, 3), 0.0) + math.dist(*bm.walls[w].face_a)
    runs = " and ".join(f"{_m(v)} m of wall {h:.3f} m high" for h, v in sorted(by.items(), key=lambda x: -x[1]))
    parts, storeys = {f["walls"][w]["part"] for w in ids}, {f["walls"][w]["storey"] for w in ids}
    said, sheets, seen, sure = [], [], {}, True
    for r in f["heights"]:
        i = seen[r["part"]] = seen.get(r["part"], -1) + 1
        if r["part"] not in parts or i not in storeys or not r["height_mm"]:
            continue
        mm = f"{r['height_mm']:.0f} mm"
        if r["basis"] == "printed":
            t = f"{mm} is printed and was checked by code"
        elif r["why"].startswith("printed"):
            t, sure = f"{mm} is printed on the drawing; the AI read it and code could not check it", False
        else:
            t, sure = f"{mm} was judged by the AI from the drawing; it is not printed", False
        if t not in said:
            said.append(t)
        if r["sheet"] and r["sheet"] not in sheets:
            sheets.append(r["sheet"])
    return runs, "; ".join(said) or "no height was read", sheets, sure


def build(bm: BimModel, facts: dict, cfg: dict) -> dict:
    """The review file (version 1) of one BIM model. `facts` (replay9.facts): `walls` {BIM model wall id: storey, part,
    ai_point}, `openings` [id, mark, kind, storey, width, height (m), size (printed, scaled, assumed), held, model_id,
    wall, wall_held, why, place_measured], `parts`, `heights` (levels.parts_for_model's rows), `thickness`, and what
    was refused or not measured. Quantities come from `bm` only; `facts` gives the words, and the openings not held.
    Raises ReviewError when the file does not pass takeoff.review.validate."""
    f = dict(facts)
    run: dict[str, float] = {}
    for wid, w in f["walls"].items():
        run[w["part"]] = run.get(w["part"], 0.0) + math.dist(*bm.walls[wid].face_a)
    f["main"] = max(run, key=run.get)
    name = {p["id"]: p.get("name") or p["id"] for p in f["parts"]}
    d, wall, plans = _Doc(cfg), cfg["wall"], {int(k): v for k, v in cfg["plans"].items()}
    held = [o for o in f["openings"] if o["held"]]
    loose = [o for o in f["openings"] if not o["held"] and o["width"] and o["height"]]
    in_wall = lambda ids: [o for o in loose if o["wall_held"] and o.get("wall") in ids]
    sheet_of, sched = cfg.get("height_sheets", {}), cfg.get("schedule") or {}
    alias = cfg.get("aliases", {})
    pages = lambda sel: sorted({(sched["drawing"], e["page"]) for o in sel
                                if (e := sched["marks"].get(alias.get(o.get("mark"), o.get("mark"))))}) if sched else []
    size = {o["model_id"]: o["size"] for o in held}
    groups = _groups(f)

    def where(s, main, ids):
        rest = sorted({name.get(f["walls"][w]["part"], f["walls"][w]["part"]) for w in ids})
        return f"{_storey(s)}, " + ("main walls" if main else " and ".join(rest))

    # ---- walls: length, then each face's net area
    for (s, main), ids in groups.items():
        ai = [w for w in ids if f["walls"][w]["ai_point"]]
        d.line("external_walls", f"{where(s, main, ids)}: length of {wall['name']}, along the outside face",
               _m(sum(math.dist(*bm.walls[w].face_a) for w in ids)), "m", "assumed" if ai else "scaled",
               "Corner to corner, straight across windows and doors. " + _measured(f, bm, ids), (plans[s], 1), nrm="2.5.1",
               question=f"Code could not measure {len(ai)} of these {len(ids)} walls, so the AI's points stand. Please check on the plan." if ai else None)
    for face, side in ((0, "outside"), (1, "inside")):
        for (s, main), ids in groups.items():
            areas = {w: a for w in ids if (a := q.wall_areas(bm, w)).gross[face].number is not None}
            if not areas:
                continue
            gross, net = (sum(getattr(a, k)[face].number for a in areas.values()) for k in ("gross", "net"))
            runs, note, sheets, sure = _heights(f, bm, areas)
            count = sum(a.count for a in areas.values())
            how = (f"{runs} (length on the outside face). Gross {_m(gross)} m2, less the {count} windows and doors the BIM model holds in "
                   f"these walls, {_m(gross - net)} m2. {_measured(f, bm, list(areas))} Height: {note}.")
            thick = f"{f['thickness'] * 1000:.0f} mm"
            ask = [] if sure else [f"Is this wall height right? {note[0].upper() + note[1:]}. The area runs from finished floor level to the "
                                   "top given; nothing below floor level is in it."]
            if any(f["walls"][w]["ai_point"] for w in areas):
                ask.append("For some of these walls the AI's points stand: please check on the plan.")
            if side == "inside" and not f["thickness_printed"]:
                how += f" The inside face is the outside face moved in by {thick}, a thickness the AI judged."
                ask = [f"Is the wall {thick} thick overall? No printed total was confirmed; this area depends on it, and on the wall height."]
            if miss := in_wall(areas):
                how += f" {NOT_HELD}{len(miss)} openings, {_area(miss):.1f} m2 in all, still to come off ({_names(miss)})."
                ask.append(f"{_names(miss)}: found in these walls but not taken off ({_area(miss):.1f} m2 in all). Please check.")
            solid = not ask and all(a.net[face].basis.value not in ("assumed", "missing") for a in areas.values())
            if not solid and not ask:
                ask.append("Each opening's place in its wall is the AI's reading. Please check the openings taken off.")
            d.line("external_walls", f"{where(s, main, ids)}: {wall['name']}, net area of the {side.upper()} face, one face only"
                   + (f" ({wall[side]})" if wall.get(side) else ""), _m(net), "m2", "scaled" if solid else "assumed", how, (plans[s], 1),
                   [(sheet_of[x], 1) for x in sheets if x in sheet_of], "2.5.1", " ".join(ask) or None)
    for s in sorted({w["storey"] for w in f["walls"].values()}):
        ids = [w for w in f["walls"] if f["walls"][w]["storey"] == s]
        mine = [o for o in bm.openings.values() if o.wall in ids]
        if not mine:
            continue
        ours = [o for o in held if o["wall"] in ids]
        across, cills = sum(o.width.number for o in mine), sum(o.width.number for o in mine if o.kind == "window")
        printed = all(size[o.id] == "printed" for o in mine)
        how = (f"{len(mine)} openings held in the BIM model, 2 x width + 2 x height each; "
               f"{'every size is printed and was checked by code' if printed else 'some sizes are not printed'}. Of it: heads {_m(across)} m, "
               f"window cills {_m(cills)} m, door thresholds {_m(across - cills)} m, sides {_m(sum(2 * o.height.number for o in mine))} m.")
        if miss := in_wall(ids):
            how += f" {NOT_HELD}{len(miss)} openings, {_m(sum(2 * (o['width'] + o['height']) for o in miss))} m round in all ({_names(miss)})."
        src = pages(ours) or [(plans[s], 1)]
        d.line("external_walls", f"{_storey(s)}: length round window and outside door openings, all four sides",
               _m(q.opening_totals(bm, ids).perimeter.number), "m", "dimensioned" if printed else "assumed", how, src[0],
               src[1:] + [(plans[s], 1)], "2.5.1", None if printed else "Some opening sizes are not printed. Please check them.")

    # ---- windows and outside doors held, by size; those found and not held named under the line of their size
    mark = {o["model_id"]: o for o in held}
    for kind, word, nrm in (("window", "Windows", "2.6.1"), ("door", "Outside doors", "2.6.2")):
        by: dict[tuple[int, int], tuple[list, list]] = {}
        for o in bm.openings.values():
            if o.kind == kind:
                by.setdefault((round(o.width.number * 1000), round(o.height.number * 1000)), ([], []))[0].append(mark[o.id])
        for o in loose:
            if o["kind"] == kind:
                by.setdefault((round(o["width"] * 1000), round(o["height"] * 1000)), ([], []))[1].append(o)
        for (w, h), (yes, no) in sorted(by.items(), key=lambda x: (-len(x[1][0]) - len(x[1][1]), -x[0][0], -x[0][1])):
            printed = all(o["size"] == "printed" for o in yes + no)
            split = "; ".join(f"{_storey(s).lower()} {len(x)} ({_names(x)})" for s in sorted({o["storey"] for o in yes})
                              if (x := [o for o in yes if o["storey"] == s]))
            how = (f"Found by the AI on the elevations and floor plans, matched by code, held in the BIM model: {split or 'none'}. "
                   + ("Size printed on the schedule, checked by code." if printed and sched else "Size printed, checked by code." if printed else "Size not printed for all."))
            ask = [] if printed else ["The size is not printed for all of these. Please check it."]
            if no:
                how += f" {NOT_HELD}{len(no)} nr, {_area(no):.1f} m2 ({_names(no)})."
                ask.append(f"{len(no)} more of this size {'were' if len(no) > 1 else 'was'} found but not held: "
                           + "; ".join(f"{_names([o])}, {_why(o)}" for o in no) + ". Please look at the drawings and add what is missing.")
            seen = [(plans[s], 1) for s in sorted({o["storey"] for o in yes + no} & set(plans))] + [(e, 1) for e in cfg.get("elevations", [])]
            src = pages(yes + no) + seen
            d.line("windows_doors", f"{word[:-1]}, opening size {w} x {h} mm (width x height)", len(yes), "nr", "counted" if printed else "assumed",
                   how, src[0], src[1:], nrm, " ".join(ask) or None)
        yes, no = [o for o in held if o["kind"] == kind], [o for o in loose if o["kind"] == kind]
        if yes:
            printed = all(o["size"] == "printed" for o in yes)
            how = f"Width x height of the {len(yes)} openings held in the BIM model, added up."
            if no:
                how += f" {NOT_HELD}{len(no)} nr, {_area(no):.1f} m2 ({_names(no)})."
            src = pages(yes) or [(plans[0], 1)]
            d.line("windows_doors", f"{word}: total opening area of the {len(yes)} counted above (the same items, not extra)",
                   _m(q.opening_totals(bm).area[kind].number), "m2", "dimensioned" if printed else "assumed", how, src[0], src[1:], nrm,
                   None if printed else "Some sizes are not printed. Please check them.")
    found, roof = {alias.get(o.get("mark"), o.get("mark")) for o in f["openings"]}, {}
    for m, e in sched.get("marks", {}).items():
        if m in found:
            continue
        if e.get("roof"):
            roof.setdefault((e["width"], e["height"]), []).append(m)
        else:
            d.ask("windows_doors", f"{m} ({e['width']} x {e['height']} mm) is on the schedule but was not found on the drawings. "
                                   "It is not in the counts. Is it needed?")
    for (w, h), ms in sorted(roof.items()):
        d.ask("windows_doors", f"{len(ms)} dormer windows {w} x {h} mm are on the schedule ({', '.join(ms)}). They stand in the roof, not in an outside "
                               "wall, so they are not in the BIM model and not in any count above. Please add them.")

    # ---- what was refused or not measured: always said
    if f.get("walls_refused"):
        d.ask("external_walls", f"{len(f['walls_refused'])} wall(s) were refused by the BIM model and are in no length or area: " + "; ".join(f["walls_refused"]))
    for w in f.get("walls_not_measured", []):
        d.ask("external_walls", f"{_storey(w['storey'])}, {name.get(w['part'], w['part'])}: {w['length']:.2f} m of wall has no height on any drawing "
                                "read, so it has a length here and no area. What is its height?")
    for w in f.get("above_not_measured", []):
        d.ask("external_walls", f"{name.get(w['part'], w['part'])}: the wall above storey {w['storey']} ({w['length']:.2f} m long) has no height read, so it has no area.")
    if not f.get("closed"):
        d.ask("external_walls", f"The ground floor walls do not close into one loop in the BIM model ({f.get('close_reason')}). Please check the outline.")
    for p in f.get("plan_only", []):
        d.ask("windows_doors", f"A {p['kind']} {p.get('mark') or 'with no mark'} is on the {_storey(p['storey']).lower()} plan, about {p['width']:.2f} m wide, "
                               "with no size on a schedule or elevation. It is in no count or area.")
    for i, why in f.get("plan_lost", []):
        d.ask("windows_doors", f"An opening on a plan ({i}) lies on no measured wall ({why}). It is in no count or area.")
    for i in f.get("no_size", []):
        d.ask("windows_doors", f"An opening ({i}) was found with no size. It is in no count or area.")
    for x in cfg.get("questions", []):
        d.ask(x["section"], x["text"])
    return _file(d, shares(bm, facts))


def _why(o: dict) -> str:
    if o.get("wall") is None:
        return "it is on no floor plan that was read, so it has no measured wall"
    return f"the BIM model refused it ({o['why']})"


def _file(d: _Doc, sh: dict) -> dict:
    level = lambda v, why: {"level": v, "reason": why}
    conf = {
        "external_walls": dict(drawings=level("good", "Plans, elevations and sections were read."),
                               dimensions=level("partial", "Lengths measured on the plans; heights and thickness need a check (see the questions)."),
                               specification=level("missing", "The wall's make-up is from the drawings only; the specification was not read."),
                               consistency=level("partial", "See the questions.")),
        "windows_doors": dict(drawings=level("good", "Plans and elevations were read."),
                              dimensions=level("partial", "Sizes as printed, where a schedule prints them; places in the walls are the AI's reading."),
                              specification=level("missing", "Frame, glazing and ironmongery were not read."),
                              consistency=level("partial", "Found on elevations and plans, matched by mark."))}
    total = sh["wall_m_by_code"] + sh["wall_m_by_ai"]
    notes = {"external_walls": f"{ROUGH}. The AI pointed at the walls; code measured {sh['wall_m_by_code']:.1f} m of {total:.1f} m of wall on the drawn "
                               f"lines, and {sh['wall_m_by_ai']:.1f} m rest on the AI's points. Heights: {sh['heights']['printed']} checked by code, "
                               f"{sh['heights']['assumed']} read or judged by the AI. Areas are one face of the whole wall: the leaves, the insulation and "
                               "the ties are not measured apart.",
             "windows_doors": f"{ROUGH}. {sh['openings_found']} openings found, {sh['openings_held']} held in the BIM model. Size printed for "
                              f"{sh['openings_size_printed']}. Place in the wall measured by code for {sh['openings_place_by_code']}; the others keep the AI's points."}
    sections = []
    for sid, title in SECTIONS:
        if sid in d.lines:
            sections.append(dict(id=sid, title=title, status="applies", confidence=conf[sid], lines=d.lines[sid],
                                 notes=[{"text": notes[sid], "added_in_version": 1}]))
        else:
            sections.append(dict(id=sid, title=title, status="not_applicable", reason=OUT, lines=[], notes=[]))
    job = {**d.cfg["job"], "title": f"{ROUGH}: {d.cfg['job']['title']}"}
    doc = {"schema": "review.v0", "version": 1, "saved_at": d.cfg["saved_at"], "made_by": "step1",
           "header": {"job": job, "drawings": d.cfg["drawings"]}, "sections": sections, "questions": d.questions}
    if problems := validate(doc):
        raise ReviewError(problems)
    return doc


def save(doc: dict, path: str) -> None:
    with open(path, "w") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)


def rows(doc: dict) -> list[dict]:
    """The lines as an estimator reads them. `not_held`: the openings found but not in the line's number, or ''."""
    dr = {x["id"]: x for x in doc["header"]["drawings"]}
    asked: dict[str, list[str]] = {}
    for x in doc["questions"]:
        if "line_ref" in x:
            asked.setdefault(x["line_ref"], []).append(x["id"])
    out = []
    for sec in doc["sections"]:
        for l in sec["lines"]:
            s = l["source"]
            how, mark, rest = s["how_measured"].partition(NOT_HELD)
            out.append(dict(section=sec["title"], ref=l["ref"], description=l["description"], quantity=l["quantity"], unit=l["unit"],
                            how=how.strip(), not_held=(mark + rest).strip(), sure=WORDS[s["basis"]], drawing=dr[s["drawing"]]["number"], page=s["page"],
                            also=", ".join(f"{dr[a['drawing']]['number']} p{a['page']}" for a in s.get("also", [])),
                            questions=", ".join(asked.get(l["ref"], []))))
    return out


def write_xlsx(doc: dict, path: str, cfg: dict) -> None:
    """The workbook: the list, the questions, what is not covered. Needs openpyxl (not a dependency of the repo)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    wb, _font = Workbook(), lambda **k: Font(name="Calibri", **k)
    head, sub, yellow, pink = (PatternFill("solid", fgColor=c) for c in ("1F3A5F", "DCE6F1", "FFF2CC", "FBE5D6"))
    line, wrap = Border(bottom=Side(style="thin", color="BFBFBF")), Alignment(wrap_text=True, vertical="top")
    high = lambda text, width: 15 * max(1, math.ceil(len(str(text)) * 1.02 / width)) + 3

    def sheet(ws, title, note, cols, widths):
        ws["A1"], ws["A2"] = title, note
        ws["A1"].font, ws["A2"].alignment = _font(bold=True, size=14), wrap
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(cols))
        ws.row_dimensions[2].height = high(note, sum(widths))
        for i, (c, w) in enumerate(zip(cols, widths, strict=True), 1):
            x = ws.cell(4, i, c)
            x.font, x.fill, x.alignment = _font(bold=True, color="FFFFFF"), head, Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes, ws.print_title_rows = "A5", "4:4"
        ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToHeight = "landscape", 9, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins.left = ws.page_margins.right = 0.4

    def put(ws, r, vals, widths):
        for i, v in enumerate(vals, 1):
            c = ws.cell(r, i, v)
            c.alignment, c.border = wrap, line
        ws.row_dimensions[r].height = max(high(v, w) for v, w in zip(vals, widths, strict=True) if v not in (None, ""))

    def band(ws, r, first, last, text, fill, font):
        ws.cell(r, first, text).font = font
        for i in range(1, last + 1):
            ws.cell(r, i).fill, ws.cell(r, i).border = fill, line
        ws.merge_cells(start_row=r, start_column=first, end_row=r, end_column=last)
        ws.cell(r, first).alignment = wrap

    ws, wd = wb.active, [6, 44, 10, 6, 11, 64, 12, 6, 22, 9]
    ws.title = "Take-off"
    sheet(ws, f"Draft take-off, {doc['header']['job']['id']}: outside walls, windows and outside doors",
          f"{ROUGH}. For an estimator to check: not a price, not a full take-off. Every quantity is read from the BIM model. "
          "Measured = code measured it on the drawing's own lines, at the drawing's scale. Printed = worked out from sizes printed on the drawings. "
          "Counted = counted. Assumed (yellow) = it rests on something the AI read or judged and code could not check: see its question. "
          "Orange rows name openings that were found but are not in the number above them.",
          ["Ref", "Item", "Quantity", "Unit", "How sure", "How it was measured", "Drawing", "Page", "Also used", "Question"], wd)
    r, last = 5, None
    text = {s["title"]: " ".join(n["text"] for n in s["notes"]) for s in doc["sections"]}
    for x in rows(doc):
        if x["section"] != last:
            last = x["section"]
            band(ws, r, 1, 10, last, sub, _font(bold=True))
            band(ws, r + 1, 1, 10, text[last], sub, _font(italic=True))
            ws.row_dimensions[r + 1].height = high(text[last], sum(wd))
            r += 2
        put(ws, r, [x[k] for k in ("ref", "description", "quantity", "unit", "sure", "how", "drawing", "page", "also", "questions")], wd)
        ws.cell(r, 3).number_format, ws.cell(r, 3).font = "0" if x["unit"] == "nr" else "#,##0.0", _font(bold=True)
        ws.cell(r, 8).alignment = Alignment(horizontal="center", vertical="top")
        if x["sure"] == "Assumed":
            ws.cell(r, 5).fill = yellow
        r += 1
        if x["not_held"]:
            band(ws, r, 2, 10, x["not_held"], pink, _font(italic=True))
            ws.row_dimensions[r].height = high(x["not_held"], sum(wd[1:]))
            r += 1
    qs, wq = wb.create_sheet("Questions"), [7, 9, 22, 100, 40]
    sheet(qs, "Questions for the estimator", "Every yellow number has a question here. The answer column is for you.",
          ["No.", "Line", "Section", "Question", "Answer"], wq)
    title = dict(SECTIONS)
    for r, x in enumerate(doc["questions"], 5):
        put(qs, r, [x["id"], x.get("line_ref"), title[x["section"]], x["text"], None], wq)
    nc, wn = wb.create_sheet("Not covered"), [6, 130]
    sheet(nc, "What this list does not cover", f"{ROUGH}. Nothing below has a quantity in this list.", ["", "Not covered"], wn)
    for r, x in enumerate(cfg.get("not_covered", []), 5):
        put(nc, r, [r - 4, x], wn)
    wb.save(path)
