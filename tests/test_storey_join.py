"""Our storey lines of one total join the judge's group of their sibling (E41, judge_flow.storey_join)."""
from evals import judge_flow as F


def ours(ref, cells, desc, layer="whole", unit="m2", code="3.3"):
    return {"ref": ref, "line_id": ref, "unit": unit, "quantity": round(sum(cells.values()), 3), "cells": cells,
            "layer": layer, "description": desc, "code": code}


def firm(ref, q, unit="m2"):
    return {"ref": ref, "unit": unit, "quantity": q}


GF = ours("L1", {"ceiling_dry.gf": 100.0}, "Plasterboard ceilings, GF (living room; kitchen)")
FF = ours("L2", {"ceiling_dry.ff": 90.0}, "Plasterboard ceilings, FF (bedrooms)")
SF = ours("L3", {"ceiling_dry.sf": 80.0}, "Plasterboard ceilings, SF")


def test_stem_drops_the_storey_and_place_words_code_added():
    assert F.storey_stem(GF) == F.storey_stem(FF) == F.storey_stem(SF)
    assert F.storey_stem(GF)[0] == "Plasterboard ceilings"
    assert F.storey_stem(ours("L9", {"ceiling_dry.gf": 1.0, "ceiling_dry.ff": 1.0}, "Ceilings")) is None   # two storeys
    assert F.storey_stem(ours("L9", {"ceiling_dry.gf": 1.0}, "Ceilings to the garage")) is None              # no storey words
    assert F.storey_stem({"ref": "L9", "description": "Ceilings, GF"}) is None                               # no key


def test_unpaired_siblings_join_the_group_and_its_total_is_right():
    got, joins = F.storey_join([GF, FF, SF], [{"firm": ["R1"], "ours": ["L1"]}])
    assert got == [{"firm": ["R1"], "ours": ["L1", "L2", "L3"]}]
    assert [j["ref"] for j in joins] == ["L2", "L3"]
    assert F.side_total([GF, FF, SF])["m2"] == 270.0           # the whole building, not the GF part
    assert F.side_total([firm("R1", 275.0)])["m2"] == 275.0


def test_a_sibling_in_a_group_of_its_own_stays_and_firm_lines_never_move():
    groups = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": ["L2"]}]
    got, joins = F.storey_join([GF, FF, SF], groups)
    assert got == [{"firm": ["R1"], "ours": ["L1", "L3"]}, {"firm": ["R2"], "ours": ["L2"]}]
    assert [j["ref"] for j in joins] == ["L3"]


def test_other_layer_unit_or_words_are_not_siblings():
    paint = ours("L4", {"ceiling_dry.ff": 90.0}, "Plasterboard ceilings, FF", layer="paint")
    other = ours("L5", {"ceiling_dry.ff": 90.0}, "Skim ceilings, FF")
    got, joins = F.storey_join([GF, paint, other], [{"firm": ["R1"], "ours": ["L1"]}])
    assert got == [{"firm": ["R1"], "ours": ["L1"]}] and joins == []


def test_mode_stamp_records_the_join():
    assert F.mode_stamp(None, None, False, join=True)["count_mode"] == "plain+join"
    assert F.mode_stamp(None, None, False)["count_mode"] == "plain"


def v13(ref, line_id, q, unit="m2", layer="whole"):
    return {"ref": ref, "line_id": line_id, "unit": unit, "quantity": q, "layer": layer, "description": "Joists"}


V1, V2 = v13("L1", "k:e38/B1/ff/whole", 165.0), v13("L2", "k:e38/B1/sf/whole", 347.7)


def test_v13_line_ids_are_siblings_without_their_storey():
    assert F.storey_stem(V1) == F.storey_stem(V2) is not None
    assert F.storey_stem(v13("L3", "k:e38/B1/all/whole", 500.0)) is None           # a whole-building line
    assert F.storey_stem(v13("L4", "k:e38/B2/ff/whole", 1.0)) != F.storey_stem(V1)  # other building
    assert F.storey_stem(v13("L5", "k:e38/B1/ff/whole", 1.0, unit="m")) != F.storey_stem(V1)


def test_join_only_where_the_firm_line_has_no_storey():
    g = [{"firm": ["R5"], "ours": ["L1"]}]
    got, joins = F.storey_join([V1, V2], g, [{"ref": "R5", "storey": None}])
    assert got == [{"firm": ["R5"], "ours": ["L1", "L2"]}] and len(joins) == 1
    assert F.side_total([V1, V2])["m2"] == 512.7               # 530.3 within 25%: right
    got, joins = F.storey_join([V1, V2], g, [{"ref": "R5", "storey": "unknown"}])
    assert len(joins) == 1
    got, joins = F.storey_join([V1, V2], g, [{"ref": "R5", "storey": "ff"}])
    assert got == g and joins == []                            # a firm first-floor line keeps our first floor only


def plain(ref, desc, q, code="2.2", unit="m2"):
    return {"ref": ref, "line_id": ref, "unit": unit, "quantity": q, "layer": None, "description": desc, "code": code}


def test_unkeyed_lines_are_siblings_by_words_without_the_storey():
    a, b = plain("L1", "Timber joists to first floor", 165.0), plain("L2", "Timber joists to second floor", 347.7)
    assert F.storey_stem(a) == F.storey_stem(b) is not None
    assert F.storey_stem(plain("L3", "Timber joists, FF", 1.0)) == F.storey_stem(plain("L4", "Timber joists, GF", 1.0))
    assert F.storey_stem(plain("L5", "Timber joists", 1.0)) is None                 # names no storey
    assert F.storey_stem(plain("L6", "Floor finish FF-07", 1.0)) is None           # a finish code, not a storey
    assert F.storey_stem(plain("L7", "Timber joists to first floor", 1.0, code="2.3")) != F.storey_stem(a)
    got, joins = F.storey_join([a, b], [{"firm": ["R5"], "ours": ["L1"]}], [{"ref": "R5", "storey": None}])
    assert got == [{"firm": ["R5"], "ours": ["L1", "L2"]}]
