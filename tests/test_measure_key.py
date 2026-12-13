"""ADR 0052: one key for the measured thing, from the draft to the scorer (map v5 faces and layers, CSV columns)."""
import csv

from extract import draft as D
from extract import measures as M
from evals import run as R

from tests.test_extract_measures import HOUSE


def test_map_v5_gives_every_measure_faces_and_a_layer_from_the_fixed_list():
    mp = M._load(M.MAP)
    assert mp["schema"] == "qty-map.v5"
    for m in mp["measures"]:
        assert m["faces"] in mp["faces"], m["key"]
        assert m["layer"] in mp["layers"], m["key"]
    assert M.key_info("ceiling_finish_wf02.ff") == {"measure": "ceiling_finish_wf02", "faces": "ceiling",
                                                    "layer": "finish", "split": "finish_code", "storey": "ff"}
    assert M.key_info("ceiling_dry")["faces"] == "ceiling" and M.key_info("nope.gf") is None


def test_annotate_gives_cells_layer_and_a_stable_line_id():
    ms = M.measures(HOUSE)
    values = {k: m["value"] for k, m in ms.items()}
    lines = [{"description": "Board and skim ceilings", "measures": ["ceiling_dry"], "quantity": 185.0},
             {"description": "Mist coat and emulsion", "measures": ["ceiling_dry"], "extra": True, "quantity": 185.0},
             {"description": "Sealer", "measures": ["ceiling_dry"], "extra": True, "quantity": 185.0},
             {"section": "2.6.1", "description": "Windows", "quantity": 4.0}]
    M.annotate(lines, values)
    assert lines[0]["cells"] == {"ceiling_dry.gf": 95.0, "ceiling_dry.ff": 90.0} and lines[0]["layer"] == "whole"
    assert lines[1]["layer"] == "paint" and lines[2]["layer"] == "paint"
    assert lines[0]["line_id"] == "m:ceiling_dry.ff+ceiling_dry.gf/whole"
    assert lines[2]["line_id"] == lines[1]["line_id"] + "#2"
    assert lines[3]["cells"] == {} and lines[3]["layer"] is None and lines[3]["line_id"].startswith("h:")
    again = M.annotate([dict(ln, line_id=None) for ln in lines], values)
    assert [ln["line_id"] for ln in again] == [ln["line_id"] for ln in lines]


def test_csv_keeps_the_old_four_columns_first_and_reads_back_the_key(tmp_path):
    lines = M.annotate([{"section": "3.3.1", "description": "Ceilings", "unit": "m2", "quantity": 185.0,
                         "measures": ["ceiling_dry"]},
                        {"section": "2.6.1", "description": "Windows", "unit": "nr", "quantity": 4.0}],
                       {"ceiling_dry.gf": 95.0, "ceiling_dry.ff": 90.0, "ceiling_dry": 185.0})
    p = tmp_path / "takeoff.csv"
    D.write_csv(lines, p)
    head = next(csv.reader(open(p, encoding="utf-8")))
    assert head[:4] == ["section", "description", "quantity", "unit"]
    assert head[4:] == ["line_id", "measures", "layer", "node"]          # node: draft v12 (ADR 0055, 0056)
    got = R.plain_lines(p)
    assert got[0]["cells"] == {"ceiling_dry.gf": 95.0, "ceiling_dry.ff": 90.0} and got[0]["layer"] == "whole"
    assert got[1]["cells"] == {} and got[1]["layer"] is None and got[1]["line_id"].startswith("h:")
    assert got[0]["node"] is None                                      # a draft before v12 writes no node


def test_an_old_four_column_csv_still_reads(tmp_path):
    p = tmp_path / "takeoff.csv"
    p.write_text("section,description,quantity,unit\n3.3.1,Ceilings,185,m2\n", encoding="utf-8")
    got = R.plain_lines(p)
    assert got[0]["quantity"] == 185.0 and "cells" not in got[0]


def test_a_sloped_ceiling_inside_a_measure_is_not_counted_again():
    """The sloped attic ceiling: its own house id, and the same term inside ceiling_dry_sf (counted twice before)."""
    house = {"storeys": [{"id": "SF"}], "quantities": [
        {"id": "ceiling_dry_sf", "unit": "m2", "value": 40.0 + 2 * 4 * 1.2 / 0.7071, "expr": "40 + 2*4*1.2/0.7071"},
        {"id": "ceiling_sloping_sf", "unit": "m2", "value": 2 * 4 * 1.2 / 0.7071, "expr": "2 * 4 * 1.2 / 0.7071"},
        {"id": "landing_area_sf", "unit": "m2", "value": 40.0, "expr": "40"},
        {"id": "dormer_cheeks_sf", "unit": "m2", "value": 4.8, "expr": "2*4*0.6"},
        {"id": "ceiling_wet_sf", "unit": "m2", "value": 4.8, "expr": "2*4*0.6"}]}
    ms = M.measures(house)
    lines = [{"description": "Board and skim ceilings", "measures": ["ceiling_dry.sf"]},
             {"section": "3.3.1", "description": "Sloped attic ceiling", "qty": "q:ceiling_sloping_sf",
              "quantity": 13.58},
             {"section": "8.2.1", "description": "Bin store paving", "qty": "q:dormer_cheeks_sf", "quantity": 4.8},
             {"description": "Landing carpet", "qty": "q:landing_area_sf", "quantity": 40.0},
             {"description": "Dormer cheeks", "qty": "q:dormer_cheeks_sf", "quantity": 4.8}]
    out, rep = M.apply(lines, ms, skip=[])
    probs = M.inside(out, house, ms, rep["skipped"])
    assert out[0]["quantity"] == round(ms["ceiling_dry.sf"]["value"], 3)
    assert out[1]["quantity"] is None and "inside q:ceiling_dry_sf" in out[1]["problem"] and len(probs) == 1
    assert out[2]["quantity"] == 4.8           # another NRM 1 group: not the same area
    out = out[:2] + out[3:]
    assert out[2]["quantity"] == 40.0          # a bare number equal to a term is no proof
    assert out[3]["quantity"] == 4.8           # a worked term found nowhere stays
    again = [{"section": "3.3.1", "description": "Sloped attic ceiling", "qty": "q:ceiling_sloping_sf", "quantity": 13.58}]
    assert M.inside(again, house, ms, skipped=["ceiling_dry.sf"]) == []     # the measure skipped: no double count
    assert again[0]["quantity"] == 13.58


def test_an_extra_over_line_inside_a_measure_keeps_its_quantity_as_a_part_of_the_cell():
    house = {"storeys": [{"id": "SF"}], "quantities": [
        {"id": "ceiling_dry_sf", "unit": "m2", "value": 53.58, "expr": "40 + 2*4*1.2/0.7071"},
        {"id": "ceiling_sloping_sf", "unit": "m2", "value": 13.58, "expr": "2*4*1.2/0.7071"}]}
    ms = M.measures(house)
    lines = [{"section": "3.3.1", "description": "Board and skim ceilings", "measures": ["ceiling_dry.sf"]},
             {"section": "3.3.1", "description": "E.O. for sloping ceilings", "qty": "q:ceiling_sloping_sf",
              "quantity": 13.58}]
    out, rep = M.apply(lines, ms, skip=[])
    assert M.inside(out, house, ms, rep["skipped"]) == []
    assert out[1]["quantity"] == 13.58 and out[1]["extra"] and out[1]["inside"] == {"ceiling_dry.sf": 13.58}
    M.annotate(out, {k: m["value"] for k, m in ms.items()})
    assert out[1]["cells"] == {"ceiling_dry.sf": 13.58} and out[1]["layer"] == "extra_over"
    assert out[1]["line_id"] == "m:ceiling_dry.sf/extra_over"
