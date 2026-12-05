"""W1.27 (ADR 0031): take-off from a planning job. job_files.py (folder name, source key, rates needed, rough
costs) and the planning-takeoff skill text. Uses the made-up example job only."""
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "plugin" / "skills" / "planning-takeoff"
TEXT = (SKILL_DIR / "SKILL.md").read_text()
EXAMPLE = ROOT / "examples" / "rear-extension"


def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-I", str(SKILL_DIR / "job_files.py"), *map(str, args)],
                          capture_output=True, text=True, cwd=cwd)


@pytest.fixture
def jf():
    sys.path.insert(0, str(SKILL_DIR))
    import job_files
    yield job_files
    sys.path.remove(str(SKILL_DIR))


@pytest.fixture
def job(tmp_path):
    folder = tmp_path / "job"
    folder.mkdir()
    shutil.copyfile(EXAMPLE / "review.v1.json", folder / "review.v1.json")
    return folder


def lines_of(folder):
    doc = json.loads((folder / "review.v1.json").read_text())
    return [ln for s in doc["sections"] for ln in s["lines"]]


# ---------- folder name and source key ----------

def test_folder_name_replaces_slashes(jf):
    assert jf.folder_name("Hertsmere", "26/1654/HSE") == "Hertsmere 26-1654-HSE"
    assert jf.folder_name("  Barnet ", " 24/0001/FUL ") == "Barnet 24-0001-FUL"
    assert jf.folder_name("Brent", 'a:b*c?"d<e>f|g\\h') == "Brent a-b-c-d-e-f-g-h"
    with pytest.raises(ValueError):
        jf.folder_name("Brent", " ")


def test_folder_command_prints_the_drive_path():
    out = run("folder", "Hertsmere", "26/1654/HSE")
    assert out.returncode == 0, out.stdout
    assert json.loads(out.stdout) == {"parent": "Take-offs", "folder": "Hertsmere 26-1654-HSE",
                                      "path": "Take-offs/Hertsmere 26-1654-HSE/"}


def test_source_key_is_stable_and_valid_for_the_schema(jf):
    s = jf.source("Hertsmere", "26/1654/HSE", "Proposed plans")
    assert s["file"] == "planning:Hertsmere/26/1654/HSE/Proposed plans"
    assert s["sha256"] == hashlib.sha256(b"planning-connector|Hertsmere|26/1654/HSE|Proposed plans").hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", s["sha256"])
    assert jf.source(" Hertsmere ", "26/1654/HSE", "Proposed  plans")["sha256"] == s["sha256"]
    with pytest.raises(ValueError):
        jf.source("Hertsmere", "26/1654/HSE", "")


def test_a_header_with_source_keys_passes_the_check(job, jf):
    from takeoff.files import check_folder
    doc = json.loads((job / "review.v1.json").read_text())
    for d in doc["header"]["drawings"]:
        s = jf.source("Hertsmere", "26/1654/HSE", d["title"])
        d["file"], d["sha256"] = s["file"], s["sha256"]
    (job / "review.v1.json").write_text(json.dumps(doc))
    assert check_folder(job) == []


# ---------- rates needed and rough costs ----------

def test_needed_lists_every_line_but_provisional_sums(job, jf):
    want = [ln["ref"] for ln in lines_of(job) if ln["source"]["basis"] != "provisional"]
    assert [n["ref"] for n in jf.needed(job)] == want
    assert all(set(n) == {"ref", "description", "unit"} for n in jf.needed(job))


def test_costs_multiplies_and_says_the_total_is_incomplete(job, jf):
    first = next(ln for ln in lines_of(job) if ln["source"]["basis"] == "dimensioned")
    rates = {"source": "builder in chat, test", "rates": [
        {"ref": first["ref"], "rate": 10, "unit": first["unit"], "from": "builder said 10 a unit"}]}
    text, summary = jf.costs(job, rates)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == [jf.WARNING] and "Not a price or a quote" in jf.WARNING
    assert summary["priced"] == 1
    assert summary["total"] == round(first["quantity"] * 10, 2)
    assert len(summary["missing"]) == len(jf.needed(job)) - 1
    row = next(r for r in rows if len(r) > 1 and r[1] == first["ref"])
    assert row[5] == "10" and row[6] == "builder said 10 a unit" and row[7] == f"{first['quantity'] * 10:.2f}"
    assert "total is incomplete" in rows[-1][2] and rows[-1][-1] == jf.WARNING
    blank = [r for r in rows if len(r) > 1 and r[1] not in ("Ref", first["ref"]) and r[1]]
    assert blank and all(r[5] == "" and r[7] == "" for r in blank)


def test_costs_marks_guessed_quantities(job, jf):
    guess = next((ln for ln in lines_of(job) if ln["source"]["basis"] == "assumed"), None)
    if guess is None:
        pytest.skip("example has no assumed line")
    rates = {"source": "test", "rates": [{"ref": guess["ref"], "rate": 1, "unit": guess["unit"], "from": "t"}]}
    rows = list(csv.reader(io.StringIO(jf.costs(job, rates)[0])))
    assert next(r for r in rows if len(r) > 1 and r[1] == guess["ref"])[8] == "quantity is a guess"


@pytest.mark.parametrize("bad,words", [
    ({"rates": []}, "'source' is needed"),
    ({"source": "x", "rates": [{"ref": "99.9", "rate": 1, "unit": "m", "from": "t"}]}, "not a line"),
    ({"source": "x", "rates": [{"ref": "REF", "rate": 0, "unit": "UNIT", "from": "t"}]}, "above 0"),
    ({"source": "x", "rates": [{"ref": "REF", "rate": True, "unit": "UNIT", "from": "t"}]}, "above 0"),
    ({"source": "x", "rates": [{"ref": "REF", "rate": 5, "unit": "OTHER", "from": "t"}]}, "the line is in"),
    ({"source": "x", "rates": [{"ref": "REF", "rate": 5, "unit": "UNIT"}]}, "'from' is needed"),
    ({"source": "x", "rates": [{"ref": "REF", "rate": 5, "unit": "UNIT", "from": "t"}] * 2}, "two rates"),
])
def test_costs_refuses_bad_rates_and_writes_nothing(job, bad, words):
    first = lines_of(job)[0]
    other = "nr" if first["unit"] != "nr" else "m"
    text = json.dumps(bad).replace("REF", first["ref"]).replace('"OTHER"', f'"{other}"') \
        .replace('"UNIT"', f'"{first["unit"]}"')
    (job / "rates.json").write_text(text)
    out = run("costs", job, job / "rates.json")
    assert out.returncode == 1 and words in out.stdout, out.stdout
    assert not (job / "rough-costs.csv").exists()


def test_costs_command_writes_the_file(job):
    first = lines_of(job)[0]
    (job / "rates.json").write_text(json.dumps({"source": "t", "rates": [
        {"ref": first["ref"], "rate": 2.5, "unit": first["unit"], "from": "t"}]}))
    out = run("costs", job, job / "rates.json")
    assert out.returncode == 0, out.stdout
    assert json.loads(out.stdout)["wrote"] == "rough-costs.csv"
    assert (job / "rough-costs.csv").read_text().startswith("DRAFT GUESS")


def test_a_broken_take_off_gives_no_costs(job):
    doc = json.loads((job / "review.v1.json").read_text())
    doc["sections"][0]["lines"].append({"ref": "bad"})
    (job / "review.v1.json").write_text(json.dumps(doc))
    out = run("needed", job)
    assert out.returncode == 1 and out.stdout.strip()


def test_runs_alone_with_its_own_core(job, tmp_path):
    dest = tmp_path / "upload" / "planning-takeoff"
    shutil.copytree(SKILL_DIR, dest, ignore=shutil.ignore_patterns("__pycache__"))
    for script, args in (("job_files.py", ["needed", job]), ("run_check.py", [job])):
        out = subprocess.run([sys.executable, "-I", "-S", str(dest / script), *map(str, args)],
                             capture_output=True, text=True, cwd=tmp_path)
        assert out.returncode == 0, out.stdout + out.stderr


# ---------- the skill text ----------

def test_front_matter_names_the_card_messages():
    front = re.match(r"^---\n(.*?)\n---\n", TEXT, re.S).group(1)
    assert re.search(r"^name: planning-takeoff$", front, re.M)
    assert '"Start a draft take-off for" a council and reference' in front
    assert "Open the draft take-off for" in front
    assert "<" not in front and ">" not in front          # claude.ai upload rejects XML-like tags
    assert len(TEXT.splitlines()) <= 110 and len(TEXT) <= 7000


def test_skill_names_the_tools_and_rules():
    for name in ("council_planning_read_document", "council_planning_read_now", "council_planning_save_takeoff",
                 "search_files", "create_file", "draft-takeoff", "review-takeoff", "run_check.py",
                 "job_files.py folder", "job_files.py source", "job_files.py needed", "job_files.py costs",
                 "Take-offs", "Never invent a rate", "Never `scaled`", "never change the check"):
        assert name in TEXT, name
    assert "skip this step" in TEXT                       # works before council_planning_save_takeoff exists


def test_flow_doc_gives_the_exact_message():
    doc = (ROOT / "architecture" / "design" / "planning-takeoff.md").read_text()
    assert "Start a draft take-off for <council> <reference>" in doc
    assert "council_planning_save_takeoff" in doc
