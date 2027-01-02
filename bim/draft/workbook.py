"""The draft take-off as one workbook a person opens (design: architecture/design/draft.md, "The workbook"). It works nothing out. No price anywhere."""
from __future__ import annotations

import re
import textwrap
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from bim.draft.beside import NOTHING, Beside
from bim.draft.causes import STILL_IN, Cause
from bim.draft.takeoff import BY_EYE, IN_DOUBT, NO_DOUBT, SAID, WAITS, Draft, DraftLine, runs
from bim.joblist.doubts import ESTIMATOR, PLAN, US
from bim.joblist.scope import NOT_HOME, NOT_YOURS, STAYS

FONT, POINTS, MOST = "Arial", 13.5, 29      # the height of one line of text, and the most of them in a row: a workbook allows 409 points
HEAD, SECTION, ITEM, TOTAL = (PatternFill("solid", fgColor=c) for c in ("1F3A5F", "C9D6E8", "F4F6F9", "E8ECF2"))
STATE = {NO_DOUBT: "DDF0E0", BY_EYE: "D9ECF7", IN_DOUBT: "FBE5CC", WAITS: "FFF6D6", SAID: "E3DDF3"}
MEANS = {NO_DOUBT: "our code measured or counted it and nothing we read speaks against it. Nobody has checked it.", BY_EYE: "a size was looked up on a sheet by eye, not measured by code. The sheet is named. Please check it.",
         IN_DOUBT: "the number is our best reading, and at least one open question may change it. Look at those questions before you use it. The last column names them.", WAITS: "it stands on a guess until you answer the question named in the last column.",
         SAID: "it stands on an answer you gave."}
WHO = {ESTIMATOR: "You", PLAN: "Anyone who looks at the plan", US: "Nobody: we do not measure it yet"}
RULE = Border(bottom=Side(style="thin", color="D0D5DD"))
COLUMNS = (("Ref", 8), ("Storey", 14), ("Description", 44), ("Quantity", 11), ("Unit", 6), ("How it was measured", 58), ("Sheet and page", 30), ("How far to trust it", 17), ("What is in doubt", 64))
ON_PICTURE, ROOMS = "On the picture", "Rooms on the picture"                       # there only where the rooms have numbers (W1.587)
FIRST_WIDE = 120
BY_OLD_PLAN = "By the old plan, laid over the new one by our code. Check it on the two plans"
AFTER = 2                                 # the columns before the one with the numbers
TOP = 5                                   # questions named on the first sheet
NOT_CHECKED = "NOBODY HAS CHECKED THESE NUMBERS. It is a draft for an estimator to check. No prices. Do not order or quote from it."


QUESTIONS = (("No.", 7), ("Question", 70), ("Who can answer", 20), ("Storey", 16), ("Lines it can change", 11), ("Of them, with nothing else in doubt", 14), ("How much those lines hold", 20),
             ("Which lines", 42), ("Also named on, and changes no number there", 34))
REPLIES = (("No.", 7), ("What you were asked", 70), ("What you said", 40), ("What we did with it", 60), ("Storey", 16), ("Which lines", 42))
ASIDE = "What you said is not in this draft, as measured, by your reason. Nothing in doubt here is asked about."
WHY = {NOT_HOME: ("Not of this home", "As a porch, a terrace or a garden wall. A wall between it and a room of the home is in the draft."),
       NOT_YOURS: ("Not your work", "A wall between one of these rooms and a room of yours is in your part."),
       STAYS: ("It stays as it is", "Floors and ceilings of the old house, by your answer. The m2 are as measured, and are no work.")}
UNUSED = "No floor of this draft was read with these pages. Those with a title of a plan, a section or an elevation stand first."
ANSWERED = "Each answer stands here once. None of these is asked again."
HOW_MUCH = ("Each question stands here once, the one with most hanging on it first. The amounts only show how much hangs on it: they add floors, ceilings and walls together. Do not price from them.")


Columns = Sequence[tuple[str, int]]


@dataclass(frozen=True)
class Rooms:
    """Where each room is: `numbers`, by storey and room, what stands in it on the picture of its floor; `pictures`, by floor. With no number every sheet is
    as it was before."""
    numbers: Mapping[tuple[str, str], str]
    pictures: Mapping[str, Sequence[str]]

    @property
    def columns(self) -> Columns:
        return (*COLUMNS[:AFTER], (ON_PICTURE, 13), *COLUMNS[AFTER:]) if self.numbers else COLUMNS

    @property
    def of_questions(self) -> Columns:
        return (*QUESTIONS, (ROOMS, 42)) if self.numbers else QUESTIONS

    @property
    def said(self) -> list[str]:
        """For the first sheet."""
        where = "; ".join(f"{floor}: {', '.join(names)}" for floor, names in self.pictures.items())
        told = (f"Where each room is: its number stands in the column '{ON_PICTURE}', and on the picture of its floor, as you saw it at the second stop. "
                f"Keep the folder of the pictures beside this workbook, also when you send it on. {where}.")
        return [told] if self.numbers and where else []

    def beside(self, x: DraftLine | None, row: Sequence[object]) -> Sequence[object]:
        """A row with the number of its room, which a line of no room has not."""
        said = self.numbers.get((x.line.storey, x.line.room), "") if x and x.line.room else ""
        return (*row[:AFTER], said, *row[AFTER:]) if self.numbers else row

    def named(self, x: Cause, row: Sequence[object]) -> Sequence[object]:
        """A question with the rooms it is about, floor by floor."""
        on = {(d.storey, i) for d in x.doubts for i in d.about}
        by: dict[str, list[str]] = {}
        for (storey, _), said in sorted(((k, v) for k, v in self.numbers.items() if k in on), key=lambda y: [int(n) for n in re.findall(r"\d+", y[1])]):
            by.setdefault(storey, []).append(said)
        told = "\n".join(f"{storey}: {', '.join(by[storey])}" for storey in dict.fromkeys((*x.storeys, *by)) if storey in by)
        return (*row, told) if self.numbers else row

    def link(self, cell: Cell, storey: str) -> None:
        if cell.value and storey in self.pictures:
            cell.hyperlink = self.pictures[storey][0]
            cell.font = Font(name=FONT, size=10, color="0563C1", underline="single")


def write(d: Draft, job: str, path: Path, notes: Sequence[str] = (), beside: Beside = NOTHING) -> Path:
    """`notes`: what a person must know of this one job, such as a scale nobody could check. They stand on the first sheet."""
    book = Workbook()
    rooms = Rooms(d.on_picture, beside.pictures)
    _first(book.active, d, job, [*notes, *rooms.said])
    _takeoff(book.create_sheet("Draft take-off"), d, job, rooms)
    if d.aside:
        _aside(book.create_sheet("Not in this draft"), d.aside, rooms)
    _table(book.create_sheet("Questions"), "Questions", HOW_MUCH, rooms.of_questions, [rooms.named(x, _question(x)) for x in d.causes])
    if d.replies:
        _table(book.create_sheet("Your answers"), "Your answers", ANSWERED, REPLIES, [(x.name, x.about, x.said, x.did, ", ".join(x.storeys), runs(x.refs) or "None") for x in d.replies])
    _table(book.create_sheet("Not measured"), "Not measured", "What a house needs and this draft does not hold, the kinds of work that cost most first. Nothing here is a zero: it is not known.",
           (("Ref", 8), ("What", 58), ("Storey", 16), ("Why not", 64), ("Where to look", 60)), [(x.ref, x.name, x.storey or "Whole house", "\n".join((*([x.why] if x.why else []), *x.words)), x.where) for x in d.not_measured])
    if beside.unused:
        _table(book.create_sheet("Pages not used"), "Pages not used", UNUSED, (("File", 70), ("Page", 8), ("By its title", 40)), beside.unused)
    book.save(path)
    return path


def _aside(ws: Worksheet, lines: Sequence[DraftLine], rooms: Rooms) -> None:
    """What a person said is not in the draft, as it was measured: a heading for each reason."""
    _page(ws, "Not in this draft", ASIDE, rooms.columns)
    n = 4
    for reason in dict.fromkeys(x.reason for x in lines):
        for text, bold in zip(WHY[reason], (True, False), strict=True):
            _put(ws, n, 1, text, bold=bold, size=12 if bold else 10).alignment = Alignment(wrap_text=False)
            n += 1
        for x in (x for x in lines if x.reason == reason):
            n = _line(ws, n, x, rooms)
        n += 1


def _question(x: Cause) -> tuple[str | int, ...]:
    much = "\n".join(f"{n:.0f} nr" if unit == "nr" else f"{n:.2f} {unit}" for unit, n in x.amount.items())
    return x.name, x.text, "; ".join(WHO[w] for w in x.who), ", ".join(x.storeys), len(x.refs), x.alone, much, runs(x.refs) or "None", runs(x.named)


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


def _wrapped(text: object, wide: float) -> list[str]:
    """The lines a text takes in a column this wide."""
    return [x for part in str(text).split("\n") for x in textwrap.wrap(part, max(1, int(wide)), replace_whitespace=False) or [""]]


def _high(texts: Iterable[tuple[object, float]]) -> float:
    """How high a row must be for these texts, each in a column this wide."""
    return POINTS * max(len(_wrapped(text, wide)) for text, wide in texts) + 3


def _fitted(values: Sequence[object], wides: Sequence[float]) -> list[list[object]]:
    """The row, or as many rows as its words need: none is cut off, and none is higher than a workbook allows. Only the first has its numbers."""
    lines = [_wrapped(v, w) if isinstance(v, str) else [] for v, w in zip(values, wides, strict=True)]
    if max(map(len, lines), default=0) <= MOST:
        return [list(values)]
    cut = [["\n".join(x[n:n + MOST]) for n in range(0, len(x), MOST)] if len(x) > MOST else [v] for x, v in zip(lines, values, strict=True)]
    return [list(row) for row in zip_longest(*cut)]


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


def _table(ws: Worksheet, title: str, note: str, columns: Sequence[tuple[str, int]], rows: Sequence[Sequence[object]]) -> None:
    _page(ws, title, note, columns)
    n = 4
    for row in rows:
        n = _row(ws, n, row, columns)


def _row(ws: Worksheet, n: int, values: Sequence[object], columns: Sequence[tuple[str, int]]) -> int:
    """One row of a table, its ref first, and the rows it goes on in. Returns the number of the next."""
    wides = [wide for _, wide in columns]
    for k, part in enumerate(_fitted(values, wides)):
        for c, value in enumerate([f"{values[0]} goes on", *part[1:]] if k else part, 1):
            cell = _put(ws, n, c, value)
            cell.border = RULE
            if isinstance(value, int | float):
                cell.alignment = Alignment(horizontal="right", vertical="top", indent=1)
        ws.row_dimensions[n].height = _high((v, w) for v, w in zip(part, wides, strict=True) if isinstance(v, str))
        n += 1
    return n


def _takeoff(ws: Worksheet, d: Draft, job: str, rooms: Rooms) -> None:
    _page(ws, f"{job}: draft take-off", NOT_CHECKED, rooms.columns)
    ws["A2"].font = Font(name=FONT, size=11, bold=True, color="B00020")
    n = 4
    for group in d.groups:
        _band(ws, n, group.title, SECTION, 12, rooms.columns)
        n += 1
        for place, lines in group.items:
            _band(ws, n, f"{place.title}. {place.note}".strip(), ITEM, 10, rooms.columns)
            n += 1
            for x in lines:
                n = _line(ws, n, x, rooms)


def _band(ws: Worksheet, row: int, text: str, fill: PatternFill, size: int, columns: Columns) -> None:
    """A heading across all columns."""
    _put(ws, row, 1, text, bold=True, size=size)
    for c in range(1, len(columns) + 1):
        ws.cell(row, c).fill = fill
    ws.merge_cells(start_row=row, end_row=row, start_column=1, end_column=len(columns))
    ws.row_dimensions[row].height = _high([(text, sum(w for _, w in columns))]) + size - 8


def _line(ws: Worksheet, row: int, x: DraftLine, rooms: Rooms) -> int:
    at = {name: c for c, (name, _) in enumerate(rooms.columns, 1)}
    words, trust = at["Description"], at["How far to trust it"]
    its = (x.ref, x.storey, x.description, x.line.quantity, x.line.unit, x.how, "\n".join(x.sheets), x.state, "\n".join(x.words))
    after = _row(ws, row, rooms.beside(x, its), rooms.columns)
    for cell in (ws.cell(n, c) for n in range(row, after) for c in range(1, len(rooms.columns) + 1) if x.is_total):
        cell.fill, cell.font = TOTAL, Font(name=FONT, size=10, bold=cell.column <= at["Unit"])
    ws.cell(row, at["Quantity"]).number_format = "0" if x.line.unit == "nr" else "0.00"
    ws.cell(row, trust).fill = PatternFill("solid", fgColor=STATE[x.state])
    if ON_PICTURE in at:
        rooms.link(ws.cell(row, at[ON_PICTURE]), x.line.storey)
    for what, number, sheet in x.of_it:                       # in no total, and with no ref: no question hangs on them
        had, after = after, _row(ws, after, rooms.beside(None, ("", "", f"of it, {what}", number, x.line.unit, BY_OLD_PLAN, sheet, "", "")), rooms.columns)
        ws.cell(had, words).alignment = Alignment(wrap_text=True, vertical="top", indent=2)
        ws.cell(had, at["Quantity"]).number_format = "0.00"
    return after


def _first(ws: Worksheet, d: Draft, job: str, notes: Sequence[str]) -> None:
    ws.title = "Read me first"
    open_ = [x for x in d.causes if x.refs]
    # what is still in the walls too, however few lines it touches
    top = open_[:TOP] + [x for x in open_[TOP:] if x.short in STILL_IN]
    count, unsettled = Counter(x.state for x in d.lines), sum(len(g.lines) for g in d.groups if g.section is None)
    text = [(16, f"{job}: draft take-off from the drawings"), (11, NOT_CHECKED), *([(12, "Read this before you use a number"), *((10, x) for x in notes)] if notes else []), (12, "What is in it"),
            (10, f"{len(d.lines)} lines, by NRM 2 work section. {'; '.join(f'{s}: {count[s]}' for s in STATE if count[s])}."),
            *([(10, f"{unsettled} lines stand under 'Section not settled': the drawings, as read, do not say which section they belong to. Each item says what decides.")] if unsettled else []),
            *((10, x) for x in dict.fromkeys(f"{p.title.partition(', less')[0]}: {p.says}" for g in d.groups for p, _ in g.items if p.says)),
            (10, f"{len(d.not_measured)} things are not measured. They have a sheet of their own, and none of them is a zero."),
            (10, f"{len(d.causes)} questions are open. Each stands once, in full, on the sheet 'Questions': who can answer it, and every line that hangs on it. A line names its questions by number, Q1, Q2 and on."),
            *([(10, f"{len(d.replies)} answer{' of yours is' if len(d.replies) == 1 else 's of yours are'} on the sheet 'Your answers', with what we did with each. A line in doubt may name one, A1 and on: it is written down, and the number does not have it yet.")] if d.replies else []),
            *([(12, "What most hangs on"), *((10, f"{x.name}, {x.short}: it can change {len(x.refs)} line{'' if len(x.refs) == 1 else 's'}; {x.alone} with nothing else in doubt.") for x in top)] if top else []),
            (12, "How to read a line"), (10, "Lengths in m, areas in m2, nr is a count. Areas and lengths are shown to two decimals; the cell holds the number unrounded."),
            (10, "Totals are in bold and add up the lines above them. Do not add a total to its lines."),
            (12, "How far to trust it"), *((10, f"{s}: {MEANS[s]}") for s in STATE)]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = FIRST_WIDE
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    for n, (size, words) in enumerate(((size, part) for size, words in text for part, in _fitted([words], [FIRST_WIDE - 5])), 1):
        _put(ws, n, 1, words, size=size, bold=size > 10)
        ws.row_dimensions[n].height = _high([(words, (FIRST_WIDE - 5) * 10 / size)]) * size / 10


__all__ = ["write"]
