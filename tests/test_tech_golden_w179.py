"""Technical golden set, W1.79: the stage score's ruler (ADR 0084, ADR 0066; tech-golden.md, golden bug register).

Invented houses shaped like the bugs the first real stage score showed on F-007 and F-002. Node ids from the data
dictionary, numbers and our own words only: no firm text, no model. Each case fails on the W1.72 code.

S1  inventory coverage matched the NRM code and unit only, not the item (a DPC covered a strip foundation)
S2  house: a layer summed with its whole (a stud partition with its insulation, a floor with its board)
S3  house: routing by the firm text: a compound word ('brickwork'), a whole ceiling against a layer, a room phrase
S4  draft: count once with or without the judge's pull, a flag, off by default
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
    """An inventory listing each node once, in its dictionary unit."""
    return {"entries": [{"id": f"e{i + 1}", "node": n, "unit": NODES[n]["unit"], "outcome": "listed"}
                        for i, n in enumerate(nodes)]}


def _house(firm, figures):
    """figures: (node, value). The house's quantities, each on its own inventory entry."""
    ks = _ks([n for n, _ in figures])
    hs = {"quantities": [{"id": f"e{i + 1}.q1", "entry": f"e{i + 1}", "value": v} for i, (_, v) in enumerate(figures)]}
    return S.house(firm, S.house_quantities(hs, ks, NODES))


def _bands(h):
    return {S.row_key(r): (r["band"], r["ours"], r["firm"]) for r in h["rows"]}


# ------------------------------------------------------------------------------------- S1: inventory needs the item
def test_s1_coverage_needs_the_item_not_only_code_and_unit():
    firm = _firm([("Concrete strip foundations", 77.0, "m", "1.1.1"),       # ours: a DPC on fnd.dpc_m, 1.1.1 m
                  ("Softwood skirting, painted", 60.0, "m", "3.2.1"),       # ours: carpet, 3.2.1 m2
                  ("Lead abutment flashing", 4.0, "m", "2.3.2"),            # ours: ridge and hip, 2.3.2 m
                  ("Ceramic floor tiling", 20.0, "m2", "3.2.1"),            # ours: vinyl, 3.2.1 m2
                  ("Damp proof course", 70.0, "m", "1.1.1"),                # control: the DPC is named
                  ("Vinyl sheet flooring", 30.0, "m2", "3.2.1")])           # control: vinyl is named
    ks = _ks(["fnd.dpc_m", "floor_finish.carpet_finish", "roof_cover.ridge_hip_m", "floor_finish.vinyl_finish"])
    st = {r: v["status"] for r, v in S.inventory(firm, ks, NODES)["refs"].items()}
    assert st == {"R1": "missing", "R2": "missing", "R3": "missing", "R4": "missing", "R5": "covered",
                  "R6": "covered"}


def test_s1_a_third_level_alone_is_not_another_item():
    """Firm 3.3.2 (the judge's tag), ours ceiling.unspecified_finish (3.3.1): one element, the item named: covered.
    The judge's pull reads one item across the sub-codes of one element; the draft scores this pair within 10%."""
    firm = _firm([("Plasterboard and skim to ceilings", 231.62, "m2", "3.3.2"),
                  ("Plasterboard and skim to ceilings", 231.62, "m2", "3.2.1")])     # another element: missing
    st = {r: v["status"] for r, v in S.inventory(firm, _ks(["ceiling.unspecified_finish"]), NODES)["refs"].items()}
    assert st == {"R1": "covered", "R2": "missing"}


# ---------------------------------------------------------------------------------- S2: layers never summed whole
def test_s2_a_stud_partition_and_its_insulation_are_not_one_total():
    firm = _firm([("Timber stud partitions, insulated", 88.0, "m2", "2.7.1"),
                  ("Dense blockwork, 100 mm", 30.0, "m2", "2.7.1")])
    h = _house(firm, [("int_wall.stud_partition", 90.0), ("int_wall.stud_partition_insulation", 90.0),
                      ("int_wall.block", 31.0)])
    assert _bands(h) == {"2.7|m2|stud_partition": ("b10", 90.0, 88.0), "2.7|m2|block": ("b10", 31.0, 30.0)}
    assert [S.row_key(r) for r in h["ours_only"]] == ["2.7|m2|stud_partition_insulation"]


def test_s2_a_floor_and_its_board_are_not_one_total():
    firm = _firm([("Upper floor construction", 52.0, "m2", "2.2.1")])
    h = _house(firm, [("upper_floor.softwood_joist", 50.0), ("upper_floor.chipboard_board", 50.0)])
    assert _bands(h) == {"2.2|m2|*": ("b10", 50.0, 52.0)}
    assert [S.row_key(r) for r in h["ours_only"]] == ["2.2|m2|chipboard_board"]


def test_s2_layer_of_reads_the_dictionary_and_the_stem():
    q = lambda node, rank=0: {"node": node, "rank": rank}
    cell = [q("int_wall.stud_partition"), q("int_wall.stud_partition_insulation", 4), q("int_wall.block")]
    assert [S.layer_of(x, cell) for x in cell] == [False, True, False]
    stem_only = [q("x.stud_partition"), q("x.stud_partition_lining")]           # both whole in the dictionary
    assert [S.layer_of(x, stem_only) for x in stem_only] == [False, True]
    finishes = [q("floor_finish.vinyl_finish", 1), q("floor_finish.carpet_finish", 1)]   # rooms, not layers
    assert [S.layer_of(x, finishes) for x in finishes] == [False, False]


def test_s2_an_unknown_layer_is_refused_never_read_as_whole():
    nodes = NODES | {"int_wall.stud_partition_insulation": NODES["int_wall.stud_partition_insulation"]
                     | {"layer": "insulatoin"}}
    hs = {"quantities": [{"id": "e1.q1", "entry": "e1", "value": 90.0}]}
    with pytest.raises(S.StageError, match="insulatoin"):
        S.house_quantities(hs, _ks(["int_wall.stud_partition_insulation"]), nodes)


# ------------------------------------------------------------------------------------ S3: routing by the firm text
def test_s3_a_compound_word_names_its_item():
    firm = _firm([("Facing brickwork outer leaf", 98.0, "m2", "2.5.1"),
                  ("Blockwork inner leaf", 102.0, "m2", "2.5.1")])
    h = _house(firm, [("ext_wall.brick", 100.0), ("ext_wall.block", 100.0), ("ext_wall.cavity_insulation", 100.0)])
    assert _bands(h) == {"2.5|m2|brick": ("b10", 100.0, 98.0), "2.5|m2|block": ("b10", 100.0, 102.0)}
    assert [S.row_key(r) for r in h["ours_only"]] == ["2.5|m2|cavity_insulation"]


def test_s3_a_whole_ceiling_line_goes_to_the_whole_not_its_layer():
    firm = _firm([("Plasterboard and skim to ceilings", 231.62, "m2", "3.3.2")])
    h = _house(firm, [("ceiling.unspecified_finish", 226.94), ("ceiling.plasterboard_board", 12.0)])
    assert _bands(h) == {"3.3|m2|unspecified_finish": ("b10", 226.94, 231.62)}
    assert [S.row_key(r) for r in h["ours_only"]] == ["3.3|m2|plasterboard_board"]


def test_s3_a_room_phrase_names_no_item_and_whb_is_a_basin():
    firm = _firm([("Bath room: WHB with pedestal", 3.0, "nr", "5.1.1"), ("Steel bath", 1.0, "nr", "5.1.1")])
    h = _house(firm, [("sanitary.basin_nr", 3.0), ("sanitary.bath_nr", 1.0)])
    assert _bands(h) == {"5.1|nr|basin": ("b10", 3.0, 3.0), "5.1|nr|bath": ("b10", 1.0, 1.0)}


def test_s3_in_doubt_the_rest_row():
    """Two wholes named (or none): the rest row, as before. 'Bathroom' is one word: no bath, no compound."""
    assert not S.item_named("sanitary.bath_nr", "Bathroom floor", NODES)
    assert not S.item_named("wall_finish.plaster_skim", "Plasterboard", NODES)
    firm = _firm([("Brick and block cavity wall", 200.0, "m2", "2.5.1")])
    h = _house(firm, [("ext_wall.brick", 100.0), ("ext_wall.block", 100.0)])
    assert _bands(h) == {"2.5|m2|*": ("b10", 200.0, 200.0)}


# ------------------------------------------------------------------------------------- S4: the draft's pull, a flag
def test_s4_pull_is_a_flag_off_by_default(tmp_path, monkeypatch):
    from evals import judge_flow as F
    from evals import money_right as M
    seen = []
    monkeypatch.setattr(M, "regroup", lambda g, jd, once=False, pull=False: seen.append(pull) or ([], {}))
    jd = tmp_path / "F-900"
    (jd / "plain").mkdir(parents=True)
    (jd / "plain" / F.OUT_FILE).write_text("{}")
    firm = _firm([("Steel bath", 1.0, "nr", "5.1.1")])
    assert S.draft(tmp_path, jd, firm)["pull"] is False
    assert S.draft(tmp_path, jd, firm, pull=True)["pull"] is True
    assert seen == [False, True]
