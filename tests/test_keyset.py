"""Stage 2 job key set: inputs, code checks, freeze (ADR 0057). A made-up job and dictionary: no firm's text."""
import copy
import json
import pathlib

import pytest

from extract import keyset as K

HEAD = "## Title block\n- Drawing title: **Door schedule**\n\n"


def _page(out, ref, file, page, what="- a plan", tags="- none", notes="none", tables=None, kind="plan"):
    body = (HEAD + f"## What is drawn where\n{what}\n\n## Notes\n{notes}\n\n## Dimensions\nnone\n\n"
            f"## Tags and labels\n{tags}\n\n## Schedules\nnone\n\n## Unreadable\nnone\n\n```json\n"
            + json.dumps({"kind": kind, "tables": tables or [], "tags": [], "rooms": []}) + "\n```\n")
    meta = {"ref": ref, "file": file, "page": page}
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    (out / "transcripts" / f"{ref}.md").write_text(
        "---\n" + "".join(f"{k}: {json.dumps(v)}\n" for k, v in meta.items()) + "---\n\n" + body, encoding="utf-8")


DIC = {"schema": "dictionary.v2",
       "enums": {"storeys": ["gf", "ff", "all"], "units": ["m2", "nr", "item", "week"],
                 "keyset_outcomes": ["listed", "question", "not_on_job"], "type_status": ["confirmed", "to_confirm"],
                 "schedule_kinds": ["door", "window", "not_takeoff"],
                 "type_sources": ["code", "schedule_column", "spec_item", "plan_label", "usual"],
                 "entry_flags": ["option", "provisional"], "question_kinds": ["type", "locator", "usual", "other"],
                 "door_locations": ["flat_entrance", "room"], "fire_ratings": ["none", "fd30"]},
       "groups": [
           {"nrm": "2.8", "name": "internal doors", "other": "2.8.other", "elements": [
               {"nrm": "2.8.1", "name": "doors", "axes": ["location", "fire"],
                "types": [{"location": "flat_entrance", "fire": "fd30"}, {"location": "room", "fire": "none"}],
                "nodes": [{"id": "door.entrance_fd30", "type": {"location": "flat_entrance", "fire": "fd30"},
                           "unit": "nr", "what": "entrance door"},
                          {"id": "door.room", "type": {"location": "room", "fire": "none"}, "unit": "nr",
                           "what": "room door"}]}]},
           {"nrm": "3.2", "name": "floor finishes", "other": "3.2.other", "elements": [
               {"nrm": "3.2.1", "name": "floor finishes", "axes": ["code"], "types": [{"code": "any"}],
                "nodes": [{"id": "floor.finish", "type": {"code": "any"}, "unit": "m2", "what": "floor finish"}]}]},
           {"nrm": "9", "name": "preliminaries", "other": "9.other", "elements": []}]}


def _scan(tmp_path):
    out = tmp_path / "scan"
    _page(out, "P001", "doors.pdf", 1, what="- door schedule", kind="schedule",
          tables=[{"title": "Door schedule", "columns": ["Ref", "Location", "Fire Rating"], "rows": [
              ["D01", "Flat 1 entrance", "FD30S"], ["D02", "Flat 1 bedroom", "-"], ["D03", "Flat 2 bedroom", "-"]]}])
    _page(out, "P002", "plan.pdf", 1, what="- ground floor plan of the flats", tags="- D01, D02, D03\n- FL-01 oak",
          notes="- FL-02 tiles in bathrooms")
    (out / "specs.json").write_text(json.dumps({"items": [
        {"id": "S001", "page": "P003", "section": "A", "item": "Site set-up for 12 weeks", "spec": "", "kind": "prelims"}]}),
        encoding="utf-8")
    return out


def _good():
    t = {"status": "confirmed", "rung": "schedule_column", "page": "P001"}
    return {"schema": "keyset.v2", "job": "F-900", "version": 1,
            "hashes": {"scan": "s", "dictionary": "d", "prompt": "p", "model": "opus", "changelog": None, "output": None},
            "buildings": [{"id": "B1", "aliases": [], "uses": [{"use": "flats", "page": "P002", "label": "flats"}]},
                          {"id": "site", "aliases": [], "uses": []}],
            "schedules": [{"id": "sch1", "kind": "door", "reason": None}],
            "entries": [
                {"id": "e1", "node": "door.entrance_fd30", "group": "2.8", "element": "2.8.1",
                 "type": t | {"codes": ["D01"], "axes": {"location": "flat_entrance", "fire": "fd30"},
                              "label": "Flat 1 entrance"},
                 "locator": {"page": "P002", "what": "tag", "label": "D01"}, "buildings": ["B1"], "storeys": ["gf"],
                 "rows": ["sch1.r1"], "outcome": "listed", "flags": [], "unit": "nr", "expect_count": 1},
                {"id": "e2", "node": "door.room", "group": "2.8", "element": "2.8.1",
                 "type": t | {"codes": ["D02", "D03"], "axes": {"location": "room", "fire": "none"},
                              "label": "Flat 1 bedroom"},
                 "locator": {"page": "P002", "what": "tag", "label": "D02"}, "buildings": ["B1"], "storeys": ["gf"],
                 "rows": ["sch1.r2", "sch1.r3"], "outcome": "listed", "flags": [], "unit": "nr", "expect_count": 2},
                {"id": "e3", "node": "floor.finish", "group": "3.2", "element": "3.2.1",
                 "type": {"status": "confirmed", "codes": ["FL-01"], "axes": {"code": "any"}, "rung": "plan_label",
                          "page": "P002", "label": "FL-01 oak"},
                 "locator": {"page": "P002", "what": "label", "label": "FL-01"}, "buildings": ["B1"],
                 "storeys": ["gf"], "rows": [], "outcome": "listed", "flags": [], "unit": "m2"},
                {"id": "e4", "node": "9.other", "group": "9", "element": None,
                 "type": {"status": "confirmed", "codes": [], "rung": "spec_item", "page": "S001",
                          "label": "Site set-up for 12 weeks"},
                 "locator": {"page": "S001", "what": "spec", "label": "site set-up"}, "buildings": ["site"],
                 "storeys": ["all"], "rows": [], "outcome": "listed", "flags": [], "unit": "week"}],
            "questions": []}


@pytest.fixture
def job(tmp_path):
    out = _scan(tmp_path)
    return out, K.keyset_inputs(out)


def test_good_key_set_passes(job):
    _, inp = job
    assert K.check_keyset(_good(), DIC, inp["rows"], inp["texts"]) == []


def test_keyset_reads_only_scan_outputs(tmp_path, monkeypatch):
    out = _scan(tmp_path)
    (out / "house.json").write_text("{}", encoding="utf-8")
    (out / "takeoff.csv").write_text("x", encoding="utf-8")
    read = []
    orig_t, orig_b = pathlib.Path.read_text, pathlib.Path.read_bytes
    monkeypatch.setattr(pathlib.Path, "read_text", lambda self, *a, **k: read.append(self) or orig_t(self, *a, **k))
    monkeypatch.setattr(pathlib.Path, "read_bytes", lambda self, *a, **k: read.append(self) or orig_b(self, *a, **k))
    K.keyset_inputs(out)
    K.scan_hash(out)
    assert read and all(p.parent.name == "transcripts" or p.name == "specs.json" for p in read)


def _fails(job, change, want):
    _, inp = job
    ks = _good()
    change(ks)
    probs = K.check_keyset(ks, DIC, inp["rows"], inp["texts"])
    assert any(want in p for p in probs), probs


def test_node_not_in_dictionary(job):
    _fails(job, lambda ks: ks["entries"][0].update(node="door.invented"), "not in the dictionary")


def test_label_only_in_notes_fails(job):
    def ch(ks):
        ks["entries"][2]["type"].update(label="FL-02 tiles", codes=["FL-02"])
    _fails(job, ch, "only under ## Notes")


def test_label_not_on_page_fails(job):
    _fails(job, lambda ks: ks["entries"][0]["type"].update(label="Fire door FD60"), "is not on P001")


def test_type_axes_must_be_the_nodes(job):
    _fails(job, lambda ks: ks["entries"][0]["type"].update(axes={"location": "room", "fire": "fd30"}),
           "are not node")


def test_to_confirm_needs_a_type_question_and_stays_listed(job):
    def ch(ks):
        ks["entries"][2]["type"] = {"status": "to_confirm", "codes": [], "rung": None}
    _fails(job, ch, "to_confirm with no type question")
    _, inp = job
    ks = _good()
    ks["entries"][2]["type"] = {"status": "to_confirm", "codes": [], "rung": None}
    ks["questions"] = [{"id": "q1", "entry": "e3", "kind": "type", "page": "P002", "text": "which floor finish"}]
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []


def test_every_row_assigned_once_and_only_code_rows(job):
    _fails(job, lambda ks: ks["entries"][1].update(rows=["sch1.r2"], expect_count=1), "assigned to no entry")
    _fails(job, lambda ks: ks["entries"][1]["rows"].append("sch1.r1"), "already used")
    _fails(job, lambda ks: ks["entries"][1]["rows"].append("sch1.r9"), "not a row code built")


def test_rows_that_differ_on_fire_never_share_an_entry(job):
    def ch(ks):
        ks["entries"][1]["rows"] = ["sch1.r1", "sch1.r2", "sch1.r3"]
        ks["entries"][0]["rows"] = []
        ks["entries"][1]["expect_count"] = 3
    _fails(job, ch, "rows differ on fire")


def test_expect_count_is_its_rows(job):
    _fails(job, lambda ks: ks["entries"][1].update(expect_count=5), "expect_count 5")


def test_usual_only_as_question(job):
    _fails(job, lambda ks: ks["entries"][2]["type"].update(rung="usual"), "usual items are outcome question only")


def test_not_on_job_needs_a_page(job):
    def ch(ks):
        ks["entries"][2].update(outcome="not_on_job")
        ks["entries"][2]["type"] = {"status": "to_confirm", "codes": []}
        ks["questions"] = [{"id": "q1", "entry": "e3", "kind": "type", "text": "x"}]
    _fails(job, ch, "not_on_job needs the page")


def test_site_groups_and_buildings(job):
    _fails(job, lambda ks: ks["entries"][3].update(buildings=["B1"]), "sits on building site")
    _fails(job, lambda ks: ks["entries"][2].update(buildings=["B9"]), "unknown")


def test_locator_or_locator_question(job):
    _fails(job, lambda ks: ks["entries"][2].update(locator=None), "no locator and no locator question")


def test_schedule_kind_and_not_takeoff_reason(job):
    _fails(job, lambda ks: ks.update(schedules=[]), "no kind given")
    _fails(job, lambda ks: ks.update(schedules=[{"id": "sch1", "kind": "not_takeoff"}]), "not_takeoff with no reason")


def test_no_quantity_in_a_key_set(job):
    _fails(job, lambda ks: ks["entries"][2].update(quantity=12.5), "carries no quantity")


def test_freeze_writes_once_only_when_checks_pass(tmp_path):
    folder = tmp_path / "keyset" / "keyset.v1-dictionary.v2"
    with pytest.raises(ValueError):
        K.freeze(folder, _good(), ["a problem"])
    f = K.freeze(folder, _good(), [])
    assert K.verify(f) and json.loads((folder / "changelog.json").read_text()) == []
    with pytest.raises(ValueError):
        K.freeze(folder, _good(), [])
    ks2 = _good() | {"version": 2}
    ks2["hashes"]["changelog"] = "c"
    K.freeze(folder, ks2, [])                                        # the one rebuild
    data = json.loads(f.read_text())
    data["entries"][0]["outcome"] = "question"                        # a hand edit
    f.write_text(json.dumps(data))
    assert not K.verify(f)


def test_build_end_to_end_with_a_patch_retry(job):
    out, _ = job
    good = _good()
    bad = copy.deepcopy(good)
    bad["entries"][1]["rows"] = ["sch1.r2"]                          # leaves sch1.r3 unassigned
    fix = {"entries": [good["entries"][1] | {"id": "e2"}]}
    answers = iter([json.dumps(bad), "```json\n" + json.dumps(fix) + "\n```"])
    prompts = []

    def call(p):
        prompts.append(p)
        return next(answers), 0.1, 1.0
    ks, problems, calls = K.build(out, "F-900", call, DIC, "opus", prompt=K.PROMPT_V1)
    assert problems == [] and len(calls) == 2
    assert "Mode: whole" in prompts[0] and "NOTES (not a type source)" in prompts[0]
    assert "Mode: patch" in prompts[1] and "assigned to no entry" in prompts[1]
    assert ks["entries"][1]["expect_count"] == 2 and ks["hashes"]["scan"] == K.scan_hash(out)


def test_resume_starts_from_a_failed_key_set(job):
    out, _ = job
    bad = _good()
    bad["entries"][2]["type"] = {"status": "to_confirm", "codes": [], "rung": None}
    fix = {"questions": [{"entry": "e3", "kind": "type", "page": "P002", "text": "which floor finish"}]}
    ks, problems, calls = K.build(out, "F-900", lambda p: (json.dumps(fix), 0.1, 1.0), DIC, "opus", start=bad)
    assert problems == [] and len(calls) == 1 and ks["questions"][0]["id"] == "q1"


def test_apply_patch_replaces_adds_and_removes():
    ks = {"entries": [{"id": "e1", "node": "a"}, {"id": "e2", "node": "b"}], "questions": [{"id": "q1", "entry": "e2"}],
          "schedules": [{"id": "sch1", "kind": "door"}], "buildings": [{"id": "B1"}]}
    out = K.apply_patch(ks, {"entries": [{"id": "e1", "node": "c"}, {"id": "e9", "node": "d"}], "remove": ["e2"],
                             "schedules": [{"id": "sch1", "kind": "window"}]})
    assert [(e["id"], e["node"]) for e in out["entries"]] == [("e1", "c"), ("e9", "d")]
    assert out["questions"] == [] and out["schedules"][0]["kind"] == "window"


def test_empty_model_answer_fails_loudly(job):
    out, _ = job
    with pytest.raises(RuntimeError):
        K.build(out, "F-900", lambda p: ("", 0.0, 0.0), DIC, "opus")


def test_big_job_goes_in_stages_with_fixed_buildings(job, monkeypatch):
    out, inp = job
    inp = dict(inp, specs=[{"id": f"S{i}", "section": f"X{i}", "item": "x" * 400} for i in range(6)])
    monkeypatch.setattr(K, "MAX_CHARS", len(K._head(DIC, "F-900", "whole")) + 500)
    monkeypatch.setattr(K, "SPEC_BATCH", 1000)
    ps = K.prompts(inp, DIC, "F-900")
    assert "Mode: drawings" in ps[0] and "Mode: rows" in ps[1] and all("Mode: specs" in p for p in ps[2:])
    assert len(ps) > 3 and all("BUILDINGS" in p for p in ps[1:]) and "Schedule rows" not in ps[0]
    a = {"entries": [{"id": "e1", "node": "floor.finish", "buildings": ["B1"], "outcome": "listed",
                      "type": {"codes": ["FL-01"]}}]}
    b = {"entries": [{"id": "e1", "node": "floor.finish", "buildings": ["B1"], "outcome": "listed",
                      "type": {"codes": ["FL-03"]}}],
         "questions": [{"id": "q1", "entry": "e1", "kind": "type", "text": "x"}]}
    m = K.merge([a, b])
    assert len(m["entries"]) == 1 and m["entries"][0]["type"]["codes"] == ["FL-01", "FL-03"]
    assert m["questions"][0]["entry"] == "e1"


def test_merge_takes_a_later_confirmed_type_and_drops_its_type_question():
    a = {"entries": [{"id": "e1", "node": "door.room", "buildings": ["B1"], "outcome": "listed", "locator": None,
                      "type": {"status": "to_confirm", "codes": []}}],
         "questions": [{"id": "q1", "entry": "e1", "kind": "type", "text": "x"},
                       {"id": "q2", "entry": "e1", "kind": "locator", "text": "y"}]}
    b = {"entries": [{"id": "e4", "node": "door.room", "buildings": ["B1"], "outcome": "listed",
                      "locator": {"page": "P1", "label": "D02"},
                      "type": {"status": "confirmed", "codes": ["D02"], "rung": "schedule_column"}, "rows": ["sch1.r2"]}]}
    m = K.merge([a, b])
    e = m["entries"][0]
    assert e["type"]["status"] == "confirmed" and e["rows"] == ["sch1.r2"] and e["locator"]["label"] == "D02"
    assert m["questions"] == []


def test_general_node_becomes_to_confirm_with_a_question(job):
    _, inp = job
    dic = copy.deepcopy(DIC)
    dic["groups"][1]["elements"][0]["nodes"].append({"id": "floor.unspecified", "type": {"code": "unspecified"},
                                                    "unit": "m2", "what": "floor finish, type not given"})
    dic["groups"][1]["elements"][0]["types"].append({"code": "unspecified"})
    ks = _good()
    ks["entries"][2].update(node="floor.unspecified")
    ks["entries"][2]["type"]["axes"] = {"code": "unspecified"}
    assert K.general_to_confirm(ks, dic) == ["e3"]
    assert ks["entries"][2]["type"]["status"] == "to_confirm" and ks["questions"][0]["kind"] == "type"
    assert K.check_keyset(ks, dic, inp["rows"], inp["texts"]) == []
    assert K.general_to_confirm(ks, dic) == []                       # once only


def _stack_dic():
    dic = copy.deepcopy(DIC)
    dic["groups"].insert(0, {"nrm": "2.5", "name": "external walls", "other": "2.5.other", "elements": [
        {"nrm": "2.5.1", "name": "external walls", "axes": ["material"], "types": [{"material": "rendered_frame"}],
         "nodes": [{"id": "ext_wall.rendered_frame", "type": {"material": "rendered_frame"}, "unit": "m2",
                    "layer": "whole", "faces": "ext_wall", "what": "framed wall with rendered board facing"}]}]})
    dic["groups"].insert(0, {"nrm": "2.1", "name": "frame", "other": "2.1.other", "elements": [
        {"nrm": "2.1.5", "name": "timber frame", "axes": ["material"],
         "types": [{"material": "softwood"}, {"material": "membrane"}],
         "nodes": [{"id": "timber_frame.softwood_m2", "type": {"material": "softwood"}, "unit": "m2",
                    "layer": "whole", "faces": "none", "what": "studs and rails"},
                   {"id": "timber_frame.membrane_m2", "type": {"material": "membrane"}, "unit": "m2",
                    "layer": "whole", "faces": "ext_wall", "what": "breathable wrap over sheathing"}]}]})
    return dic


def _stack_entries():
    t = {"status": "to_confirm", "codes": [], "rung": None}
    ent = lambda i, node, g, el, st: {"id": i, "node": node, "group": g, "element": el, "type": dict(t),
                                      "locator": None, "buildings": ["B1"], "storeys": st, "rows": [],
                                      "outcome": "listed", "flags": [], "unit": "m2"}
    return [ent("w1", "ext_wall.rendered_frame", "2.5", "2.5.1", ["all"]),
            ent("w2", "timber_frame.softwood_m2", "2.1", "2.1.5", ["ff"]),
            ent("w3", "timber_frame.membrane_m2", "2.1", "2.1.5", ["ff"])]


def test_a_frame_inside_a_rendered_frame_wall_is_a_double_count():
    ks = {"entries": _stack_entries()}
    found = K.conflicts(ks, _stack_dic())
    assert [(c["keep"], c["drop"], c["material"]) for c in found] == [("w1", "w2", ["frame"])]
    # a membrane is not named by the rendered frame; another storey or building is another place
    ks["entries"][1]["storeys"] = ["ff"]
    ks["entries"][0]["storeys"] = ["gf"]
    assert K.conflicts(ks, _stack_dic()) == []


def test_the_double_count_becomes_a_question_and_passes_the_checks(job):
    _, inp = job
    dic = _stack_dic()
    ks = _good()
    extra = _stack_entries()
    for e in extra:
        e["locator"] = None
    ks["entries"] += extra
    for e in extra:
        ks["questions"] += [{"id": f"q{len(ks['questions']) + 1}", "entry": e["id"], "node": e["node"], "kind": k,
                             "page": "P002", "text": "which?"} for k in ("type", "locator")]
    done = K.resolve_conflicts(ks, dic)
    assert [c["drop"] for c in done] == ["w2"]
    w2 = next(e for e in ks["entries"] if e["id"] == "w2")
    assert w2["outcome"] == "question" and w2["counted_in"] == "w1"
    assert any(q["entry"] == "w2" and q["kind"] == "other" and q["text"].startswith("counted in w1")
               for q in ks["questions"])
    assert K.check_keyset(ks, dic, inp["rows"], inp["texts"]) == []
    assert K.resolve_conflicts(ks, dic) == []                        # once only
    w2["counted_in"] = "w3x"
    assert any("counted_in" in p for p in K.check_keyset(ks, dic, inp["rows"], inp["texts"]))


def _layer_dic():
    dic = copy.deepcopy(DIC)
    grp = lambda g, el, nodes: {"nrm": g, "name": g, "other": f"{g}.other", "elements": [
        {"nrm": el, "name": el, "axes": ["material"], "types": [n["type"] for n in nodes], "nodes": nodes}]}
    node = lambda i, mat, layer, faces: {"id": i, "type": {"material": mat}, "unit": "m2", "layer": layer,
                                         "faces": faces, "what": i}
    dic["groups"][:0] = [
        grp("2.7", "2.7.1", [node("int_wall.stud_partition_board", "stud_partition", "board", "wall_lining")]),
        grp("3.1", "3.1.1", [node("wall_finish.plasterboard_finish", "plasterboard", "finish", "wall_lining"),
                             node("wall_finish.insulated_plasterboard_insulation", "insulated_plasterboard",
                                  "insulation", "wall_lining")]),
        grp("2.4", "2.4.2", [node("stair_finish.plasterboard_board_m2", "plasterboard", "board", "ceiling")]),
        grp("3.3", "3.3.1", [node("ceiling.acoustic_plasterboard_board", "acoustic_plasterboard", "board",
                                  "ceiling")])]
    return dic


def _layer_entries():
    ent = lambda i, node, el: {"id": i, "node": node, "group": el.rsplit(".", 1)[0], "element": el,
                               "type": {"status": "confirmed", "codes": [], "rung": None}, "locator": None,
                               "buildings": ["B1"], "storeys": ["all"], "rows": [], "outcome": "listed",
                               "flags": [], "unit": "m2"}
    return [ent("p1", "int_wall.stud_partition_board", "2.7.1"), ent("f1", "wall_finish.plasterboard_finish", "3.1.1"),
            ent("f2", "wall_finish.insulated_plasterboard_insulation", "3.1.1"),
            ent("s1", "stair_finish.plasterboard_board_m2", "2.4.2"),
            ent("c1", "ceiling.acoustic_plasterboard_board", "3.3.1")]


def test_a_wall_finish_board_inside_the_partition_board_is_a_double_count():
    found = K.conflicts({"entries": _layer_entries()}, _layer_dic())
    # the partition's board (2.7, the build-up) is kept; insulated board names more than board: apart;
    # a stair soffit (2.4) sits beside the room ceiling, never on it
    assert [(c["keep"], c["drop"], c["material"]) for c in found] == [("p1", "f1", ["board"])]


def test_the_house_check_finds_one_area_measured_under_two_elements():
    q = lambda e, node, st, room, v: {"entry": e, "node": node, "unit": "m2", "storey": st, "room": room, "value": v}
    house = {"quantities": [
        q("p1", "int_wall.stud_partition_board", "gf", "r1", 164.42), q("p1", "int_wall.stud_partition_board", "ff", "r2", 80),
        q("f1", "wall_finish.plasterboard_finish", "gf", "r1", 164.4), q("f1", "wall_finish.plasterboard_finish", "ff", "r2", 80),
        q("f2", "wall_finish.insulated_plasterboard_insulation", "gf", "ext", 51.0),     # another wall
        q("f3", "wall_finish.plasterboard_finish", "gf", "r1", 164.4)]}                  # f1's element: by right
    found = K.shared_quantities(house, _layer_dic())
    assert [c["entries"] for c in found] == [["f1", "p1"], ["f3", "p1"]]
    assert found[0] == {"entries": ["f1", "p1"], "shared": 2, "m2": 244.4, "material": ["board"]}
    # f2 measured another wall; f3 is f1's own element (layers of one build-up share their areas)
