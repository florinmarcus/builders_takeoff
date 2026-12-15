"""Technical golden set, W1.82: four more ruler bugs in the stage score (ADR 0084, ADR 0066; tech-golden.md).

Invented lines shaped like what a rerun of the stage score on saved runs showed. Node ids from the data dictionary,
numbers and our own words only: no firm text, no model. Each case fails on the W1.79 code.

T1  a general node (floor_finish.unspecified_finish) covers the lines of its sub-element in its unit; a named one wins
T2  a two-letter item word ('WC', 'W.C.') names its node (sanitary.wc_nr)
T3  alias: a strip light or fluorescent fitting is a batten luminaire (lighting.batten_nr)
T4  the item word decides: a flashing line naming the glazed roof it abuts names no rooflight, no roof structure
T5  aliases, the same item in other words: ufh, coats, architrave, iron fencing, water points, fire-rated door
T6  word forms: '-ing' (trenching, turfing), '-ies' (gullies), an item tail (sandstone); words that stay whole
"""
from __future__ import annotations

import pytest

from evals import stage_score as S

pytestmark = [pytest.mark.techgolden]

NODES = S.node_table()


def _firm(rows):
    """rows: (description, quantity, unit, NRM code) -> counted firm lines R1.."""
    return [{"ref": f"R{i + 1}", "description": d, "quantity": q, "unit": u, "code": c}
            for i, (d, q, u, c) in enumerate(rows)]


def _ks(nodes):
    return {"entries": [{"id": f"e{i + 1}", "node": n, "unit": NODES[n]["unit"], "outcome": "listed"}
                        for i, n in enumerate(nodes)]}


def _inv(firm, nodes):
    return {r: v["status"] for r, v in S.inventory(firm, _ks(nodes), NODES)["refs"].items()}


def _house(firm, figures):
    ks = _ks([n for n, _ in figures])
    hs = {"quantities": [{"id": f"e{i + 1}.q1", "entry": f"e{i + 1}", "value": v} for i, (_, v) in enumerate(figures)]}
    return S.house(firm, S.house_quantities(hs, ks, NODES), NODES)


def _bands(h):
    return {S.row_key(r): (r["band"], r["ours"], r["firm"]) for r in h["rows"]}


# ---------------------------------------------------------------------------- T1: a general node covers its element
def test_t1_unspecified_floor_finish_covers_named_finishes_in_its_unit():
    firm = _firm([("Carpet to bedrooms", 40.0, "m2", "3.2.1"), ("Vinyl to kitchen", 12.0, "m2", "3.2.1"),
                  ("Softwood skirting", 60.0, "m", "3.2.1")])            # another unit: not covered by it
    assert _inv(firm, ["floor_finish.unspecified_finish"]) == {"R1": "covered", "R2": "covered", "R3": "missing"}


def test_t1_a_general_node_never_crosses_its_sub_element():
    """roof_struct.general_m2 is the roof structure (2.3.1): it does not cover a roof covering (2.3.2)."""
    firm = _firm([("Interlocking concrete tiles", 80.0, "m2", "2.3.2")])
    assert _inv(firm, ["roof_struct.general_m2"]) == {"R1": "missing"}
    assert not S.general_node("roof_cover.insulation_unstated")          # its item is insulation
    assert not S.general_node("floor_finish.unspecified_skirting_m")     # its item is skirting
    assert S.general_node("floor_finish.unspecified_finish") and S.general_node("roof_struct.general_m2")


def test_t1_a_named_node_wins_over_the_general_one():
    firm = _firm([("Carpet to bedrooms", 40.0, "m2", "3.2.1")])
    ks = _ks(["floor_finish.unspecified_finish", "floor_finish.carpet_finish"])
    assert S.inventory(firm, ks, NODES)["refs"]["R1"]["entries"] == ["e2"]


def test_t1_house_groups_the_unnamed_lines_with_the_general_node():
    firm = _firm([("Carpet to bedrooms", 40.0, "m2", "3.2.1"), ("Vinyl to kitchen", 12.0, "m2", "3.2.1"),
                  ("Floor finishes generally", 5.0, "m2", "3.2.1")])
    h = _house(firm, [("floor_finish.unspecified_finish", 56.0)])
    assert _bands(h) == {"3.2|m2|unspecified_finish": ("b10", 56.0, 57.0)}


def test_t1_house_a_named_family_keeps_its_own_row():
    firm = _firm([("Carpet to bedrooms", 40.0, "m2", "3.2.1"), ("Vinyl to kitchen", 12.0, "m2", "3.2.1")])
    h = _house(firm, [("floor_finish.unspecified_finish", 12.5), ("floor_finish.carpet_finish", 41.0)])
    assert _bands(h) == {"3.2|m2|carpet_finish": ("b10", 41.0, 40.0),
                         "3.2|m2|unspecified_finish": ("b10", 12.5, 12.0)}


# --------------------------------------------------------------------------------------- T2: short item words
def test_t2_wc_names_the_wc():
    firm = _firm([("WC suite, close coupled", 2.0, "nr", "5.1.1"), ("W.C. pan", 1.0, "nr", "5.1.1"),
                  ("Toilets", 3.0, "nr", "5.1.1"), ("Bath", 1.0, "nr", "5.1.1")])
    assert _inv(firm, ["sanitary.wc_nr"]) == {"R1": "covered", "R2": "covered", "R3": "covered", "R4": "missing"}
    assert S.item_named("sanitary.wc_nr", "WCs", NODES)
    assert not S.item_named("comms.tv_outlet_nr", "Wall in kitchen", NODES)   # 'in', 'on', 'up': not item words
    assert not S.item_named("low_floor.build_up_m2", "Make up levels", NODES)


# ---------------------------------------------------------------------------------------------- T3: an alias
def test_t3_a_strip_light_is_a_batten_luminaire():
    firm = _firm([("LED strip light to garage", 2.0, "nr", "5.8.3"), ("Fluorescent fitting", 1.0, "nr", "5.8.3")])
    assert _inv(firm, ["lighting.batten_nr"]) == {"R1": "covered", "R2": "covered"}
    h = _house(firm, [("lighting.batten_nr", 3.0)])
    assert _bands(h) == {"5.8|nr|batten": ("b10", 3.0, 3.0)}


# ---------------------------------------------------------------------------- T4: the item word decides, not the place
def test_t4_a_flashing_abutting_a_glazed_roof_names_no_rooflight():
    firm = _firm([("Lead abutment flashing to glazed roof", 6.0, "m", "2.3.2")])
    assert _inv(firm, ["roof_struct.general_m2", "rooflight.glazed_roof"]) == {"R1": "missing"}
    assert _inv(firm, ["roof_struct.general_m2", "rooflight.glazed_roof", "roof_cover.flashing_m"]) == {
        "R1": "covered"}


def test_t4_a_place_names_the_item_when_the_head_is_of_its_sub_element():
    """'Plasterboard and skim to ceilings': the head names a ceiling item (3.3.1), so 'ceilings' still names the
    ceiling finish; a head naming nothing of the element leaves the place words as before."""
    assert S.item_named("ceiling.unspecified_finish", "Plasterboard and skim to ceilings", NODES, "3.3.2")
    assert S.item_named("rooflight.glazed_roof", "Making good to glazed roof", NODES, "2.3.5")


# ------------------------------------------------------------------------------------- T5: more aliases, one item
@pytest.mark.parametrize("node,text,code,unit", [
    ("heating.wet_ufh_m2", "Underfloor heating to ground floor", "5.6.1", "m2"),
    ("wall_finish.paint_paint", "Mist coat and two coats emulsion", "3.1.1", "m2"),
    ("int_door.decoration_nr", "Two coats gloss to doors", "2.8.1", "nr"),
    ("int_door.trim_nr", "Softwood architrave sets", "2.8.1", "nr"),
    ("fence.metal_railing_m", "Iron fencing to front boundary", "8.4.1", "m"),
    ("cold_water.installation_nr", "Cold water points", "5.4.2", "nr"),
    ("hot_water.distribution_nr", "Hot water points", "5.4.3", "nr"),
    ("int_door.room_fd30", "Fire-rated door to kitchen", "2.8.1", "nr"),
])
def test_t5_an_alias_names_the_item(node, text, code, unit):
    firm = _firm([(text, 5.0, unit, code)])
    assert _inv(firm, [node]) == {"R1": "covered"}


def test_t5_an_alias_still_needs_the_element():
    """'Two coats' names paint only in the paint's own element; 'underfloor' names no floor board layer of 2.2."""
    assert _inv(_firm([("Two coats emulsion", 50.0, "m2", "3.1.1")]), ["ext_wall.paint"]) == {"R1": "missing"}
    assert _inv(_firm([("Underfloor heating", 50.0, "m2", "5.6.1")]), ["upper_floor.ufh_board_extra_over"]) == {
        "R1": "missing"}


# ------------------------------------------------------------------------------------------------ T6: word forms
@pytest.mark.parametrize("node,text,code,unit", [
    ("water_main.trench_m", "Trenching for water main", "8.7.1", "m"),
    ("seed_turf.turf", "Turfing to rear garden", "8.3.1", "m2"),
    ("drain.gully_nr", "Trapped gullies", "8.6.1", "nr"),
    ("paving.stone_slabs_m2", "Riven sandstone paving", "8.2.1", "m2"),
])
def test_t6_a_word_form_names_the_item(node, text, code, unit):
    firm = _firm([(text, 5.0, unit, code)])
    assert _inv(firm, [node]) == {"R1": "covered"}


def test_t6_words_that_stay_whole():
    """An item word of its own ('padstone', 'heating') or a trade noun ('lighting', 'roofing') keeps its form."""
    assert not S.item_named("ext_wall.cast_stone_m", "Concrete padstones", NODES, "2.5.1")
    assert not S.item_named("lighting.wall_light_nr", "Lighting", NODES, "5.8.3")
    assert not S.item_named("rooflight.glazed_roof", "Roofing felt", NODES, "2.3.5")
    assert {"heating", "padstone"} <= S._tokens("Heating padstone") and "heat" not in S._tokens("Heating")
