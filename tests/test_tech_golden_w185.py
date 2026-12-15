"""Technical golden set, W1.85: four more ruler bugs in the stage score (ADR 0084, ADR 0066; tech-golden.md).

Invented lines shaped like what a rerun of the stage score (W1.82) on saved runs showed. Node ids from the data
dictionary, numbers and our own words only: no firm text, no model. Each bug case fails on the W1.82 code.

T1  a phrase alias matches on word forms: 'strip lighting' is a strip light (lighting.batten_nr)
T2  a compound written split: 'under floor heating' is underfloor heating (heating.wet_ufh_m2)
T3  an abbreviation: 'FR door' is a fire-rated door (int_door.room_fd30), whole token only
T4  the general-node fallback refuses a line naming another item or layer of its element (inventory and house)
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


# ------------------------------------------------------------------------ T1: a phrase alias on word forms
@pytest.mark.parametrize("text", ["LED strip lighting to garage", "Strip lights to store", "LED strip-lighting"])
def test_t1_strip_lighting_is_a_batten_luminaire(text):
    assert _inv(_firm([(text, 2.0, "nr", "5.8.3")]), ["lighting.batten_nr"]) == {"R1": "covered"}


def test_t1_word_forms_need_every_word_of_the_phrase_in_order():
    assert not S.item_named("lighting.batten_nr", "Lighting strip", NODES, "5.8.3")
    assert not S.item_named("lighting.batten_nr", "Wall lighting", NODES, "5.8.3")
    assert not S.item_named("lighting.wall_light_nr", "Lighting", NODES, "5.8.3")      # W1.82: stays whole


# -------------------------------------------------------------------------------- T2: a compound written split
@pytest.mark.parametrize("text", ["Under floor heating to ground floor", "Under-floor heating", "Underfloor heating"])
def test_t2_under_floor_heating_is_underfloor_heating(text):
    assert _inv(_firm([(text, 40.0, "m2", "5.6.1")]), ["heating.wet_ufh_m2"]) == {"R1": "covered"}


def test_t2_a_joined_word_is_added_never_replaces_its_parts():
    toks = S._tokens("under floor heating")
    assert {"under", "floor", "heating", "underfloor"} <= toks
    assert "padstone" in S._tokens("pad stone") and "pad" in S._tokens("pad stone")
    assert "groundfloor" not in S._tokens("ground floor")                 # not a word of the dictionary or an alias


# ------------------------------------------------------------------------------------- T3: an abbreviation
@pytest.mark.parametrize("text", ["FR door to kitchen", "F.R. doors", "FR30 door set"])
def test_t3_fr_names_the_fire_door(text):
    assert S.item_named("int_door.room_fd30", text, NODES, "2.8.1") is (text != "FR30 door set")


def test_t3_fr_covers_in_the_inventory():
    assert _inv(_firm([("FR door to kitchen", 3.0, "nr", "2.8.1")]), ["int_door.room_fd30"]) == {"R1": "covered"}
    assert not S.item_named("int_door.room_fd30", "Frame to door", NODES, "2.8.1")   # 'fr' only as a whole word


# ------------------------------------------------------------ T4: the general node holds no other item or layer
def test_t4_fallback_refuses_a_line_naming_another_item_or_layer():
    firm = _firm([("Skirting decoration", 14.0, "m2", "3.2.1"), ("Subfloor ply build-up", 30.0, "m2", "3.2.1"),
                  ("Sand and cement screed", 30.0, "m2", "3.2.1"), ("Decoration to skirtings", 9.0, "m2", "3.2.1")])
    assert _inv(firm, ["floor_finish.unspecified_finish"]) == {
        "R1": "missing", "R2": "missing", "R3": "missing", "R4": "missing"}


def test_t4_fallback_still_covers_a_kind_of_finish():
    """A finish of a stated kind (carpet, vinyl, timber, tiles, decking) is what the general finish holds; a place
    after 'to' names nothing ('Carpet to stairs and steps')."""
    firm = _firm([("Carpet to stairs and steps", 12.0, "m2", "3.2.1"), ("Vinyl to kitchen", 12.0, "m2", "3.2.1"),
                  ("Timber floor to lounge", 20.0, "m2", "3.2.1"), ("Ceramic floor tiles", 8.0, "m2", "3.2.1"),
                  ("Decking to terrace", 15.0, "m2", "3.2.1"), ("Floor finishes generally", 5.0, "m2", "3.2.1")])
    got = _inv(firm, ["floor_finish.unspecified_finish"])
    assert got == {f"R{i}": "covered" for i in range(1, 7)}


def test_t4_names_other_reads_the_element_dictionary():
    g = "floor_finish.unspecified_finish"
    assert S.names_other(g, "Skirting decoration", NODES)
    assert S.names_other(g, "Ply overlay", NODES)
    assert not S.names_other(g, "Carpet to bedrooms", NODES)
    assert not S.names_other(g, "Floor finishes", NODES)


def test_t4_house_unnamed_lines_naming_another_item_leave_the_general_row():
    firm = _firm([("Carpet to bedrooms", 40.0, "m2", "3.2.1"), ("Floor finishes generally", 5.0, "m2", "3.2.1"),
                  ("Skirting decoration", 14.0, "m2", "3.2.1")])
    h = _house(firm, [("floor_finish.unspecified_finish", 46.0)])
    assert _bands(h) == {"3.2|m2|unspecified_finish": ("b10", 46.0, 45.0), "3.2|m2|*": ("not_found", 0.0, 14.0)}
