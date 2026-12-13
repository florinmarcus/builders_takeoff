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


# ================================================================ the house-quantities API (W1.34, ADR 0062)
# takeoff.quantities: its own surface and version (API_VERSION, tags takeoff-house-api-vX.Y.Z). Synthetic pair only: no firm file.

import takeoff.quantities as hq  # noqa: E402

HOUSE_PINNED = {
    "1.0.0": {
        "names": ["API_VERSION", "HOUSE_READS", "House", "HouseError", "KEYSET_READS", "KINDS", "STOREYS",
                  "WHOLE_BUILDING", "load", "query"],
        "signatures": {
            "load": "(keyset: 'str | Path', house: 'str | Path', dictionary: 'str | Path | None' = None, "
                    "transcripts: 'str | Path | None' = None, strict: 'bool' = True) -> 'House'",
            "query": "(ks: 'dict', house: 'dict | None', node: 'str', building: 'str | None' = None, "
                     "storey: 'str | None' = None, room: 'str | None' = None, layer: 'str | None' = None, "
                     "lines: 'list[dict] | None' = None, strict: 'bool' = False) -> 'dict'",
            "House.list_entries": "(self) -> 'list[dict]'",
            "House.storeys": "(self) -> 'list[dict]'",
            "House.rows": "(self, node: 'str | None' = None, type_code: 'str | None' = None, "
                          "storey: 'str | None' = None, building: 'str | None' = None, "
                          "kind: 'str | None' = None, layer: 'str | None' = None) -> 'dict'",
        },
        "HOUSE_READS": ("house-results.v1",),
        "KEYSET_READS": ("keyset.v2",),
        "KINDS": ("measured", "assumed", "check", "question"),
        "WHOLE_BUILDING": "all",
        "entry": ["building_total", "buildings", "element", "group", "id", "measured_at", "measured_at_from", "node",
                  "outcome", "result", "rooms", "storeys", "type", "unit"],
        "entry_type": ["codes", "drawing_no", "label", "page", "revision", "status", "title_block"],
        "storey": ["buildings", "id", "name"],
        "rows": ["questions", "rows"],
        "row": ["assumptions", "basis", "building", "checks", "element", "entry", "expr", "group", "id", "kind",
                "layer", "node", "questions", "room", "sources", "storey", "type_codes", "unit", "value"],
        "source": ["drawing_no", "page", "ref", "revision"],
    },
}


def _hpin():
    assert hq.API_VERSION in HOUSE_PINNED, f"house API {hq.API_VERSION} has no pinned surface: add one"
    return HOUSE_PINNED[hq.API_VERSION]


def _freeze(ks):
    ks["hashes"]["output"] = hq.keyset_output_hash(ks)
    return ks


def _pair():
    """A made-up two-storey house: walls per storey, a whole-building roof, doors by type code (one door count
    resting on an assumption), a key set question and a house question entry, a code check on the roof."""
    ks = {"schema": "keyset.v2", "job": "T-API-01", "version": 1,
          "hashes": {"scan": "s", "dictionary": "d", "prompt": "p", "model": "m", "changelog": None, "output": None},
          "buildings": [{"id": "B1", "aliases": ["House"], "uses": []}],
          "entries": [
              {"id": "e1", "node": "wall.ext_m2", "group": "2.5", "element": "2.5.1", "unit": "m2", "outcome": "listed",
               "type": {"status": "confirmed", "codes": ["WT-01"], "page": "P002", "label": "WT-01"},
               "buildings": ["B1"], "storeys": ["gf", "ff"], "rooms": []},
              {"id": "e2", "node": "roof.pitched_m2", "group": "2.3", "element": "2.3.2", "unit": "m2",
               "outcome": "listed", "type": {"status": "confirmed", "codes": [], "page": "P003"},
               "buildings": ["B1"], "storeys": ["all"], "rooms": []},
              {"id": "e3", "node": "door.int_nr", "group": "2.8", "element": "2.8.1", "unit": "nr", "outcome": "listed",
               "type": {"status": "confirmed", "codes": ["D01"], "page": "P002"},
               "buildings": ["B1"], "storeys": ["gf"], "rooms": ["gf.1"]},
              {"id": "e4", "node": "stair.timber_nr", "group": "2.4", "element": "2.4.1", "unit": "nr",
               "outcome": "question", "type": {"status": "to_confirm", "codes": [], "page": "P002"},
               "buildings": ["B1"], "storeys": ["all"], "rooms": []},
              {"id": "e5", "node": "skirting.timber_m", "group": "3.1", "element": "3.1.1", "unit": "m",
               "outcome": "listed", "type": {"status": "confirmed", "codes": [], "page": None},
               "buildings": ["B1"], "storeys": ["gf"], "rooms": []}],
          "questions": [{"id": "q1", "entry": "e4", "kind": "type", "text": "Which stair?"}]}
    _freeze(ks)
    q = lambda i, e, n, u, v, st, room=None, expr=None, refs=("P002",): {  # noqa: E731
        "id": i, "entry": e, "node": n, "building": "B1", "storey": st, "room": room, "layer": "whole", "unit": u,
        "expr": expr or str(v), "value": v, "refs": list(refs), "basis": "made up"}
    house = {"schema": "house-results.v1", "job": "T-API-01",
             "keyset": {"path": "keyset.json", "version": 1, "output": ks["hashes"]["output"]},
             "results": [{"entry": "e1", "outcome": "measured"}, {"entry": "e2", "outcome": "measured"},
                         {"entry": "e3", "outcome": "measured"}, {"entry": "e5", "outcome": "question"}],
             "quantities": [q("e1.q1", "e1", "wall.ext_m2", "m2", 40.5, "gf", refs=("P002:p1", "FR3")),
                            q("e1.q2", "e1", "wall.ext_m2", "m2", 38.25, "ff"),
                            q("e2.q1", "e2", "roof.pitched_m2", "m2", 61.2, "all", refs=("P003",)),
                            q("e3.q1", "e3", "door.int_nr", "nr", 3.0, "gf", room="gf.1"),
                            q("e3.q2", "e3", "door.int_nr", "nr", 2.0, "gf", room="gf.2", refs=("P002", "int_a1"))],
             "assumptions": [{"id": "int_a1", "what": "two doors where the plan is cut", "value": 2}],
             "questions": [{"id": "hq1", "entry": "e5", "kind": "missing", "text": "No skirting shown.", "by": "int"},
                           {"id": "cq1", "entry": "e2", "kind": "roof", "text": "Roof parts short?", "by": "code"}]}
    return ks, house


TRANSCRIPT = ("---\nref: P002\n---\n\n## Title block\n- Title: Plans\n- **Drawing no.:** 100-A-02 (r1c2)\n"
              "- Revision: T1. Revision table row ...\n\n## What is drawn where\n- Revision: Z9\n")


def test_house_api_names_signatures_and_constants_are_pinned():
    pin = _hpin()
    assert sorted(hq.__all__) == pin["names"]
    for name, sig in pin["signatures"].items():
        obj = hq
        for part in name.split("."):
            obj = getattr(obj, part)
        assert str(inspect.signature(obj)) == sig, name
    for k in ("HOUSE_READS", "KEYSET_READS", "KINDS", "WHOLE_BUILDING"):
        assert getattr(hq, k) == pin[k], k


def test_house_api_version_is_in_the_adr_and_the_doc():
    """A new API_VERSION is written down where the client reads it (ADR 0062's tag scheme)."""
    doc = (ROOT / "architecture" / "design" / "review-file.md").read_text(encoding="utf-8")
    assert f"takeoff-house-api-v{hq.API_VERSION}" in doc


def test_house_api_imports_with_the_standard_library_only():
    code = "import sys; sys.path.insert(0, sys.argv[1]); import takeoff.quantities"
    out = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(ROOT)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_house_api_storeys_are_the_dictionary_enum():
    dic = json.loads((ROOT / "plugin" / "skills" / "draft-takeoff" / "method" / "dictionary.v2.json")
                     .read_text(encoding="utf-8"))
    assert list(hq.STOREYS) == dic["enums"]["storeys"] and hq.STOREYS[-1] == hq.WHOLE_BUILDING


def test_house_api_hashes_are_the_key_set_s_own():
    from extract import keyset as KS
    ks, _ = _pair()
    assert hq.keyset_output_hash(ks) == KS.output_hash(ks) == ks["hashes"]["output"]
    dic = {"groups": [], "enums": {"storeys": ["gf"]}, "é": 1}
    assert hq.dictionary_hash(dic) == KS.dict_hash(dic)


def _load(tmp_path, ks, house, **kw):
    (tmp_path / "keyset.json").write_text(json.dumps(ks), encoding="utf-8")
    (tmp_path / "house.json").write_text(json.dumps(house), encoding="utf-8")
    (tmp_path / "tr").mkdir(exist_ok=True)
    (tmp_path / "tr" / "P002.md").write_text(TRANSCRIPT, encoding="utf-8")
    return hq.load(tmp_path / "keyset.json", tmp_path / "house.json", transcripts=tmp_path / "tr", **kw)


def test_house_api_loads_a_pair_and_its_shapes_are_pinned(tmp_path):
    ks, house = _pair()
    h = _load(tmp_path, ks, house)
    assert h.problems == []
    pin = _hpin()
    for e in h.list_entries():
        assert sorted(e) == pin["entry"] and sorted(e["type"]) == pin["entry_type"]
    st = h.storeys()
    assert all(sorted(s) == pin["storey"] for s in st)
    out = h.rows()
    assert sorted(out) == pin["rows"]
    assert all(sorted(r) == pin["row"] and all(sorted(s) == pin["source"] for s in r["sources"]) for r in out["rows"])
    assert [q["id"] for q in out["questions"]] == ["q1", "hq1", "cq1"]


# ---- decision 1: measured_at on each entry, from the dictionary node; the house file carries it too

def _dic(ks, at):
    """A dictionary holding the pair's nodes, each with the measured_at given; the key set re-frozen on its hash."""
    nodes = {}
    for e in ks["entries"]:
        nodes.setdefault((e["group"], e["element"]), []).append({"id": e["node"], "measured_at": at.get(e["node"])})
    dic = {"groups": [{"nrm": g, "other": f"{g}.other", "elements": [{"nrm": el, "nodes": ns}]}
                      for (g, el), ns in nodes.items()]}
    ks["hashes"]["dictionary"] = hq.dictionary_hash(dic)
    _freeze(ks)
    return dic


def test_1_measured_at_comes_from_the_dictionary_node_then_the_house_then_the_quantities():
    ks, house = _pair()
    dic = _dic(ks, {"wall.ext_m2": "storey", "door.int_nr": "room"})
    house["keyset"]["output"] = ks["hashes"]["output"]
    house["results"][1]["measured_at"] = "building"                # e2: written by house8 (stamp_results)
    ents = {e["id"]: e for e in hq.House(ks, house, dictionary=dic).list_entries()}
    assert [(ents[i]["measured_at"], ents[i]["measured_at_from"]) for i in ("e1", "e3", "e2")] == [
        ("storey", "dictionary"), ("room", "dictionary"), ("building", "house")]
    assert (ents["e4"]["measured_at"], ents["e4"]["measured_at_from"]) == (None, None)
    assert {e["id"]: e["measured_at"] for e in hq.House(*_pair()).list_entries()}["e3"] == "room"  # off quantities


def test_1_and_5_house8_stamps_measured_at_and_the_building_total_on_each_result():
    from extract import house8
    ks, house = _pair()
    house8.stamp_results(house, ks, {"wall.ext_m2": {"measured_at": "storey"}})
    r = {x["entry"]: x for x in house["results"]}
    assert (r["e1"]["measured_at"], r["e1"]["building_total"]) == ("storey", {"B1": {"whole": 78.75}})
    assert (r["e5"]["measured_at"], r["e5"]["building_total"]) == (None, {})
    assert hq.House(ks, house).problems == []                     # the API reads the stored totals and agrees


# ---- decision 2: type codes as printed, with page, drawing number and revision, or null and "not read"

def test_2_type_codes_carry_page_drawing_number_and_revision_or_not_read(tmp_path):
    ks, house = _pair()
    ents = {e["id"]: e for e in _load(tmp_path, ks, house).list_entries()}
    assert ents["e1"]["type"] == {"codes": ["WT-01"], "status": "confirmed", "label": "WT-01", "page": "P002",
                                  "drawing_no": "100-A-02", "revision": "T1", "title_block": "read"}
    assert ents["e2"]["type"] | {} == {"codes": [], "status": "confirmed", "label": None, "page": "P003",
                                       "drawing_no": None, "revision": None, "title_block": "not read"}
    assert ents["e5"]["type"]["page"] is None and ents["e5"]["type"]["title_block"] == "not read"
    rows = _load(tmp_path, ks, house).rows(node="wall.ext_m2")["rows"]
    assert rows[0]["sources"] == [{"ref": "P002:p1", "page": "P002", "drawing_no": "100-A-02", "revision": "T1"},
                                  {"ref": "FR3", "page": None, "drawing_no": None, "revision": None}]
    for e in ents.values():                                       # never the page id in place of a drawing number
        assert e["type"]["drawing_no"] != e["type"]["page"] or e["type"]["page"] is None


def test_title_blocks_are_read_as_printed():
    assert hq.sheet_of(TRANSCRIPT) == {"sheet": "100-A-02", "revision": "T1"}
    blank = "## Title block\n- Drawing number: not printed\n- Revision: none printed.\n"
    assert hq.sheet_of(blank) == {"sheet": None, "revision": None}
    inline = "## Title block\n- Drawing no.: M101. Project no.: 7. Rev: T2 (r2c2)\n"
    assert hq.sheet_of(inline) == {"sheet": "M101", "revision": "T2"}
    for words, rev in [('"-"', None), ("the REVISION box is empty", None), ("Rev P02", "P02"), ("A (r1c2)", "A")]:
        assert hq.sheet_of(f"## Title block\n- Revision: {words}\n")["revision"] == rev, words
    assert hq.sheet_of("no title block here\n- Revision: A\n") == {"sheet": None, "revision": None}


# ---- decision 3: storeys, ids and names; the name only as the scan or key set read it

def test_3_storeys_are_ids_and_names_read_or_null():
    ks, house = _pair()
    assert hq.House(ks, house).storeys() == [{"id": "gf", "name": None, "buildings": ["B1"]},
                                            {"id": "ff", "name": None, "buildings": ["B1"]}]
    ks["storeys"] = [{"id": "gf", "name": "Ground floor"}]
    _freeze(ks)
    house["keyset"]["output"] = ks["hashes"]["output"]
    assert [s["name"] for s in hq.House(ks, house).storeys()] == ["Ground floor", None]


# ---- decision 4: the whole building is storey None; the files' "all" is mapped

def test_4_whole_building_is_storey_none():
    ks, house = _pair()
    h = hq.House(ks, house)
    roof = h.rows(node="roof.pitched_m2")["rows"]
    assert [(r["id"], r["storey"]) for r in roof] == [("e2.q1", None)]
    assert [r["id"] for r in h.rows(storey=hq.WHOLE_BUILDING, kind="measured")["rows"]] == []    # e2 is a check
    assert [r["id"] for r in h.rows(storey=hq.WHOLE_BUILDING)["rows"]] == ["e2.q1"]
    assert {e["id"]: e["storeys"] for e in h.list_entries()}["e2"] == [None]
    assert "all" not in [s["id"] for s in h.storeys()]


# ---- decision 5: the building total, computed and checked; storeys must add up to it

def test_5_building_total_is_computed_and_storeys_add_up_to_it():
    ks, house = _pair()
    h = hq.House(ks, house)
    ents = {e["id"]: e for e in h.list_entries()}
    assert ents["e1"]["building_total"] == {"B1": {"whole": 78.75}}
    assert ents["e4"]["building_total"] == {}
    q = h.query("wall.ext_m2")
    assert sum(q["by_storey"].values()) == q["by_building"]["B1"] == q["total"] == 78.75


def test_5_a_stored_building_total_that_differs_raises():
    ks, house = _pair()
    house["results"][0]["building_total"] = {"B1": {"whole": 80.0}}
    with pytest.raises(hq.HouseError, match=r"entry e1 B1/whole: the house stored a building total of 80 m2, its "
                                            r"quantities add up to 78.75"):
        hq.House(ks, house)


def test_5_a_whole_building_line_is_compared_with_its_storeys():
    ks, house = _pair()
    twice = copy.deepcopy(house)
    twice["quantities"].append({**twice["quantities"][0], "id": "e1.q9", "storey": "all", "value": 78.75})
    with pytest.raises(hq.HouseError, match=r"a whole-building quantity \(78.75 m2\) beside storey quantities that "
                                            r"sum to 78.75 m2: the same work counted twice"):
        hq.House(ks, twice)
    differs = copy.deepcopy(house)
    differs["quantities"].append({**differs["quantities"][0], "id": "e1.q9", "storey": "all", "value": 100})
    assert hq.House(ks, differs, strict=False).problems == [
        "entry e1 B1/whole: a whole-building quantity (100 m2) beside storey quantities that sum to 78.75 m2: they "
        "do not agree"]


# ---- decision 6: a value that is not a number raises, naming the entry; extract.query has a strict flag

def test_6_a_value_that_is_not_a_number_raises_naming_the_entry():
    ks, house = _pair()
    house["quantities"][1] |= {"value": "x", "expr": "{FR3} * 2"}
    with pytest.raises(hq.HouseError, match=r"entry e1 \(quantity e1.q2\): the value is not a number"):
        hq.House(ks, house)
    house["quantities"][1] |= {"value": None, "expr": "(2 + 3) × 1.5 - 1"}       # a plain sum is worked out
    assert [r["value"] for r in hq.House(ks, house).rows(node="wall.ext_m2")["rows"]] == [40.5, 6.5]


def test_6_query_strict_raises_and_the_default_still_leaves_it_out():
    from extract import query as EQ
    ks, house = _pair()
    house["quantities"][1]["value"] = "x"
    assert EQ.query(ks, house, "wall.ext_m2")["total"] == 40.5                    # default unchanged
    with pytest.raises(ValueError, match=r"entry e1 \(quantity e1.q2\)"):
        EQ.query(ks, house, "wall.ext_m2", strict=True)


def test_values_are_worked_out_only_from_a_plain_sum():
    assert hq.value_of({"value": 2.5}) == 2.5
    for expr in ("__import__('os')", "{FR3}", "1/0", "2**3", ""):
        assert hq.value_of({"expr": expr}) is None, expr


# ---- kind (the row's outcome) and layer, the other filters

def test_pieces_on_one_key_keep_their_own_ids_and_add_up():
    """Two quantities on one key (entry, building, storey, room, layer) on purpose: two walls of one type on one
    storey. Both come back, each with its own id; sums add them (review-file.md, API rules: pieces on one key)."""
    ks, house = _pair()
    piece = dict(house["quantities"][0], id="e1.q3", value=12.0, expr="12.0", refs=["P002:p2"])
    house["quantities"].append(piece)
    h = hq.House(ks, house)
    assert h.problems == []
    rows = [r for r in h.rows(node="wall.ext_m2", storey="gf")["rows"] if r["kind"] == "measured"]
    assert sorted(r["id"] for r in rows) == ["e1.q1", "e1.q3"]
    assert [r["value"] for r in sorted(rows, key=lambda r: r["id"])] == [40.5, 12.0]
    q = hq.query(ks, house, "wall.ext_m2", storey="gf")
    assert q["total"] == 52.5 and {s["id"] for s in q["sources"]} == {"e1.q1", "e1.q3"}
    assert {e["id"]: e for e in h.list_entries()}["e1"]["building_total"] == {"B1": {"whole": 90.75}}


def test_kind_is_the_row_s_outcome_and_layer_is_its_own_filter():
    ks, house = _pair()
    h = hq.House(ks, house)
    kinds = {r["id"]: (r["kind"], r["value"]) for r in h.rows()["rows"]}
    assert kinds == {"e1.q1": ("measured", 40.5), "e1.q2": ("measured", 38.25), "e2.q1": ("check", 61.2),
                     "e3.q1": ("measured", 3.0), "e3.q2": ("assumed", 2.0), "e4.question": ("question", None),
                     "e5.question": ("question", None)}
    a = h.rows(kind="assumed")
    assert [(r["id"], r["assumptions"]) for r in a["rows"]] == [("e3.q2", ["int_a1"])] and a["questions"] == []
    c = h.rows(kind="check")
    assert c["rows"][0]["checks"] == ["cq1"] and [q["id"] for q in c["questions"]] == ["cq1"]
    qs = h.rows(kind="question")
    assert [(r["entry"], r["questions"]) for r in qs["rows"]] == [("e4", ["q1"]), ("e5", ["hq1"])]
    assert [r["id"] for r in h.rows(layer="whole")["rows"]] == ["e1.q1", "e1.q2", "e2.q1", "e3.q1", "e3.q2"]
    assert h.rows(layer="paint")["rows"] == []
    with pytest.raises(ValueError, match="kind '2.6' is not one of"):
        h.rows(kind="2.6")


def test_rows_filter_by_node_type_code_storey_and_building():
    ks, house = _pair()
    h = hq.House(ks, house)
    ids = lambda **kw: [r["id"] for r in h.rows(**kw)["rows"]]  # noqa: E731
    assert ids(node="wall.ext_m2") == ["e1.q1", "e1.q2"]
    assert ids(type_code="D01") == ["e3.q1", "e3.q2"]
    assert ids(storey="gf") == ["e1.q1", "e3.q1", "e3.q2"]
    assert ids(building="B2") == []


def test_house_query_is_extract_query():
    from extract import query as EQ
    ks, house = _pair()
    h = hq.House(ks, house)
    assert EQ.query is hq.query
    assert all(h.query(n) == EQ.query(ks, house, n) for n in {e["node"] for e in ks["entries"]})
    assert h.query("stair.timber_nr")["outcome"] == "question"


def test_house_api_refuses_an_unknown_schema_like_review_v0():
    ks, house = _pair()
    with pytest.raises(hq.HouseError, match="house schema 'house-results.v2' is not one this release reads"):
        hq.House(ks, {**house, "schema": "house-results.v2"})
    with pytest.raises(hq.HouseError, match="key set schema 'keyset.v1'"):
        hq.House({**ks, "schema": "keyset.v1"}, house)


def test_house_api_refuses_a_mismatched_pair_and_a_hand_edited_key_set():
    ks, house = _pair()
    other = copy.deepcopy(ks)
    other["entries"][0]["unit"] = "m"
    _freeze(other)
    with pytest.raises(hq.HouseError, match="a mismatched pair"):
        hq.House(other, house)
    edited = copy.deepcopy(ks)
    edited["entries"][0]["unit"] = "m"                       # hash left as it was
    with pytest.raises(hq.HouseError, match="not a frozen key set"):
        hq.House(edited, house)
    with pytest.raises(hq.HouseError, match="dictionary is not the one"):
        hq.House(ks, house, dictionary={"groups": []})


def test_house_api_refuses_unknown_storeys_and_a_room_with_no_storey():
    ks, house = _pair()
    house["quantities"][0]["storey"] = "mezzanine"
    house["quantities"][2] |= {"room": "loft"}
    assert hq.House(ks, house, strict=False).problems == [
        "entry e1 (quantity e1.q1): storey 'mezzanine' is not one of lg, gf, ff, sf, tf, 4f, roof, all",
        "entry e2 (quantity e2.q1): room 'loft' with no storey"]
