"""ADR 0052, end to end on a made-up job (no model, no firm file): house -> measures -> lines (a fake writer) ->
takeoff.csv -> query -> count_once -> the score's item group. Numbers are invented for the test."""
import json

from evals import count_once as CO
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import run as R
from extract import draft as D

SLOPE = 2 * 4 * 1.2 / 0.7071          # the sloped attic ceiling, inside ceiling_dry_sf and again under its own id


def q(i, v, expr=None, unit="m2"):
    return {"id": i, "unit": unit, "value": v, "expr": expr or str(v)}


HOUSE = {"storeys": [{"id": "GF"}, {"id": "FF"}, {"id": "SF"}], "quantities": [
    q("ceiling_dry_gf", 80.0), q("ceiling_wet_gf", 5.0), q("ceiling_dry_ff", 70.0), q("ceiling_wet_ff", 10.0),
    q("ceiling_dry_sf", 40.0 + SLOPE, "40 + 2*4*1.2/0.7071"), q("ceiling_sloping_sf", SLOPE, "2*4*1.2/0.7071"),
    q("ceiling_finish_wf02_gf", 85.0), q("ceiling_finish_wf02_ff", 80.0),
    q("ceiling_finish_wf02_sf", 40.0 + SLOPE, "40 + 2*4*1.2/0.7071"),
    q("floor_living_gf", 30.0), q("floor_bedroom_ff", 50.0),
    q("skirting_dry_gf", 40.0, unit="m"), q("skirting_dry_ff", 45.0, unit="m")]}

WRITER = [   # what a writer (draft v9) might send for group 3: lines citing measures, plus two free lines
    {"section": "3.3.1", "description": "Plasterboard and skim ceilings, ground floor",
     "measures": ["ceiling_dry.gf", "ceiling_wet.gf"]},
    {"section": "3.3.1", "description": "Plasterboard and skim ceilings, first floor",
     "measures": ["ceiling_dry.ff", "ceiling_wet.ff"]},
    {"section": "3.3.1", "description": "Plasterboard and skim ceilings, second floor and attic slopes",
     "measures": ["ceiling_dry.sf"]},
    {"section": "3.3.1", "description": "Mist coat and two coats emulsion, finish WF-02", "measures": ["ceiling_finish_wf02"]},
    {"section": "3.3.1", "description": "Sealer to new ceilings", "measures": ["ceiling_dry"], "extra": True},
    {"section": "3.3.1", "description": "E.O. for sloping ceilings, bedrooms", "unit": "m2", "qty": "q:ceiling_sloping_sf"},
    {"section": "3.3.1", "description": "Sloped attic ceiling", "unit": "m2", "qty": "q:ceiling_sloping_sf"},
    {"section": "3.2.1", "description": "Floor finish, living room", "measures": ["floor_living.gf"]},
    {"section": "3.2.1", "description": "Floor finish, bedrooms", "measures": ["floor_bedroom.ff"]},
    {"section": "3.2.1", "description": "Softwood skirting", "measures": ["skirting_dry"]}]


def drafted(tmp_path):
    (tmp_path / "house.json").write_text(json.dumps(HOUSE))
    (tmp_path / "specs.json").write_text(json.dumps({"items": []}))
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": []}))

    def call(prompt):
        return json.dumps({"lines": WRITER if "\n\nMEASURES:\n" in prompt else []}), 0.0, 1
    d = D.build(tmp_path, call, jobs=1)
    csv_p = tmp_path / "run" / "F-900" / "plain" / "takeoff.csv"
    D.write_csv(d["lines"], csv_p)
    return d, R.plain_lines(csv_p)


def test_the_key_survives_from_the_house_to_the_csv(tmp_path):
    d, rows = drafted(tmp_path)
    by = {r["description"]: r for r in rows}
    assert by["Plasterboard and skim ceilings, ground floor"]["cells"] == {"ceiling_dry.gf": 80.0, "ceiling_wet.gf": 5.0}
    assert by["Sealer to new ceilings"]["layer"] == "paint"
    assert by["Mist coat and two coats emulsion, finish WF-02"]["layer"] == "finish"
    eo = by["E.O. for sloping ceilings, bedrooms"]
    assert eo["layer"] == "extra_over" and eo["cells"] == {"ceiling_dry.sf": round(SLOPE, 3)}
    assert by["Sloped attic ceiling"]["unit"] == "item"                   # counted twice: no quantity
    assert any("inside q:ceiling_dry_sf" in p for p in d["measures"]["problems"])
    assert by["Softwood skirting"]["cells"] == {"skirting_dry.gf": 40.0, "skirting_dry.ff": 45.0}
    assert len({r["line_id"] for r in rows}) == len(rows)


def test_query_reads_the_csv_by_key_storeys_first_then_the_total(tmp_path):
    _, rows = drafted(tmp_path)
    ceil = CO.query(rows, faces="ceiling")
    sf = 40.0 + SLOPE
    assert ceil["storeys"]["gf"]["layers"] == {"finish": 85.0, "paint": 80.0, "whole": 85.0}
    assert ceil["storeys"]["sf"]["layers"]["extra_over"] == round(SLOPE, 3)
    assert [ceil["storeys"][s]["quantity"] for s in ("ff", "gf", "sf")] == [80.0, 85.0, round(sf, 3)]
    assert ceil["quantity"] == round(85.0 + 80.0 + sf, 3) and ceil["unit"] == "m2"
    assert CO.query(rows, faces="ceiling", layer="paint")["quantity"] == round(80.0 + 70.0 + sf, 3)
    floor = CO.query(rows, faces="floor")
    assert floor["storeys"]["gf"]["quantity"] == 30.0 and floor["storeys"]["ff"]["quantity"] == 50.0
    assert floor["quantity"] == 80.0
    assert CO.query(rows, faces="skirting")["quantity"] == 85.0 and CO.query(rows, faces="skirting")["unit"] == "m"


def test_count_once_scores_a_three_layer_firm_ceiling_against_our_keyed_lines(tmp_path):
    _, rows = drafted(tmp_path)
    ceilings = [r for r in rows if r["unit"] == "m2" and ("ceiling" in r["description"].lower()
                                                          or "WF-02" in r["description"])]
    assert len(ceilings) == 6
    plain = sum(r["quantity"] for r in ceilings)
    ours_once = CO.count_once(ceilings)["m2"]
    assert abs(ours_once - (85.0 + 80.0 + 40.0 + SLOPE)) < 0.01 and plain > 2.9 * ours_once
    firm = [{"ref": f"R{i}", "unit": "m2", "quantity": v, "description": f"made-up firm line {i}", "faces": "ceiling",
             "storey": st, "layer": lay, **({"room": room} if room else {})}
            for i, (v, st, lay, room) in enumerate([
                (85.0, "gf", "board", None), (85.0, "gf", "skim", None), (85.0, "gf", "paint", None),
                (50.0, "ff", "board", "bed 1"), (30.0, "ff", "board", "bed 2"), (80.0, "ff", "skim", None),
                (80.0, "ff", "paint", None), (53.6, "sf", "board", None), (53.6, "sf", "skim", None)], start=2)]
    assert abs(CO.count_once(firm)["m2"] - (85.0 + 80.0 + 53.6)) < 1e-9
    # through the score: one item group with every ceiling line on both sides
    kinds = {N._key(f): "measured" for f in firm}
    group = [{"firm": [f["ref"] for f in firm], "ours": [r["ref"] for r in ceilings]}]
    before = F.qty_right(firm, ceilings, group, kinds, once=False)
    after = F.qty_right(firm, ceilings, group, kinds, once=True)
    assert before["qty_right"] == 9 and after["qty_right"] == 9          # plain sums: 654 vs 602, both inflated
    firm_only_board = [f for f in firm if f["layer"] == "board"]
    group = [{"firm": [f["ref"] for f in firm_only_board], "ours": [r["ref"] for r in ceilings]}]
    assert F.qty_right(firm_only_board, ceilings, group, kinds, once=False)["qty_right"] == 0   # 654 vs 218.6
    assert F.qty_right(firm_only_board, ceilings, group, kinds, once=True)["qty_right"] == 4    # 218.6 vs 218.6
