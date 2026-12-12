"""W1.34: a fixed house vocabulary and measures computed in code, so the same house gives the same quantities."""
import json

import pytest

from extract import draft as D
from extract import house as H
from extract import measures as M


MARK = "\n\nMEASURES:\n"          # where code puts the measures in a writer's prompt


def q(i, v):
    return {"id": i, "unit": "m2", "value": v, "expr": str(v)}


HOUSE = {"storeys": [{"id": "GF"}, {"id": "FF"}], "quantities": [
    q("wall_lining_dry_gf", 200.0), q("wall_lining_wet_gf", 15.0), q("wall_lining_other_gf", 40.0),
    q("wall_lining_dry_ff", 190.0), q("wall_lining_wet_ff", 60.0), q("wall_lining_other_ff", 0),
    q("wall_tiling_ff", 45.0),
    q("ceiling_dry_gf", 95.0), q("ceiling_wet_gf", 3.0), q("ceiling_fire_gf", 16.0),
    q("ceiling_dry_ff", 90.0), q("ceiling_wet_ff", 12.0), q("ceiling_fire_ff", 0),
    q("int_wall_block100_gf", 60.0), q("int_wall_stud70_ff", 90.0), q("gf_paint_walls", 180.0)]}


def test_vocab_and_map_files_load_and_name_only_known_codes():
    v, mp = M._load(M.VOCAB), M._load(M.MAP)
    ids = {x["id"] for x in v["ids"]}
    for m in mp["measures"]:
        for a in m["add"] + m.get("minus", []):
            assert a in ids or a in mp["derived"], a
    cards = {c["code"] for c in json.loads(D.CARDS.read_text(encoding="utf-8"))["cards"]}
    assert {m["code"] for m in mp["measures"]} <= cards


def test_check_names_storeys_types_and_missing_ids():
    c = M.check(HOUSE)
    assert c["storeys"] == ["gf", "ff"] and c["wall_types"] == ["block100", "stud70"]
    assert "floor_wet_gf" in c["missing"] and "wall_tiling_gf" not in c["missing"]     # optional
    assert "gf_paint_walls" not in c["vocab_ids"] and "int_wall_block100_gf" in c["vocab_ids"]


def test_plaster_is_lining_less_tiling_and_tiling_falls_back_to_wet_walls():
    ms = M.measures(HOUSE)
    assert ms["wall_tiling.ff"]["value"] == 45.0                   # extent given
    assert ms["wall_tiling.gf"]["value"] == 15.0                   # none given: wet walls full height
    assert ms["wall_plaster.gf"]["value"] == 200.0                 # wet walls all tiled: dry only
    assert ms["wall_plaster.ff"]["value"] == 190.0 + 60.0 - 45.0   # wet walls above the tiles are plastered
    assert ms["wall_plaster"]["value"] == 405.0 and ms["wall_plaster"]["storeys"] == ["gf", "ff"]
    assert "wall_other.ff" not in ms and ms["wall_other"]["value"] == 40.0    # zero parts drop out
    assert ms["int_wall_block100"]["value"] == 60.0 and ms["int_wall_stud70.ff"]["code"] == "2.7.1"


def test_apply_fills_quantities_refuses_double_use_and_adds_unused():
    ms = {k: m for k, m in M.measures(HOUSE).items() if m["code"].startswith("3.3")}
    lines = [{"description": "board ceilings", "measures": ["ceiling_dry", "ceiling_wet.gf"]},
             {"description": "paint", "measures": ["ceiling_dry"], "extra": True},
             {"description": "fire board", "measures": ["ceiling_fire.gf"]}]
    out, rep = M.apply(lines, ms, skip=[])
    assert out[0]["quantity"] == 188.0 and out[0]["qty"] == "m:ceiling_dry + m:ceiling_wet.gf"
    assert out[1]["quantity"] == 185.0                              # extra: same area, not used up
    added = [ln for ln in out if ln.get("auto")]
    assert [ln["measures"] for ln in added] == [["ceiling_wet.ff"]] and rep["auto_added"] == 1
    lines = [{"description": "a", "measures": ["ceiling_dry"]}, {"description": "b", "measures": ["ceiling_dry.ff"]},
             {"description": "c", "measures": ["nope"]}]
    out, rep = M.apply(lines, ms, skip=[{"measure": "ceiling_wet"}, {"measure": "ceiling_fire"}])
    assert out[0]["quantity"] is None and out[1]["quantity"] is None and out[2]["quantity"] is None
    assert any("twice" in p for p in rep["problems"]) and rep["auto_added"] == 0


def test_draft_with_vocabulary_house_sends_measures_and_hides_their_ids(tmp_path):
    (tmp_path / "house.json").write_text(json.dumps(HOUSE))
    (tmp_path / "specs.json").write_text(json.dumps({"items": []}))
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": []}))
    seen = []

    def call(prompt):
        seen.append(prompt)
        if MARK not in prompt:
            return json.dumps({"lines": []}), 0.0, 1
        return json.dumps({"lines": [
            {"section": "3.1.1", "description": "dot and dab", "measures": ["wall_plaster.gf", "wall_plaster.ff"]},
            {"section": "3.1.1", "description": "tiling", "measures": ["wall_tiling"]},
            {"section": "3.1.1", "description": "paint", "unit": "m2", "qty": "q:gf_paint_walls"}],
            "skip": [{"measure": "wall_other", "why": "garage left fair faced"}]}), 0.0, 1
    d = D.build(tmp_path, call, jobs=1)
    with_m = [p for p in seen if MARK in p]
    assert len(with_m) == 1                              # 2.7 and 3 are in one writer; the other three get none
    assert all("draft.v7" not in p for p in seen) and "q:wall_lining_dry_gf" not in json.dumps(with_m)
    hb = with_m[0].split("HOUSE:\n")[1].split("\n\n")[0]
    assert "wall_lining_dry_gf" not in hb and "gf_paint_walls" in hb
    by = {ln["description"]: ln["quantity"] for ln in d["lines"] if not ln.get("auto")}
    assert by["dot and dab"] == 405.0 and by["tiling"] == 60.0 and by["paint"] == 180.0
    auto = {ln["measures"][0] for ln in d["lines"] if ln.get("auto")}
    assert "wall_other.gf" not in auto and "ceiling_dry.gf" in auto
    assert d["measures"]["vocab_missing"] and d["prompt_sha256"] == D.hashlib.sha256(
        D.PROMPT_MEASURED.read_bytes()).hexdigest()


def test_draft_without_vocabulary_is_unchanged(tmp_path):
    (tmp_path / "house.json").write_text(json.dumps({"quantities": [q("gf_area", 10.0)]}))
    (tmp_path / "specs.json").write_text(json.dumps({"items": []}))
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": []}))
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"lines": [{"description": "x", "qty": "q:gf_area"}]}), 0.0, 1
    d = D.build(tmp_path, call, jobs=1)
    assert not any(MARK in p for p in seen) and "measures" not in d
    assert d["prompt_sha256"] == D.hashlib.sha256(D.PROMPT.read_bytes()).hexdigest()
    assert [ln["quantity"] for ln in d["lines"]] == [10.0] * 4


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_house_v5_gives_the_vocabulary_to_the_interiors_call_only(tmp_path):
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "transcripts" / "P1.md").write_text("---\n---\n```json\n" + json.dumps(
        {"dimensions": [{"id": "d1", "mm": 5000}]}) + "\n```\n", encoding="utf-8")
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"storeys": [{"id": "GF"}], "quantities": [
            {"id": "wall_lining_dry_gf", "expr": "5000/1000", "refs": ["P1:d1"]}] if "FIXED NAMES" in prompt
            else []}), 0.0, 1.0
    h = H.build(out, call, jobs=1, prompt=H.PROMPT.with_name("house.v5.md"))
    assert sum("FIXED NAMES" in p for p in seen) == 1 and all("{VOCAB}" not in p for p in seen)
    assert "wall_lining_wet_gf" in h["_meta"]["vocab"]["missing"]
    seen.clear()
    H.build(out, call, jobs=1)                              # v4: no vocabulary
    assert not any("FIXED NAMES" in p for p in seen)


def test_wet_floors_always_get_a_line_of_their_own():
    h = {"storeys": [{"id": "GF"}], "quantities": [q("floor_wet_gf", 3.0), q("floor_kitchen_gf", 18.0),
                                                   q("floor_living_gf", 60.0)]}
    ms = M.measures(h)
    assert ms["floor_wet"]["alone"] and not ms["floor_kitchen"]["alone"]
    lines = [{"section": "3.2.1", "description": "Tiling to kitchen and wet rooms", "refs": ["S1"],
              "measures": ["floor_kitchen", "floor_wet.gf"]},
             {"section": "3.2.1", "description": "Tanking", "measures": ["floor_wet", "floor_kitchen"], "extra": True},
             {"section": "3.2.1", "description": "Oak", "measures": ["floor_living"]}]
    out, rep = M.apply(lines, ms, skip=[])
    by = {ln["description"]: ln for ln in out}
    assert by["Tiling to kitchen and wet rooms"]["quantity"] == 18.0
    wet = [ln for ln in out if ln.get("measures") == ["floor_wet.gf"]]
    assert len(wet) == 1 and wet[0]["quantity"] == 3.0 and wet[0]["refs"] == ["S1"]
    assert wet[0]["description"].startswith("Floor finish, wet rooms, GF")
    assert by["Tanking"]["quantity"] == 21.0                    # an extra line keeps its grouping
    assert rep["moved_alone"] == ["floor_wet.gf"] and rep["auto_added"] == 0 and rep["problems"] == []


def test_finish_codes_are_a_second_split_and_wall_types_are_a_fixed_list():
    h = {"storeys": [{"id": "GF"}, {"id": "FF"}], "quantities": [
        q("wall_lining_dry_gf", 200.0), q("wall_lining_wet_gf", 10.0), q("wall_finish_wf01_gf", 180.0),
        q("wall_finish_wf03_gf", 20.0), q("wall_finish_wf01_ff", 150.0), q("ceiling_finish_cl01_gf", 90.0),
        {"id": "ceiling_trim_cc01_gf", "unit": "m", "value": 40.0}, q("int_wall_block100_gf", 50.0),
        q("int_wall_cavity350_gf", 15.0)]}
    c = M.check(h)
    assert c["finish_codes"] == ["cc01", "cl01", "wf01", "wf03"] and c["unknown_wall_types"] == ["cavity350"]
    ms = M.measures(h)
    assert ms["wall_finish_wf01"]["value"] == 330.0 and ms["wall_finish_wf01"]["storeys"] == ["gf", "ff"]
    assert ms["wall_finish_wf03.gf"]["name"] == "scheduled wall finish wf03"
    assert ms["ceiling_trim_cc01"]["unit"] == "m" and ms["ceiling_finish_cl01"]["code"] == "3.3.1"
    assert ms["wall_plaster"]["value"] == 200.0                     # the finish split does not add to the linings
    out, rep = M.apply([{"description": "board", "measures": ["wall_plaster"]},
                        {"description": "paint", "measures": ["wall_finish_wf01"]}], ms, skip=[])
    assert out[0]["quantity"] == 200.0 and out[1]["quantity"] == 330.0 and rep["problems"] == []


@pytest.mark.extract       # needs the extract group (pymupdf): laptop only, run with -m extract
def test_house_v6_sends_vocabulary_v2_with_its_own_wording(tmp_path):
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "transcripts" / "P1.md").write_text("---\n---\n```json\n" + json.dumps(
        {"dimensions": [{"id": "d1", "mm": 5000}]}) + "\n```\n", encoding="utf-8")
    seen = []

    def call(prompt):
        seen.append(prompt)
        return json.dumps({"storeys": [{"id": "GF"}], "quantities": [
            {"id": "int_wall_cavity350_gf", "expr": "5000/1000", "refs": ["P1:d1"]}]}), 0.0, 1.0
    h = H.build(out, call, jobs=1, prompt=H.PROMPT.with_name("house.v6.md"))
    vocab = [p for p in seen if "FIXED NAMES" in p]
    assert len(vocab) == 1 and "wall_finish_{f}_{st}" in vocab[0] and "stud100, metalstud, other" in vocab[0]
    assert "no totals or other splits" not in vocab[0] and all("{VOCAB" not in p for p in seen)
    assert h["_meta"]["vocab"]["unknown_wall_types"] == ["cavity350"]


def test_a_total_under_a_fixed_name_is_not_a_storey():
    h = {"storeys": [{"id": "GF"}, {"id": "FF"}], "quantities": [
        q("wall_lining_dry_gf", 200.0), q("wall_lining_dry_ff", 100.0), q("wall_lining_dry_total", 300.0)]}
    c = M.check(h)
    assert c["storeys"] == ["gf", "ff"] and c["not_storey"] == ["wall_lining_dry_total"]
    assert M.measures(h)["wall_plaster"]["value"] == 300.0
    assert M.storeys({"quantities": h["quantities"]}) == ["gf", "ff"]         # no storey list: known words dropped


NETS = {"storeys": [{"id": "GF"}], "quantities": [
    q("wall_lining_dry_gf", 200.0), {"id": "wall_opening_dry_gf", "unit": "m2", "value": 12.5,
                                     "expr": "2*1.2*1.5+5*0.9*2.1"},
    q("wall_lining_wet_gf", 30.0), q("wall_opening_wet_gf", 2.0),
    q("ext_wall_brick_gf", 120.0), q("ext_opening_brick_gf", 18.0), q("ext_wall_render_gf", 40.0),
    q("wall_finish_wf01_gf", 80.0), q("int_wall_stud70_gf", 50.0)]}


def test_v3_walls_are_net_of_openings_with_gross_and_each_opening_in_the_working():
    ms = M.measures(NETS)
    assert ms["ext_wall_brick.gf"]["value"] == 102.0 and ms["ext_wall_brick.gf"]["gross"] == 120.0
    assert ms["ext_wall_brick"]["code"] == "2.5.1"
    assert ms["ext_wall_render.gf"]["missing"] == ["ext_opening_render_gf"]       # not given: asked, not guessed
    assert ms["wall_plaster.gf"]["value"] == 187.5 and ms["wall_plaster.gf"]["gross"] == 200.0
    assert "wall_opening_dry_gf 12.5 (2*1.2*1.5+5*0.9*2.1)" in ms["wall_plaster.gf"]["working"]
    assert ms["wall_tiling.gf"]["value"] == 28.0 and ms["wall_tiling.gf"]["gross"] == 30.0   # wet walls less openings
    assert ms["wall_finish_wf01.gf"]["value"] == 80.0 and ms["wall_finish_wf01.gf"]["missing"] == []  # optional
    assert ms["int_wall_stud70"]["value"] == 50.0 and ms["int_wall_stud70"]["working"] == ""      # 2.7 stays gross


def test_apply_puts_gross_and_working_on_the_line_and_draft_writes_gross_json(tmp_path):
    ms = M.measures(NETS)
    out, _ = M.apply([{"description": "Facing brick", "measures": ["ext_wall_brick"]},
                      {"description": "Studs", "measures": ["int_wall_stud70"]}], ms, skip=[])
    brick, studs = out[0], out[1]
    assert brick["quantity"] == 102.0 and brick["gross"] == 120.0
    assert brick["working"].startswith("ext_wall_brick: GF: gross 120 less openings: ext_opening_brick_gf 18")
    assert "gross" not in studs and "working" not in studs
    p = tmp_path / "plain" / "gross.json"
    assert D.write_gross(out, p) >= 1
    rows = json.loads(p.read_text(encoding="utf-8"))["lines"]
    assert {"description": "Facing brick", "net": 102.0, "gross": 120.0}.items() <= rows[0].items()


def test_v3_vocab_asks_for_openings_and_names_external_facing_types():
    v = M._load(M.VOCAB)
    assert v["schema"] == "house-vocab.v3" and "brick" in v["ext_wall_types"]
    assert "wall_opening_other_gf" in M.check(NETS)["missing"] and "wall_opening_dry_gf" not in M.check(NETS)["missing"]
    inner, env = H.vocab_text("v3"), H.vocab_text("v3", "env")
    assert "GROSS here" in inner and "wall_opening_dry_{st}" in inner and "ext_wall_{e}_{st}" not in inner
    assert "ext_wall_{e}_{st}" in env and "ext_opening_{e}_{st}" in env and "wall_lining_dry" not in env
    assert "{e} = the outer facing type" in env
    assert H.vocab_text("v2", "env") == "" and H.vocab_text("v3", "ext") == ""     # older vocabularies: interiors only
