"""ADR 0028 steps 5 and 7, and the spec digest: the plain-code parts (no model)."""
import pytest

from extract import draft as D
from extract import house as H
from extract import specs as S
from extract.llm import first_json


def test_first_json_skips_prose_and_broken_braces():
    assert first_json('Here {not json} then ```json\n{"a": 1}\n```') == {"a": 1}
    assert first_json("nothing") is None


def test_spec_batches_and_page_check():
    pages = [("P001", "a" * 10), ("P002", "b" * 10), ("P003", "c" * 10)]
    assert [[r for r, _ in b] for b in S.batches(pages, 25)] == [["P001", "P002"], ["P003"]]
    got = S.check([{"page": "P001", "item": "x", "kind": "odd"}, {"page": "P009", "item": "y"}], {"P001"})
    assert got == [{"page": "P001", "item": "x", "kind": "work"}]


def test_evaluate_is_arithmetic_only():
    assert H.evaluate("2*(12149+9850)/1000") == 43.998
    assert H.evaluate("__import__('os')") is None and H.evaluate("1/0") is None


def test_house_check_computes_and_finds_ungrounded_and_bad_refs():
    sheets = {"P1": {"dimensions": [{"id": "d1", "mm": 12149}, {"id": "d2", "mm": 9850}]}}
    house = {"quantities": [
        {"id": "girth", "expr": "2*(12149+9850)/1000", "refs": ["P1:d1", "P1:d2"]},
        {"id": "bad", "expr": "4567*2", "refs": ["P1:d7", "P9:d1"]}],
        "assumptions": []}
    r = H.check(house, sheets)
    assert house["quantities"][0]["value"] == 43.998
    assert "bad:4567" in r["ungrounded"] and "girth:12149" not in " ".join(r["ungrounded"] + r["uncited"])
    assert any("P9" in p for p in r["problems"]) and any("no dimension d7" in p for p in r["problems"])


def test_draft_quantity_from_house_ids():
    vals = {"a": 10.0, "b": 2.5}
    assert D.compute("q:a + q:b*2", vals) == 15.0
    assert D.compute("q:a + q:zz", vals) is None and D.compute(None, vals) is None and D.compute(4, vals) == 4.0


def test_merge_joins_parts_and_renames_clashing_ids():
    h = H.merge({"env": {"storeys": [{"id": "GF"}], "quantities": [{"id": "area"}]},
                 "int": {"storeys": [{"id": "GF"}], "quantities": [{"id": "area"}, {"id": "skirting"}]}})
    assert [s["id"] for s in h["storeys"]] == ["GF"]
    assert [q["id"] for q in h["quantities"]] == ["area", "int_area", "skirting"]


def test_judged_quantities_compare_same_pairs_only():
    from evals.judged_qty import compare
    firm = [{"ref": "R1", "quantity": 100.0, "unit": "m2"}, {"ref": "R2", "quantity": 10.0, "unit": "nr"},
            {"ref": "R3", "quantity": 5.0, "unit": "m"}]
    ours = [{"ref": "L1", "quantity": 108.0, "unit": "m2"}, {"ref": "L2", "quantity": 10.0, "unit": "m"}]
    v = {"R1": {"kind": "same", "ours": "L1"}, "R2": {"kind": "same", "ours": "L2"}, "R3": {"kind": "within"}}
    r = compare(firm, ours, v)
    assert r == {"same": 2, "comparable": 1, "within_5": 0, "within_10": 1, "within_25": 1}


def test_spec_items_can_ground_a_quantity():
    sheets = {"P1": {"dimensions": [{"id": "d1", "mm": 30000}]}}
    house = {"quantities": [{"id": "trench", "expr": "30000/1000*0.7*1.5", "refs": ["P1:d1", "S004"]},
                            {"id": "deep", "expr": "30000/1000*1500/1000", "refs": ["P1:d1", "S004"]}]}
    r = H.check(house, sheets, {"S004": {"id": "S004", "spec": "trench fill 1500 deep"}})
    assert r["ungrounded"] == [] and r["problems"] == []


def test_symbol_totals_are_the_room_sums():
    from extract.symbols import sums
    assert sums({"rooms": [{"counts": {"socket": 2, "light": 3}}, {"counts": {"socket": 4}}]}) == {"socket": 6, "light": 3}


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_build_sends_sheets_specs_and_symbols_and_keeps_parts(tmp_path):
    import json
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "symbols").mkdir()
    (out / "transcripts" / "P1.md").write_text("---\n---\n```json\n" + json.dumps(
        {"dimensions": [{"id": "d1", "mm": 5000}]}) + "\n```\n", encoding="utf-8")
    (out / "specs.json").write_text(json.dumps({"items": [{"id": "S001", "item": "trench", "spec": "1500 deep"}]}))
    (out / "symbols" / "P1.json").write_text(json.dumps({"totals": {"downlight": 12}}))
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"quantities": [{"id": f"q{len(seen)}", "expr": "5000/1000*1500/1000",
                                           "refs": ["P1:d1", "S001"]}]}), 0.1, 1.0
    h = H.build(out, call, jobs=1)
    assert len(seen) == 3 and all("SPECS:" in p and "SHEET P1:" in p and "SYM-P1" in p for p in seen)
    assert h["_meta"]["ungrounded"] == [] and (out / "house.parts.json").exists()
    assert {q["value"] for q in h["quantities"]} == {7.5} and h["_meta"]["trimmed"] and not h["_meta"]["split"]
    seen.clear()
    H.build(out, call, jobs=1, split=True)
    assert len(seen) == 4 and all("SPECS:" in p and "SHEET P1:" in p for p in seen)   # no scrapbook: every sheet
    assert sum("SYM-P1" in p for p in seen) == 1                                    # split: symbols to services only


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_scaled_room_sizes_reach_the_house_and_ground_a_quantity(tmp_path):
    import json
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "roomsizes").mkdir()
    (out / "transcripts" / "P1.md").write_text("---\n---\n```json\n{}\n```\n", encoding="utf-8")
    (out / "roomsizes" / "P1.json").write_text(json.dumps({"rooms": [
        {"id": "RS-P1-R01", "name": "BEDROOM 2", "status": "used", "area_m2": 112.25, "perimeter_m": 43.1},
        {"id": "RS-P1-R02", "name": "KITCHEN", "status": "question", "why": "open-plan name"},
        {"id": "RS-P1-R03", "name": "UTILITY", "status": "presumed", "confidence": "presumed, check",
         "area_m2": 5.0, "perimeter_m": 9.0, "why": "small room"}]}))
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"quantities": [{"id": f"q{len(seen)}", "expr": "112.25", "refs": ["RS-P1"]},
                                          {"id": f"r{len(seen)}", "expr": "112.25", "refs": ["RS-P1-R01"]},
                                          {"id": f"s{len(seen)}", "expr": "43.1 * 2.4", "refs": ["RS-P1-SUM"]}]}), 0.1, 1.0
    h = H.build(out, call, jobs=1)
    assert all("ROOM SIZES" in p and "RS-P1-R01" in p for p in seen)
    assert "presumed, check" in seen[0]
    rs = json.loads(seen[0].split("needs no question):\n")[1].split("\n\n")[0])
    assert rs["RS-P1"]["sum"] == {"id": "RS-P1-SUM", "rooms_sized": 2, "room_labels": 3, "area_m2": 117.25,
                                  "perimeter_m": 52.1, "of_which_presumed_m2": 5.0,
                                  "not_sized": ["KITCHEN"]}                                  # the kitchen: named, no size
    assert [r["id"] for r in rs["RS-P1"]["rooms"]] == ["RS-P1-R01", "RS-P1-R03"]             # used and presumed
    assert rs["RS-P1"]["rooms"][1]["confidence"] == "presumed, check"
    assert h["_meta"]["ungrounded"] == [] and h["_meta"]["problems"] == []                  # RS-P1, -R01, -SUM ground


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_sound_outlines_reach_the_house_and_a_doubtful_one_does_not(tmp_path):
    import json
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "footprints").mkdir()
    (out / "transcripts" / "P1.md").write_text("---\n---\n```json\n{}\n```\n", encoding="utf-8")
    (out / "footprints" / "P1.json").write_text(json.dumps({"sheet": "P1", "title": "GF", "area_m2": 287.0,
                                                            "girth_m": 84.66, "note": "outer face, gross"}))
    (out / "footprints" / "P2.json").write_text(json.dumps({"sheet": "P2", "title": "FF", "area_m2": 432.0,
                                                            "girth_m": 125.2, "question": "P2: jagged shape"}))
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"quantities": [{"id": f"q{len(seen)}", "expr": "287.0 - 84.66 * 0.35",
                                           "refs": ["OL-P1"]}]}), 0.1, 1.0
    h = H.build(out, call, jobs=1)
    assert all("OUTLINES" in p and "OL-P1" in p and "OL-P2" not in p for p in seen)   # a jagged outline is a question
    assert h["_meta"]["ungrounded"] == [] and h["_meta"]["problems"] == []


def test_trim_drops_only_what_the_house_does_not_use():
    fs = {"P1": {"dimensions": [{"id": "d1", "text": "24,610", "mm": 24610, "label": None, "tile": "r0c1"},
                                {"id": "d2", "text": "3.5m", "mm": 3500, "view": "v1"}],
                 "tables": [{"id": "s1", "title": "Revision table", "rows": [["A"]]},
                            {"id": "s2", "title": "Door schedule", "rows": [["D1"]], "tiles": ["r0c0"]}],
                 "notes": ["All blockwork 7N", "Garage door infilled"],
                 "specs": [{"id": "p1", "element": "block", "text": "7N block", "view": "v2"}]},
          "P2": {"notes": ["All blockwork 7N"], "specs": [{"id": "p4", "element": "block", "text": "7N block", "view": "v9"}],
                 "tags": []}}
    t = H.trim(fs)
    assert t["P1"]["dimensions"] == [{"id": "d1", "mm": 24610}, {"id": "d2", "text": "3.5m", "mm": 3500, "view": "v1"}]
    assert [x["id"] for x in t["P1"]["tables"]] == ["s2"] and "tiles" not in t["P1"]["tables"][0]
    assert t["P2"] == {"notes_same_as": ["P1"], "specs_same_as": ["P1"]}
    assert fs["P1"]["dimensions"][0]["tile"] == "r0c1"                                # the input is not changed


def test_draft_gaps_and_review_add_only_missing_lines(tmp_path):
    import json
    from extract import draft
    h = {"quantities": [{"id": "a", "what": "wall", "unit": "m2", "value": 10.0},
                        {"id": "b", "what": "bath", "unit": "nr", "value": 1.0}], "elements": []}
    (tmp_path / "house.json").write_text(json.dumps(h))
    (tmp_path / "specs.json").write_text(json.dumps({"items": [
        {"id": "S001", "item": "wall", "kind": "work"}, {"id": "S002", "item": "skip", "kind": "work"},
        {"id": "S003", "item": "by them", "kind": "by_others"}]}))
    d = {"lines": [{"description": "wall", "qty": "q:a", "refs": ["S001"], "quantity": 10.0}]}
    g = draft.gaps(d, h, json.loads((tmp_path / "specs.json").read_text())["items"])
    assert [q["id"] for q in g["quantities"]] == ["b"] and [s["id"] for s in g["specs"]] == ["S002"]
    seen = {}

    def call(prompt):
        seen["p"] = prompt
        return json.dumps({"lines": [{"description": "bath", "unit": "nr", "qty": "q:b * 2"}]}), 0.5, 1
    r = draft.review(tmp_path, d, call)
    assert "UNUSED QUANTITIES" in seen["p"] and r["review_added"] == 1
    assert [ln["quantity"] for ln in r["lines"]] == [10.0, 2.0] and r["lines"][1]["review"] is True


def test_latest_revision_only():
    from extract.house import latest, rev_key
    assert rev_key("D") > rev_key("C") > rev_key("3") > rev_key(None) and rev_key("AA") > rev_key("Z")
    assert rev_key("P2") > rev_key("P1") and rev_key("Rev B") == rev_key("B")
    fs = {"P1": {"drawing_number": "18 SRD 09", "revision": "A"}, "P2": {"drawing_number": "18 SRD 09", "revision": "A"},
          "P6": {"drawing_number": "18  srd 09", "revision": "D"}, "P7": {"drawing_number": None},
          "P8": {"drawing_number": "SP1", "revision": "F"}, "P9": {"drawing_number": "SP1", "revision": "A"}}
    kept, dropped = latest(fs)
    assert sorted(kept) == ["P6", "P7", "P8"] and dropped == {"P1": "P6", "P2": "P6", "P9": "P8"}


def test_route_page_choices_are_rules():
    from extract import route
    e = [{"ref": "P1", "drawing": True, "takeoff": "yes", "title": "Ground floor electrical layout"},
         {"ref": "P2", "drawing": True, "takeoff": "maybe", "title": "Sections"},
         {"ref": "P3", "drawing": True, "takeoff": "no", "title": "Lighting chart"},
         {"ref": "P4", "drawing": False, "takeoff": "yes", "title": "Specification"},
         {"ref": "P5", "drawing": True, "takeoff": "yes", "title": "Plan", "shows": "small power and sockets"}]
    assert route.transcribe_refs(e) == ["P1", "P2", "P5"]
    assert route.symbol_refs(e) == ["P1", "P5"]


def test_notes_and_labels_reach_the_house():
    from extract.house import notes_of
    body = ("## Title block\n- Sheet no.: P004\n\n## Notes\n**Ground floor plan:**\n"
            '- "PROPOSED SIDE EXTENSION FOR GARAGE."\n- "GARAGE DOOR TO BE REMOVED AND INFILLED."\n\n'
            "## Dimensions\n- 3500\n\n## Tags and labels\n- GARAGE 32 m2\n\n## Schedules\nnone\n")
    assert notes_of(body) == ['"PROPOSED SIDE EXTENSION FOR GARAGE."', '"GARAGE DOOR TO BE REMOVED AND INFILLED."',
                              "GARAGE 32 m2"]
    assert notes_of("## Dimensions\n- 3500\n") == []


def test_assumed_values_ending_in_zero_are_grounded():
    from extract.house import check
    house = {"quantities": [{"id": "wall", "expr": "8000*2500/1000000", "refs": ["P1:d1", "a2"]},
                            {"id": "door", "expr": "2400*2100/1000000", "refs": ["a9"]}],
             "assumptions": [{"id": "a2", "value": 2500}, {"id": "a9", "value": "2400 x 2100"}]}
    facts = {"P1": {"dimensions": [{"id": "d1", "mm": 8000}]}}
    assert check(house, facts)["ungrounded"] == []
    house["assumptions"] = []
    assert sorted(check(house, facts)["ungrounded"]) == ["door:2100", "door:2400", "wall:2500"]


def test_each_call_gets_only_its_sheets():
    entries = {"A1": {"kind": "plan", "title": "Ground Floor Plan"},
               "S1": {"kind": "plan", "title": "Foundation Layout"},
               "E1": {"kind": "plan", "title": "Ground Floor Lighting Layout"},
               "D1": {"kind": "detail", "title": "External Wall Details 1"},
               "L1": {"kind": "site", "title": "Landscape Plan"},
               "X1": {"kind": "unknown", "title": ""}}
    r = H.routed(list(entries) + ["N1"], entries)                   # N1: no scrapbook entry
    assert r["shell"] == {"A1", "D1", "X1", "N1"}
    assert r["frame"] == {"A1", "S1", "L1", "X1", "N1"}
    assert r["int"] == {"A1", "D1", "X1", "N1"}
    assert r["ext"] == {"A1", "E1", "L1", "X1", "N1"}
    assert H.trade_of({"title": "Steel Frames 2"}) == "structure" and H.trade_of({"title": "M&E Layout"}) == "services"


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_small_rooms_wet_used_rough_odd_presumed_tiny_question():
    """Rules register, step 1: 4-8 m2 wet rooms used (rough), other 4-8 m2 rooms presumed, under 4 m2 a question."""
    from extract import roomsize as R
    s = R.Sheet.__new__(R.Sheet)
    s.vx, s.hy = [], []

    def room(name, side_m):
        s.words = [(name.split()[0], 40, 40, 60, 50, 0, 0)]
        return s.measure([[0, 0], [side_m, 0], [side_m, side_m], [0, side_m]], (0, 0), 100, name)

    assert room("BATHROOM", 2.2)["status"] == "used"
    assert room("BATHROOM", 2.2)["confidence"] == "rough, about 15%"
    assert room("UTILITY", 2.2)["status"] == "presumed"
    assert room("UTILITY", 1.8)["status"] == "question"
    assert room("BEDROOM", 3.0)["status"] == "used" and "confidence" not in room("BEDROOM", 3.0)


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_symbol_step_renders_sharp_tiles_once(tmp_path):
    import json
    import pymupdf
    from extract import symbols as S
    job, out = tmp_path / "job", tmp_path / "out"
    job.mkdir()
    doc = pymupdf.open()
    doc.new_page(width=200, height=100)
    doc.save(str(job / "E.pdf"))
    (out / "pages" / "P1").mkdir(parents=True)
    (out / "pages.json").write_text(json.dumps({"job_dir": str(job), "pages": [{"ref": "P1", "file": "E.pdf", "page": 1}]}))
    f = S.sharp_folder(out, "P1", None)
    assert f.name == f"sym{S.SYMBOL_DPI}" and (f / "overview.png").exists() and list(f.glob("t_r*.png"))
    assert S.sharp_folder(out, "P1", None) == f


def test_every_dictionary_group_has_an_explicit_house_call():
    """Handover 13 Dec: groups 9, 9.x and 13 matched no call and fell to svc by default. Now named; unknown raises."""
    import json
    from extract import house8 as H8
    from extract import keyset as KS
    nodes = KS.dict_nodes(json.loads(KS.DICTIONARY.read_text(encoding="utf-8")))
    for calls in (H8.CALLS, H8.CALLS_V15):
        assert all(H8.call_of(str(n.get("group")), calls) for n in nodes.values())
        assert H8.route_of("9.1", calls) == H8.route_of("13", calls) == "svc"
        with pytest.raises(ValueError, match="matches no house call"):
            H8.route_of("10", calls)
