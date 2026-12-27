"""Scratch (W1.272): the list as one spreadsheet a person can check: read me first, quantities, questions, what changed, not measured.

Written by `house.py` from its `list.json`; it works nothing out. No price anywhere.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from proto.w1272.house import shown

FONT = "Arial"
HEAD, TOTAL, BAND = (PatternFill("solid", fgColor=c) for c in ("1F3A5F", "E8ECF2", "F4F6F9"))
STATUS = {"readings agree": ("Two readings agree", "DDF0E0"), "read by eye": ("Read by eye", "D9ECF7"), "question": ("Question", "FBE5CC"), "said by the estimator": ("By your answer", "E3DDF3")}
LINE = Border(bottom=Side(style="thin", color="D0D5DD"))


def ids(elements) -> str:
    """Rooms 1, 2; wall 4."""
    by: dict[str, list[str]] = {}
    for e in elements:
        word, n = shown(e).split(" ") if " " in shown(e) else (e, "")
        by.setdefault(word, []).append(n)
    return "; ".join(f"{word}{'s' if len(n) > 1 else ''} {', '.join(sorted(n, key=int))}" for word, n in by.items())


def nums(n) -> str:
    """1 to 4, 7."""
    out: list[list[int]] = []
    for x in sorted(set(n)):
        if out and x == out[-1][-1] + 1:
            out[-1].append(x)
        else:
            out.append([x])
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}, {r[1]}" if len(r) == 2 else f"{r[0]} to {r[-1]}" for r in out)


def table(ws, top: int, heads, widths, rows) -> int:
    for c, (h, w) in enumerate(zip(heads, widths, strict=True), 1):
        x = ws.cell(top, c, h)
        x.font, x.fill, x.alignment = Font(name=FONT, size=10, bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[top].height = 30
    for n, row in enumerate(rows, top + 1):
        high = 1
        for c, v in enumerate(row, 1):
            x = ws.cell(n, c, v)
            x.font, x.border, x.alignment = Font(name=FONT, size=10), LINE, Alignment(wrap_text=True, vertical="top")
            if isinstance(v, int) or (c == 1 and v is not None and len(str(v)) < 4):
                x.alignment = Alignment(horizontal="center", vertical="top")
            high = max(high, sum(-(-len(part) // max(1, int(widths[c - 1] * 1.02))) or 1 for part in str(v or "").split("\n")))
        ws.row_dimensions[n].height = 13.5 * high + 3
    return top + len(rows)


def page(ws, title: str, note: str, freeze: str, last: str, top: int = 3) -> None:
    ws["A1"], ws["A2"] = title, note
    ws["A1"].font, ws["A2"].font = Font(name=FONT, size=14, bold=True), Font(name=FONT, size=10, color="555555")
    ws.freeze_panes = freeze
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 8, 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{top}:{top}"


def main(out: Path) -> None:
    got = json.loads((out / "list.json").read_text())
    lines, asks = got["lines"], got["asks"]
    known = dict(enumerate(sorted(got["questions"], key=lambda q: -len(q["lines"])), len(asks) + 1))
    number = {q["cause"]: n for n, q in known.items()}
    wb = Workbook()
    first, qty, ask, new, gone = wb.active, *(wb.create_sheet(n) for n in ("Quantities", "Questions", "What changed", "Not measured"))
    first.title = "Read me first"

    page(qty, f"{got['job']}: quantities, a draft to check", "NOBODY HAS CHECKED THESE NUMBERS. Lengths in m, areas in m2, nr is a count. No prices. The room, wall and door numbers are the ones on the marked plans.", "E4", "L")
    qty["A2"].font = Font(name=FONT, size=11, bold=True, color="B00020")
    rows = [(x["n"], x["storey"], x["item"], x["what"] + (" (listed apart)" if x["apart"] else ""), x["quantity"] if x["unit"] == "nr" else round(x["quantity"], 2), x["unit"],
             STATUS[x["status"]][0] + (f": see {nums([number[c] for c in x['questions']] or x['waits'])}" if x["status"] == "question" else ""), nums(x["waits"]) or None, x["how"],
             ids(x["elements"]) if x["what"] != "All rooms listed" else "the rooms above", "\n".join(x["sources"]), x["nrm1"]) for x in lines]
    end = table(qty, 3, ("Line", "Storey", "Item", "Room, size or type", "Quantity", "Unit", "How far to trust it", "Waits for your answer to", "How it was worked out", "On the marked plan", "Drawing", "NRM 1"),
                (6, 13, 24, 30, 10, 6, 20, 13, 52, 28, 44, 8), rows)
    for n, x in enumerate(lines, 4):
        qty.cell(n, 5).number_format = "0" if x["unit"] == "nr" else "0.00"
        qty.cell(n, 7).fill = PatternFill("solid", fgColor=STATUS[x["status"]][1])
        if x["what"] == "All rooms listed":
            for c in (*range(1, 7), *range(8, 13)):
                qty.cell(n, c).fill = TOTAL
            for c in range(1, 7):
                qty.cell(n, c).font = Font(name=FONT, size=10, bold=True)
    qty.auto_filter.ref = f"A3:L{end}"

    page(ask, "Questions", "First the ones for you. Then what we could not read or place ourselves: check those on the plan. Each cause is asked once.", "C4", "I")
    waiting, done = [x for x in asks if x["said"] is None], [x for x in asks if x["said"] is not None]

    def row(x, who):
        choices = "\n".join(f"- {v}" for v in x["says"].values()) + "\n- I don't know"
        answer = f"{x['said']}\n(the estimator, {x['date'] or 'no date'})" if x["said"] else "I don't know, so far" if x["answer"] else None
        return x["number"], who, x["text"], choices, "Used in the list" if x["said"] else f"Until you answer: {x['meanwhile'][0].lower() + x['meanwhile'][1:]}", len(x["lines"]), nums(x["lines"]), ids(x["elements"]), answer
    rows = [row(x, "For you") for x in waiting] + [
        (n, "Ours: please check on the plan" if q["elements"] else "Ours: about the whole house", q["cause"], None, None, len(q["lines"]), nums(q["lines"]) or "no number", ids(q["elements"]), None)
        for n, q in known.items()] + [row(x, "Answered") for x in done]
    table(ask, 3, ("No.", "For whom", "Question", "Choices", "What the list does now", "Lines it touches", "Which lines", "On the marked plan", "Your answer"), (6, 18, 58, 42, 34, 10, 26, 34, 34), rows)
    for n, r in enumerate(rows, 4):
        for c in (1, 2, 3, 9) if r[1] in ("For you", "Answered") else ():
            ask.cell(n, c).fill = PatternFill("solid", fgColor="FFF6D6" if r[1] == "For you" else STATUS["said by the estimator"][1])

    page(new, "What changed", "Each line before and after, when something other than our reading of the plan was put in.", "A4", "F")
    table(new, 3, ("Changed by", "Storey", "Item", "Room, size or type", "Before", "After"), (30, 14, 38, 40, 34, 34),
          [(x["by"], x["storey"], x["item"], x["what"], x["before"], x["after"]) for x in got["changes"]])

    page(gone, "Not measured", "What a house needs and this list does not hold. Nothing here is a zero: it is not known.", "A4", "D")
    table(gone, 3, ("What", "Storey", "Why not", "Where to look"), (58, 16, 60, 60), [(x["name"], x["storey"] or "Whole house", x["why"], x["where"]) for x in got["not_measured"]])

    def total(storey, item):
        return next((x for x in lines if x["storey"] == storey and x["item"] == item and x["what"] == "All rooms listed"), None)
    count = {k: sum(x["status"] == k for x in lines) for k in STATUS}
    text = [("h", f"{got['job']}: first list from the drawings"), ("p", "Nobody has checked these numbers. It is a draft for an estimator to check. No prices. Do not order or quote from it."), ("", ""),
            ("h2", "What is in it"), ("p", f"{len(lines)} lines: floors, ceilings, skirting lengths, doors and wall lengths, room by room. " + "; ".join(f"{STATUS[k][0].lower()}: {n}" for k, n in count.items() if n) + "."),
            ("p", f"{sum(bool(x['waits']) for x in lines)} lines also wait for an answer from you: {len(waiting)} question{'s' if len(waiting) > 1 else ''}, on the Questions sheet. They stand on a guess until then, and the sheet says which.")]
    for i in ("Floor area", "Ceiling area", "Room perimeter less doors (for skirting)"):
        t = total("Whole house", i)
        rooms = [x for x in lines if x["item"] == i and x["what"] != "All rooms listed"]
        inside = {k: sum(x["quantity"] for x in rooms if x["status"] == k and not x["apart"]) for k in ("question", "read by eye")}
        apart = [x for x in rooms if x["apart"]]
        if t:
            text.append(("p", f"{i}, whole house: {t['quantity']:.1f} {t['unit']}. Of it {inside['question']:.1f} {t['unit']} is a question and {inside['read by eye']:.1f} {t['unit']} rests on something read by eye."
                         + "".join(f" Not in it: {x['what'].lower()}, {x['quantity']:.1f} {t['unit']}." for x in apart)))
    text += [("", ""), ("h2", "What the words mean"),
             ("p", "Two readings agree: our code measured or counted it twice, within 2%, and nothing we read speaks against it. Both can be wrong in the same way: it is not checked."),
             ("p", "Read by eye: a size or a flat ceiling was looked up on a sheet by eye, not measured by code. The Drawing column names the sheet. Please check it."),
             ("p", "Question: the number is our best reading, and something is in doubt. The question's number is beside it."),
             ("p", "Waits for your answer: the number will stay or change with what you say."), ("", ""),
             ("h2", "Read this before you use a number"),
             ("p", next((f"A hole in a floor is still in our numbers, so the totals are too high. {q['cause']}" for q in got["questions"] if q["cause"].startswith("Not taken off the floor")), "")),
             ("p", "Two sheets print slightly different sizes for the same rooms (under 1% apart): the floor plan and the joist plan. We measured the floor plan."),
             ("p", "Walls are lengths only. There are no heights, so no brick, block, plaster or paint areas. Windows are not in it. See the Not measured sheet."),
             ("p", "We know this house: our code was built with it in view. The list shows what can be done, not how right it will be on a new job.")]
    first.sheet_view.showGridLines = False
    first.column_dimensions["A"].width = 120
    first.page_setup.orientation, first.page_setup.fitToHeight = "landscape", 0
    first.sheet_properties.pageSetUpPr.fitToPage = True
    for n, (kind, t) in enumerate((x for x in text if x[0] != "p" or x[1]), 1):
        c = first.cell(n, 1, t)
        c.font = Font(name=FONT, size={"h": 16, "h2": 12}.get(kind, 11), bold=kind in ("h", "h2"))
        c.alignment = Alignment(wrap_text=True, vertical="top")
        first.row_dimensions[n].height = {"h": 24, "h2": 19, "": 8}.get(kind, 15 * -(-len(t) // 118) + 3)
    path = out / f"{got['job']} first list.xlsx"
    wb.save(path)
    print(path)
