"""Read a firm's take-off (CSV or Excel) into our line shape (W1.16, ADR 0017). Standard library only.

A column map (JSON) says which column is which:

    {"sheet": "Take-off",                      # Excel only; optional, else the first sheet
     "header_row": 1,                          # optional, 1-based; the row with the column names
     "columns": {"section": "Trade", "description": "Item", "quantity": "Qty", "unit": "Unit"},
     "units": {"sq m": "m2", "lm": "m", "no": "nr"},          # optional: their unit words to ours
     "sections": {"Brickwork": "external_walls"},             # optional: their section words to ours
     "section_from_headings": false}           # optional: a row with a description and no quantity sets the section

"section" may be left out of "columns" when the firm has no section column. Rows with no quantity are skipped
(headings, notes). Each line gets a ref "R<row>" from its row number, so the firm's own row stays findable.

A column may be given by its letter instead of its name: "@D" is column D, whatever its header says (some take-offs
leave the description column without a header). A field may list several columns, ["@C", "@D"]: the first with text
in that row is used (a take-off that indents item descriptions one column right of the headings). "header_row": 0 means the sheet has no header row; then every
column is given by letter.

A take-off spread over several sheets lists them in "parts". Each part is laid over the top-level settings, so a
part names its sheet and only what differs:

    {"header_row": 4, "columns": {"description": "Description", "quantity": "Quantity", "unit": "Unit"},
     "parts": [{"sheet": "A Prelims"}, {"sheet": "C Substructure"},
               {"sheet": "Groundworks BOQ", "header_row": 5, "columns": {...}}]}

With parts, refs are "P<part>.R<row>" (P1 is the first part listed).
"""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from takeoff.review import SECTION_IDS, UNITS

FIELDS = ("section", "description", "quantity", "unit")
_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
BASE_UNITS = {"m": "m", "lm": "m", "m1": "m", "metre": "m", "metres": "m", "lin m": "m",
              "m2": "m2", "m²": "m2", "sq m": "m2", "sqm": "m2", "sq.m": "m2", "square metres": "m2",
              "m3": "m3", "m³": "m3", "cu m": "m3", "cum": "m3",
              "nr": "nr", "no": "nr", "no.": "nr", "each": "nr", "ea": "nr", "number": "nr",
              "item": "item", "sum": "item", "ps": "item", "p.s.": "item", "lot": "item",
              "t": "t", "tonne": "t", "tonnes": "t"}


class TakeoffImportError(ValueError):
    """The take-off or its column map cannot be read. The message says why, in plain English."""


def load_map(path: Path | str) -> dict:
    m = json.loads(Path(path).read_text())
    for part in _parts(m):
        missing = [f for f in ("description", "quantity", "unit") if f not in part.get("columns", {})]
        if missing:
            where = f" (sheet {part['sheet']!r})" if part.get("sheet") else ""
            raise TakeoffImportError(f"column map{where}: needs a column for {', '.join(missing)}")
    return m


def _parts(m: dict) -> list[dict]:
    """The map itself, or one map per entry of "parts", each entry laid over the top-level settings."""
    base = {k: v for k, v in m.items() if k != "parts"}
    if "parts" not in m:
        return [base]
    if not isinstance(m["parts"], list) or not m["parts"]:
        raise TakeoffImportError("column map: parts must be a list of sheets")
    return [base | part for part in m["parts"]]


def read_rows(path: Path | str, sheet: str | None = None) -> list[list[str]]:
    """All rows as text cells. CSV (utf-8, with or without a BOM) or .xlsx."""
    p = Path(path)
    if p.suffix.lower() == ".csv":
        text = p.read_bytes().decode("utf-8-sig", errors="replace")
        return [row for row in csv.reader(io.StringIO(text))]
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        return _xlsx_rows(p, sheet)
    raise TakeoffImportError(f"{p.name}: only .csv and .xlsx are read")


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref).group()
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def sheet_part(z: zipfile.ZipFile, name: str, sheet: str | None) -> str:
    """The zip member holding the sheet's cells (the first sheet when None)."""
    names = set(z.namelist())
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    sheets = [(s.get("name"), s.get(_REL)) for s in wb.find("m:sheets", _NS)]
    if not sheets:
        raise TakeoffImportError(f"{name}: no sheets")
    if sheet is not None and sheet not in [s for s, _ in sheets]:
        raise TakeoffImportError(f"{name}: no sheet called {sheet!r}; sheets: {', '.join(s for s, _ in sheets)}")
    rid = next(r for s, r in sheets if sheet is None or s == sheet)
    target = None
    if "xl/_rels/workbook.xml.rels" in names:
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        for r in rels:
            if r.get("Id") == rid:
                target = r.get("Target").lstrip("/")
                target = target if target.startswith("xl/") else "xl/" + target
    return target or "xl/worksheets/sheet1.xml"


def _xlsx_rows(path: Path, sheet: str | None) -> list[list[str]]:
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise TakeoffImportError(f"{path.name}: not an Excel file")
    with z:
        names = set(z.namelist())
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        ws = ET.fromstring(z.read(sheet_part(z, path.name, sheet)))
    rows: list[list[str]] = []
    for row in ws.iter(f"{{{_NS['m']}}}row"):
        r = int(row.get("r", len(rows) + 1))
        while len(rows) < r - 1:
            rows.append([])
        cells: list[str] = []
        for c in row.findall("m:c", _NS):
            i = _col_index(c.get("r")) if c.get("r") else len(cells)
            t = c.get("t")
            v = c.find("m:v", _NS)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{_NS['m']}}}t"))
            else:
                val = v.text if v is not None and v.text is not None else ""
            while len(cells) < i:
                cells.append("")
            cells.append(val)
        rows.append(cells)
    return rows


def _number(text: str) -> float | None:
    t = text.strip().replace(",", "")
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def import_takeoff(path: Path | str, colmap: dict) -> dict:
    """{'lines': [...], 'skipped': n, 'problems': [...]}. Lines: ref, section (ours or None), description, quantity,
    unit (ours), and unit_raw when it was not one of ours. With "parts", each sheet is read in turn and refs are
    "P<part>.R<row>"."""
    parts = _parts(colmap)
    lines, problems, skipped = [], [], 0
    for k, part in enumerate(parts, start=1):
        prefix = f"P{k}." if len(parts) > 1 else ""
        res = _import_sheet(read_rows(path, part.get("sheet")), part, prefix)
        lines += res["lines"]
        skipped += res["skipped"]
        problems += [prefix + pr for pr in res["problems"]]
    return {"lines": lines, "skipped": skipped, "problems": problems}


def _column(name: str, header: list[str]) -> int:
    """A column by its header name, or by its letter: "@D" is column D whatever its header says."""
    if re.fullmatch(r"@[A-Z]{1,3}", name):
        return _col_index(name[1:])
    if name not in header:
        raise TakeoffImportError(f"take-off: no column called {name!r}; columns: {', '.join(h for h in header if h)}")
    return header.index(name)


def _import_sheet(rows: list[list[str]], colmap: dict, prefix: str = "") -> dict:
    hr = colmap.get("header_row", 1)                         # 0: no header row, columns given by letter ("@D")
    if len(rows) < hr:
        raise TakeoffImportError("take-off: no header row")
    header = [h.strip() for h in rows[hr - 1]] if hr else []
    idx = {}
    for field, names in colmap["columns"].items():
        if field not in FIELDS:
            raise TakeoffImportError(f"column map: unknown field {field!r}")
        idx[field] = []
        for name in names if isinstance(names, list) else [names]:
            if not hr and not name.startswith("@"):
                raise TakeoffImportError(f"column map: with no header row, give columns by letter (\"@D\"), not {name!r}")
            idx[field].append(_column(name, header))
    units = {**BASE_UNITS, **{k.lower(): v for k, v in colmap.get("units", {}).items()}}
    secs = {k.lower(): v for k, v in colmap.get("sections", {}).items()}
    bad = [v for v in secs.values() if v not in SECTION_IDS]
    if bad:
        raise TakeoffImportError(f"column map: unknown section ids {', '.join(bad)}")
    def cell(row: list[str], f: str) -> str:                 # the first of the field's columns that has text
        return next((row[i].strip() for i in idx.get(f, []) if i < len(row) and row[i].strip()), "")
    lines, problems, skipped = [], [], 0
    current = None
    for n, row in enumerate(rows[hr:], start=hr + 1):
        desc, qty_text = cell(row, "description"), cell(row, "quantity")
        qty = _number(qty_text)
        if qty is None:
            if desc and colmap.get("section_from_headings"):
                current = secs.get(desc.lower(), current)
            skipped += 1
            if qty_text:
                problems.append(f"row {n}: quantity {qty_text!r} is not a number, skipped")
            continue
        raw_sec = cell(row, "section")
        section = secs.get(raw_sec.lower()) if raw_sec else current
        if section is None and raw_sec in SECTION_IDS:
            section = raw_sec
        raw_unit = cell(row, "unit")
        unit = units.get(raw_unit.lower(), raw_unit.lower() if raw_unit.lower() in UNITS else None)
        line = {"ref": f"{prefix}R{n}", "section": section, "description": desc, "quantity": qty, "unit": unit}
        if unit is None:
            line["unit_raw"] = raw_unit
            problems.append(f"row {n}: unit {raw_unit!r} is not mapped to one of {', '.join(UNITS)}")
        lines.append(line)
    return {"lines": lines, "skipped": skipped, "problems": problems}
