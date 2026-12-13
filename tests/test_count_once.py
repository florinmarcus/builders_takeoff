"""ADR 0052: a query by fixed keys, and one counting rule for both sides of the score."""
import json

import pytest

from evals import count_once as CO
from evals import judge_nrm as N


def ours(ref, cells, layer, unit="m2", **kw):
    return {"ref": ref, "line_id": ref, "unit": unit, "quantity": round(sum(cells.values()), 3), "cells": cells,
            "layer": layer, **kw}


def firm(ref, q, faces, storey, layer, unit="m2", **kw):
    return {"ref": ref, "unit": unit, "quantity": q, "faces": faces, "storey": storey, "layer": layer, **kw}


def test_query_gives_storeys_first_then_the_total_and_traces_every_source():
    rows = [ours("L1", {"ceiling_dry.gf": 95.0, "ceiling_dry.ff": 90.0}, "whole"),
            ours("L2", {"ceiling_wet.gf": 3.0}, "whole"),
            ours("L3", {"ceiling_finish_wf02.gf": 98.0, "ceiling_finish_wf02.ff": 90.0}, "finish"),
            ours("L4", {"floor_living.gf": 40.0}, "finish")]
    q = CO.query(rows, faces="ceiling")
    assert q["storeys"]["gf"]["layers"] == {"finish": 98.0, "whole": 98.0} and q["storeys"]["gf"]["quantity"] == 98.0
    assert q["storeys"]["ff"]["quantity"] == 90.0 and q["quantity"] == 188.0 and q["unit"] == "m2"
    assert {(f["line"], f["source"]) for f in q["storeys"]["gf"]["from"]} == {
        ("L1", "ceiling_dry.gf"), ("L2", "ceiling_wet.gf"), ("L3", "ceiling_finish_wf02.gf")}
    assert CO.query(rows, faces="ceiling", storey="ff", layer="whole")["quantity"] == 90.0
    assert CO.query(rows, faces="ceiling", layer="paint")["quantity"] == 0.0
    assert CO.query(rows, faces="floor")["quantity"] == 40.0
    assert CO.query(rows, faces="ceiling") == CO.query(list(reversed(rows)), faces="ceiling")   # order-free


def test_query_by_job_and_rooms_and_a_whole_building_line():
    rows = [firm("R1", 20.0, "floor", "gf", "finish", job="F-900", room="kitchen"),
            firm("R2", 30.0, "floor", "gf", "finish", job="F-900", room="lounge"),
            firm("R3", 20.0, "floor", "gf", "screed", job="F-900", room="kitchen"),
            firm("R4", 99.0, "floor", "gf", "finish", job="F-901")]
    q = CO.query(rows, job="F-900", faces="floor")
    assert q["storeys"]["gf"]["rooms"] == {"kitchen": 20.0, "lounge": 30.0} and q["quantity"] == 50.0
    rows.append(firm("R5", 60.0, "floor", CO.ALL, "finish", job="F-900"))
    assert CO.query(rows, job="F-900", faces="floor")["quantity"] == 60.0      # the whole line stands for the storeys


def test_a_firm_line_of_unknown_storey_adds_as_a_part_not_the_whole_building():
    side = [firm("R1", 50.0, "wall_lining", "gf", "board"), firm("R2", 40.0, "wall_lining", "ff", "board"),
            firm("R3", 12.0, "wall_lining", None, "board")]       # a wall named by room, no storey: a part (E34)
    q = CO.query(side, faces="wall_lining")
    assert q["storeys"][CO.UNKNOWN]["quantity"] == 12.0 and q["quantity"] == 102.0
    assert CO.count_once(side)["m2"] == 102.0


def test_query_refuses_two_units():
    rows = [ours("L1", {"skirting_dry.gf": 50.0}, "whole", unit="m"), ours("L2", {"ceiling_dry.gf": 9.0}, "whole")]
    with pytest.raises(ValueError):
        CO.query(rows)
    assert CO.query(rows, unit="m")["quantity"] == 50.0


def test_count_once_a_three_layer_ceiling_is_one_ceiling_and_storeys_add():
    side = [firm("R1", 131.5, "ceiling", "ff", "board"), firm("R2", 131.5, "ceiling", "ff", "skim"),
            firm("R3", 130.0, "ceiling", "ff", "paint"), firm("R4", 83.25, "ceiling", "gf", "board")]
    assert CO.count_once(side)["m2"] == 131.5 + 83.25
    mine = [ours("L1", {"ceiling_dry.ff": 120.0, "ceiling_dry.gf": 80.0}, "whole"),
            ours("L2", {"ceiling_wet.ff": 11.5}, "whole"),
            ours("L3", {"ceiling_finish_wf02.ff": 131.5}, "finish")]
    assert CO.count_once(mine)["m2"] == 131.5 + 80.0


def test_count_once_falls_back_to_equal_areas_and_leaves_for_lines_with_no_key():
    side = [{"unit": "m2", "quantity": 100.0, "description": "Linings"},
            {"unit": "m2", "quantity": 100.3, "description": "Skim"},
            {"unit": "m2", "quantity": 60.0, "description": "Blockwork inner leaf"},
            {"unit": "m2", "quantity": 58.0, "description": "Brick outer leaf"},
            {"unit": "nr", "quantity": 10, "description": "Sockets"}, {"unit": "nr", "quantity": 10, "description": "Sw"},
            firm("R9", 40.0, "floor", "gf", "finish")]
    tot = CO.count_once(side)
    assert round(tot["m2"], 3) == 100.3 + 60.0 + 40.0 and tot["nr"] == 20
    # an un-keyed paint line equal to a keyed faces total is a layer of it
    assert CO.count_once([firm("R1", 40.0, "floor", "gf", "finish"),
                          {"unit": "m2", "quantity": 40.1, "description": "Sealer"}])["m2"] == 40.0


def test_firm_lines_take_their_area_tags_from_the_ideal_set(tmp_path):
    lines = [{"ref": "R2", "unit": "m2", "description": "Plasterboard to ceilings FF", "quantity": 131.5},
             {"ref": "R3", "unit": "m2", "description": "Something else", "quantity": 4.0}]
    (tmp_path / "F-900").mkdir()
    (tmp_path / "F-900" / CO.TAGS).write_text(json.dumps({"tags": {
        N._key(lines[0]): {"faces": "ceiling", "storey": "ff", "layer": "board"}}}))
    assert CO.tag_firm(lines, tmp_path, "F-900") == 1
    assert lines[0]["faces"] == "ceiling" and "faces" not in lines[1]


def test_tiles_in_wet_rooms_and_paint_in_the_rest_are_parts_not_layers():
    side = [firm("R1", 100.0, "wall_lining", "gf", "board"), firm("R2", 20.0, "wall_lining", "gf", "tile"),
            firm("R3", 80.0, "wall_lining", "gf", "paint")]
    assert CO.count_once(side)["m2"] == 100.0
    mine = [ours("L1", {"wall_plaster.gf": 80.0}, "plaster"), ours("L2", {"wall_tiling.gf": 20.0}, "tile"),
            ours("L3", {"wall_plaster.gf": 80.0}, "paint"),
            ours("L4", {"wall_finish_wf01.gf": 80.0, "wall_finish_wf05.gf": 20.0}, "finish")]
    q = CO.query(mine, faces="wall_lining")
    assert q["quantity"] == 100.0 and q["storeys"]["gf"]["layers"]["paint"] == 80.0


def test_new_counting_in_compare_and_totals_only_with_once():
    """ADR 0052: off by default, so no existing score changes; with once both scorers use count_once."""
    from evals import compare as C
    from evals import totals as T
    fl = {"R1": firm("R1", 100.0, "ceiling", "gf", "board"), "R2": firm("R2", 60.0, "ceiling", "gf", "skim"),
          "R3": firm("R3", 40.0, "ceiling", "gf", "skim")}
    ol = {"L1": {"ref": "L1", "unit": "m2", "quantity": 100.0}}
    v = {r: {"kind": "same", "ours": "L1"} for r in fl}
    assert C.group_closeness(fl, ol, v)["closeness"] == 0.5              # old: 100 / 200, the skim added
    assert C.group_closeness(fl, ol, v, once=True)["closeness"] == 1.0   # new: one ceiling, board 100 = skim 100
    lines = [dict(x, code="3.3.1") for x in fl.values()]
    assert T.sums(lines, "size")[("3.3.1", "m2")] == 200.0
    assert T.sums(lines, "size", once=True)[("3.3.1", "m2")] == 100.0


def test_a_span_heading_takes_the_first_storey():
    from evals import area_tags as A
    assert A.storey("Masonry > Ground floor to First Floor > 100mm block") == "gf"
    assert A.storey("Masonry > Ground floor to First Floor > First floor to Second Floor > block") == "ff"
    assert A.storey("Masonry > Ground floor to First Floor > block", span=False) == "ff"
    assert A.storey("Finishes > First floor > Ceilings") == "ff"
    assert A.storey("Ground floor > Walls > First floor stud") == "ff"


def test_equal_firm_lines_of_one_layer_under_different_headings_count_once():
    a = firm("R1", 154.0, "ceiling", "sf", "board", description="Roof > Attic > board")
    b = firm("R2", 154.0, "ceiling", "sf", "board", description="Finishes > Ceilings > Second floor > board")
    assert CO.count_once([a, b])["m2"] == 154.0
    c = firm("R3", 154.0, "ceiling", "sf", "board", description="Finishes > Ceilings > Second floor > board")
    assert CO.count_once([b, c])["m2"] == 308.0                 # one heading: two rooms of one size
    d = firm("R4", 154.0, "ceiling", "sf", "skim", description="Roof > Attic > skim")
    assert CO.count_once([a, d])["m2"] == 154.0                 # other layer: the largest coat, as before


def test_a_finish_code_is_not_a_storey():
    from evals import area_tags as A
    assert A.storey("Finishes > Floor finishes at ground floor > Type FF-01 oak") == "gf"
    assert A.storey("Finishes > Type FF-07 mosaic") is None
    assert A.storey("Finishes > FF ceilings") == "ff"


def test_key_regroup_moves_a_keyed_firm_line_to_the_group_with_our_line_of_its_key():
    from evals import judge_flow as F
    f1 = firm("R1", 100.0, "ceiling", "ff", "board")
    f2 = firm("R2", 100.0, "ceiling", "ff", "skim")
    f3 = firm("R3", 50.0, "ceiling", None, "skim")                  # unknown storey: stays
    o1 = ours("L1", {"ceiling_dry.ff": 98.0}, "whole")
    groups = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": []}, {"firm": ["R3"], "ours": []}]
    got, moves = F.key_regroup([f1, f2, f3], [o1], groups)
    assert got == [{"firm": ["R1", "R2"], "ours": ["L1"]}, {"firm": ["R3"], "ours": []}]
    assert [m["ref"] for m in moves] == ["R2"]


def test_key_view_scores_cells_and_a_draft_with_no_keys_scores_nothing():
    from evals import key_view as V
    fl = [firm("R1", 100.0, "ceiling", "ff", "board"), firm("R2", 100.0, "ceiling", "ff", "skim"),
          firm("R3", 80.0, "ceiling", "gf", "board")]
    v = V.view(fl, [ours("L1", {"ceiling_dry.ff": 98.0, "ceiling_dry.gf": 40.0}, "whole")])
    assert (v["cells"], v["cells_right"], v["firm_lines_right"], v["keyed_firm_lines"]) == (3, 2, 2, 3)  # ff + total
    assert V.view(fl, [{"ref": "L9", "unit": "m2", "quantity": 180.0}])["cells_right"] == 0
