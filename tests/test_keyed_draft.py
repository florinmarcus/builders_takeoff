"""Draft v11 (W1.34, ADR 0054): code writes every measured line, the writer only words; every quantity has a key."""
import json

import pytest

from extract import draft as D
from extract import keyed as KD
from extract import keys as KY
from extract import measures as M


def q(i, v, unit="m2", storey=None):
    return {"id": i, "unit": unit, "value": v, "expr": str(v), "storey": storey}


HOUSE = {"storeys": [{"id": "GF"}, {"id": "FF"}], "quantities": [
    q("wall_lining_dry_gf", 200.0), q("wall_lining_wet_gf", 15.0), q("wall_lining_dry_ff", 190.0),
    q("wall_lining_wet_ff", 60.0), q("wall_tiling_ff", 45.0),
    q("ceiling_dry_gf", 95.0), q("ceiling_wet_gf", 3.0), q("ceiling_dry_ff", 90.0),
    q("floor_living_gf", 40.0), q("floor_wet_ff", 9.0),
    q("int_wall_block100_gf", 60.0), q("int_wall_stud70_ff", 90.0),
    q("roof_pitched_slope_area", 120.0), q("roof_flat_area", 18.5),
    q("ff_sloped_ceiling_area", 22.0, storey="FF"), q("downpipe_count", 4, "nr")]}


@pytest.fixture
def ms():
    return M.measures(HOUSE)


def test_keys_constants_match_the_map():
    assert KY.same_lists() == []


def test_every_measure_is_one_code_line_with_its_quantity_and_a_valid_key(ms):
    code = KD.code_lines(ms)
    totals = {k: m for k, m in ms.items() if m.get("storey") is None}
    assert sorted(ln["measures"][0] for ln in code) == sorted(totals)
    for ln in code:
        m = totals[ln["measures"][0]]
        assert ln["quantity"] == m["value"] and sum(ln["cells"].values()) == pytest.approx(m["value"])
        assert KY.problems(ln) == []
    chk = KD.check(code, ms)
    assert chk["ok"] and chk["keyed_share"] == 1.0 and chk["unused_measures"] == []


def test_merge_takes_words_extra_and_house_lines_and_refuses_numbers(ms):
    code = KD.code_lines(ms)
    ceil = next(ln for ln in code if ln["measures"] == ["ceiling_dry"])
    lines, probs = KD.merge(
        code,
        words=[{"line_id": ceil["line_id"], "description": "12.5 plasterboard ceilings, skim", "quantity": 999}],
        extra=[{"line_id": ceil["line_id"], "layer": "paint", "description": "Emulsion to ceilings"},
               {"line_id": ceil["line_id"], "layer": "gloss", "description": "not a layer"}],
        others=[{"section": "2.3.2", "description": "Slates", "unit": "m2", "qty": "q:roof_pitched_slope_area"},
                {"section": "2.3.2", "description": "Felt", "unit": "m2", "qty": "q:roof_flat_area * 1.1"},
                {"section": "2.3.2", "description": "Typed", "unit": "m2", "qty": 18},
                {"section": "3.3.1", "description": "Ceiling again", "unit": "m2", "qty": "q:ceiling_dry_gf"},
                {"section": "9", "description": "Site set-up", "unit": "item", "qty": None}],
        house=HOUSE, ms=ms)
    by = {ln["description"]: ln for ln in lines}
    assert by["12.5 plasterboard ceilings, skim"]["quantity"] == 185.0           # code's number, not the writer's
    paint = by["Emulsion to ceilings"]
    assert paint["extra"] and paint["quantity"] == 185.0 and paint["key"]["layer"] == "paint" and KY.problems(paint) == []
    assert by["Slates"]["quantity"] == 120.0 and by["Slates"]["key"]["kind"] == "house"
    assert by["Slates"]["cells"] == {"q:roof_pitched_slope_area": 120.0}
    for d in ("Felt", "Typed", "Ceiling again"):
        assert by[d]["quantity"] is None and by[d]["problem"].startswith("refused")
    assert by["Site set-up"]["quantity"] is None
    assert any("gloss" in p for p in probs)
    chk = KD.check(lines, ms)
    assert chk["ok"] and chk["keyed_share"] == 1.0 and chk["house_lines"] == 1


def test_check_fails_on_a_quantity_without_a_key_and_on_an_unused_measure(ms):
    code = KD.code_lines(ms)
    dropped = [ln for ln in code if ln["measures"] != ["floor_wet"]]
    loose = {"description": "free line", "unit": "m2", "quantity": 12.0}
    chk = KD.check(dropped + [loose], ms)
    assert not chk["ok"] and chk["unused_measures"] == ["floor_wet.ff"]
    assert chk["unkeyed"][0]["problems"] == ["quantity with no key"]


@pytest.mark.parametrize("field,value", [("faces", "roof"), ("layer", "gloss"), ("kind", "free"),
                                         ("storeys", ["first"])])
def test_any_unknown_key_value_fails(ms, field, value):
    ln = KD.code_lines(ms)[0]
    ln["key"] = dict(ln["key"]) | {field: value}
    assert KY.problems(ln)


def test_a_measure_cell_not_in_the_map_fails(ms):
    ln = dict(KD.code_lines(ms)[0])
    ln["cells"] = {"ceiling_sloped.ff": 22.0}
    assert any("no measure of the map" in p for p in KY.problems(ln))


def test_coverage_names_each_card_and_the_vocabulary_gaps(ms):
    lines, _ = KD.merge(KD.code_lines(ms), [], [], [
        {"section": "2.3.2 Roof coverings", "description": "Slates", "unit": "m2", "qty": "q:roof_pitched_slope_area"}],
        HOUSE, ms)
    cov = KD.coverage(HOUSE, ms, lines)
    st = {r["code"]: r["status"] for r in cov["cards"]}
    assert st["3.3.1"] == "measured" and st["2.3.2"] == "house ids only" and st["2.5.1"] == "map measure, house gave nothing"
    assert st["9"] == "no line"
    assert [g["id"] for g in cov["vocab_gaps"]] == ["ff_sloped_ceiling_area"]


def test_build_keyed_asks_for_words_only_and_reports(tmp_path, ms):
    (tmp_path / "house.json").write_text(json.dumps(HOUSE), encoding="utf-8")
    (tmp_path / "specs.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    seen = []

    def call(prompt):
        seen.append(prompt)
        if "\n\nCODE LINES:\n" not in prompt:
            return json.dumps({"lines": [{"section": "2.3.2 Roof coverings", "description": "Slates", "unit": "m2",
                                          "qty": "q:roof_pitched_slope_area"}] if "2.3 Roof" in prompt else []}), 0.1, 1
        return json.dumps({"words": []}), 0.1, 1
    d = D.build(tmp_path, call, jobs=1, prompt=tmp_path / "draft.v11.md")
    assert d["keyed"] and d["key_check"]["ok"] and d["key_check"]["keyed_share"] == 1.0
    assert all("never write" in p and "MEASURES:" not in p for p in seen)
    assert sum(1 for ln in d["lines"] if ln.get("code_line")) == len([k for k, m in ms.items() if m.get("storey") is None])
    assert any(ln["description"] == "Slates" and ln["quantity"] == 120.0 for ln in d["lines"])
