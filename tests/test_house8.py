"""Stage 3 house v8 (ADR 0057, 0058): measures only the frozen key set. A made-up two-storey house, made-up
dictionary and key set: no firm's text, no model (a fake call answers)."""
import copy
import json
import re

import pytest

from extract import house8 as H8
from extract import keyset as KS
from extract.measurement import validate_house
from extract.query import query


def _node(i, unit, faces, layer, at, what, **type_):
    return {"id": i, "type": type_, "layer": layer, "unit": unit, "faces": faces, "measured_at": at,
            "line_at": "building", "what": what}


DIC = {"schema": "dictionary.v2",
       "enums": {"storeys": ["gf", "ff", "roof", "all"], "units": ["m2", "nr", "item"],
                 "house_outcomes": ["measured", "question"], "layers": ["whole", "board", "tile", "screed"]},
       "groups": [
           {"nrm": "1.1", "name": "substructure", "other": "1.1.other", "elements": [
               {"nrm": "1.1.3", "name": "lowest floor", "axes": ["material"], "nodes": [
                   _node("low_floor.slab", "m2", "slab", "whole", "storey", "ground bearing slab, area",
                         material="concrete")]}]},
           {"nrm": "2.2", "name": "upper floors", "other": "2.2.other", "elements": [
               {"nrm": "2.2.1", "name": "upper floors", "axes": ["material"], "nodes": [
                   _node("upper_floor.joist", "m2", "floor", "whole", "storey", "timber joisted floor, gross area",
                         material="joist")]}]},
           {"nrm": "2.3", "name": "roof", "other": "2.3.other", "elements": [
               {"nrm": "2.3.2", "name": "roof coverings", "axes": ["material"], "nodes": [
                   _node("roof_cover.tile", "m2", "roof", "whole", "building", "tile covering to pitched roof, area "
                         "on slope", material="tile"),
                   _node("roof_cover.flat", "m2", "roof", "whole", "building", "flat roof membrane, plan area",
                         material="membrane")]}]},
           {"nrm": "2.5", "name": "external walls", "other": "2.5.other", "elements": [
               {"nrm": "2.5.1", "name": "external walls", "axes": ["material"], "nodes": [
                   _node("ext_wall.brick", "m2", "ext_wall", "whole", "storey", "brick facing, wall face area",
                         material="brick"),
                   _node("ext_wall.render", "m2", "ext_wall", "whole", "storey", "render facing, wall face area",
                         material="render")]}]},
           {"nrm": "2.8", "name": "internal doors", "other": "2.8.other", "elements": [
               {"nrm": "2.8.1", "name": "internal doors", "axes": ["location", "fire"], "nodes": [
                   _node("int_door.room_none", "nr", "opening", "whole", "storey", "room door set",
                         location="room", fire="none")]}]},
           {"nrm": "3.1", "name": "wall finishes", "other": "3.1.other", "elements": [
               {"nrm": "3.1.1", "name": "wall finishes", "axes": ["material"], "nodes": [
                   _node("wall_finish.board", "m2", "wall_lining", "board", "room", "board lining to walls, net",
                         material="plasterboard"),
                   _node("wall_finish.tile", "m2", "wall_lining", "tile", "room", "ceramic wall tiling, net",
                         material="ceramic")]}]},
           {"nrm": "3.2", "name": "floor finishes", "other": "3.2.other", "elements": [
               {"nrm": "3.2.1", "name": "floor finishes", "axes": ["material"], "nodes": [
                   _node("floor_finish.screed", "m2", "floor", "screed", "storey", "cement screed to floors",
                         material="screed")]}]},
           {"nrm": "9", "name": "preliminaries", "other": "9.other", "elements": []}]}


def _sheet(out, ref, dims, kind="plan", rooms=None):
    body = ("## Title block\n- Drawing title: **made-up**\n\n## What is drawn where\n- a view\n\n## Notes\nnone\n\n"
            "```json\n" + json.dumps({"kind": kind, "dimensions": [{"id": f"d{i + 1}", "mm": mm}
                                                                    for i, mm in enumerate(dims)],
                                      "rooms": rooms or []}) + "\n```\n")
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    (out / "transcripts" / f"{ref}.md").write_text(f"---\nref: \"{ref}\"\n---\n\n" + body, encoding="utf-8")


def _entry(i, node, group, element, unit, storeys, buildings=("B1",), status="confirmed", count=None):
    return {"id": i, "node": node, "group": group, "element": element,
            "type": {"status": status, "codes": [], "axes": {}, "rung": "plan_label", "page": "P001", "label": "x"},
            "locator": {"page": "P001", "what": "label", "label": "x"}, "buildings": list(buildings),
            "storeys": list(storeys), "rooms": [], "rows": [], "expect_count": count, "outcome": "listed",
            "flags": [], "unit": unit, "reason": None}


def _keyset():
    es = [_entry("e1", "low_floor.slab", "1.1", "1.1.3", "m2", ["gf"]),
          _entry("e2", "upper_floor.joist", "2.2", "2.2.1", "m2", ["ff"]),
          _entry("e3", "floor_finish.screed", "3.2", "3.2.1", "m2", ["gf", "ff"]),
          _entry("e4", "roof_cover.tile", "2.3", "2.3.2", "m2", ["roof"]),
          _entry("e5", "ext_wall.brick", "2.5", "2.5.1", "m2", ["gf", "ff"]),
          _entry("e6", "ext_wall.render", "2.5", "2.5.1", "m2", ["gf", "ff"], status="to_confirm"),
          _entry("e7", "int_door.room_none", "2.8", "2.8.1", "nr", ["gf"], count=2),
          _entry("e8", "wall_finish.board", "3.1", "3.1.1", "m2", ["gf"]),
          _entry("e9", "wall_finish.tile", "3.1", "3.1.1", "m2", ["gf"]),
          _entry("e10", "9.other", "9", None, "item", ["all"], buildings=("site",)),
          dict(_entry("e11", "roof_cover.flat", "2.3", "2.3.2", "m2", ["roof"]), outcome="not_on_job",
               page="P001")]
    return {"schema": "keyset.v2", "job": "F-900", "version": 1,
            "hashes": {"scan": "s", "dictionary": "d", "prompt": "p", "model": "opus", "changelog": None,
                       "output": None},
            "buildings": [{"id": "B1", "aliases": ["House"], "uses": []}, {"id": "site", "aliases": [], "uses": []}],
            "schedules": [], "entries": es,
            "questions": [{"id": "q1", "entry": "e6", "node": "ext_wall.render", "page": "P003", "kind": "type",
                           "text": "render system not named"}]}


FRAME = {"frame": [
    {"id": "FR1", "kind": "outline_gross", "building": "B1", "storey": "gf", "expr": "10000*8000/1000000",
     "refs": ["P001:d1", "P001:d2"], "basis": "overall dimensions"},
    {"id": "FR2", "kind": "outline_inside", "building": "B1", "storey": "gf", "expr": "(10000-600)*(8000-600)/1000000",
     "refs": ["P001:d1", "P001:d2", "P001:d3"], "basis": "less 300 walls"},
    {"id": "FR3", "kind": "girth", "building": "B1", "storey": "gf", "expr": "2*(10000+8000)/1000",
     "refs": ["P001:d1", "P001:d2"], "basis": "outer face"},
    {"id": "FR4", "kind": "height", "building": "B1", "storey": "gf", "expr": "2700/1000", "refs": ["P004:d1"],
     "basis": "section"},
    {"id": "FR5", "kind": "outline_inside", "building": "B1", "storey": "ff", "expr": "(10000-600)*(8000-600)/1000000",
     "refs": ["P002:d1", "P002:d2", "P002:d3"], "basis": "as gf"},
    {"id": "FR6", "kind": "height", "building": "B1", "storey": "ff", "expr": "2700/1000", "refs": ["P004:d1"],
     "basis": "section"},
    {"id": "FR7", "kind": "face", "building": "B1", "storey": "gf", "face": "front", "material": "brick",
     "entry": "e5", "expr": "10000/1000", "refs": ["P003:d1"], "basis": "front elevation"},
    {"id": "FR8", "kind": "face", "building": "B1", "storey": "gf", "face": "rear", "material": "brick",
     "entry": "e5", "expr": "10000/1000", "refs": ["P003:d1"], "basis": "rear elevation"},
    {"id": "FR9", "kind": "face", "building": "B1", "storey": "gf", "face": "left", "material": "render",
     "entry": "e6", "expr": "8000/1000", "refs": ["P003:d2"], "basis": "side elevation"},
    {"id": "FR10", "kind": "face", "building": "B1", "storey": "gf", "face": "right", "material": "render",
     "entry": "e6", "expr": "8000/1000", "refs": ["P003:d2"], "basis": "side elevation"},
    {"id": "FR11", "kind": "roof_part", "building": "B1", "storey": "roof", "roof": "pitched", "pitch_deg": 35,
     "pitch_refs": ["P004:d2"], "expr": "10600*8600/1000000", "refs": ["P001:d4", "P001:d5"], "basis": "roof plan"}],
    "questions": [], "assumptions": []}


def _q(b, s, expr, refs, room=None, layer=None):
    q = {"building": b, "storey": s, "room": room, "expr": expr, "refs": refs, "basis": "made-up"}
    return q | ({"layer": layer} if layer else {})


GOOD = {
    "e1": {"outcome": "measured", "quantities": [_q("B1", "gf", "{FR2}", ["FR2"])]},
    "e2": {"outcome": "measured", "quantities": [_q("B1", "ff", "{FR5} - 2.4*1.1", ["FR5", "P002:d4"])]},
    "e3": {"outcome": "measured", "quantities": [_q("B1", "gf", "{FR2}", ["FR2"]),
                                                 _q("B1", "ff", "4*10", ["P002:room/BED"])]},     # a sum of rooms
    "e4": {"outcome": "measured", "quantities": [_q("B1", "all", "10600*8600/1000000/0.8192", ["FR11", "P001:d4"])]},
    "e5": {"outcome": "measured", "quantities": [_q("B1", "gf", "({FR7}+{FR8})*{FR4} - 2*1.2*1.2", ["P005:d1"])]},
    "e6": {"outcome": "measured", "quantities": [_q("B1", "gf", "({FR9}+{FR10})*{FR4}", ["P003:d2"])]},
    "e7": {"outcome": "measured", "quantities": [_q("B1", "gf", "3", ["P001:tag/D01"])]},     # schedule says 2
    "e8": {"outcome": "measured", "quantities": [_q("B1", "gf", "20", ["P001:room/BATH"], room="gf.bath",
                                                    layer="board")]},
    "e9": {"outcome": "measured", "quantities": [_q("B1", "gf", "25", ["P001:room/BATH"], room="gf.bath",
                                                    layer="tile")]},
}


@pytest.fixture
def job(tmp_path):
    out = tmp_path / "job"
    _sheet(out, "P001", [10000, 8000, 300, 10600, 8600])
    _sheet(out, "P002", [10000, 8000, 300, 2400])
    _sheet(out, "P003", [10000, 8000], kind="elevation")
    _sheet(out, "P004", [2700, 35], kind="section")
    _sheet(out, "P005", [1200], kind="schedule")
    folder = out / "keyset" / "keyset.v1-dictionary.v2"
    ks = _keyset()
    KS.freeze(folder, ks, [])
    (folder / "rows.json").write_text(json.dumps({"rows": [{"id": "sch1.r1", "tag": "D01", "storey": "gf",
                                                            "count": 2}]}), encoding="utf-8")
    return out, folder / "keyset.json"


V14 = H8.PROMPT.with_name("house.v14.md")    # these tests pin the one-call frame (v14); the split is tested apart


def fake(answers=None, frame=None, calls=None):
    answers = answers if answers is not None else GOOD

    def call(prompt):
        if calls is not None:
            calls.append(prompt)
        if "THIS CALL: the frame" in prompt or "THIS CALL: one part of the frame" in prompt:
            return json.dumps(frame or FRAME), 0.0, 0.0
        ents = json.loads(re.search(r"ENTRIES \(measure every one\):\n(.*)\n", prompt).group(1))
        res = [{"entry": v["entry"]} | answers.get(v["entry"], {"outcome": "question", "question": "none"})
               for v in ents]
        return json.dumps({"results": res, "tags": [{"tag": "D09", "storey": "gf", "count": 1,
                                                     "refs": ["P001:tag/D09"]}],
                           "changelog": [{"page": "P001", "what": "a made-up thing", "node": "4.1.other"}]}), 0.0, 0.0
    return call


def test_house_measures_every_listed_entry_and_nothing_else(job):
    out, ksp = job
    calls = []
    h = H8.build(out, ksp, DIC, fake(calls=calls), prompt=V14)
    assert h["_meta"]["problems"] == []
    got = {r["entry"]: r["outcome"] for r in h["results"]}
    assert set(got) == {f"e{i}" for i in range(1, 10)}            # not e10 (other), not e11 (not_on_job)
    assert got["e6"] == "measured"                                # to_confirm is measured (N1)
    assert {q["entry"] for q in h["quantities"]} <= set(got)
    assert all(q["refs"] and q["basis"] for q in h["quantities"])
    assert len(calls) == 3 and "THIS CALL: the frame" in calls[0]      # frame, envelope, interiors (no services)
    assert all("e10" not in c.split("ENTRIES (measure every one):")[-1].split("SCHEDULE TAGS")[0] for c in calls[1:])


def test_frame_figures_are_computed_and_substituted(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    fr = {f["id"]: f for f in h["frame"]}
    assert fr["FR2"]["value"] == pytest.approx(69.56)
    assert fr["FR11"]["slope"] == pytest.approx(91.16 / 0.819152, rel=1e-4)
    q = next(q for q in h["quantities"] if q["entry"] == "e5")
    assert q["value"] == pytest.approx(20 * 2.7 - 2.88) and "FR7" in q["refs"] and "{" not in q["expr"]


def test_code_questions_count_whole_plan_board_under_tiles(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    code = {(q["entry"], q["kind"]) for q in h["questions"] if q.get("by") == "code"}
    assert ("e7", "count") in code                         # 3 counted, schedule 2: a question, not a fail
    assert ("e3", "whole_plan") in code                    # ff screed 40 m2 against 69.56 inside the walls
    assert ("e1", "whole_plan") not in code and ("e2", "whole_plan") not in code
    assert (None, "board_under_tiles") in code             # board 20 under tiles 25
    assert ("e4", "roof") not in code                      # slope 111.3 against the pitched part
    assert not any(k == "facing" for _, k in code)


def test_facings_and_faces_against_the_girth(job):
    out, ksp = job
    fr = copy.deepcopy(FRAME)
    fr["frame"] = [f for f in fr["frame"] if f["id"] != "FR10"]     # one face missing: 28 m against 36 m
    ans = copy.deepcopy(GOOD)
    ans["e5"]["quantities"][0]["expr"] = "({FR7}+{FR8})*{FR4}*1.5"   # above the gross of its faces
    ans["e6"]["quantities"][0]["expr"] = "{FR9}*{FR4}"               # no FR10 to cite (ADR 0064: a dangling ref raises)
    h = H8.build(out, ksp, DIC, fake(answers=ans, frame=fr), prompt=V14)
    code = [(q["entry"], q["kind"]) for q in h["questions"] if q.get("by") == "code"]
    assert (None, "frame") in code and ("e5", "facing") in code


def test_roof_by_type_flags_plan_area_given_for_a_slope(job):
    out, ksp = job
    ans = copy.deepcopy(GOOD)
    ans["e4"]["quantities"][0]["expr"] = "10600*8600/1000000*0.8"     # less than the plan: not on the slope
    h = H8.build(out, ksp, DIC, fake(answers=ans), prompt=V14)
    assert ("e4", "roof") in {(q["entry"], q["kind"]) for q in h["questions"] if q.get("by") == "code"}


def test_validate_house_fails_off_list_levels_sources_and_missing(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    nodes = KS.dict_nodes(DIC)
    bad = copy.deepcopy(h)
    bad["results"] = [r for r in bad["results"] if r["entry"] != "e2"]
    bad["quantities"] = [q for q in bad["quantities"] if q["entry"] != "e2"]
    bad["results"].append({"entry": "e10", "outcome": "measured"})             # an other entry
    room = next(q for q in bad["quantities"] if q["entry"] == "e8")
    room["room"] = None                                                         # a storey total on a room entry
    slab = next(q for q in bad["quantities"] if q["entry"] == "e1")
    slab["refs"] = []                                                           # no sources
    bad["tags"].append({"tag": "D10", "storey": "gf"})                         # no count, no question
    bad["changelog"].append({"stage": "house", "page": "P001"})                 # no what, no node
    p = " | ".join(validate_house(ks, bad, nodes, DIC["enums"]))
    for want in ("e2: listed entry with no result", "'e10': is not a listed entry", "e8.q1 (e8): a room-level",
                 "e1.q1 (e1): a quantity needs sources", "plan tag 'D10'", "change log row 3: no what, node"):
        assert want in p
    bad = copy.deepcopy(h)
    bad["questions"] = [q for q in bad["questions"] if q.get("kind") != "count"]
    assert any("not the schedule's 2" in x for x in validate_house(ks, bad, nodes, DIC["enums"]))


def test_a_bad_answer_gets_one_retry_with_the_problems(job):
    out, ksp = job
    bad = copy.deepcopy(GOOD)
    bad["e1"]["quantities"][0]["storey"] = "all"                     # wrong level for a storey node
    calls, seen = [], {"n": 0}
    good = fake(calls=calls)

    def call(p):
        if "ENTRIES (measure every one)" in p and '"e1"' in p.split("ENTRIES (measure every one):")[1][:4000] \
                and seen["n"] == 0:
            seen["n"] += 1
            return fake(answers=bad)(p)
        return good(p)
    h = H8.build(out, ksp, DIC, call, prompt=V14)
    assert h["_meta"]["problems"] == []
    assert any("FAILED THESE CODE CHECKS" in c and "storey-level entry" in c for c in calls)


def test_an_entry_left_out_of_an_answer_is_sent_back_in_the_same_task(job):
    """ADR 0064: an entries answer that drops an entry it was given (rung 6 asked) is wrong; the task names the
    entry, the model answers again, and the house has every entry."""
    out, ksp = job
    calls, real = [], fake()

    def call(prompt):
        calls.append(prompt)
        text, c, s = real(prompt)
        if "ENTRIES (measure every one)" in prompt and "FAILED THESE CODE CHECKS" not in prompt and '"e8"' in prompt:
            ans = json.loads(text)
            ans["results"] = [r for r in ans["results"] if r["entry"] != "e8"]       # e8 left out the first time
            return json.dumps(ans), c, s
        return text, c, s
    h = H8.build(out, ksp, DIC, call, prompt=V14)
    assert any("FAILED THESE CODE CHECKS" in c and "e8: listed entry with no result" in c for c in calls)
    assert "e8" in {r["entry"] for r in h["results"]} and h["_meta"]["problems"] == []


def test_an_answer_still_wrong_after_two_fixes_fails_the_house(job):
    """ADR 0064: no leftover problem goes on quietly; the house stage fails and says which task and why."""
    from extract.tasks import ModelAnswerError
    out, ksp = job
    bad = copy.deepcopy(GOOD)
    bad["e1"]["quantities"][0]["storey"] = "all"                     # wrong level, every time
    calls = []
    with pytest.raises(ModelAnswerError, match="storey-level entry") as e:
        H8.build(out, ksp, DIC, fake(answers=bad, calls=calls), prompt=V14)
    assert "house:" in e.value.task
    assert sum("FAILED THESE CODE CHECKS" in c and "storey-level entry" in c for c in calls) == 2


def test_refuses_an_edited_key_set(job):
    out, ksp = job
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    ks["entries"][0]["storeys"] = ["ff"]
    ksp.write_text(json.dumps(ks), encoding="utf-8")
    with pytest.raises(ValueError, match="not a frozen key set"):
        H8.build(out, ksp, DIC, fake(), prompt=V14)


def test_query_joins_key_set_and_house(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    r = query(ks, h, "floor_finish.screed")
    assert r["result"] == "measured" and r["total"] == pytest.approx(69.56 + 40)
    assert r["by_storey"] == {"B1/gf": pytest.approx(69.56), "B1/ff": 40.0}
    assert any(q.get("kind") == "whole_plan" for q in r["questions"])
    assert query(ks, h, "roof_cover.flat")["outcome"] == "not_on_job"
    assert query(ks, h, "ext_wall.stone")["outcome"] == "not_listed"
    rr = query(ks, h, "wall_finish.board", storey="gf")
    assert rr["by_room"] == {"B1/gf/gf.bath": 20.0}
    lines = [{"id": "L1", "node": "floor_finish.screed", "quantity": 69.56 + 40}, {"id": "L2", "node": "x"}]
    assert query(ks, h, "floor_finish.screed", lines=lines)["agrees"] is True
    assert json.loads(ksp.read_text(encoding="utf-8")) == ks                 # the key set is never written


def test_assumptions_keep_their_refs_when_made_unique_per_call(job):
    out, ksp = job
    ans = copy.deepcopy(GOOD)
    ans["e1"]["quantities"][0] = _q("B1", "gf", "{FR2} - 2.4", ["FR2", "a1"])

    def call(p):
        text, c, s = fake(answers=ans)(p)
        o = json.loads(text)
        if "results" in o:
            o["assumptions"] = [{"id": "a1", "what": "a void", "value": 2.4, "why": "made-up"}]
        return json.dumps(o), c, s
    h = H8.build(out, ksp, DIC, call, prompt=V14)
    assert h["_meta"]["problems"] == []
    q = next(q for q in h["quantities"] if q["entry"] == "e1")
    assert "env_a1" in q["refs"] and any(a["id"] == "env_a1" for a in h["assumptions"])


def test_parts_whole_plan_against_the_outline_cited_and_unread_faces(job):
    out, ksp = job
    fr = copy.deepcopy(FRAME)
    fr["frame"] += [
        {"id": "FR20", "kind": "outline_inside", "building": "B1", "part": "east", "storey": "ff",
         "expr": "4000*7400/1000000", "refs": ["P002:d2"], "basis": "east part"},
        {"id": "FR21", "kind": "face", "building": "B1", "storey": "ff", "face": "rear", "entry": None,
         "expr": "10000/1000", "refs": ["P003:d1"], "basis": "not read"}]
    ans = copy.deepcopy(GOOD)
    ans["e3"]["quantities"][1] = _q("B1", "ff", "{FR20}", ["FR20"])            # screed on one part only
    h = H8.build(out, ksp, DIC, fake(answers=ans, frame=fr), prompt=V14)
    code = [(q["entry"], q["kind"]) for q in h["questions"] if q.get("by") == "code"]
    assert ("e3", "whole_plan") not in code                                    # 29.6 against its part's 29.6
    assert (None, "facing") in code                                            # FR21 has no facing entry


def test_resettle_reruns_code_questions_without_a_model(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    n = sum(q.get("by") == "code" for q in h["questions"])
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    h2 = H8.resettle(copy.deepcopy(h), ks, DIC)
    assert sum(q.get("by") == "code" for q in h2["questions"]) == n and h2["_meta"]["problems"] == []


def _resettle_cli(out, ksp, tmp, house_file):
    dic = tmp / "dictionary.json"
    dic.write_text(json.dumps(DIC), encoding="utf-8")
    return H8.main([str(out), "--keyset", str(ksp), "--dictionary", str(dic), "--resettle", str(house_file)])


def test_resettle_of_a_valid_house_writes_it_back_byte_equal(job, tmp_path):
    out, ksp = job
    folder = tmp_path / "h"
    path = H8.save(folder, H8.build(out, ksp, DIC, fake(), prompt=V14))
    before = path.read_bytes()
    assert _resettle_cli(out, ksp, tmp_path, path) == 0
    assert path.read_bytes() == before and not (folder / "house.failed.json").exists()


def test_resettle_never_promotes_a_house_refused_by_a_sheet_rule(job, tmp_path):
    """W1.36 review: resettle checked no sheet rule, so a house refused for grounding came back as house.json. The
    CLI rechecks with the scan folder; resettle() with no facts keeps the earlier problems (fails closed)."""
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    q = next(q for q in h["quantities"] if q["entry"] == "e1")
    q["refs"] = ["P999:d1"]                                    # a sheet the job does not have: not grounded
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    facts = H8.house_facts(out, ksp, h["frame"])
    h["_meta"]["problems"] = validate_house(ks, h, KS.dict_nodes(DIC), DIC["enums"], facts)
    sheet_probs = [p for p in h["_meta"]["problems"] if "P999" in p]
    assert sheet_probs and not validate_house(ks, h, KS.dict_nodes(DIC), DIC["enums"])   # entry rules alone pass
    folder = tmp_path / "h"
    with pytest.raises(H8.HouseRefused):
        H8.save(folder, h)
    assert _resettle_cli(out, ksp, tmp_path, folder / "house.failed.json") == 2
    assert not (folder / "house.json").exists()
    again = H8.resettle(copy.deepcopy(h), ks, DIC)                     # no facts: the earlier problems stand
    assert all(p in again["_meta"]["problems"] for p in sheet_probs)


def test_every_face_counts_unread_and_kept_faces_asked_storey_facings_checked(job):
    out, ksp = job
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    assert not [q for q in h["questions"] if q.get("by") == "code" and "faces left out" in q["text"]]
    fr = copy.deepcopy(FRAME)
    for f in fr["frame"]:
        if f["id"] == "FR9":
            f["material_read"] = False
        if f["id"] == "FR10":
            f["retained"] = True
    ans = copy.deepcopy(GOOD)
    ans["e6"]["quantities"][0]["expr"] = "1"                      # the render faces dropped: 1 m2
    h = H8.build(out, ksp, DIC, fake(answers=ans, frame=fr), prompt=V14)
    texts = [q["text"] for q in h["questions"] if q.get("by") == "code"]
    assert any("material not read" in t for t in texts) and any("kept wall" in t for t in texts)
    assert any("facings of B1 gf" in t and "faces left out" in t for t in texts)


def test_roof_plan_layers_and_roof_parts_checked_against_it(job, tmp_path):
    from extract import roofplan as RP
    assert RP.roof_layers(["P Roof", "Roof lights", "Walls", "ROOF-COVERING", "roof text"]) == ["P Roof", "ROOF-COVERING"]
    out, ksp = job
    (out / "roofplans").mkdir()
    (out / "roofplans" / "P001.json").write_text(json.dumps({"sheet": "P001", "area_m2": 200.0, "girth_m": 60}))
    assert RP.for_house(out)["RP-P001"]["roof_plan_m2"] == 200.0
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)                            # one roof part of 91.2 m2 against 200
    assert any(q.get("kind") == "roof" and "code roof plan" in q["text"] for q in h["questions"])
    assert h["roof_plans"]["RP-P001"]["roof_plan_m2"] == 200.0


def test_communal_areas_left_out_of_floor_finishes_asked():
    ks = {"entries": [{"id": "f1", "node": "ff.vinyl", "outcome": "listed"}], "buildings": [{"id": "B1"}]}
    nodes = {"ff.vinyl": {"group": "3.2", "element": "3.2.1", "unit": "m2", "layer": "finish", "measured_at": "room"}}
    frame = [{"id": "FR1", "kind": "outline_inside", "building": "B1", "storey": "gf", "value": 100.0}]

    def house(areas):
        return {"frame": frame, "results": [{"entry": "f1", "outcome": "measured"}], "questions": [],
                "quantities": [{"entry": "f1", "building": "B1", "storey": "gf", "room": f"r{i}", "value": a}
                               for i, a in enumerate(areas)]}
    h = house([30, 30])                                            # flats only: 60 of 100
    H8.settle(ks, nodes, h)
    assert any(q["kind"] == "communal" for q in h["questions"])
    h = house([30, 30, 25])                                        # the corridor too
    H8.settle(ks, nodes, h)
    assert not any(q["kind"] == "communal" for q in h["questions"])


def _wallruns(d):
    (d / "wallruns").mkdir(parents=True, exist_ok=True)
    (d / "wallruns.json").write_text(json.dumps({"schema": "wallruns.v1", "sheets": {
        "P001": {"storey": "gf", "internal_wall_m": 40.0, "lining_face_m": 60.0, "room_perimeter_m": 70.0,
                 "wall_runs": [{"side": "internal", "class": "up to 110", "length_m": 30.0},
                               {"side": "external", "class": "over 250", "length_m": 36.0}],
                 "skirting": {"net_m": 64.0}},
        "P002": {"storey": "ff", "question": "no layers"}}}))
    (d / "wallruns" / "P001.json").write_text(json.dumps({"rooms": [
        {"id": "r1", "area_m2": 12.0, "perimeter_m": 14.0, "open_air": False, "words": ["Bed", "D-01"]},
        {"id": "r2", "area_m2": 3.0, "perimeter_m": 7.0, "open_air": True, "words": []}]}))


def test_wall_runs_read_from_out_or_beside_the_key_set(job, tmp_path):
    out, ksp = job
    assert H8.wall_runs(out, ksp) == {}
    _wallruns(ksp.resolve().parents[2])                            # where the key set step ran it
    wr = H8.wall_runs(out, ksp)
    assert list(wr) == ["WR-P001"] and wr["WR-P001"]["internal_runs_m_by_class"] == {"up to 110": 30.0}
    assert [r["id"] for r in wr["WR-P001"]["rooms"]] == ["WR-P001/r1"]     # open air left out
    g = H8.wall_grounds(wr)
    assert "WR-P001/r1" in g and "rooms" not in g["WR-P001"]
    h = H8.build(out, ksp, DIC, fake(), prompt=V14)
    assert h["wall_runs"]["WR-P001"]["skirting_net_m"] == 64.0


def test_partitions_linings_and_skirting_checked_against_wall_runs():
    ks = {"entries": [{"id": "p", "node": "iw.stud", "outcome": "listed"}, {"id": "l", "node": "wf.board", "outcome": "listed"},
                      {"id": "s", "node": "ff.skirt", "outcome": "listed"}], "buildings": [{"id": "B1"}]}
    nodes = {"iw.stud": {"group": "2.7", "unit": "m2", "layer": "whole", "faces": "int_wall"},
             "wf.board": {"group": "3.1", "unit": "m2", "layer": "board", "faces": "wall_lining"},
             "ff.skirt": {"group": "3.2", "unit": "m", "layer": "finish", "faces": "skirting"}}
    frame = [{"id": "FR1", "kind": "height", "building": "B1", "storey": "gf", "value": 2.5}]
    wr = {"WR-P001": {"storey": "gf", "internal_wall_run_m": 40.0, "lining_face_m": 60.0, "skirting_net_m": 64.0}}

    def house(p, l, s):
        return {"frame": frame, "wall_runs": wr, "questions": [],
                "results": [{"entry": i, "outcome": "measured"} for i in "pls"],
                "quantities": [{"entry": "p", "building": "B1", "storey": "gf", "value": p},
                               {"entry": "l", "building": "B1", "storey": "gf", "room": "r1", "value": l},
                               {"entry": "s", "building": "B1", "storey": "gf", "room": "r1", "value": s}]}
    h = house(90, 140, 60)                                          # all in their bands
    H8.settle(ks, nodes, h)
    assert not [q for q in h["questions"] if q["kind"] == "wall_runs"]
    h = house(20, 40, 30)                                           # each well short
    H8.settle(ks, nodes, h)
    assert len([q for q in h["questions"] if q["kind"] == "wall_runs"]) == 2       # linings and skirting
    from extract.measurement.walls import wall_problems                 # W1.93: partitions short are a problem
    assert [p for p in wall_problems(ks, h, nodes) if "internal walls on gf" in p]
    assert not wall_problems(ks, house(90, 140, 60), nodes)


def test_assumptions_named_in_text_are_cited_and_carried_down_from_the_frame():
    ans = {"frame": [{"id": "FR1", "expr": "10*8", "refs": ["P001:d1"], "basis": "plan area, height (a1)"},
                     {"id": "FR2", "expr": "{FR1}-5", "refs": ["P001:d2"], "basis": "roof plan less FR1"}],
           "assumptions": [{"id": "a1", "what": "storey height", "value": 2.5}]}
    fans = H8.prefix_assumptions(ans, "frame")
    assert "frame_a1" in fans["frame"][0]["refs"]                  # named in the basis only: now cited
    house = {"frame": fans["frame"], "assumptions": fans["assumptions"],
             "quantities": [{"entry": "e1", "refs": ["FR2"], "basis": "the flat part"},
                            {"entry": "e2", "refs": ["P003:d1"], "basis": "as FR1 less the stair"}]}
    n = H8.carry_assumptions(house)
    q1, q2 = house["quantities"]
    assert "FR1" in house["frame"][1]["refs"] and "frame_a1" in house["frame"][1]["refs"]
    assert "frame_a1" in q1["refs"] and "FR1" in q2["refs"] and "frame_a1" in q2["refs"] and n >= 3


def test_a_call_naming_its_own_assumptions_env_a4_cites_them_renamed_only():
    ans = {"frame": [{"id": "FR1", "expr": "3.1", "refs": ["P026:d2", "env_a4"], "basis": "wall plate (assumed, env_a4)"}],
           "assumptions": [{"id": "env_a4", "what": "wall plate level", "value": 0.25}]}
    f = H8.prefix_assumptions(ans, "frame")["frame"][0]
    assert f["refs"] == ["P026:d2", "frame_env_a4"]
    q = {"basis": "as the frame (frame_a2) and env_a9 elsewhere", "expr": "1"}
    assert H8.named_ids(q, {"a1": "env_a1"}) == ["frame_a2"]


def test_an_assumption_ref_owned_under_another_id_is_resolved_or_asked_never_a_lost_run():
    house = {"assumptions": [{"id": "frame_env_a4"}, {"id": "env_a1"}],
             "frame": [{"id": "FR1", "refs": ["P026:d2", "env_a4"]}],
             "quantities": [{"id": "e1.q1", "entry": "e1", "refs": ["FR1", "int_a9", "env_a1"]}], "questions": []}
    assert H8.resolve_refs(house) == 2
    assert house["frame"][0]["refs"] == ["P026:d2", "frame_env_a4"]
    assert house["quantities"][0]["refs"] == ["FR1", "env_a1"]
    assert [q["entry"] for q in house["questions"] if q["kind"] == "ref"] == ["e1"]


def test_ground_report_pages_by_title_only():
    assert H8.GROUND_TITLE.search("Ground Investigation Report: Introduction")
    assert H8.GROUND_TITLE.search("Comments on the Ground Conditions in Relation to Foundation Design")
    assert not H8.GROUND_TITLE.search("Q28 Topsoil and soil ameliorants")
    from pathlib import Path
    assert H8.ground_report(Path("no-such-folder")) == {}


# ---------- house v14: check sheets (W1.34) ----------

def test_v14_shows_the_entrys_check_sheets_and_v13_does_not():
    from extract import house8 as H8
    e = {"id": "e1", "node": "n", "page": "P1", "cited": ["P1", "P5", "P7"]}
    assert H8.entry_view(e, {}, checks=True)["checks"] == ["P5", "P7"]
    assert "checks" not in H8.entry_view(e, {})
    assert H8.prompt_version(H8.PROMPT) >= 14
    assert H8.prompt_version(H8.PROMPT.with_name("house.v13.md")) == 13


def test_check_quantities_never_add_to_the_entry_and_a_difference_is_a_question():
    from extract import house8 as H8
    qs = [{"entry": "e1", "building": "B1", "storey": "gf", "value": 40.0},
          {"entry": "e1", "building": "B1", "storey": "gf", "value": 10.0},
          {"entry": "e1", "building": "B1", "storey": "gf", "value": 62.0, "check": True, "refs": ["P5:d2"]},
          {"entry": "e2", "building": "B1", "storey": "gf", "value": 20.0},
          {"entry": "e2", "building": "B1", "storey": "gf", "value": 21.0, "check": True, "refs": ["P6:d1"]},
          {"entry": "e3", "building": "B1", "storey": "ff", "value": 5.0, "check": True, "refs": ["P7:d1"]}]
    measured, checks = H8.split_checks(qs)
    assert len(measured) == 3 and len(checks) == 3
    asked = H8.compare_checks(measured, checks)
    assert [q["entry"] for q in asked] == ["e1", "e3"]            # e2 is within 10%
    assert "measured 50.00" in asked[0]["text"] and "62.00" in asked[0]["text"] and asked[0]["by"] == "code"
    assert "nothing measured" in asked[1]["text"]


# ---------- house v14: below-DPC and trench guesses only from printed figures (W1.34) ----------

def _depth_house():
    return {"assumptions": [{"id": "e_a1", "what": "foundation depth", "value": 1.0, "guess": True, "why": "usual"},
                            {"id": "e_a2", "what": "GL to DPC plus trench-fill top", "value": 0.45, "guess": True,
                             "why": "printed", "refs": ["P004:d12", "P005:d3"]}],
            "quantities": [
                {"id": "e4.q1", "entry": "e4", "node": "fnd_wall.block_m2", "unit": "m2", "value": 47.0,
                 "refs": ["FR3", "e_a1"]},
                {"id": "e5.q1", "entry": "e5", "node": "fnd_wall.brick_m2", "unit": "m2", "value": 21.6,
                 "refs": ["FR3", "e_a2"]},
                {"id": "e1.q1", "entry": "e1", "node": "fnd.excavate_trench_m3", "unit": "m3", "value": 28.2,
                 "refs": ["FR3", "e_a1"]},
                {"id": "e3.q1", "entry": "e3", "node": "fnd.concrete_m", "unit": "m", "value": 46.9,
                 "refs": ["FR3", "e_a1"]}],
            "results": [{"entry": e, "outcome": "measured"} for e in ("e1", "e3", "e4", "e5")]}


def test_v14_withdraws_below_dpc_and_trench_volume_on_a_default_depth():
    h = _depth_house()
    qs = H8.unprinted_depth_guesses(h)
    assert {q["id"] for q in h["quantities"]} == {"e5.q1", "e3.q1"}   # printed-figure guess and the run (m) stay
    assert {q["id"] for q in h["withdrawn"]} == {"e4.q1", "e1.q1"}
    assert {q["entry"] for q in qs} == {"e1", "e4"} and all(q["by"] == "code" for q in qs)
    out = {r["entry"]: r["outcome"] for r in h["results"]}
    assert out == {"e1": "question", "e3": "measured", "e4": "question", "e5": "measured"}


def test_w1109_an_entry_whose_every_quantity_is_withdrawn_is_a_question_with_text():
    """Golden bug W1.109 (F-012 house r2, 15 Dec): the dig disposal's one quantity rested on a bare guess; it was
    withdrawn and the result set to question with no text, so validate_house refused the whole house. Fails on
    main 9bf5956."""
    from extract.measurement import validate as MV
    h = _depth_house()
    H8.unprinted_depth_guesses(h)
    for r in h["results"]:
        assert MV.question_has_text(r) is None, r
    e1 = next(r for r in h["results"] if r["entry"] == "e1")
    assert "foundation depth" in e1["question"] and "e_a1" in e1["question"]


def test_v14_keeps_a_trench_volume_built_from_printed_width_and_depth():
    h = _depth_house()
    h["quantities"] = [dict(q, refs=["FR3", "e_a2"]) for q in h["quantities"]]
    assert H8.unprinted_depth_guesses(h) == [] and len(h["quantities"]) == 4 and "withdrawn" not in h


def test_v14_prompt_asks_rather_than_default_depth():
    text = (H8.PROMPT.parent / "house.v14.md").read_text(encoding="utf-8")
    assert "1.0 m below ground" not in text and "600 mm as a guess" not in text
    assert "never a default" in text and "trench width and depth are printed" in text


# W1.44, key set before house (method point 3): test 1 runs before any model call; a miss refuses the key set (exit 4)
# unless an accept file names it. `FC.run_test1` is stubbed: the made-up job has no pages.json (a real test 1 on it
# cannot run, and that refuses too).
MISSES = ["storey gf: no floor finish", "floor plan present: no listed entry in group 2.7"]


def _house_cli(out, ksp, tmp, folder, *more):
    dic = tmp / "dictionary.json"
    dic.write_text(json.dumps(DIC), encoding="utf-8")
    return H8.main([str(out), "--keyset", str(ksp), "--dictionary", str(dic), "--prompt", str(V14), "--to",
                    str(folder), *more])


@pytest.fixture
def test1(monkeypatch):
    """Stub test 1 with the given misses; the model call factory answers with `fake()` and counts its uses."""
    from extract import fillcheck as FC
    from extract import llm
    state = {"misses": [], "models": 0}
    monkeypatch.setattr(FC, "run_test1", lambda out, ks, dic: {"misses": list(state["misses"]),
                                                               "passes": not state["misses"]})

    def model(*a, **k):
        state["models"] += 1
        return fake()
    monkeypatch.setattr(llm, "claude_model", model)
    return state


def _accept(tmp, misses, reason="research run: the misses are the rung's subject"):
    f = tmp / "accept.json"
    f.write_text(json.dumps({"reason": reason, "misses": misses}), encoding="utf-8")
    return f


def test_a_key_set_with_a_test1_miss_is_refused_before_the_house(job, tmp_path, test1):
    out, ksp = job
    folder = tmp_path / "h"
    folder.mkdir()
    (folder / "house.json").write_text("{}", encoding="utf-8")          # a stale house from an older run
    test1["misses"] = MISSES
    assert _house_cli(out, ksp, tmp_path, folder) == 4
    rep = json.loads((folder / "test1.refused.json").read_text(encoding="utf-8"))
    assert rep["unaccepted"] == MISSES and rep["error"] is None
    assert not (folder / "house.json").exists() and test1["models"] == 0


def test_an_accept_file_naming_every_miss_lets_the_house_run_and_is_recorded(job, tmp_path, test1):
    out, ksp = job
    folder = tmp_path / "h"
    test1["misses"] = MISSES
    f = _accept(tmp_path, MISSES)
    assert _house_cli(out, ksp, tmp_path, folder, "--accept-test1", str(f)) == 0
    t1 = json.loads((folder / "house.json").read_text(encoding="utf-8"))["_meta"]["test1"]
    assert t1["accepted"] == MISSES and t1["reason"].startswith("research run") and t1["file"] == str(f)
    assert t1["by_check"] == {"storey finish": 1, "group missing": 1} and len(t1["sha256"]) == 64
    assert not (folder / "test1.refused.json").exists()


def test_a_miss_the_accept_file_does_not_name_still_refuses(job, tmp_path, test1):
    out, ksp = job
    folder = tmp_path / "h"
    test1["misses"] = MISSES
    assert _house_cli(out, ksp, tmp_path, folder, "--accept-test1", str(_accept(tmp_path, MISSES[:1]))) == 4
    assert json.loads((folder / "test1.refused.json").read_text(encoding="utf-8"))["unaccepted"] == MISSES[1:]
    assert test1["models"] == 0


def test_an_accept_file_with_no_reason_refuses(job, tmp_path, test1):
    out, ksp = job
    folder = tmp_path / "h"
    test1["misses"] = MISSES
    assert _house_cli(out, ksp, tmp_path, folder, "--accept-test1", str(_accept(tmp_path, MISSES, " "))) == 4
    assert "needs a 'reason'" in json.loads((folder / "test1.refused.json").read_text(encoding="utf-8"))["error"]


def test_no_test1_result_refuses(job, tmp_path, monkeypatch):
    """The real test 1 on a folder with no pages.json cannot run: no result, no house."""
    from extract import llm
    monkeypatch.setattr(llm, "claude_model", lambda *a, **k: pytest.fail("no model call before test 1"))
    out, ksp = job
    folder = tmp_path / "h"
    assert _house_cli(out, ksp, tmp_path, folder) == 4
    assert "test 1 could not run" in json.loads((folder / "test1.refused.json").read_text(encoding="utf-8"))["error"]


def test_a_clean_key_set_builds_the_same_house_byte_for_byte(job, tmp_path, test1):
    out, ksp = job
    folder = tmp_path / "h"
    folder.mkdir()
    (folder / "test1.refused.json").write_text("{}", encoding="utf-8")   # an older refusal, no longer true
    assert _house_cli(out, ksp, tmp_path, folder) == 0
    before = H8.save(tmp_path / "lib", H8.build(out, ksp, DIC, fake(), prompt=V14)).read_bytes()
    assert (folder / "house.json").read_bytes() == before
    assert "test1" not in json.loads(before)["_meta"] and not (folder / "test1.refused.json").exists()
