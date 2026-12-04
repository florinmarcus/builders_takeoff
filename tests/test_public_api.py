"""W1.24: the public API of the take-off core (ADR 0013 sections 2 and 3), pinned.

Each name, signature and return shape is pinned to a version. Changing one without bumping the version in
pyproject.toml (and adding it to CHANGELOG.md) fails here. The example files exercise every name.
"""
import copy
import inspect
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import takeoff.api as api
from takeoff.step2 import apply, next_version

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "rear-extension"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]

# The public surface of each released version. A new version adds an entry; an old entry never changes.
PINNED = {
    "0.1.0": {
        "names": ["READS", "RULES", "SCHEMA_VERSION", "floor_area", "summary", "validate"],
        "signatures": {"validate": "(review: 'Any') -> 'list[str]'",
                       "floor_area": "(review: 'dict') -> 'dict | None'",
                       "summary": "(review: 'dict') -> 'dict | None'"},
        "SCHEMA_VERSION": "review.v0",
        "READS": ("review.v0",),
        "floor_area": {"top": ["floors", "m2", "measure"],
                       "floor": ["basis", "confidence", "level", "m2", "source"],
                       "source": ["drawing", "page"]},
        "summary": ["confidence", "lines", "open_questions", "status", "title"],
        "rule": ["every_line", "measure", "nrm1", "section", "title"],
    },
}
SECTION_IDS = ["preliminaries", "demolition_openings", "groundworks_drainage", "ground_floor", "external_walls",
               "frame_upper_floors", "roof", "windows_doors", "internal_walls_stairs", "insulation", "services",
               "finishes", "fittings", "external_works", "provisional_exclusions"]


def _example(v):
    return json.loads((EX / f"review.v{v}.json").read_text())


def _pin():
    assert VERSION in PINNED, f"version {VERSION} has no pinned surface: add one to PINNED"
    return PINNED[VERSION]


@pytest.fixture
def two_storey():
    """The example's v1, made two storeys: a dimensioned upper floor, and a guessed second one with a question."""
    doc = _example(1)
    ground = doc["sections"][3]
    upper = doc["sections"][5]
    upper.pop("reason")
    upper["status"] = "applies"
    upper["confidence"] = copy.deepcopy(ground["confidence"])
    upper["confidence"]["specification"] = {"level": "partial", "reason": "Floor build-up not shown."}
    base = {"nrm1_code": "2.2", "origin": "step1", "added_in_version": 1, "unit": "m2"}
    upper["lines"] = [
        {**base, "changes": [], "ref": "6.1", "description": "First floor, timber joists, build-up not shown", "quantity": 14.4,
         "source": {"drawing": "D1", "page": 1, "how_measured": "4.00 x 3.60, to the outer face",
                    "basis": "dimensioned"}},
        {**base, "changes": [], "ref": "6.2", "description": "Second floor, timber joists, build-up not shown", "quantity": 10,
         "source": {"drawing": "D3", "page": 1, "how_measured": "Guess: no plan of this floor",
                    "basis": "assumed"}},
    ]
    doc["questions"].append({"id": "Q90", "section": "frame_upper_floors", "line_ref": "6.2",
                             "text": "Is there a plan of the second floor?", "asked_in_version": 1, "answers": []})
    assert api.validate(doc) == []
    return doc


# ---------------------------------------------------------------- names, signatures, constants

def test_version_is_in_the_changelog():
    assert re.search(rf"^## {re.escape(VERSION)}\b", (ROOT / "CHANGELOG.md").read_text(), re.MULTILINE)


def test_distribution_name():
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["name"] == "builders-takeoff-core"


def test_names_are_pinned():
    assert sorted(api.__all__) == _pin()["names"]
    for name in api.__all__:
        assert hasattr(api, name), f"takeoff.api.{name} is gone"


@pytest.mark.parametrize("name", ["validate", "floor_area", "summary"])
def test_signatures_are_pinned(name):
    assert str(inspect.signature(getattr(api, name))) == _pin()["signatures"][name]


def test_schema_versions():
    assert api.SCHEMA_VERSION == _pin()["SCHEMA_VERSION"]
    assert api.READS == _pin()["READS"]
    assert api.SCHEMA_VERSION in api.READS          # a release reads what it writes (ADR 0013 section 4)
    assert all(_example(v)["schema"] in api.READS for v in (1, 2))


def test_rules_one_entry_per_section_in_build_order():
    assert [r["section"] for r in api.RULES] == SECTION_IDS
    for r in api.RULES:
        assert sorted(r) == _pin()["rule"]
        assert r["measure"].strip() and r["every_line"].strip()
        assert all(re.fullmatch(r"\d+(\.\d+)?", code) for code in r["nrm1"]), r   # section numbers only


# ---------------------------------------------------------------- validate

@pytest.mark.parametrize("v", [1, 2])
def test_validate_the_example(v):
    assert api.validate(_example(v)) == []


def test_validate_reports_problems():
    doc = _example(1)
    doc["sections"].pop()
    assert api.validate(doc)
    assert api.validate(None)
    assert api.validate({**_example(1), "schema": "review.v9"}) == [
        "schema 'review.v9' is not one this release reads (review.v0)"]


# ---------------------------------------------------------------- floor_area

def _shape(area):
    pin = _pin()["floor_area"]
    assert sorted(area) == pin["top"]
    for f in area["floors"]:
        assert sorted(f) == pin["floor"]
        assert f["source"] is None or sorted(f["source"]) == pin["source"]
        assert f["basis"] in ("written", "scaled", "derived")
        assert f["confidence"] in ("good", "partial", "missing")
    assert area["measure"] in ("GEA", "GIA")


@pytest.mark.parametrize("v", [1, 2])
def test_floor_area_of_the_single_storey_example(v):
    area = api.floor_area(_example(v))
    _shape(area)
    # The example's ground floor line says "Internal 3.70 x 3.00 (... less 300 mm walls)": internal, so GIA.
    assert area == {"m2": 11.1, "measure": "GIA", "floors": [
        {"level": "ground", "m2": 11.1, "basis": "written", "source": {"drawing": "EX-101", "page": 1},
         "confidence": "good"}]}


def test_floor_area_counts_upper_floors(two_storey):
    area = api.floor_area(two_storey)
    _shape(area)
    assert [f["level"] for f in area["floors"]] == ["ground", "upper", "upper 2"]
    assert area["m2"] == 35.5
    assert area["measure"] == "GEA"                 # the upper floors are to the outer face: never called GIA
    assert [f["basis"] for f in area["floors"]] == ["written", "written", "derived"]
    assert [f["confidence"] for f in area["floors"]] == ["good", "partial", "partial"]
    assert area["floors"][2]["source"] == {"drawing": "EX-301", "page": 1}


def test_floor_area_reads_builder_changes(two_storey):
    v2 = next_version(two_storey, "2026-12-02")
    assert apply(v2, [
        {"do": "remove", "ref": "6.2", "why": "Two storeys only."},
        {"do": "change", "ref": "6.1", "field": "quantity", "now": 14.0, "why": "Builder measured on site."},
        {"do": "add_line", "section": "frame_upper_floors", "description": "Loft floor", "quantity": 6,
         "unit": "m2", "how_measured": "Builder's figure"},
    ]) == []
    assert api.validate(v2) == []
    area = api.floor_area(v2)
    _shape(area)
    assert [(f["level"], f["m2"]) for f in area["floors"]] == [("ground", 11.1), ("upper", 14.0), ("upper 2", 6)]
    assert area["m2"] == 31.1
    assert area["floors"][2]["basis"] == "written" and area["floors"][2]["source"] is None    # builder figure


def test_floor_area_none_without_a_ground_floor_line_or_when_not_valid():
    doc = _example(1)
    doc["sections"][3]["lines"][0]["unit"] = "m"
    assert api.floor_area(doc) is None
    bad = _example(1)
    bad["version"] = 2
    assert api.floor_area(bad) is None


def test_internal_walls_do_not_make_a_gia(two_storey):
    line = two_storey["sections"][3]["lines"][0]
    line["source"]["how_measured"] = "4.00 x 3.60 outer face, internal walls not deducted"
    assert api.floor_area(two_storey)["measure"] == "GEA"


# ---------------------------------------------------------------- summary

@pytest.mark.parametrize("v", [1, 2])
def test_summary_of_the_example(v):
    doc = _example(v)
    out = api.summary(doc)
    assert list(out) == SECTION_IDS
    for sid, s in out.items():
        assert sorted(s) == _pin()["summary"]
        assert s["status"] in ("applies", "not_applicable")
        if s["status"] == "applies":
            assert sorted(s["confidence"]) == ["consistency", "dimensions", "drawings", "specification"]
        else:
            assert s["confidence"] is None and s["lines"] == 0
    opened = sum(1 for q in doc["questions"] if not q["answers"])
    assert sum(s["open_questions"] for s in out.values()) == opened


def test_summary_counts_standing_lines_and_open_questions(two_storey):
    s = api.summary(two_storey)["frame_upper_floors"]
    assert s == {"title": "Frame and upper floors", "status": "applies", "lines": 2, "open_questions": 1,
                 "confidence": {"drawings": "good", "dimensions": "good", "specification": "partial",
                                "consistency": "good"}}
    v2 = next_version(two_storey, "2026-12-02")
    assert apply(v2, [{"do": "remove", "ref": "6.2", "why": "Two storeys only."},
                      {"do": "answer", "question": "Q90", "text": "No second floor."}]) == []
    s = api.summary(v2)["frame_upper_floors"]
    assert (s["lines"], s["open_questions"]) == (1, 0)


def test_summary_none_when_not_valid():
    assert api.summary({}) is None


# ---------------------------------------------------------------- no host assumptions (ADR 0013 section 3)

def test_api_imports_with_the_standard_library_only():
    code = "import sys; sys.path.insert(0, sys.argv[1]); import takeoff.api"
    out = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(ROOT)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_api_does_not_read_files_or_call_a_network():
    source = (ROOT / "takeoff" / "api.py").read_text()
    for word in ("open(", "pathlib", "Path(", "socket", "urllib", "http", "subprocess", "import files", ".files"):
        assert word not in source, word


def test_old_file_helper_imports_still_work():
    from takeoff import files, review
    from takeoff.review import check_folder, latest, load, versions   # noqa: F401
    assert review.check_folder is files.check_folder
    assert check_folder(EX) == []
    with pytest.raises(AttributeError):
        review.no_such_name  # noqa: B018
