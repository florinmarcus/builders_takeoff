"""The draft take-off as one workbook a person opens (design: architecture/design/draft.md, "The workbook"). It works nothing out. No price anywhere."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from bim.draft.takeoff import BY_EYE, IN_DOUBT, NO_DOUBT, SAID, WAITS, Draft, DraftLine, who
from bim.joblist.doubts import ESTIMATOR, PLAN, US

FONT, POINTS, HIGHEST = "Arial", 13.5, 409.0      # the height of one line of text, and the most a row can be
HEAD, SECTION, ITEM, TOTAL = (PatternFill("solid", fgColor=c) for c in ("1F3A5F", "C9D6E8", "F4F6F9", "E8ECF2"))
STATE = {NO_DOUBT: "DDF0E0", BY_EYE: "D9ECF7", IN_DOUBT: "FBE5CC", WAITS: "FFF6D6", SAID: "E3DDF3"}
MEANS = {NO_DOUBT: "our code measured or counted it and nothing we read speaks against it. Nobody has checked it.", BY_EYE: "a size was looked up on a sheet by eye, not measured by code. The sheet is named. Please check it.",
         IN_DOUBT: "the number is our best reading, and something may change it. The last column says what.", WAITS: "it stands on a guess until you answer the question in the last column.",
         SAID: "it stands on an answer you gave."}
WHO = {ESTIMATOR: "You", PLAN: "Anyone who looks at the plan", US: "Nobody: we do not measure it yet"}
RULE = Border(bottom=Side(style="thin", color="D0D5DD"))
COLUMNS = (("Ref", 8), ("Storey", 14), ("Description", 44), ("Quantity", 11), ("Unit", 6), ("How it was measured", 58), ("Sheet and page", 30), ("How far to trust it", 17), ("What is in doubt", 64))
TRUST = 8                                 # the column that takes the colour
NOT_CHECKED = "NOBODY HAS CHECKED THESE NUMBERS. It is a draft for an estimator to check. No prices. Do not order or quote from it."


def write(d: Draft, job: str, path: Path, notes: Sequence[str] = ()) -> Path:
    """`notes`: what a person must know of this one job, such as a scale nobody could check. They stand on the first sheet."""
    book = Workbook()
    _first(book.active, d, job, notes)
    _takeoff(book.create_sheet("Draft take-off"), d, job)
    _table(book.create_sheet("Not measured"), "Not measured", "What a house needs and this draft does not hold, the kinds of work that cost most first. Nothing here is a zero: it is not known.",
           (("What", 58), ("Storey", 16), ("Why not", 64), ("Where to look", 60)), [(x.name, x.storey or "Whole house", x.why, x.where) for x in d.not_measured])
    _table(book.create_sheet("Asked of the job"), "Asked of the job", "What is open and stands on no line above.", (("Storey", 16), ("Question", 100), ("Who can answer", 32)),
           [(", ".join(dict.fromkeys(y.storey for y in d.whole_job if y.text == t)), t, "; ".join(dict.fromkeys(WHO[who(y)] for y in d.whole_job if y.text == t))) for t in _asked(d)])
    book.save(path)
    return path


def _asked(d: Draft) -> list[str]:
    """What is asked of the job, each question once, however many storeys it is asked of."""
    return list(dict.fromkeys(x.text for x in d.whole_job))


def _put(ws: Worksheet, row: int, column: int, value: object, *, bold: bool = False, size: int = 10, colour: str = "000000") -> Cell:
    """A value in a cell. Words are words: a room's name that starts with "=" is no formula, and a sign no workbook can hold is left out."""
    cell = ws.cell(row, column)
    if isinstance(value, str):
        cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
        cell.data_type = "s"
    else:
        cell.value = value
    cell.font, cell.alignment = Font(name=FONT, size=size, bold=bold, color=colour), Alignment(wrap_text=True, vertical="top")
    return cell


def _high(texts: Iterable[tuple[object, float]]) -> float:
    """How high a row must be for these texts, each in a column this wide; no higher than a workbook can hold."""
    return min(HIGHEST, POINTS * max(sum(-(-len(part) // max(1, int(wide * 1.1))) or 1 for part in str(text).split("\n")) for text, wide in texts) + 3)


def _page(ws: Worksheet, title: str, note: str, columns: Sequence[tuple[str, int]]) -> None:
    """Its title, its note and the heads of its columns, on rows 1 to 3."""
    for row, text, size, bold, colour in ((1, title, 14, True, "000000"), (2, note, 10, False, "555555")):
        _put(ws, row, 1, text, size=size, bold=bold, colour=colour).alignment = Alignment(wrap_text=False)
    for c, (head, wide) in enumerate(columns, 1):
        _put(ws, 3, c, head, bold=True, colour="FFFFFF").fill = HEAD
        ws.column_dimensions[get_column_letter(c)].width = wide
    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 8, 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "3:3"


def _table(ws: Worksheet, title: str, note: str, columns: Sequence[tuple[str, int]], rows: Sequence[Sequence[str]]) -> None:
    _page(ws, title, note, columns)
    for n, row in enumerate(rows, 4):
        for c, text in enumerate(row, 1):
            _put(ws, n, c, text).border = RULE
        ws.row_dimensions[n].height = _high(zip(row, (wide for _, wide in columns), strict=True))


def _takeoff(ws: Worksheet, d: Draft, job: str) -> None:
    _page(ws, f"{job}: draft take-off", NOT_CHECKED, COLUMNS)
    ws["A2"].font = Font(name=FONT, size=11, bold=True, color="B00020")
    n = 4
    for group in d.groups:
        _band(ws, n, group.title, SECTION, 12)
        n += 1
        for place, lines in group.items:
            _band(ws, n, f"{place.title}. {place.note}".strip(), ITEM, 10)
            n += 1
            for x in lines:
                _line(ws, n, x)
                n += 1


def _band(ws: Worksheet, row: int, text: str, fill: PatternFill, size: int) -> None:
    """A heading across all columns."""
    _put(ws, row, 1, text, bold=True, size=size)
    for c in range(1, len(COLUMNS) + 1):
        ws.cell(row, c).fill = fill
    ws.merge_cells(start_row=row, end_row=row, start_column=1, end_column=len(COLUMNS))
    ws.row_dimensions[row].height = _high([(text, sum(w for _, w in COLUMNS))]) + size - 8


def _line(ws: Worksheet, row: int, x: DraftLine) -> None:
    doubt = "\n".join((*x.doubts, *(f"Also asked, and changes no number here: {t}" for t in x.asked)))
    values = x.ref, x.line.storey, x.description, x.line.quantity, x.line.unit, x.how, "\n".join(x.sheets), x.state, doubt
    for c, value in enumerate(values, 1):
        cell = _put(ws, row, c, value, bold=x.is_total and c < 6)
        cell.border = RULE
        if x.is_total:
            cell.fill = TOTAL
    ws.cell(row, 4).number_format = "0" if x.line.unit == "nr" else "0.00"
    ws.cell(row, 4).alignment = Alignment(horizontal="right", vertical="top", indent=1)
    ws.cell(row, TRUST).fill = PatternFill("solid", fgColor=STATE[x.state])
    ws.row_dimensions[row].height = _high((v, wide) for v, (head, wide) in zip(values, COLUMNS, strict=True) if head != "Quantity")


def _first(ws: Worksheet, d: Draft, job: str, notes: Sequence[str]) -> None:
    ws.title = "Read me first"
    count, unsettled = Counter(x.state for x in d.lines), sum(len(g.lines) for g in d.groups if g.section is None)
    text = [(16, f"{job}: draft take-off from the drawings"), (11, NOT_CHECKED), *([(12, "Read this before you use a number"), *((10, x) for x in notes)] if notes else []), (12, "What is in it"),
            (10, f"{len(d.lines)} lines, by NRM 2 work section. {'; '.join(f'{s}: {count[s]}' for s in STATE if count[s])}."),
            *([(10, f"{unsettled} lines stand under 'Section not settled': the drawings, as read, do not say which section they belong to. Each item says what decides.")] if unsettled else []),
            (10, f"{len(d.not_measured)} things are not measured. They have a sheet of their own, and none of them is a zero."),
            (10, f"{len(_asked(d))} questions stand on no line. They are on the sheet 'Asked of the job'."),
            (12, "How to read a line"), (10, "Lengths in m, areas in m2, nr is a count. Areas and lengths are shown to two decimals; the cell holds the number unrounded."),
            (10, "Totals are in bold and add up the lines above them. Do not add a total to its lines."),
            (12, "How far to trust it"), *((10, f"{s}: {MEANS[s]}") for s in STATE)]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 120
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    for n, (size, words) in enumerate(text, 1):
        _put(ws, n, 1, words, size=size, bold=size > 10)
        ws.row_dimensions[n].height = _high([(words, 115)]) + (size - 10) * 2


__all__ = ["write"]
