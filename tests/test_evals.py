"""W1.16: the eval importer, matcher, scorer, source check and runner (ADR 0017). Made-up data only.

PDFs are written by the tests themselves (no drawing files in git). A public council job can be checked locally by
pointing EVALS_PUBLIC_DRAWING at its PDF (skipped otherwise).
"""
import copy
import csv
import json
import os
import re
import shutil
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

from tests.drawn_mark import mark as mark_drawn

from evals import importer, match, run, score, source_check
from evals.pdftext import Pdf, PdfError, page_text
from takeoff.files import load
from takeoff.review import SECTION_IDS, validate

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "rear-extension"


# ---------------------------------------------------------------- a tiny PDF writer for the tests

def make_pdf(path: Path, pages: list[list[str] | None], *, flate=False, tounicode=False, bad_length=False,
             form=False) -> Path:
    """Write a PDF. Each page is a list of text runs, or None for a page with no text (a scanned sheet)."""
    objs: dict[int, bytes] = {}
    nxt = [1]

    def new(body: bytes | None = None) -> int:
        n = nxt[0]
        nxt[0] += 1
        if body is not None:
            objs[n] = body
        return n

    def stream(head: str, data: bytes) -> bytes:
        if flate:
            data = zlib.compress(data)
            head += " /Filter /FlateDecode"
        length = len(data) + (40 if bad_length else 0)
        return f"<< {head} /Length {length} >>\nstream\n".encode() + data + b"\nendstream"

    catalog, pages_id = new(), new()
    if tounicode:
        chars = sorted({c for p in pages if p for run_ in p for c in run_})
        code = {c: i + 1 for i, c in enumerate(chars)}
        cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n1 begincodespacerange <0000> <FFFF> "
                f"endcodespacerange\n{len(chars)} beginbfchar\n"
                + "".join(f"<{code[c]:04X}> <{ord(c):04X}>\n" for c in chars)
                + "endbfchar\nendcmap CMapName currentdict /CMap defineresource pop end end").encode()
        tu = new(stream("", cmap))
        font = new(f"<< /Type /Font /Subtype /Type0 /BaseFont /Fake /Encoding /Identity-H /ToUnicode {tu} 0 R >>"
                   .encode())
        enc = lambda s: "<" + "".join(f"{code[c]:04X}" for c in s) + ">"
    else:
        font = new(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        enc = lambda s: "(" + s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"
    kids = []
    for p in pages:
        if p is None:
            ops = b"q 100 0 0 100 0 0 cm 0 0 1 1 re f Q"
        else:
            ops = "BT /F1 9 Tf 20 800 Td " + " ".join(f"{enc(r)} Tj 0 -12 Td" for r in p) + " ET"
            ops = ops.encode()
        res = f"<< /Font << /F1 {font} 0 R >> >>"
        if form and p is not None:
            fx = new(stream(f"/Type /XObject /Subtype /Form /BBox [0 0 600 800] /Resources {res}", ops))
            ops = b"q /X1 Do Q"
            res = f"<< /XObject << /X1 {fx} 0 R >> >>"
        content = new(stream("", ops))
        kids.append(new(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 1191 842] /Resources {res} "
                        f"/Contents {content} 0 R >>".encode()))
    objs[catalog] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
    objs[pages_id] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offs = {}
    for n in sorted(objs):
        offs[n] = len(out)
        out += f"{n} 0 obj\n".encode() + objs[n] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offs[n]:010d} 00000 n \n".encode() for n in sorted(objs))
    out += f"trailer\n<< /Size {len(objs) + 1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))
    return path


# ---------------------------------------------------------------- PDF text, standard library only

@pytest.mark.parametrize("opts", [{}, {"flate": True}, {"tounicode": True}, {"flate": True, "tounicode": True},
                                  {"bad_length": True}, {"form": True}], ids=str)
def test_page_text(tmp_path, opts):
    f = make_pdf(tmp_path / "d.pdf", [["PROPOSED PLANS", "5000", "6528 (rear)"], ["Scale 1:100", "3000"]], **opts)
    pdf = Pdf.open(f)
    assert pdf.page_count() == 2
    t1, t2 = pdf.page_text(1), pdf.page_text(2)
    assert "PROPOSED PLANS" in t1 and "6528 (rear)" in t1 and "3000" not in t1
    assert "1:100" in t2 and "3000" in t2


def test_page_with_no_text_layer(tmp_path):
    f = make_pdf(tmp_path / "scan.pdf", [None])
    assert page_text(f, 1).strip() == ""


def test_not_a_pdf_and_missing_page(tmp_path):
    (tmp_path / "x.pdf").write_text("hello")
    with pytest.raises(PdfError, match="not a PDF"):
        Pdf.open(tmp_path / "x.pdf")
    f = make_pdf(tmp_path / "d.pdf", [["a"]])
    with pytest.raises(PdfError, match="page 2"):
        page_text(f, 2)


@pytest.mark.public_data                 # opt-in: pytest -m public_data, with EVALS_PUBLIC_DRAWING set to a public PDF
def test_a_public_council_drawing_has_text():
    assert len(page_text(os.environ["EVALS_PUBLIC_DRAWING"], 1).strip()) > 20


def test_evals_use_the_standard_library_only():
    allowed = {"__future__", "argparse", "ast", "collections", "csv", "datetime", "hashlib", "io", "json", "math", "random", "re", "shutil", "statistics",
               "subprocess", "sys", "time", "zipfile", "zlib", "pathlib", "xml", "takeoff", "evals", "extract", "typing", "concurrent", "os",
               "tempfile", "dataclasses", "inspect"}
    for f in (ROOT / "evals").glob("*.py"):
        for m in re.finditer(r"^(?:from|import)\s+([\w.]+)", f.read_text(encoding="utf-8"), re.M):
            top = m.group(1).split(".")[0]
            assert top in allowed or top == "", f"{f.name} imports {top}"


# ---------------------------------------------------------------- importer

MAP = {"columns": {"section": "Trade", "description": "Item", "quantity": "Qty", "unit": "Unit"},
       "units": {"sq m": "m2", "lm": "m"},
       "sections": {"Brickwork": "external_walls", "Roofing": "roof", "Groundworks": "groundworks_drainage",
                    "Windows": "windows_doors"}}
ROWS = [["Trade", "Item", "Qty", "Unit", "Rate"],
        ["Brickwork", "Facing brick cavity wall", "25.5", "sq m", ""],
        ["Roofing", "EPDM flat roof covering", "14.4", "m2", ""],
        ["Groundworks", "Excavate foundation trench", "7.2", "m3", ""],
        ["Windows", "Bifold patio doors", "1", "No", ""],
        ["", "Notes: all rates exclude VAT", "", "", ""],
        ["Roofing", "Rooflight", "1", "each", ""],
        ["Brickwork", "Odd thing", "3", "bags", ""]]


def write_csv(path: Path, rows=ROWS) -> Path:
    with path.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    return path


def write_xlsx(path: Path, rows=ROWS, sheet="Take-off") -> Path:
    strings, idx = [], {}

    def s(v):
        if v not in idx:
            idx[v] = len(strings)
            strings.append(v)
        return idx[v]

    def col(i):
        out = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            out = chr(65 + r) + out
        return out

    xml_rows = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, v in enumerate(row):
            if v == "":
                continue
            ref = f"{col(c)}{r}"
            try:
                float(v)
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            except ValueError:
                cells.append(f'<c r="{ref}" t="s"><v>{s(v)}</v></c>')
        xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="Notes" sheetId="1" r:id="rId1"/>'
                                      f'<sheet name="{sheet}" sheetId="2" r:id="rId2"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData><row r="1"><c r="A1" t="inlineStr">'
                                               '<is><t>nothing here</t></is></c></row></sheetData></worksheet>')
        z.writestr("xl/worksheets/sheet2.xml", f'<worksheet {ns}><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{x}</t></si>" for x in strings) + "</sst>")
    return path


def _check_import(res):
    lines = res["lines"]
    assert [ln["ref"] for ln in lines] == ["R2", "R3", "R4", "R5", "R7", "R8"]
    assert lines[0] == {"ref": "R2", "section": "external_walls", "description": "Facing brick cavity wall",
                        "quantity": 25.5, "unit": "m2"}
    assert [ln["unit"] for ln in lines] == ["m2", "m2", "m3", "nr", "nr", None]
    assert lines[-1]["unit_raw"] == "bags"
    assert res["skipped"] == 1
    assert any("bags" in p for p in res["problems"])


def test_import_csv(tmp_path):
    _check_import(importer.import_takeoff(write_csv(tmp_path / "t.csv"), MAP))


def test_import_xlsx_named_sheet(tmp_path):
    _check_import(importer.import_takeoff(write_xlsx(tmp_path / "t.xlsx"), MAP | {"sheet": "Take-off"}))


def test_import_columns_by_letter_and_no_header_row(tmp_path):
    letters = MAP | {"columns": {"section": "@A", "description": "@B", "quantity": "@C", "unit": "@D"}}
    _check_import(importer.import_takeoff(write_csv(tmp_path / "t.csv"), letters))     # header ignored
    no_header = letters | {"header_row": 0}
    res = importer.import_takeoff(write_csv(tmp_path / "n.csv", ROWS[1:]), no_header)
    assert [ln["ref"] for ln in res["lines"]] == ["R1", "R2", "R3", "R4", "R6", "R7"]   # rows counted from 1
    assert res["lines"][0]["description"] == "Facing brick cavity wall"
    blank = [["", "", "Qty", "Unit"]] + [[r[0], r[1], r[2], r[3]] for r in ROWS[1:]]   # description has no header
    mixed = MAP | {"columns": {"description": "@B", "quantity": "Qty", "unit": "Unit"}}
    assert len(importer.import_takeoff(write_csv(tmp_path / "b.csv", blank), mixed)["lines"]) == 6
    with pytest.raises(importer.TakeoffImportError, match="by letter"):
        importer.import_takeoff(write_csv(tmp_path / "x.csv"), MAP | {"header_row": 0})
    indented = [["Groundworks", "", "", ""], ["", "Excavate trench", "7.2", "m3"], ["Brick cavity wall", "", "25", "m2"]]
    two = {"header_row": 0, "columns": {"description": ["@B", "@A"], "quantity": "@C", "unit": "@D"}}
    res = importer.import_takeoff(write_csv(tmp_path / "i.csv", indented), two)
    assert [ln["description"] for ln in res["lines"]] == ["Excavate trench", "Brick cavity wall"]


def test_import_parts_over_several_sheets(tmp_path):
    path = write_xlsx(tmp_path / "t.xlsx")
    m = MAP | {"parts": [{"sheet": "Take-off"},
                         {"sheet": "Notes", "header_row": 0,
                          "columns": {"description": "@A", "quantity": "@B", "unit": "@C"}}]}
    res = importer.import_takeoff(path, m)
    assert [ln["ref"] for ln in res["lines"]] == ["P1.R2", "P1.R3", "P1.R4", "P1.R5", "P1.R7", "P1.R8"]
    assert res["skipped"] == 2 and any(p.startswith("P1.row 8") for p in res["problems"])
    with pytest.raises(importer.TakeoffImportError, match="sheet 'Notes'.*needs a column for unit"):
        (tmp_path / "m.json").write_text(json.dumps({"parts": [{"sheet": "Notes", "columns": {
            "description": "@A", "quantity": "@B"}}]}))
        importer.load_map(tmp_path / "m.json")


def test_import_explains_problems(tmp_path):
    f = write_csv(tmp_path / "t.csv")
    with pytest.raises(importer.TakeoffImportError, match="no column called 'Quantity'"):
        importer.import_takeoff(f, {"columns": MAP["columns"] | {"quantity": "Quantity"}})
    with pytest.raises(importer.TakeoffImportError, match="unknown section ids loft"):
        importer.import_takeoff(f, MAP | {"sections": {"Brickwork": "loft"}})
    with pytest.raises(importer.TakeoffImportError, match="no sheet called"):
        importer.import_takeoff(write_xlsx(tmp_path / "t.xlsx"), MAP | {"sheet": "Prices"})
    (tmp_path / "m.json").write_text(json.dumps({"columns": {"description": "Item"}}))
    with pytest.raises(importer.TakeoffImportError, match="quantity, unit"):
        importer.load_map(tmp_path / "m.json")


def test_import_sections_from_heading_rows(tmp_path):
    rows = [["Item", "Qty", "Unit"], ["Brickwork", "", ""], ["Facing brick", "20", "m2"], ["Roofing", "", ""],
            ["Felt", "10", "m2"]]
    res = importer.import_takeoff(write_csv(tmp_path / "t.csv", rows),
                                  {"columns": {"description": "Item", "quantity": "Qty", "unit": "Unit"},
                                   "sections": MAP["sections"], "section_from_headings": True})
    assert [(ln["section"], ln["quantity"]) for ln in res["lines"]] == [("external_walls", 20.0), ("roof", 10.0)]


# ---------------------------------------------------------------- matcher

def test_words_group_synonyms():
    w = match.Words.load()
    assert w.keys("Facing brickwork") == w.keys("brick facings") == {"brick"}
    assert "rooflight" in w.keys("New skylight to flat roof") and "roof" in w.keys("New skylight to flat roof")
    assert w.keys("Supply and fix new 100 mm") == set()


def test_words_file_is_our_own_and_versioned():
    data = json.loads(match.WORDS_PATH.read_text())
    assert isinstance(data["version"], int)
    seen = {}
    for key, words in data["groups"].items():
        for word in words:
            assert word == word.lower()
            assert seen.setdefault(word, key) == key, f"{word!r} is in two groups"


def test_match_pairs_by_section_unit_and_words():
    ours = [{"ref": "5.1", "section": "external_walls", "description": "Cavity wall, facing brick outer leaf",
             "quantity": 25.02, "unit": "m2"},
            {"ref": "7.1", "section": "roof", "description": "Flat roof joists and deck", "quantity": 14.4, "unit": "m2"},
            {"ref": "7.2", "section": "roof", "description": "Rooflight on upstand", "quantity": 1, "unit": "nr"},
            {"ref": "12.3", "section": "finishes", "description": "Ceiling plasterboard and skim", "quantity": 11.1,
             "unit": "m2"}]
    theirs = [{"ref": "R2", "section": "external_walls", "description": "Facing brick cavity wall", "quantity": 25.5,
               "unit": "m2"},
              {"ref": "R3", "section": "roof", "description": "EPDM flat roof covering", "quantity": 14.4, "unit": "m2"},
              {"ref": "R7", "section": None, "description": "Skylight", "quantity": 1, "unit": "nr"},
              {"ref": "R9", "section": "roof", "description": "Facing brick parapet", "quantity": 2, "unit": "m"}]
    m = match.match(ours, theirs)
    assert {(o, t) for o, t, _ in m["pairs"]} == {("5.1", "R2"), ("7.1", "R3"), ("7.2", "R7")}
    assert m["missed"] == ["R9"] and m["added"] == ["12.3"]


def test_match_never_crosses_units_or_sections():
    o = [{"ref": "5.1", "section": "external_walls", "description": "Facing brick", "quantity": 1, "unit": "m2"}]
    assert match.match(o, [{"ref": "R1", "section": "external_walls", "description": "Facing brick", "quantity": 1,
                            "unit": "m"}])["pairs"] == []
    assert match.match(o, [{"ref": "R1", "section": "roof", "description": "Facing brick", "quantity": 1,
                            "unit": "m2"}])["pairs"] == []


def test_our_lines_leave_out_removed_and_use_changes():
    v2 = load(EX / "review.v2.json")
    lines = {ln["ref"]: ln for ln in match.our_lines(v2)}
    assert "15.1" not in lines and lines["3.1"]["quantity"] == 8.35


# ---------------------------------------------------------------- scorer

@pytest.mark.parametrize("how,qty,want", [
    ("11.60 x 2.70 = 31.32, less openings 5.04 + 1.26 = 25.02", 25.02, True),
    ("5.000 x 6.528 less 1.65 x 1.65 / 2", 31.28, True),
    ("written 5000, 3350 to a 45-degree corner, 6528. Outer face 3.350 + 2.333 + 4.878 + 5.000", 15.56, True),
    ("girth 15.561 x height 3.000", 46.68, True),
    ("Internal 3.70 x 3.00 (external 4.00 x 3.60 less 300 mm walls)", 11.1, True),
    ("Internal girth 3.70 + 3.00 + 3.70 = 10.40 x 2.40 = 24.96, less openings 6.30; reveals not added", 18.66, True),
    ("Opening 3.00 m plus 200 mm bearing each end", 3.2, True),
    ("3.350 + 2.333 = 5.683", 9, False),
    ("4.70 x 5.93 = 30", 30, False),
    ("One rooflight shown dashed; size written", 1, None),
    ("D2 page 1: 2 x 3", 6, True),
])
def test_check_sum(how, qty, want):
    assert score.check_sum(how, qty) is want


def test_score_job_on_the_example():
    v1 = load(EX / "review.v1.json")
    firm = [{"ref": "R2", "section": "external_walls", "description": "Facing brick cavity wall", "quantity": 25.5,
             "unit": "m2"},
            {"ref": "R3", "section": "roof", "description": "Flat roof joists", "quantity": 18.0, "unit": "m2"},
            {"ref": "R4", "section": "roof", "description": "Rooflight", "quantity": 1, "unit": "nr"},
            {"ref": "R5", "section": "external_works", "description": "Patio paving", "quantity": 12, "unit": "m2"}]
    m = match.match(match.our_lines(v1), firm)
    s = score.score_job(v1, firm, m)
    assert s["schema_valid"] is True
    assert s["coverage"] == {"value": 0.75, "k": 3, "n": 4}
    assert s["quantity_within_tolerance"] == {"value": 0.6667, "k": 2, "n": 3}      # 18.0 vs 14.4 is out
    assert s["quantity_within_tolerance_by_unit"]["nr"] == {"value": 1.0, "k": 1, "n": 1}
    assert s["missed"]["k"] == 1 and s["added"]["k"] == s["lines"]["ours"] - 3
    assert s["asked_vs_guessed"] == {"questions": 6, "guessed_lines": 4, "scaled_from_do_not_scale": 0, "lines": 21}
    assert s["arithmetic"]["n"] == 8 and s["arithmetic"]["k"] == 7                  # 2.2: "each end" is not a sum
    text = json.dumps(s)
    assert "Facing" not in text and "25.5" not in text                               # numbers only


def test_score_job_with_a_broken_file_counts_it():
    v1 = load(EX / "review.v1.json")
    v1["sections"].pop()
    firm = [{"ref": "R2", "section": None, "description": "x", "quantity": 1, "unit": "m2"}]
    s = score.score_job(v1, firm, {"pairs": [], "missed": ["R2"], "added": []})
    assert s["schema_valid"] is False and s["coverage"] == {"value": 0.0, "k": 0, "n": 1}


def test_total_pools_k_and_n():
    a = {"schema_valid": True, "coverage": score.share(1, 2), "quantity_within_tolerance": score.share(1, 1),
         "missed": score.share(1, 2), "added": score.share(0, 3), "arithmetic": score.share(2, 2),
         "asked_vs_guessed": {"questions": 1, "guessed_lines": 0, "scaled_from_do_not_scale": 0, "lines": 3}}
    b = a | {"coverage": score.share(9, 10)}
    t = score.total({"F-001": a, "F-002": b, "F-003": {"status": "failed"}})
    assert t["coverage"] == {"value": round(10 / 12, 4), "k": 10, "n": 12}
    assert t["jobs_failed"] == 1 and t["jobs_scored"] == 2


# ---------------------------------------------------------------- source check

def example_drawings(folder: Path, *, scanned_d3=False) -> None:
    """Made-up drawings for the made-up example job: the figures its lines cite."""
    make_pdf(folder / "EX-101.pdf", [["GROUND FLOOR PLAN", "4000", "3600", "3000", "3.70", "3.00", "11.60",
                                      "2.70", "10.40", "2.40", "Rooflight 1000 x 1000"]], flate=True)
    make_pdf(folder / "EX-201.pdf", [["ELEVATIONS", "2400 x 2100", "1200 x 1050", "5.04", "1.26"]])
    make_pdf(folder / "EX-301.pdf", [None] if scanned_d3 else [["SECTION A-A", "600", "1000", "225", "0.60",
                                                                "1.00", "0.225", "3.60"]], tounicode=True)


def test_cited_items():
    figs, labels = source_check.cited_items("D3 note 'door to be removed'; 5.000 x 6.528 less 1.65 x 1.65 / 2 = 31.28",
                                            31.28)
    assert figs == ["5.000", "6.528", "1.65"] and labels == ["door to be removed"]


@pytest.mark.parametrize("tok,page,want", [("6.528", "6528", True), ("5.000", "5000", True), ("3000", "3000", True),
                                           ("6.53", "6528", True), ("6.53", "6500", False), ("1730", "1730", True),
                                           ("2.64", "+2.64m", True), ("15.56", "15561", True)])
def test_figure_on_page(tok, page, want):
    assert source_check.figure_on_page(tok, source_check._page_numbers(page)) is want


def test_source_check_on_the_example(tmp_path):
    example_drawings(tmp_path)
    res = source_check.check_review(load(EX / "review.v1.json"), tmp_path)
    by = {r["ref"]: r["status"] for r in res["lines"]}
    assert by["5.1"] == "found" and by["1.1"] == "found" and by["3.1"] == "found"
    assert by["15.1"] == "not_cited"                                    # a provisional sum cites no drawing
    assert set(by.values()) <= set(source_check.STATUSES)
    assert res["cited"] == res["found"] + res["not_found"] + res["no_text"]
    assert res["share"] == round(res["found"] / (res["cited"] - res["no_text"]), 4)
    line = next(r for r in res["lines"] if r["ref"] == "5.1")
    assert line["drawing"] == "D1" and line["page"] == 1 and line["also"] == [{"drawing": "D2", "page": 1}]
    assert {"item": "11.60", "kind": "figure", "found": True} in line["items"]


def test_source_check_not_found_and_no_text(tmp_path):
    example_drawings(tmp_path, scanned_d3=True)
    v1 = load(EX / "review.v1.json")
    res = source_check.check_review(v1, tmp_path)
    by = {r["ref"]: r for r in res["lines"]}
    assert by["3.1"]["status"] == "no_text" and "no text layer" in by["3.1"]["why"]
    bad = copy.deepcopy(v1)
    ln = next(x for s in bad["sections"] for x in s["lines"] if x["ref"] == "5.1")
    ln["source"]["how_measured"] = "17.25 x 9.10 = 156.98"
    ln["quantity"] = 156.98
    assert {r["ref"]: r["status"] for r in source_check.check_review(bad, tmp_path)["lines"]}["5.1"] == "not_found"
    (tmp_path / "EX-201.pdf").unlink()
    assert {r["ref"]: r["status"] for r in source_check.check_review(v1, tmp_path)["lines"]}["5.1"] == "no_text"


# ---------------------------------------------------------------- the runner, on a made-up golden folder

def golden_folder(base: Path, n_jobs: int = 5, *, xlsx_job: str | None = "F-002", no_review: str | None = "F-005") -> Path:
    g = base / "golden"
    g.mkdir()
    (g / "columns.json").write_text(json.dumps(MAP))
    v1 = load(EX / "review.v1.json")
    for i in range(1, n_jobs + 1):
        jid = f"F-{i:03d}"
        d = g / jid
        (d / "drawings").mkdir(parents=True)
        example_drawings(d / "drawings")
        if jid == xlsx_job:                                  # its own column map, naming the sheet
            write_xlsx(d / "takeoff.xlsx")
            (d / "columns.json").write_text(json.dumps(MAP | {"sheet": "Take-off"}))
        else:
            write_csv(d / "takeoff.csv")
        if jid != no_review:
            doc = copy.deepcopy(v1)
            doc["header"]["job"]["id"] = jid
            (d / "review.v1.json").write_text(json.dumps(doc))
    return mark_drawn(g)                                     # a scorer reads only a drawings-only set (ADR 0073)


def test_dry_run_on_a_made_up_golden_folder(tmp_path, capsys):
    g = golden_folder(tmp_path)
    assert run.main(["--golden", str(g), "--dry-run", "--out", str(tmp_path / "out")]) == 0
    printed = capsys.readouterr().out
    rep = json.loads((tmp_path / "out" / "report.json").read_text())
    sp = json.loads((g / "holdout.json").read_text())
    assert sp["seed"] == run.SEED and len(sp["holdout"]) == 1 and len(sp["work"]) == 4
    assert set(rep["jobs"]) == set(sp["work"])
    assert rep["run"]["holdout_file_sha256"] and rep["run"]["dry_run"] is True
    assert rep["run"]["contestants"] == ["loop", "single"]
    for jid, job in rep["jobs"].items():
        for who in ("loop", "single"):
            j = job[who]
            if jid == "F-005":
                assert j["status"] == "failed" and j["stage"] == "draft"     # counted, never dropped
            else:
                assert j["status"] == "scored" and j["schema_valid"] and j["coverage"]["n"] == 6
                assert j["source_confirmed"]["n"] > 0
    t = rep["total"]["single"]
    failed = 1 if "F-005" in sp["work"] else 0
    assert t["jobs"] == 4 and t["jobs_failed"] == failed == t["jobs_failed_draft"]
    assert t["coverage"]["n"] == 6 * 4 and t["coverage"]["k"] == 4 * (4 - failed)   # a failed draft found 0 of 6
    assert t["missed"]["k"] == 2 * (4 - failed) + 6 * failed
    p = rep["loop_vs_single"]
    assert p["jobs"] == 4 and p["coverage"]["same"] == 4                     # the same file for both here
    assert "Total" in printed and "Loop against single pass" in printed and "A failed import is left out" in printed
    assert (tmp_path / "out" / "report.md").read_text() == printed


def _drop_lines(doc: dict, refs: set) -> dict:
    doc = copy.deepcopy(doc)
    for sec in doc["sections"]:
        sec["lines"] = [ln for ln in sec["lines"] if ln["ref"] not in refs]
    doc["questions"] = [q for q in doc["questions"] if q.get("line_ref") not in refs]
    return doc


def test_loop_against_single_shows_the_difference(tmp_path):
    g = golden_folder(tmp_path, 3, no_review=None)
    v1 = load(EX / "review.v1.json")
    for jid in ("F-001", "F-002", "F-003"):                  # single pass missed the wall and the roof
        (g / jid / "single").mkdir()
        (g / jid / "single" / "review.v1.json").write_text(json.dumps(_drop_lines(v1, {"5.1", "7.1"})))
    rep = run.run(g, tmp_path / "out", dry_run=True)
    p = rep["loop_vs_single"]
    assert p["jobs"] == 3 and p["coverage"]["better"] == 3 and p["coverage"]["worse"] == 0
    assert p["coverage"]["a"]["value"] > p["coverage"]["b"]["value"]
    only = run.run(g, tmp_path / "out2", dry_run=True, single_pass=True)
    assert only["run"]["contestants"] == ["single"] and "loop_vs_single" not in only
    lo = run.run(g, tmp_path / "out3", dry_run=True, loop_only=True)
    assert lo["run"]["contestants"] == ["loop"] and "loop_vs_single" not in lo
    with pytest.raises(run.RunError):
        run.run(g, tmp_path / "out4", dry_run=True, single_pass=True, loop_only=True)


def test_external_contestant_review_file_and_spreadsheet(tmp_path):
    g = golden_folder(tmp_path, 2, no_review=None, xlsx_job=None)
    ext1 = g / "F-001" / "external" / "eddie"
    ext1.mkdir(parents=True)
    shutil.copy(EX / "review.v1.json", ext1 / "review.v1.json")
    ext2 = g / "F-002" / "external" / "eddie"
    ext2.mkdir(parents=True)
    write_csv(ext2 / "takeoff.csv", ROWS[:4])                                 # their own take-off, 3 lines
    rep = run.run(g, tmp_path / "out", dry_run=True, externals=["eddie"])
    assert rep["run"]["contestants"] == ["loop", "single", "eddie"]
    full, lines_only = rep["jobs"]["F-001"]["eddie"], rep["jobs"]["F-002"]["eddie"]
    assert full["status"] == "scored" and full["schema_valid"] and "source_confirmed" in full
    assert lines_only["status"] == "scored" and lines_only["lines_only"] and "schema_valid" not in lines_only
    assert lines_only["coverage"] == {"value": 0.5, "k": 3, "n": 6}
    t = rep["total"]["eddie"]
    assert t["jobs_scored"] == 2 and t["coverage"]["n"] == 12 and t["schema_valid"]["n"] == 1
    md = (tmp_path / "out" / "report.md").read_text()
    assert "## eddie" in md and "lines only" in md
    with pytest.raises(run.RunError, match="external names"):
        run.run(g, tmp_path / "out3", dry_run=True, externals=["../x"])
    missing = run.run(g, tmp_path / "out4", dry_run=True, externals=["nobody"])
    assert missing["jobs"]["F-001"]["nobody"]["why"] == "no external take-off for this job"


FAKE_LOOP = """import json, shutil, sys
from pathlib import Path
args = sys.argv[1:]
job = Path(args[0])
single = "--single-pass" in args
src = Path({src!r})
if {fail!r}:
    sys.exit(3)
shutil.copy(src, job / "review.v1.json")
(job / "loop.log.json").write_text(json.dumps({{"rounds": 1 if single else 3, "verdict": "fix_first",
                                               "cost_usd": 0.5, "seconds": 12.0, "model": "x",
                                               "findings": ["a finding with words in it"]}}))
"""


def _fake_loop(tmp_path: Path, fail=False) -> list[str]:
    script = tmp_path / ("fail_loop.py" if fail else "fake_loop.py")
    script.write_text(FAKE_LOOP.format(src=str(EX / "review.v1.json"), fail=fail))
    return ["python", str(script)]


def test_real_run_through_the_loop_command(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    rep = run.run(g, tmp_path / "out", loop_cmd=_fake_loop(tmp_path))
    loop, single = rep["jobs"]["F-001"]["loop"], rep["jobs"]["F-001"]["single"]
    assert loop["status"] == single["status"] == "scored"
    assert loop["loop"] == {"rounds": 3, "verdict": "fix_first", "cost_usd": 0.5, "seconds": 12.0}
    assert single["loop"]["rounds"] == 1                                      # ran with --single-pass
    assert "finding" not in json.dumps(rep)                                   # only numbers from the log
    assert "3 round(s)" in (tmp_path / "out" / "report.md").read_text()
    bad = run.run(g, tmp_path / "out2", loop_cmd=_fake_loop(tmp_path, fail=True))
    assert bad["jobs"]["F-001"]["loop"]["status"] == "failed" and "loop exit 3" in bad["jobs"]["F-001"]["loop"]["why"]


def test_loop_command_shape():
    cmd = run.loop_command(run.DEFAULT_LOOP, Path("/x/F-001/single"), True, 2.0)
    assert cmd[1:] == ["-m", "takeoff.loop", str(Path("/x/F-001/single")), "--single-pass", "--max-budget-usd",
                       "2.00"]                                  # the path as this system writes it (P117)
    assert "--single-pass" not in run.loop_command(run.DEFAULT_LOOP, Path("/x"), False, 2.0)


def test_report_holds_numbers_and_opaque_ids_only(tmp_path):
    g = golden_folder(tmp_path)
    run.run(g, tmp_path / "out", dry_run=True)
    text = (tmp_path / "out" / "report.json").read_text() + (tmp_path / "out" / "report.md").read_text()
    firm_words = [r[1] for r in ROWS[1:]] + [ln["description"] for s in load(EX / "review.v1.json")["sections"]
                                              for ln in s["lines"]]
    for w in firm_words:
        assert w not in text
    for name in ("EX-101", "takeoff.csv", str(g)):
        assert name not in text


def test_split_is_made_once_and_kept(tmp_path):
    g = golden_folder(tmp_path, 8, no_review=None)
    first = run.split(g, run.find_jobs(g))
    assert len(first["holdout"]) == 2
    (g / "F-009").mkdir()
    again = run.split(g, run.find_jobs(g))
    assert again == first                                                    # never redrawn by the runner
    rep = run.run(g, tmp_path / "out", dry_run=True)
    assert rep["run"]["jobs_not_in_split"] == ["F-009"]
    assert set(rep["jobs"]).isdisjoint(first["holdout"])
    hold = run.run(g, tmp_path / "out2", dry_run=True, holdout=True)
    assert set(hold["jobs"]) == set(first["holdout"])


def test_small_golden_folder_has_no_holdout(tmp_path):
    g = golden_folder(tmp_path, 2, no_review=None)
    assert run.split(g, run.find_jobs(g))["holdout"] == []


def test_golden_folder_rules(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    (g / "14 Some Road").mkdir()
    with pytest.raises(run.RunError, match="opaque id"):
        run.find_jobs(g)
    with pytest.raises(run.RunError, match="outside the repo"):
        run.find_jobs(ROOT / "examples")
    assert run.main(["--golden", str(tmp_path / "nowhere")]) == 1


def test_left_out_job_is_not_split_run_scored_or_counted(tmp_path):
    g = golden_folder(tmp_path, 5, no_review=None)
    shutil.rmtree(g / "F-003" / "drawings")
    (g / "F-003" / "takeoff.csv").unlink()                  # like a PDF quote: no take-off the importer can read
    (g / "F-003" / "answer").mkdir()
    (g / "golden.v1.json").write_text(json.dumps({"version": "golden.v1", "cases": []}))
    (g / "golden.v2.json").write_text(json.dumps({"version": "golden.v2", "cases": [],
                                                  "left_out": [{"id": "F-003", "why": "no measured reference"}]}))
    assert run.left_out(g) == ["F-003"]
    rep = run.run(g, tmp_path / "out", dry_run=True)
    sp = json.loads((g / "holdout.json").read_text())
    assert "F-003" not in sp["holdout"] + sp["work"] and len(sp["holdout"] + sp["work"]) == 4
    assert "F-003" not in rep["jobs"] and rep["run"]["jobs_left_out"] == 1
    assert rep["total"]["single"]["jobs_failed"] == 0                         # not a failed job either
    md = (tmp_path / "out" / "report.md").read_text()
    assert "F-003" not in md and "Left out by the golden list" in md
    assert (g / "F-003" / "answer").is_dir()                                  # its files stay


def test_left_out_from_an_older_golden_list_or_a_bad_one(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    assert run.left_out(g) == []                                              # no golden list: none left out
    (g / "golden.v1.json").write_text(json.dumps({"left_out": [{"id": "F-001", "why": "x"}]}))
    (g / "golden.v2.json").write_text(json.dumps({"cases": []}))
    assert run.left_out(g) == []                                              # only the newest list counts
    (g / "golden.v10.json").write_text(json.dumps({"left_out": [{"id": "77 Some Road"}]}))
    with pytest.raises(run.RunError, match="look like F-001"):
        run.left_out(g)
    (g / "golden.v10.json").write_text(json.dumps({"left_out": ["F-001"]}))
    with pytest.raises(run.RunError, match="must be a list"):
        run.left_out(g)


def test_import_failure_is_counted_without_firm_text(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None, xlsx_job=None)
    (g / "columns.json").write_text(json.dumps({"columns": MAP["columns"] | {"quantity": "Secret Qty Column"}}))
    rep = run.run(g, tmp_path / "out", dry_run=True)
    for who in ("loop", "single"):
        j = rep["jobs"]["F-001"][who]
        assert j["status"] == "failed" and j["stage"] == "import"
    assert "Secret" not in json.dumps(rep)


def test_draft_command_uses_the_skill_headless():
    cmd = run.draft_command("F-001", 2.5)
    assert cmd[:2] == ["claude", "-p"]
    assert cmd[cmd.index("--plugin-dir") + 1] == str(ROOT / "plugin")
    assert (ROOT / "plugin" / "skills" / "draft-takeoff" / "SKILL.md").exists()
    assert cmd[cmd.index("--max-budget-usd") + 1] == "2.50"
    assert "draft-takeoff" in cmd[-1] and "F-001" in cmd[-1]
    assert "--output-format" in cmd and "--no-session-persistence" in cmd


def test_without_the_loop_single_falls_back_to_the_skill(tmp_path, monkeypatch):
    g = golden_folder(tmp_path, 1, no_review=None)
    monkeypatch.setattr(run, "loop_available", lambda cmd: False)
    monkeypatch.setattr(run.shutil, "which", lambda name: None)
    rep = run.run(g, tmp_path / "out", dry_run=False)
    assert rep["jobs"]["F-001"]["loop"] == {"status": "failed", "stage": "draft",
                                            "why": "the loop is not there yet (W2.7)", "firm_lines": 6}
    single = rep["jobs"]["F-001"]["single"]
    assert single["status"] == "failed" and single["why"] == "claude CLI not found"


def test_out_folder_must_be_outside_the_golden_folder_and_the_repo(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    with pytest.raises(run.RunError, match="outside the golden folder"):
        run.run(g, g / "runs", dry_run=True)
    with pytest.raises(run.RunError, match="outside the golden folder"):
        run.run(g, g, dry_run=True)
    with pytest.raises(run.RunError, match="outside the repo"):
        run.run(g, ROOT / "evals" / "out", dry_run=True)
    assert not (ROOT / "evals" / "out").exists()
    assert run.main(["--golden", str(g), "--dry-run", "--out", str(g / "x")]) == 1
    assert run.DEFAULT_RUNS == Path.home() / "bt-eval-runs"


def test_failed_draft_counts_as_nothing_found(tmp_path):
    g = golden_folder(tmp_path, 2, no_review="F-002")
    rep = run.run(g, tmp_path / "out", dry_run=True, single_pass=True)
    t = rep["total"]["single"]
    assert rep["jobs"]["F-002"]["single"]["firm_lines"] == 6
    assert t["coverage"] == {"value": 0.3333, "k": 4, "n": 12}                 # 4 of 6, then 0 of 6
    assert t["missed"] == {"value": 0.6667, "k": 8, "n": 12}
    assert t["quantity_within_tolerance"]["n"] == 4                           # nothing to compare for F-002


def test_draft_command_keeps_the_drafter_off_the_web_and_connectors():
    cmd = run.draft_command("F-001", 1.0)
    assert "--strict-mcp-config" in cmd and "--mcp-config" not in cmd
    assert cmd[cmd.index("--disallowedTools") + 1] == "WebFetch,WebSearch"


# ---------------------------------------------------------------- the PDF reader on hostile files

def _raw_pdf(path: Path, objs: dict[int, bytes], root: int = 1) -> Path:
    out = bytearray(b"%PDF-1.4\n")
    for n, body in objs.items():
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    out += f"trailer\n<< /Root {root} 0 R >>\n%%EOF\n".encode()
    path.write_bytes(bytes(out))
    return path


def test_pdf_deep_nesting_does_not_crash(tmp_path):
    deep = b"[" * 200_000 + b"]" * 200_000
    f = _raw_pdf(tmp_path / "deep.pdf", {1: b"<< /Type /Catalog /Pages 2 0 R >>",
                                         2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                                         3: b"<< /Type /Page /Parent 2 0 R /Junk " + deep + b" >>"})
    pdf = Pdf.open(f)                                                          # the deep object is skipped
    assert pdf.page_count() <= 1
    pages = source_check.Pages(tmp_path)
    assert pages.text("deep.pdf", 1) in (None, "")


def test_pdf_page_tree_that_loops_ends(tmp_path):
    f = _raw_pdf(tmp_path / "loop.pdf", {1: b"<< /Type /Catalog /Pages 2 0 R >>",
                                         2: b"<< /Type /Pages /Kids [2 0 R 3 0 R 2 0 R] /Count 1 >>",
                                         3: b"<< /Type /Pages /Kids [2 0 R 3 0 R 4 0 R] >>",
                                         4: b"<< /Type /Page /Parent 3 0 R >>"})
    assert Pdf.open(f).page_count() == 1


def test_pdf_zip_bomb_is_cut(tmp_path):
    from evals import pdftext
    co = zlib.compressobj(9)
    chunk = b"\0" * (1 << 20)
    data = b"".join(co.compress(chunk) for _ in range(pdftext.MAX_STREAM // len(chunk) + 20)) + co.flush()
    assert len(data) < 1_000_000
    body = f"<< /Length {len(data)} /Filter /FlateDecode >>\nstream\n".encode() + data + b"\nendstream"
    f = _raw_pdf(tmp_path / "bomb.pdf", {1: b"<< /Type /Catalog /Pages 2 0 R >>",
                                         2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                                         3: b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>", 4: body})
    pdf = Pdf.open(f)
    assert len(pdf.stream(4)) == pdftext.MAX_STREAM
    assert pdf.page_text(1).strip() == ""


def test_job_option_runs_only_those_jobs_of_the_set(tmp_path):
    g = golden_folder(tmp_path, 8, no_review=None)
    sp = run.split(g, run.find_jobs(g))
    one = sp["work"][0]
    rep = run.run(g, tmp_path / "out", dry_run=True, only=[one])
    assert list(rep["jobs"]) == [one] and rep["run"]["only"] == [one]
    assert f"(only {one})" in (tmp_path / "out" / "report.md").read_text()
    with pytest.raises(run.RunError, match="must be in the work set"):
        run.run(g, tmp_path / "out2", dry_run=True, only=[sp["holdout"][0]])


# ---------------------------------------------------------------- the plain prompt (Claude as the customer uses it)

FAKE_CLAUDE = """import json, os, sys
from pathlib import Path
mode = {mode!r}
Path({rec!r}).write_text(json.dumps({{"argv": sys.argv[1:], "files": sorted(os.listdir("."))}}))
if mode == "fail":
    print("not json"); sys.exit(1)
rows = [["Section", "Description", "Quantity", "Unit"],
        ["Walls", "Facing brick cavity wall", "25", "m2"],
        ["Roof", "EPDM flat roof covering", "14.4", "m2"],
        ["Doors", "Bifold patio doors", "1", "nr"],
        ["Misc", "Skip hire", "2", "loads"]]
if mode == "badcols":
    rows[0] = ["Trade", "Item", "Qty", "Unit"]
Path("takeoff.csv").write_text("\\n".join(",".join(r) for r in rows) + "\\n")
print(json.dumps({{"type": "result", "total_cost_usd": 0.25, "num_turns": 7, "result": "words from the model"}}))
"""


def _fake_claude(tmp_path: Path, mode: str = "ok") -> tuple[list[str], Path]:
    script, rec = tmp_path / f"fake_claude_{mode}.py", tmp_path / f"claude_call_{mode}.json"
    script.write_text(FAKE_CLAUDE.format(mode=mode, rec=str(rec)))
    return [sys.executable, str(script)], rec


def test_plain_command_is_the_plain_prompt_only():
    cmd = run.plain_command(1.5)
    assert cmd[:2] == ["claude", "-p"] and "--plugin-dir" not in cmd
    assert cmd[cmd.index("--allowedTools") + 1] == "Read,Write,Glob,Bash(python:*),Bash(pdftotext:*)"
    assert cmd[cmd.index("--disallowedTools") + 1] == "WebFetch,WebSearch"
    assert "--strict-mcp-config" in cmd and "--mcp-config" not in cmd and "--no-session-persistence" in cmd
    assert cmd[cmd.index("--output-format") + 1] == "json" and cmd[cmd.index("--max-budget-usd") + 1] == "1.50"
    prompt = cmd[-1]
    assert prompt == " ".join((ROOT / "evals" / "prompts" / "plain.v1.md").read_text().split())
    assert "takeoff.csv" in prompt and "section, description, quantity, unit" in prompt
    assert not re.search(r"skill|NRM|review\.v1|method", prompt, re.I)        # nothing cleverer than a builder


def test_plain_and_single_run_together_with_a_fake_claude(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    claude, rec = _fake_claude(tmp_path)
    rep = run.run(g, tmp_path / "out", single_pass=True, plain=True, loop_cmd=_fake_loop(tmp_path), claude=claude)
    assert rep["run"]["contestants"] == ["single", "plain"]
    assert rep["run"]["plain_prompt"]["file"] == "plain.v1.md" and len(rep["run"]["plain_prompt"]["sha256"]) == 64
    plain = rep["jobs"]["F-001"]["plain"]
    assert plain["status"] == "scored" and plain["lines_only"] and "schema_valid" not in plain
    assert plain["coverage"] == {"value": 0.5, "k": 3, "n": 6} and plain["unit_not_mapped"] == 1
    assert plain["quantity_within_tolerance"]["n"] == 3
    assert plain["plain"]["cost_usd"] == 0.25 and plain["plain"]["turns"] == 7 and plain["plain"]["seconds"] >= 0
    call = json.loads(rec.read_text())
    assert "--plugin-dir" not in call["argv"] and "--strict-mcp-config" in call["argv"]
    assert call["files"] and all(f.endswith(".pdf") for f in call["files"])  # the drawings only, no answer key
    assert "words from the model" not in json.dumps(rep)                     # only numbers from its output
    p = rep["plain_vs_single"]
    assert p["jobs"] == 1 and p["coverage"]["worse"] == 1                     # single found 4 of 6, plain 3
    assert p["source_confirmed"] == {"better": 0, "worse": 0, "same": 0, "a": score.share(0, 0),
                                     "b": score.share(0, 0)}                  # plain has none: not compared
    assert "loop_vs_single" not in rep and "plain_vs_loop" not in rep
    assert rep["total"]["plain"]["cost_usd"] == 0.25 and rep["total"]["plain"]["seconds"] is not None
    assert rep["total"]["single"]["cost_usd"] == 0.5
    md = (tmp_path / "out" / "report.md").read_text()
    assert "## plain" in md and "Plain prompt against single pass (1 jobs" in md and "$0.25" in md
    assert "| Plain better | Plain worse |" in md


def test_failed_plain_run_counts_as_nothing_found(tmp_path):
    g = golden_folder(tmp_path, 1, no_review=None)
    claude, _ = _fake_claude(tmp_path, "fail")
    rep = run.run(g, tmp_path / "out", plain=True, loop_cmd=_fake_loop(tmp_path), claude=claude)
    assert rep["run"]["contestants"] == ["loop", "single", "plain"]
    plain = rep["jobs"]["F-001"]["plain"]
    assert plain["status"] == "failed" and plain["stage"] == "draft" and plain["firm_lines"] == 6
    assert plain["why"] == "no takeoff.csv (claude exit 1)" and plain["plain"]["cost_usd"] == 0.0
    t = rep["total"]["plain"]
    assert t["jobs_failed_draft"] == 1 and t["coverage"] == {"value": 0.0, "k": 0, "n": 6}
    assert rep["plain_vs_loop"]["jobs"] == 1 and rep["plain_vs_loop"]["coverage"]["worse"] == 1
    assert rep["plain_vs_single"]["jobs"] == 1 and rep["loop_vs_single"]["jobs"] == 1
    claude, _ = _fake_claude(tmp_path, "badcols")                             # its own columns: still counted
    bad = run.run(g, tmp_path / "out2", single_pass=True, plain=True, loop_cmd=_fake_loop(tmp_path), claude=claude)
    j = bad["jobs"]["F-001"]["plain"]
    assert j["status"] == "failed" and j["stage"] == "draft" and j["firm_lines"] == 6
    assert j["why"] == "takeoff.csv: column not found" and bad["total"]["plain"]["coverage"]["n"] == 6


def test_plain_dry_run_and_name_rules(tmp_path, monkeypatch):
    g = golden_folder(tmp_path, 2, no_review=None, xlsx_job=None)
    (g / "F-001" / "plain").mkdir()
    write_csv(g / "F-001" / "plain" / "takeoff.csv", [["section", "description", "quantity", "unit"],
                                                      ["", "Facing brick cavity wall", "25.5", "m2"]])
    rep = run.run(g, tmp_path / "out", dry_run=True, plain=True, single_pass=True)
    assert rep["jobs"]["F-001"]["plain"]["coverage"]["k"] == 1
    assert rep["jobs"]["F-002"]["plain"]["why"] == "dry run: no plain/takeoff.csv in the job folder"
    with pytest.raises(run.RunError, match="not loop, single or plain"):
        run.run(g, tmp_path / "out2", dry_run=True, externals=["plain"])
    monkeypatch.setattr(run.shutil, "which", lambda name: None)
    none = run.run(g, tmp_path / "out3", plain=True, single_pass=True, loop_cmd=_fake_loop(tmp_path))
    assert none["jobs"]["F-001"]["plain"]["why"] == "claude CLI not found"
