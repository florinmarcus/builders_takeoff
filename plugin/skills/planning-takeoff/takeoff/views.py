"""Markdown, spreadsheet and Excel views of a review file (W1.7, ADR 0004, ADR 0023). Made by code from the latest
version.

review.xlsx is the estimator's file: a Summary tab, one tab per section that applies, Questions and Not applicable.
It shows the NRM 1 code; review.md and review.csv hide it. Removed lines are left out of review.csv and review.xlsx.
The job's specifications (ADR 0024) are listed on the Summary tab and in review.md; each line's spec_ref shows in a
Specification column (the workbook always, review.md when the file lists specifications).
Never a price: no rate or price column, no formulas.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from xml.sax.saxutils import escape

from .review import DIMENSIONS, effective_line

LEVEL_WORD = {"good": "good", "partial": "partial", "missing": "missing"}
BASIS_WORD = {"dimensioned": "written on drawing", "scaled": "scaled from drawing", "counted": "counted",
              "assumed": "GUESS", "provisional": "provisional sum", "builder": "builder"}
CSV_COLUMNS = ["Section", "Ref", "Description", "Quantity", "Unit", "Rate", "Source", "How measured", "Basis",
               "Builder change"]


def qty(value: float | int) -> str:
    return f"{value:g}" if isinstance(value, float) else str(value)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def source_text(line: dict, drawings: dict) -> str:
    """The main drawing and page, then any other drawings the line's figures come from, '; ' between them."""
    src = line["source"]
    if "drawing" not in src:
        return BASIS_WORD[src["basis"]]
    cited = [src] + src.get("also", [])
    out = []
    for c in cited:
        d = drawings[c["drawing"]]
        rev = f" rev {d['revision']}" if d["revision"] not in ("", "-") else ""
        page = f", p{c['page']}" if "page" in c else ""
        out.append(f"{d['number']}{rev}{page}")
    return "; ".join(out)


def spec_text(line: dict, specs: dict) -> str:
    """Where the description's specification comes from: title, revision, page, clause or note (ADR 0024)."""
    ref = line.get("spec_ref")
    if not ref or ref["spec"] not in specs:
        return ""
    s = specs[ref["spec"]]
    out = s["title"] + (f" rev {s['revision']}" if s["revision"] not in ("", "-") else "")
    if "page" in ref:
        out += f", p{ref['page']}"
    if "clause" in ref:
        out += f", {ref['clause']}"
    return out


def change_text(line: dict) -> str:
    """Short: per version, the quantity and unit as was/now, other fields named, then the reasons once."""
    out = [f"v{line['added_in_version']}: added by builder"] if line["origin"] == "builder" else []
    by_version: dict[int, list[dict]] = {}
    for ch in line["changes"]:
        by_version.setdefault(ch["version"], []).append(ch)
    for ver, chs in by_version.items():
        what = []
        for ch in chs:
            f = ch["field"]
            if f == "removed":
                what.append("removed" if ch["now"] else "put back")
            elif f in ("quantity", "unit"):
                what.append(f"{f} was {_show(ch['was'])}, now {_show(ch['now'])}")
            elif f == "basis":
                what.append(f"basis now {BASIS_WORD[ch['now']]}")
            else:
                what.append(f"{f.replace('_', ' ')} changed")
        whys = list(dict.fromkeys(ch["why"] for ch in chs))
        out.append(f"v{ver}: {'; '.join(what)}. Why: {' '.join(whys)}")
    return " ".join(out)


def _show(v) -> str:
    return qty(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def to_markdown(doc: dict) -> str:
    h = doc["header"]
    drawings = {d["id"]: d for d in h["drawings"]}
    specs = {s["id"]: s for s in h.get("specifications", [])}
    out = [f"# Draft take-off: {h['job']['title']}", "",
           f"Job {h['job']['id']}" + (f", planning reference {h['job']['planning_reference']}"
                                      if "planning_reference" in h["job"] else "")
           + f". Version {doc['version']}, saved {doc['saved_at']}.", "",
           "A draft for the estimator to check. Not a price.", "",
           "## Drawings used", "",
           "| Drawing | Title | Rev | Scale | File (pages, SHA-256 start) | Scale checked |",
           "|---|---|---|---|---|---|"]
    for d in h["drawings"]:
        sc = d["scale_check"]
        out.append(f"| {_cell(d['number'])} | {_cell(d['title'])} | {_cell(d['revision'])} | {_cell(d['scale'])} "
                   f"| {_cell(d['file'])} ({d['pages']} p, {d['sha256'][:12]}) "
                   f"| {sc['status'].replace('_', ' ')}: {_cell(sc['how'])} |")
    if specs:
        out += ["", "## Specifications used", "", "| Id | Title | Rev | File (pages, SHA-256 start) |",
                "|---|---|---|---|"]
        out += [f"| {s['id']} | {_cell(s['title'])} | {_cell(s['revision'])} "
                f"| {_cell(s['file'])} ({s['pages']} p, {s['sha256'][:12]}) |" for s in specs.values()]

    for n, sec in enumerate(doc["sections"], start=1):
        out += ["", f"## {n}. {sec['title']}", ""]
        if sec["status"] == "not_applicable":
            out.append(f"Not applicable: {sec['reason']}")
        else:
            conf = sec["confidence"]
            out += ["Confidence:", ""]
            out += [f"- {dim}: **{LEVEL_WORD[conf[dim]['level']]}**. {conf[dim]['reason']}" for dim in DIMENSIONS]
            if sec["lines"]:
                spec_col = " Specification |" if specs else ""
                out += ["", f"| Ref | Description |{spec_col} Qty | Unit | Source | How measured | Builder change |",
                        "|---|---|" + ("---|" if specs else "") + "---|---|---|---|---|"]
                for raw in sec["lines"]:
                    line = effective_line(raw)
                    strike = "~~" if line["removed"] else ""
                    basis = line["source"]["basis"]
                    how = line["source"]["how_measured"]
                    if basis in ("assumed", "scaled", "builder", "provisional"):
                        how = f"{BASIS_WORD[basis]}: {how}"
                    spec = f" {_cell(spec_text(line, specs))} |" if specs else ""
                    out.append(f"| {strike}{line['ref']}{strike} | {strike}{_cell(line['description'])}{strike} |{spec}"
                               f" {qty(line['quantity'])} | {line['unit']} | {_cell(source_text(line, drawings))} "
                               f"| {_cell(how)} | {_cell(change_text(raw))} |")
        for note in sec["notes"]:
            by = "" if note["added_in_version"] == 1 else f" (builder, v{note['added_in_version']})"
            out += ["", f"Note{by}: {note['text']}"]

    out += ["", "## Questions", ""]
    if not doc["questions"]:
        out.append("None.")
    for q in doc["questions"]:
        about = f"line {q['line_ref']}" if "line_ref" in q else q["section"].replace("_", " ")
        out.append(f"- **{q['id']}** ({about}): {q['text']}")
        if not q["answers"]:
            out.append("  - Open.")
        for a in q["answers"]:
            out.append(f"  - Answer (v{a['version']}): {a['text']}")
    return "\n".join(out) + "\n"


def to_csv(doc: dict) -> str:
    drawings = {d["id"]: d for d in doc["header"]["drawings"]}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for sec in doc["sections"]:
        for raw in sec["lines"]:
            line = effective_line(raw)
            if line["removed"]:
                continue
            w.writerow([sec["title"], line["ref"], line["description"], qty(line["quantity"]), line["unit"], "",
                        source_text(line, drawings), line["source"]["how_measured"],
                        BASIS_WORD[line["source"]["basis"]], change_text(raw)])
    return buf.getvalue()


# ---- review.xlsx (ADR 0023): SpreadsheetML written with zipfile, standard library only -------------------------

XLSX_COLUMNS = ["Ref", "Description", "Specification", "Quantity", "Unit", "Basis", "Drawing", "Page", "How measured",
                "NRM 1 code", "Question"]
XLSX_WIDTHS = [7, 50, 30, 10, 7, 20, 22, 6, 50, 10, 45]
_BAD_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")
_BAD_XML_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
# Cell styles (cellXfs index): 0 plain, 1 header (bold, grey), 2 wrapped text, 3 bold title.
PLAIN, HEADER, WRAP, TITLE = 0, 1, 2, 3


def sheet_name(title: str, used: set) -> str:
    """A legal, unique tab name: no []:*?/\\, not starting or ending with ', at most 31 characters."""
    name = _BAD_SHEET_CHARS.sub("-", title).strip().strip("'").strip() or "Sheet"
    name = name[:31].rstrip()
    base, n = name, 2
    while name.lower() in used:
        tail = f" ({n})"
        name = base[:31 - len(tail)].rstrip() + tail
        n += 1
    used.add(name.lower())
    return name


def _col_letter(i: int) -> str:
    out = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        out = chr(65 + r) + out
    return out


def _xml_text(text) -> str:
    return escape(_BAD_XML_CHARS.sub("", str(text))[:32767], {'"': "&quot;"})


def _xcell(ref: str, value, style: int) -> str:
    s = f' s="{style}"' if style else ""
    if value is None or value == "":
        return f'<c r="{ref}"{s}/>' if style else ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}"{s}><v>{repr(value) if isinstance(value, float) else value}</v></c>'
    return f'<c r="{ref}"{s} t="inlineStr"><is><t xml:space="preserve">{_xml_text(value)}</t></is></c>'


def _sheet_xml(rows: list, widths: list, wrap_cols: tuple = (), freeze: bool = True, selected: bool = False) -> str:
    """rows: lists of values, or (values, style) for a styled row (header, title)."""
    out = []
    for r, row in enumerate(rows, start=1):
        values, style = row if isinstance(row, tuple) else (row, None)
        cells = "".join(_xcell(f"{_col_letter(c)}{r}", v,
                               style if style is not None else (WRAP if c in wrap_cols else PLAIN))
                        for c, v in enumerate(values))
        out.append(f'<row r="{r}">{cells}</row>' if cells else f'<row r="{r}"/>')
    pane = ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>') if freeze else ""
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, start=1))
    tab = ' tabSelected="1"' if selected else ""
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="{_MAIN}" xmlns:r="{_REL}">'
            f'<sheetViews><sheetView workbookViewId="0"{tab}>{pane}</sheetView></sheetViews>'
            f'<sheetFormatPr defaultRowHeight="15"/><cols>{cols}</cols>'
            f'<sheetData>{"".join(out)}</sheetData></worksheet>')


def _drawing_page(line: dict, drawings: dict) -> tuple:
    src = line["source"]
    if "drawing" not in src:
        return "", ""
    cited = [src] + src.get("also", [])
    names = []
    for c in cited:
        d = drawings[c["drawing"]]
        names.append(d["number"] + (f" rev {d['revision']}" if d["revision"] not in ("", "-") else ""))
    pages = [c["page"] for c in cited if "page" in c]
    page = pages[0] if len(pages) == 1 and len(cited) == 1 else "; ".join(str(p) for p in pages)
    return "; ".join(names), page


def _open_questions(doc: dict) -> list:
    return [q for q in doc["questions"] if not q["answers"]]


def xlsx_sheets(doc: dict) -> list:
    """(tab name, rows, widths, wrapped columns, freeze header) for each tab, in order."""
    h = doc["header"]
    job = h["job"]
    drawings = {d["id"]: d for d in h["drawings"]}
    specs = {s["id"]: s for s in h.get("specifications", [])}
    opened = _open_questions(doc)
    used = {"summary", "questions", "not applicable"}
    sheets = []

    summary = [(["Draft take-off", job["title"]], TITLE),
               ["A draft for the estimator to check. Not a price."], [],
               ["Job", job["id"]]]
    if "planning_reference" in job:
        summary.append(["Planning reference", job["planning_reference"]])
    summary += [["Version", doc["version"]], ["Saved", doc["saved_at"]], ["Made by", doc["made_by"]], [],
                (["Drawing", "Title", "Revision", "Scale", "Scale check", "How checked"], HEADER)]
    for d in h["drawings"]:
        sc = d["scale_check"]
        summary.append([d["number"], d["title"], d["revision"], d["scale"], sc["status"].replace("_", " "), sc["how"]])
    summary += [[], (["Specification", "Title", "Revision", "Pages", "File"], HEADER)]
    summary += [[s["id"], s["title"], s["revision"], s["pages"], s["file"]] for s in specs.values()] or \
        [["None", "No specification in the job folder: descriptions come from the drawings only."]]
    summary += [[], (["Section", "Tab", "Status", "Lines", "Open questions"], HEADER)]

    section_sheets, not_applicable = [], []
    for n, sec in enumerate(doc["sections"], start=1):
        if sec["status"] == "not_applicable":
            not_applicable.append([sec["title"], sec["reason"]])
            summary.append([sec["title"], "", "not applicable", 0, 0])
            continue
        tab = sheet_name(f"{n} {sec['title']}", used)
        rows = [(XLSX_COLUMNS, HEADER)]
        standing = [ln for ln in map(effective_line, sec["lines"]) if not ln["removed"]]
        for line in standing:
            drawing, page = _drawing_page(line, drawings)
            qs = "; ".join(f"{q['id']}: {q['text']}" for q in opened if q.get("line_ref") == line["ref"])
            rows.append([line["ref"], line["description"], spec_text(line, specs), line["quantity"], line["unit"],
                         BASIS_WORD[line["source"]["basis"]], drawing, page, line["source"]["how_measured"],
                         line.get("nrm1_code", ""), qs])
        if not standing:
            rows.append(["", "No lines measured in this section."])
        for q in opened:
            if q["section"] == sec["id"] and "line_ref" not in q:
                rows.append([""] * (len(XLSX_COLUMNS) - 1) + [f"{q['id']}: {q['text']}"])
        for note in sec["notes"]:
            rows.append(["", f"Note: {note['text']}"])
        n_open = sum(1 for q in opened if q["section"] == sec["id"])
        summary.append([sec["title"], tab, "applies", len(standing), n_open])
        section_sheets.append((tab, rows, XLSX_WIDTHS, (1, 2, 8, 10), True))

    sheets.append(("Summary", summary, [22, 50, 10, 14, 14, 50], (1, 5), False))
    sheets += section_sheets
    questions = [(["Question", "Section", "Line ref", "Text"], HEADER)]
    titles = {s["id"]: s["title"] for s in doc["sections"]}
    questions += [[q["id"], titles.get(q["section"], q["section"]), q.get("line_ref", ""), q["text"]] for q in opened]
    if not opened:
        questions.append(["", "", "", "No open questions."])
    sheets.append(("Questions", questions, [10, 28, 9, 80], (3,), True))
    na = [(["Section", "Reason"], HEADER)] + (not_applicable or [["None", ""]])
    sheets.append(("Not applicable", na, [28, 80], (1,), True))
    return sheets


_STYLES = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<styleSheet xmlns="{_MAIN}">'
           '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
           '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
           '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/><bgColor indexed="64"/></patternFill></fill>'
           '</fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="4">'
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top"/></xf>'
           '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1">'
           '<alignment vertical="top" wrapText="1"/></xf>'
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
           '<alignment vertical="top" wrapText="1"/></xf>'
           '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
           '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
           '</styleSheet>')


def to_xlsx(doc: dict) -> bytes:
    """The latest version as an Excel workbook with tabs (ADR 0023). Opens in Excel and LibreOffice."""
    sheets = xlsx_sheets(doc)
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    parts = {
        "[Content_Types].xml": head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{ct}.sheet.main+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{ct}.styles+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{ct}.worksheet+xml"/>'
                  for i in range(1, len(sheets) + 1)) + "</Types>",
        "_rels/.rels": head + f'<Relationships xmlns="{_PKG}"><Relationship Id="rId1" Type="{_REL}/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": head + f'<workbook xmlns="{_MAIN}" xmlns:r="{_REL}">'
        '<bookViews><workbookView activeTab="0"/></bookViews><sheets>'
        + "".join(f'<sheet name="{_xml_text(name)}" sheetId="{i}" r:id="rId{i}"/>'
                  for i, (name, *_rest) in enumerate(sheets, start=1)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": head + f'<Relationships xmlns="{_PKG}">'
        + "".join(f'<Relationship Id="rId{i}" Type="{_REL}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                  for i in range(1, len(sheets) + 1))
        + f'<Relationship Id="rId{len(sheets) + 1}" Type="{_REL}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": _STYLES,
    }
    for i, (name, rows, widths, wrap, freeze) in enumerate(sheets, start=1):
        parts[f"xl/worksheets/sheet{i}.xml"] = _sheet_xml(rows, widths, wrap, freeze, selected=(i == 1))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, text in parts.items():
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))   # same bytes for the same review
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, text.encode("utf-8"))
    return buf.getvalue()
