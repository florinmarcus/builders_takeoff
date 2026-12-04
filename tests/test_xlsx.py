"""review.xlsx, the estimator's workbook with tabs (P89, ADR 0023). Standard library only."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from evals.importer import read_rows
from takeoff.views import XLSX_COLUMNS, sheet_name, to_markdown, to_xlsx

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "rear-extension" / "review.v1.json"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


@pytest.fixture
def doc() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _sheets(data: bytes) -> list[str]:
    with zipfile.ZipFile(BytesIO(data)) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.find("m:sheets", NS)]


def _rows(tmp_path: Path, data: bytes, sheet: str) -> list[list[str]]:
    p = tmp_path / "review.xlsx"
    p.write_bytes(data)
    return read_rows(p, sheet)


def test_sheets_in_order(doc):
    data = to_xlsx(doc)
    with zipfile.ZipFile(BytesIO(data)) as z:
        assert z.testzip() is None
        for name in z.namelist():                       # every part is well-formed XML
            ET.fromstring(z.read(name))
    applies = [f"{n} {s['title']}"[:31].rstrip()
               for n, s in enumerate(doc["sections"], start=1) if s["status"] == "applies"]
    assert _sheets(data) == ["Summary"] + applies + ["Questions", "Not applicable"]


def test_section_tab_columns_and_numeric_quantities(doc, tmp_path):
    data = to_xlsx(doc)
    rows = _rows(tmp_path, data, "2 Demolition and openings")
    assert rows[0] == XLSX_COLUMNS
    assert rows[1][0] == "2.1" and rows[1][3] == "1" and rows[1][4] == "nr"
    with zipfile.ZipFile(BytesIO(data)) as z:
        names = _sheets(data)
        ws = ET.fromstring(z.read(f"xl/worksheets/sheet{names.index('2 Demolition and openings') + 1}.xml"))
    qty = [c for c in ws.iter(f"{{{NS['m']}}}c") if c.get("r").startswith("D") and c.get("r") != "D1"]
    assert qty and all(c.get("t") is None and c.find("m:v", NS) is not None for c in qty)   # numbers, not text
    assert ws.find("m:sheetViews/m:sheetView/m:pane", NS).get("state") == "frozen"


def test_question_on_line_and_tabs_for_questions_and_not_applicable(doc, tmp_path):
    data = to_xlsx(doc)
    line = next(r for r in _rows(tmp_path, data, "2 Demolition and openings") if r[0] == "2.2")
    assert line[10].startswith("Q1: ")
    questions = _rows(tmp_path, data, "Questions")
    assert questions[0] == ["Question", "Section", "Line ref", "Text"]
    assert questions[1][:3] == ["Q1", "Demolition and openings", "2.2"]
    na = _rows(tmp_path, data, "Not applicable")
    assert [r[0] for r in na[1:]] == [s["title"] for s in doc["sections"] if s["status"] == "not_applicable"]


def test_summary_counts_and_no_price(doc, tmp_path):
    data = to_xlsx(doc)
    summary = _rows(tmp_path, data, "Summary")
    flat = [c for r in summary for c in r]
    assert "EX-101" in flat and doc["header"]["job"]["id"] in flat and "step1" in flat
    roof = next(r for r in summary if r and r[0] == "Roof")
    assert roof[2] == "applies" and roof[3] == "3"
    text = b"".join(zipfile.ZipFile(BytesIO(data)).read(n) for n in zipfile.ZipFile(BytesIO(data)).namelist())
    assert b"<f>" not in text and b"Rate" not in text and b"Price" not in text


def test_escaping(doc, tmp_path):
    doc = copy.deepcopy(doc)
    doc["sections"][1]["lines"][0]["description"] = 'Beam & pad <300> "A" \'B\''
    data = to_xlsx(doc)
    rows = _rows(tmp_path, data, "2 Demolition and openings")
    assert rows[1][1] == 'Beam & pad <300> "A" \'B\''


def test_specification_column_and_summary(doc, tmp_path):
    """ADR 0024: section tabs have a Specification column; the Summary lists the job's specifications."""
    assert XLSX_COLUMNS[2] == "Specification"
    rows = _rows(tmp_path, to_xlsx(doc), "Summary")
    assert ["Specification", "Title", "Revision", "Pages", "File"] in rows
    assert any(r and r[0] == "None" for r in rows)                      # no spec in the folder: said plainly
    doc = copy.deepcopy(doc)
    doc["header"]["specifications"] = [{"id": "S1", "file": "spec.pdf", "title": "SP-01 Specification",
                                        "revision": "C", "pages": 6, "sha256": "b" * 64}]
    doc["sections"][1]["lines"][0]["spec_ref"] = {"spec": "S1", "page": 3, "clause": "F10/120"}
    data = to_xlsx(doc)
    summary = _rows(tmp_path, data, "Summary")
    assert ["S1", "SP-01 Specification", "C", "6", "spec.pdf"] in summary
    line = _rows(tmp_path, data, "2 Demolition and openings")[1]
    assert line[2] == "SP-01 Specification rev C, p3, F10/120"
    md = to_markdown(doc)
    assert "## Specifications used" in md and "| Specification |" in md and "SP-01 Specification rev C, p3, F10/120" in md
    assert "Specification" not in to_markdown(json.loads(EXAMPLE.read_text(encoding="utf-8"))).split("## 1.")[1]


def test_sheet_name_rules():
    used: set = set()
    assert sheet_name("Walls [ext]: a/b*c?d\\e", used) == "Walls -ext-- a-b-c-d-e"
    long = sheet_name("x" * 40, used)
    assert len(long) == 31
    again = sheet_name("x" * 40, used)
    assert len(again) <= 31 and again != long and again.endswith("(2)")
    assert sheet_name("'quoted'", used) == "quoted"


def test_same_bytes_each_time(doc):
    assert to_xlsx(doc) == to_xlsx(doc)


def test_run_check_views_writes_xlsx(tmp_path):
    for p in (ROOT / "examples" / "rear-extension").glob("review.v*.json"):
        (tmp_path / p.name).write_bytes(p.read_bytes())
    runner = ROOT / "plugin" / "skills" / "draft-takeoff" / "run_check.py"
    out = subprocess.run([sys.executable, str(runner), str(tmp_path), "--views"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "review.xlsx" in out.stdout
    assert _sheets((tmp_path / "review.xlsx").read_bytes())[0] == "Summary"
