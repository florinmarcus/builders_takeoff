"""Draft v13 end to end on a made-up job (ADR 0057, dictionary/stages/4-draft.md): a key set and a house v8 output in,
one line per entry at its node's line_at out, with a total row where it splits, item lines for other entries, the
writer's words and joins only, and the draft checks. No model: the writer is a fake."""
import csv
import json

from extract import draft as D
from extract import keyed as KD
from extract import keyset as KS

DIC = {"schema": "dictionary.v2", "groups": [
    {"nrm": "2.5", "name": "external walls", "other": "2.5.other", "elements": [
        {"nrm": "2.5.1", "name": "external walls", "axes": ["code"], "nodes": [
            {"id": "ext_wall.brick", "type": {}, "layer": "whole", "unit": "m2", "faces": "ext_wall",
             "measured_at": "storey", "line_at": "building", "what": "external wall, brick facing"}]}]},
    {"nrm": "3.2", "name": "floor finishes", "other": "3.2.other", "elements": [
        {"nrm": "3.2.1", "name": "finishes to floors", "axes": ["code"], "nodes": [
            {"id": "floor_finish.timber", "type": {}, "layer": "finish", "unit": "m2", "faces": "floor",
             "measured_at": "room", "line_at": "storey", "what": "timber floor finish"},
            {"id": "floor_finish.tile", "type": {}, "layer": "finish", "unit": "m2", "faces": "floor",
             "measured_at": "room", "line_at": "room", "what": "tiled floor finish"}]}]},
    {"nrm": "2.8", "name": "internal doors", "other": "2.8.other", "elements": [
        {"nrm": "2.8.1", "name": "internal doors", "axes": ["location", "fire"], "nodes": [
            {"id": "int_door.room", "type": {}, "layer": "whole", "unit": "nr", "faces": "opening",
             "measured_at": "storey", "line_at": "building", "what": "internal door, room"}]}]},
    {"nrm": "9", "name": "preliminaries", "other": "9.other", "elements": []},
]}


def entry(i, node, unit, storeys, status="confirmed", flags=(), outcome="listed", **kw):
    return {"id": i, "node": node, "type": {"status": status, "codes": ["X1"], "label": "type X1"},
            "buildings": ["B1"], "storeys": storeys, "rooms": [], "outcome": outcome, "flags": list(flags),
            "unit": unit} | kw


KSET = {"schema": "keyset.v2", "job": "F-900", "buildings": [{"id": "B1", "aliases": []}, {"id": "site", "aliases": []}],
        "entries": [entry("e1", "ext_wall.brick", "m2", ["gf", "ff"]),
                    entry("e2", "floor_finish.timber", "m2", ["gf", "ff"]),
                    entry("e3", "floor_finish.tile", "m2", ["gf"]),
                    entry("e4", "int_door.room", "nr", ["gf"], status="to_confirm"),
                    entry("e5", "9.other", "item", ["all"], buildings=["site"]),
                    entry("e6", "2.5.other", "item", ["all"], flags=["provisional"]),
                    entry("e7", "int_door.room", "nr", ["ff"], outcome="question"),
                    entry("e8", "ext_wall.brick", "m2", ["ff"], buildings=["B1"])],
        "questions": [{"id": "q1", "entry": "e4", "kind": "type", "text": "door type not scheduled"},
                      {"id": "q2", "entry": "e7", "kind": "usual", "text": "doors on the first floor?"}]}


def hq(i, e, b, s, r, v, layer="whole", unit="m2"):
    return {"id": i, "entry": e, "building": b, "storey": s, "room": r, "layer": layer, "unit": unit, "value": v,
            "refs": ["P003"], "basis": "scaled from the plan"}


HOUSE = {"schema": "house-results.v1",
         "results": [{"entry": e, "outcome": "measured"} for e in ("e1", "e2", "e3", "e4")]
         + [{"entry": "e8", "outcome": "question", "question": "elevation missing"}],
         "quantities": [hq("e1.q1", "e1", "B1", "gf", None, 50.0), hq("e1.q2", "e1", "B1", "ff", None, 45.5),
                        hq("e2.q1", "e2", "B1", "gf", "G01", 20.0, "finish"),
                        hq("e2.q2", "e2", "B1", "gf", "G02", 10.0, "finish"),
                        hq("e2.q3", "e2", "B1", "ff", "F01", 12.0, "finish"),
                        hq("e3.q1", "e3", "B1", "gf", "G03", 4.0, "finish"),
                        hq("e3.q2", "e3", "B1", "gf", "G04", 3.0, "finish"),
                        hq("e4.q1", "e4", "B1", "gf", None, 6.0, unit="nr")],
         "questions": []}


def nodes():
    return KS.dict_nodes(DIC)


def test_code_lines_split_at_line_at_with_a_total_row_and_item_lines():
    lines, qs = KD.v13_lines(KSET, HOUSE, nodes())
    by = {ln["line_id"]: ln for ln in lines}
    assert by["k:e1/B1/whole"]["quantity"] == 95.5                     # measured per storey, line at building
    assert "t:e1" not in by                                             # one line: no total row
    assert by["k:e2/B1/gf/finish"]["quantity"] == 30.0                  # rooms added to the storey
    assert by["k:e2/B1/ff/finish"]["quantity"] == 12.0
    assert by["t:e2"]["total"] and by["t:e2"]["total_value"] == 42.0   # split: a total row on top
    assert [ln["line_id"] for ln in lines].index("t:e2") < [ln["line_id"] for ln in lines].index("k:e2/B1/gf/finish")
    assert by["k:e3/B1/gf/G03/finish"]["quantity"] == 4.0               # line at room
    assert by["k:e4/B1/whole"]["quantity"] == 6.0 and by["k:e4/B1/whole"]["type_status"] == "to_confirm"
    assert by["k:e5"]["item"] and by["k:e5"]["quantity"] is None and by["k:e6"]["flags"] == ["provisional"]
    assert by["k:e8"]["quantity"] is None and "elevation missing" in by["k:e8"]["basis"]
    assert not any(ln.get("entry") == "e7" for ln in lines)             # a usual question: no line, a question
    assert [q["q"] for q in qs] == ["doors on the first floor?"]
    assert KD.check_v13(lines, KSET, HOUSE, nodes())["ok"]


def fake_writer(prompt):
    words = [{"line_id": "k:e1/B1/whole", "description": "Facing brick external wall, garage and house",
              "refs": ["S001"], "quantity": 999},
             {"line_id": "k:e2/B1/gf/finish", "description": "Engineered oak floor"},
             {"line_id": "k:e6", "description": "making good to the retained wall"}]
    join = [{"line_ids": ["k:e3/B1/gf/G03/finish", "k:e3/B1/gf/G04/finish"], "description": "tiles"},   # one entry
            {"line_ids": ["k:e2/B1/gf/finish", "k:e1/B1/whole"], "description": "bad"}]                   # two elements
    if "CODE LINES" not in prompt:
        return "{}", 0.0, None
    mine = [w for w in words if w["line_id"] in prompt]
    return json.dumps({"words": mine, "join": [j for j in join if j["line_ids"][0] in prompt],
                       "questions": [{"node": "int_door.room", "line_id": None, "q": "ironmongery?"}]}), 0.01, None


def make_job(tmp_path):
    out = tmp_path / "F-900"
    out.mkdir()
    (out / "specs.json").write_text(json.dumps({"items": [{"id": "S001", "section": "F10", "item": "facing brick",
                                                           "kind": "work"}]}), encoding="utf-8")
    (out / "pages.json").write_text(json.dumps({"pages": [{"ref": "P003", "file": "plan.pdf", "page": 1,
                                                          "drawing": True}]}), encoding="utf-8")
    for name, data in (("keyset.json", KSET), ("house.json", HOUSE), ("dictionary.json", DIC)):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    return out


def test_end_to_end_writes_takeoff_with_node_and_key_columns(tmp_path, monkeypatch):
    out = make_job(tmp_path)
    monkeypatch.setattr(D, "claude_call", lambda *a, **k: fake_writer)
    rc = D.main([str(out), "--run", str(tmp_path / "run"), "--job", "F-900", "--prompt", "extract/prompts/draft.v13.md",
                 "--keyset", str(tmp_path / "keyset.json"), "--house", str(tmp_path / "house.json"),
                 "--dictionary", str(tmp_path / "dictionary.json")])
    assert rc == 0
    d = json.loads((out / "draft13" / "draft.json").read_text(encoding="utf-8"))
    kc = d["key_check"]
    assert kc["ok"] and kc["lines_on_node"] == kc["lines"] and kc["keyed"] == kc["with_quantity"]
    assert kc["with_sources"] == kc["with_quantity"]
    assert any("fields ignored" in p for p in d["problems"])                    # the writer's number is not used
    assert sum("join refused" in p for p in d["problems"]) == 2
    rows = list(csv.DictReader(open(tmp_path / "run" / "F-900" / "plain" / "takeoff.csv", encoding="utf-8")))
    assert list(rows[0])[:8] == D.CSV_COLUMNS and list(rows[0])[8:] == D.V13_COLUMNS
    by = {r["line_id"]: r for r in rows}
    assert by["k:e1/B1/whole"]["description"] == "Facing brick external wall, garage and house"
    assert by["k:e1/B1/whole"]["quantity"] == "95.5" and by["k:e1/B1/whole"]["node"] == "ext_wall.brick"
    assert by["k:e2/B1/gf/finish"]["description"] == "Engineered oak floor, GF"
    assert by["k:e2/B1/gf/finish"]["storey"] == "gf" and by["k:e2/B1/gf/finish"]["entry"] == "e2"
    assert by["t:e2"]["quantity"] == "" and by["t:e2"]["description"].startswith("Total: Engineered oak floor: 42")
    assert by["k:e3/B1/gf/G03/finish"]["description"].endswith(", GF (G03)")
    assert "[type to confirm: door type not scheduled]" in by["k:e4/B1/whole"]["description"]
    assert by["k:e6"]["description"].startswith("Provisional sum: Making good") and by["k:e6"]["unit"] == "item"
    assert by["k:e8"]["quantity"] == "1" and by["k:e8"]["unit"] == "item"
    assert by["k:e1/B1/whole"]["measures"] == "h:e1.q1=50; h:e1.q2=45.5"
    qs = json.loads((tmp_path / "run" / "F-900" / "plain" / "questions.json").read_text(encoding="utf-8"))
    assert {q["by"] for q in qs} == {"keyset", "writer"}


def test_join_of_two_entries_is_kept_and_checked_per_part():
    ks = json.loads(json.dumps(KSET))
    ks["entries"].append(entry("e9", "floor_finish.timber", "m2", ["ff"]))
    house = json.loads(json.dumps(HOUSE))
    house["results"].append({"entry": "e9", "outcome": "measured"})
    house["quantities"].append(hq("e9.q1", "e9", "B1", "ff", "F02", 5.0, "finish"))
    lines, _ = KD.v13_lines(ks, house, nodes())
    lines, probs = KD.v13_join(lines, [{"line_ids": ["k:e2/B1/ff/finish", "k:e9/B1/ff/finish"], "description": "oak"}])
    assert not probs
    j = next(ln for ln in lines if ln["line_id"].startswith("j:"))
    assert j["quantity"] == 17.0 and j["entries"] == ["e2", "e9"] and len(j["parts"]) == 2
    assert KD.check_v13(lines, ks, house, nodes())["ok"]


def test_checks_fail_on_a_lost_quantity_a_wrong_sum_a_wrong_level_and_an_item_with_a_quantity():
    lines, _ = KD.v13_lines(KSET, HOUSE, nodes())
    lost = [ln for ln in lines if ln["line_id"] != "k:e3/B1/gf/G04/finish"]
    kc = KD.check_v13(lost, KSET, HOUSE, nodes())
    assert not kc["ok"] and kc["unused"] == ["h:e3.q2"] and kc["query_disagrees"]
    bad = json.loads(json.dumps(lines))
    by = {ln["line_id"]: ln for ln in bad}
    by["k:e1/B1/whole"]["quantity"] = 90.0
    by["k:e2/B1/gf/finish"]["level"] = "room"
    by["k:e5"]["quantity"] = 3.0
    kc = KD.check_v13(bad, KSET, HOUSE, nodes())
    assert kc["sum_wrong"] == ["k:e1/B1/whole", "k:e5"] and kc["wrong_level"] == ["k:e2/B1/gf/finish"]
    assert kc["item_entries_wrong"] == ["e5"]
    off = lines + [dict(lines[0], line_id="x", node="no_such_node", cells={})]
    assert KD.check_v13(off, KSET, HOUSE, nodes())["off_node"] == ["x"]


def test_query_check_allows_the_rounding_of_the_house_total():
    """query rounds its total to 4 places; a sum of unrounded parts must still agree (found on F-008)."""
    house = json.loads(json.dumps(HOUSE))
    for q, v in zip([q for q in house["quantities"] if q["entry"] == "e1"], (2.94805, 2.94805)):
        q["value"] = v
    lines, _ = KD.v13_lines(KSET, house, nodes())
    kc = KD.check_v13(lines, KSET, house, nodes())
    assert kc["query_disagrees"] == [] and kc["ok"]


def assumed_house():
    h = json.loads(json.dumps(HOUSE))
    h["assumptions"] = [{"id": "env_a1", "what": "trench width (m)", "value": 0.6, "why": "no section"}]
    h["frame"] = [{"id": "FR1", "kind": "girth", "expr": "40", "value": 40.0, "refs": ["env_a1"], "basis": "girth"}]
    for q in h["quantities"]:
        if q["id"] == "e1.q2":
            q["refs"] = ["FR1", "P003"]                   # through a frame figure that rests on an assumption
        if q["id"] == "e4.q1":
            q["basis"] = "one per room, typical"           # assumed in its own words
    return h


def test_a_line_on_an_assumption_is_flagged_assumed_with_its_words():
    h = assumed_house()
    lines, _ = KD.v13_lines(KSET, h, nodes())
    KD.v13_words(lines, [])
    by = {ln["line_id"]: ln for ln in lines}
    wall = by["k:e1/B1/whole"]
    assert "assumed" in wall["flags"] and wall["type_status"] == "assumed"
    assert "[assumed: trench width (m) = 0.6]" in wall["description"]
    door = by["k:e4/B1/whole"]
    assert "assumed" in door["flags"] and door["type_status"] == "to_confirm"    # to confirm stays to confirm
    assert "assumed" not in by["k:e2/B1/gf/finish"]["flags"] and by["k:e2/B1/gf/finish"]["type_status"] == "confirmed"
    kc = KD.check_v13(lines, KSET, h, nodes())
    assert kc["ok"] and kc["assumed"] == 2 and kc["assumed_unflagged"] == []


def test_the_check_fails_when_an_assumed_line_lost_its_flag():
    h = assumed_house()
    lines, _ = KD.v13_lines(KSET, h, nodes())
    wall = next(ln for ln in lines if ln["line_id"] == "k:e1/B1/whole")
    wall["flags"], wall["type_status"] = [], "confirmed"
    kc = KD.check_v13(lines, KSET, h, nodes())
    assert kc["assumed_unflagged"] == ["k:e1/B1/whole"] and not kc["ok"]


def lost_house() -> dict:
    """HOUSE with group 2.5 given no answer at all: e1's quantities and e8's question gone."""
    h = json.loads(json.dumps(HOUSE))
    h["quantities"] = [q for q in h["quantities"] if q["entry"] != "e1"]
    h["results"] = [r for r in h["results"] if r["entry"] not in ("e1", "e8")]
    return h


def test_a_group_answered_all_with_questions_is_not_lost_and_is_recorded():
    """Rung 6 (F-007 2.7 and 8.7, F-012 8.2): every entry of a group asked 'not dimensioned'. Questions are answers
    (rule 4): the draft goes on, and key_check names the group in groups_asked for the deep dive."""
    ks = json.loads(json.dumps(KSET))
    ks["entries"] += [entry(f"w{i}", "ext_wall.brick", "m2", ["gf"]) for i in (1, 2)]      # 2.5: e1, e8, w1, w2
    h = json.loads(json.dumps(HOUSE))
    h["quantities"] = [q for q in h["quantities"] if q["entry"] != "e1"]
    h["results"] = [r for r in h["results"] if r["entry"] != "e1"] + [
        {"entry": i, "outcome": "question", "question": "not dimensioned"} for i in ("e1", "w1", "w2")]
    assert KD.groups_missing(ks, h, nodes()) == []
    assert KD.groups_asked(ks, h, nodes()) == [{"group": "2.5", "entries": 4}]
    one_lost = json.loads(json.dumps(h))
    one_lost["results"] = [r for r in one_lost["results"] if r["entry"] != "w2"]           # 3 asked, 1 no answer
    assert KD.groups_missing(ks, one_lost, nodes()) == [] and KD.groups_asked(ks, one_lost, nodes())
    assert KD.groups_missing(ks, lost_house(), nodes()) == [{"group": "2.5", "entries": 4}]
    assert KD.groups_asked(ks, lost_house(), nodes()) == []


def test_a_house_that_lost_a_whole_group_is_refused(tmp_path, monkeypatch):
    ks = json.loads(json.dumps(KSET))
    ks["entries"] += [entry(f"w{i}", "ext_wall.brick", "m2", ["gf"]) for i in (1, 2)]      # 2.5: e1, e8, w1, w2
    h = lost_house()
    assert KD.groups_missing(ks, h, nodes()) == [{"group": "2.5", "entries": 4}]
    assert KD.groups_missing(KSET, h, nodes()) == []        # 2 entries unmeasured: questions, not a lost group
    out = make_job(tmp_path)
    (tmp_path / "keyset.json").write_text(json.dumps(ks), encoding="utf-8")
    (tmp_path / "house.json").write_text(json.dumps(h), encoding="utf-8")
    called = []
    monkeypatch.setattr(D, "claude_call", lambda *a, **k: (lambda prompt: called.append(1) or ("{}", 0.0, None)))
    rc = D.main([str(out), "--run", str(tmp_path / "run"), "--job", "F-900", "--prompt", "extract/prompts/draft.v13.md",
                 "--keyset", str(tmp_path / "keyset.json"), "--house", str(tmp_path / "house.json"),
                 "--dictionary", str(tmp_path / "dictionary.json")])
    assert rc == 3 and not called and not (tmp_path / "run").exists()


def test_a_lost_group_can_be_allowed_by_name_and_is_recorded(tmp_path, monkeypatch):
    ks = json.loads(json.dumps(KSET))
    ks["entries"] += [entry(f"w{i}", "ext_wall.brick", "m2", ["gf"]) for i in (1, 2)]
    h = lost_house()
    out = make_job(tmp_path)
    (tmp_path / "keyset.json").write_text(json.dumps(ks), encoding="utf-8")
    (tmp_path / "house.json").write_text(json.dumps(h), encoding="utf-8")
    monkeypatch.setattr(D, "claude_call", lambda *a, **k: fake_writer)
    rc = D.main([str(out), "--run", str(tmp_path / "run"), "--job", "F-900", "--prompt", "extract/prompts/draft.v13.md",
                 "--keyset", str(tmp_path / "keyset.json"), "--house", str(tmp_path / "house.json"),
                 "--dictionary", str(tmp_path / "dictionary.json"), "--allow-lost", "2.5,3.1"])
    d = json.loads((out / "draft13" / "draft.json").read_text(encoding="utf-8"))
    assert rc == 0 and d["key_check"]["ok"] and d["lost_groups_allowed"] == [{"group": "2.5", "entries": 4}]


def test_an_uncited_inline_assumption_marker_in_a_frame_row_needs_the_flag():
    """Rung 2 deep dive: a frame row wrote '(a1)' in its basis without citing the id; the check read cited ids only."""
    h = json.loads(json.dumps(HOUSE))
    h["assumptions"] = [{"id": "frame_a1", "what": "dormer wall height (m)", "value": 2.0, "why": "not printed"}]
    h["frame"] = [{"id": "FR1", "kind": "face", "expr": "2*1", "value": 2.0, "refs": ["P003"],
                   "basis": "Dormer roof: width x cheek length (a1 / tan 39 deg)."}]
    for q in h["quantities"]:
        if q["id"] == "e1.q1":
            q["refs"] = ["FR1"]                                        # cites the frame row, never the assumption
        if q["id"] == "e2.q3":
            q["basis"] = "room area, height a7 from the section"       # a marker naming no known assumption
    lines, _ = KD.v13_lines(KSET, h, nodes())
    KD.v13_words(lines, [])
    by = {ln["line_id"]: ln for ln in lines}
    wall = by["k:e1/B1/whole"]
    assert "assumed" in wall["flags"] and "dormer wall height (m) = 2.0" in wall["description"]
    assert "assumed" in by["k:e2/B1/ff/finish"]["flags"]
    assert "assumed" not in by["k:e2/B1/gf/finish"]["flags"]
    assert KD.check_v13(lines, KSET, h, nodes())["ok"]
    wall["flags"], wall["type_status"] = [], "confirmed"
    kc = KD.check_v13(lines, KSET, h, nodes())
    assert kc["assumed_unflagged"] == ["k:e1/B1/whole"] and not kc["ok"]


def test_an_also_unit_on_the_entry_is_passed_through_to_every_line_with_a_quantity_only_when_counted():
    ks = json.loads(json.dumps(KSET))
    ks["entries"][0]["also"] = [{"unit": "nr", "as": "also measured as", "source": "same as the entry", "count": 15}]
    ks["entries"][1]["also"] = [{"unit": "m", "as": "also measured as", "source": "same as the entry", "count": None}]
    lines, _ = KD.v13_lines(ks, HOUSE, KS.dict_nodes(DIC))
    e1 = [ln for ln in lines if ln["entry"] == "e1"]
    e2 = [ln for ln in lines if ln["entry"] == "e2"]
    assert e1 and all(ln["also"] == [{"unit": "nr", "as": "also measured as", "source": "same as the entry",
                                      "count": 15, "quantity": 15}] for ln in e1)
    assert e2 and all(ln["also"][0]["quantity"] is None for ln in e2)
    assert not any("also" in ln for ln in lines if ln["entry"] not in ("e1", "e2"))
