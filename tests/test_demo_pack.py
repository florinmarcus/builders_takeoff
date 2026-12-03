"""P79: the demo pack page. Fixtures in tests/fixtures/demo-pack/ are made up; no firm data."""
import json
import re
import shutil
from pathlib import Path

import pytest

from tools import demo_pack

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "rear-extension" / "review.v1.json"
FIX = ROOT / "tests" / "fixtures" / "demo-pack"
SECTIONS = ['id="scores"', 'id="side"', 'id="ours"', 'id="reviewer"', 'id="cost"']


@pytest.fixture
def run_dir(tmp_path):
    d = tmp_path / "run"
    d.mkdir()
    shutil.copy2(EXAMPLE, d / "review.v1.json")
    shutil.copy2(FIX / "loop.log.json", d / "loop.log.json")
    return d


def page(run_dir, tmp_path, *extra):
    out = tmp_path / "demo.html"
    assert demo_pack.main([str(run_dir), "--out", str(out), *extra]) == 0
    return out.read_text(encoding="utf-8")


def test_full_page_holds_every_section(run_dir, tmp_path):
    html = page(run_dir, tmp_path, "--plain-csv", str(FIX / "takeoff.csv"), "--report", str(FIX / "report.json"))
    assert html.startswith("<!doctype html>") and html.rstrip().endswith("</html>")
    for s in SECTIONS:
        assert s in html
    assert "EXAMPLE-001" in html
    # 1. scores with k of n, all three contestants
    assert "16 of 20 (80%)" in html and "9 of 20 (45%)" in html
    for name in ("Our agent, with reviewer", "Our agent, one pass", "Plain prompt (plain)"):
        assert name in html
    # 2. side by side: plain rows and ours, unmatched plain section at the end
    assert "Excavate foundations" in html and "Skip hire (plain prompt only)" in html
    # 3. our lines: working, drawing and page, NRM 1 code, questions
    assert "Girth on external face: 4.00 + 3.60 + 4.00" in html
    assert "EX-101 (Ground floor plan, proposed), page 1" in html
    assert "<td>2.5</td>" in html
    assert "What beam size and bearing length has the engineer given?" in html
    # 4. reviewer: findings per round, method highlighted, changes
    assert "Round 1" in html and "Round 2" in html
    assert html.count('<tr class="method">') == 2
    assert "R1.2: openings deducted, sizes on D2" in html
    # 5. cost and time
    assert "$1.84" in html and "10 min 12 s" in html


def test_no_urls_no_scripts(run_dir, tmp_path):
    html = page(run_dir, tmp_path, "--plain-csv", str(FIX / "takeoff.csv"), "--report", str(FIX / "report.json"))
    assert not re.search(r"https?://", html, re.I)
    assert "<script" not in html.lower() and "<link" not in html.lower() and "@import" not in html


def test_text_is_escaped(run_dir, tmp_path):
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    doc["sections"][0]["lines"][0]["description"] = '<script>alert("x")</script> & <img src=x onerror=y>'
    doc["header"]["job"]["id"] = '"><b>job</b>'
    (run_dir / "review.v1.json").write_text(json.dumps(doc), encoding="utf-8")
    csv_file = tmp_path / "plain.csv"
    csv_file.write_text('section,description,quantity,unit\nRoof,<iframe>,1,"<u>m</u>"\n', encoding="utf-8")
    html = page(run_dir, tmp_path, "--plain-csv", str(csv_file))
    assert "<script" not in html and "<img" not in html and "<iframe" not in html and "<u>" not in html
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; &lt;img" in html
    assert "<b>job</b>" not in html
    assert "<b>test</b>" not in html and "&lt;b&gt;test&lt;/b&gt;" in html   # from the fixture log


def test_review_only_still_renders(tmp_path):
    d = tmp_path / "run"
    d.mkdir()
    shutil.copy2(EXAMPLE, d / "review.v1.json")
    html = page(d, tmp_path)
    for s in SECTIONS:
        assert s in html
    assert "No eval report given" in html and "No plain prompt take-off given" in html
    assert "No loop.log.json" in html


def test_missing_contestant_and_report_totals(run_dir, tmp_path):
    rep = json.loads((FIX / "report.json").read_text(encoding="utf-8"))
    del rep["jobs"]["EXAMPLE-001"]["single"]
    rep["jobs"]["OTHER"] = rep["jobs"].pop("EXAMPLE-001")
    rep["total"] = {"loop": {"coverage": {"value": 0.5, "k": 5, "n": 10}}}
    f = tmp_path / "report.json"
    f.write_text(json.dumps(rep), encoding="utf-8")
    html = page(run_dir, tmp_path, "--report", str(f))
    assert "all 1 job(s) in the run" in html and "5 of 10 (50%)" in html
    assert "Not in this report." in html                 # single and plain are not in the totals
    html = page(run_dir, tmp_path, "--report", str(f), "--job", "OTHER")
    assert "job OTHER" in html and "16 of 20 (80%)" in html


def test_bad_inputs_say_why(tmp_path, capsys):
    assert demo_pack.main([str(tmp_path / "nope"), "--out", str(tmp_path / "x.html")]) == 1
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "review.v1.json").write_text("{not json", encoding="utf-8")
    assert demo_pack.main([str(tmp_path / "r"), "--out", str(tmp_path / "x.html")]) == 1
    assert "not readable JSON" in capsys.readouterr().err
    assert not (tmp_path / "x.html").exists()
