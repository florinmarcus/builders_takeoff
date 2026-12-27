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
from proto.w1272.house import shown, total_in_words

FONT = "Arial"
HEAD, TOTAL, BAND = (PatternFill("solid", fgColor=c) for c in ("1F3A5F", "E8ECF2", "F4F6F9"))
STATUS = {"readings agree": ("Two readings agree", "DDF0E0"), "read by eye": ("Read by eye", "D9ECF7"), "question": ("Question", "FBE5CC"), "said by the estimator": ("By your answer", "E3DDF3")}
WHO = {"estimator": "For you", "plan": "Anyone who looks at the plan", "us": "Not asked: we do not measure it yet"}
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


def chosen(got: dict, step: dict) -> str:
    """What was chosen, in words: once when it is the same in every place."""
    said = {k: v for q in got["questions"] for k, v in zip(q["spots"], q["answers"], strict=True)} | {f"ask {a['number']}": a["said"] or "I don't know" for a in got["asks"]}
    return "\n".join(dict.fromkeys(said.get(k) or v for k, v in step["answers"].items()))


def main(out: Path) -> None:
    got = json.loads((out / "list.json").read_text())
    lines, asks = got["lines"], got["asks"]
    known = dict(enumerate(sorted(got["questions"], key=lambda q: -len(q["lines"])), len(asks) + 1))
    number = {q["id"]: n for n, q in known.items()}
    wb = Workbook()
    first, qty, ask, new, gone = wb.active, *(wb.create_sheet(n) for n in ("Quantities", "Questions", "What changed", "Not measured"))
    first.title = "Read me first"

    page(qty, f"{got['job']}: quantities, a draft to check", "NOBODY HAS CHECKED THESE NUMBERS. Lengths in m, areas in m2, nr is a count. No prices. The room, wall and door numbers are the ones on the marked plans.", "E4", "L")
    qty["A2"].font = Font(name=FONT, size=11, bold=True, color="B00020")
    rows = [(x["n"], x["storey"], x["item"], x["what"] + (" (listed apart)" if x["apart"] else ""), x["quantity"] if x["unit"] == "nr" else round(x["quantity"], 2), x["unit"],
             STATUS[x["status"]][0] + (f": see {see}" if (see := nums([number[c] for c in x["asked"]])) else ""), nums(x["waits"]) or None, x["how"],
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

    page(ask, "Questions", "First the ones written for this job. Then all else in doubt, each cause once, the one that can change most lines first.", "C4", "I")
    waiting, done = [x for x in asks if x["said"] is None], [x for x in asks if x["said"] is not None]

    def row(x, who):
        choices = "\n".join(f"- {v}" for v in x["says"].values()) + "\n- I don't know"
        answer = f"{x['said']}\n(the estimator, {x['date'] or 'no date'})" if x["said"] else "I don't know, so far" if x["answer"] else None
        return x["number"], who, x["text"], choices, "Used in the list" if x["said"] else f"Until you answer: {x['meanwhile'][0].lower() + x['meanwhile'][1:]}", len(x["lines"]), nums(x["lines"]), ids(x["elements"]), answer
    rows = [row(x, "For you") for x in waiting] + [
        (n, WHO[q["who"]], q["cause"] + "".join(f"\n- {x}" for x in q["says"] if x != q["cause"]) + (f"\nIn {q['places']} places." if q["places"] > 1 else ""), None, None, len(q["lines"]), nums(q["lines"]) or "no number", ids(q["elements"]),
         "\n".join(x or "no answer yet" for x in q["answers"]) if any(q["answers"]) else None)
        for n, q in known.items()] + [row(x, "Answered") for x in done]
    table(ask, 3, ("No.", "For whom", "Question", "Choices", "What the list does now", "Lines it touches", "Which lines", "On the marked plan", "Your answer"), (6, 18, 58, 42, 34, 10, 26, 34, 34), rows)
    for n, r in enumerate(rows, 4):
        for c in (1, 2, 3, 9) if r[1] in ("For you", "Answered") else ():
            ask.cell(n, c).fill = PatternFill("solid", fgColor="FFF6D6" if r[1] == "For you" else STATUS["said by the estimator"][1])

    page(new, "What changed", "Each line before and after, when something other than our reading of the plan was put in.", "A4", "F")
    table(new, 3, ("Changed by", "Storey", "Item", "Room, size or type", "Before", "After"), (30, 14, 38, 40, 34, 34),
          [(x["by"], x["storey"], x["item"], x["what"], x["before"], x["after"]) for x in got["changes"]])

    if got["steps"]:
        did = wb.create_sheet("Your answers", 4)
        page(did, "Your answers", "What each answer changed, in the order you gave them. One with no line changed no number and no state.", "A4", "G")
        end = table(did, 3, ("Answer", "Question", "What you chose", "Seconds", "Lines it changed", "Before", "After"), (8, 50, 40, 9, 50, 40, 40), [
            (n if k == 0 else None, words[x["question"]] if k == 0 else None, chosen(got, x) if k == 0 else None, round(x["seconds"]) if k == 0 and x["seconds"] is not None else None,
             f"{y['storey']}, {y['item'].lower()}, {y['what']}" if y else "none", y and y["before"], y and y["after"])
            for words in ({**{f"ask {a['number']}": a["text"] for a in asks}, **{q["id"]: q["cause"] for q in got["questions"]}},) for n, x in enumerate(got["steps"], 1) for k, y in enumerate(x["changes"] or [None])])
        did.cell(end + 2, 1, "If we had stopped asking sooner. The measure is the list with all your answers. It is not the truth.").font = Font(name=FONT, size=11, bold=True)
        table(did, end + 3, ("Answers", "The line furthest off", "Then, and with all answers", "Lines", "Lines nothing speaks against", "Same number as with all answers", "Off by up to 10%, 25%, 50%, more; in one list only"), (8, 50, 40, 9, 50, 40, 40), [
            (x["after"], x["worst"] and x["worst"]["line"], x["worst"] and f"{x['worst']['then']:.2f}, {x['worst']['all']:.2f} {x['worst']['unit']}", x["lines"], str(x["clear"]), str(x["same"]), ", ".join(map(str, x["bands"])) + f"; {x['missing']}") for x in got["stops"]])
    page(gone, "Not measured", "What a house needs and this list does not hold. Nothing here is a zero: it is not known.", "A4", "D")
    table(gone, 3, ("What", "Storey", "Why not", "Where to look"), (58, 16, 60, 60), [(x["name"], x["storey"] or "Whole house", x["why"], x["where"]) for x in got["not_measured"]])

    count = {k: sum(x["status"] == k for x in lines) for k in STATUS}
    text = [("h", f"{got['job']}: first list from the drawings"), ("p", "Nobody has checked these numbers. It is a draft for an estimator to check. No prices. Do not order or quote from it."), ("", ""),
            ("h2", "What is in it"), ("p", f"{len(lines)} lines: floors, ceilings, skirting lengths, doors and wall lengths, room by room. " + "; ".join(f"{STATUS[k][0].lower()}: {n}" for k, n in count.items() if n) + "."),
            ("p", f"{sum(bool(x['waits']) for x in lines)} lines also wait for an answer from you: {len(waiting)} question{'s' if len(waiting) > 1 else ''}, on the Questions sheet. They stand on a guess until then, and the sheet says which.")]
    text += [("p", t) for i in ("Floor area", "Ceiling area", "Room perimeter less doors (for skirting)") if (t := total_in_words(lines, i, number))]
    text += [("", ""), ("h2", "What the words mean"),
             ("p", "Two readings agree: our code measured or counted it twice, within 2%, and nothing we read speaks against it. Both can be wrong in the same way: it is not checked."),
             ("p", "Read by eye: a size or a flat ceiling was looked up on a sheet by eye, not measured by code. The Drawing column names the sheet. Please check it."),
             ("p", "Question: the number is our best reading, and something is in doubt."),
             ("p", "See 7, 9: the numbers of all that is asked about a line, on the Questions sheet. Beside a line that is no question they change no quantity: the name of a room, the type of a wall."),
             ("p", "Waits for your answer: the number will stay or change with what you say."), ("", ""),
             ("h2", "Read this before you use a number"),
             ("p", next((f"A hole in a floor is still in our numbers, so the totals are too high. {q['says'][0]}" for q in got["questions"] if q["id"] == "floor_hole"), "")),
             *(("p", x) for x in got["notes"]),
             ("p", "Walls are lengths only. There are no heights, so no brick, block, plaster or paint areas. Windows are not in it. See the Not measured sheet.")]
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
