"""Golden bug W1.98 (tech-golden.md, golden bug register; ADR 0066), F-012 inventory cause G: the two-layer rule
(E52) turned a wall finish board into a question "counted in" the stud partition board, though the finish was a
lining on block walls (dry-lining). The lining was never listed. Real inventory shape: the finish cites the same
detail as the external block and brick walls; a second finish from a spec item names no wall, beside internal
block walls. Invented job, node ids and numbers only: no firm's text, no model.

The fix (keyset.on_other_walls): the finish joins the partition's board only when it lies on the same stud walls;
otherwise both stay listed. Controls: the F-008 shape (no masonry wall, the finish joins) and a finish sharing the
partition's wall type code, or naming the partition, beside block walls (joins).
"""
import copy
import json

import pytest

from extract import keyset as K

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))


def _e(i, node, storeys=("gf", "ff"), page=None, label=None, codes=(), loc=None):
    n = K.dict_nodes(DIC)[node]
    return {"id": i, "node": node, "group": n["element"].rsplit(".", 1)[0], "element": n["element"],
            "type": {"status": "confirmed", "codes": list(codes), "rung": "detail_title" if page else None,
                     "page": page, "label": label},
            "locator": {"page": loc[0], "what": "detail", "label": loc[1]} if loc else None,
            "buildings": ["B1"], "storeys": list(storeys), "rooms": [], "rows": [], "outcome": "listed",
            "flags": [], "unit": "m2"}


def _studs():
    return [_e("p1", "int_wall.stud_partition", page="T03", label="WT-1", codes=["WT-1"]),
            _e("p2", "int_wall.stud_partition_board", page="T03", label="WT-1", codes=["WT-1"])]


def _blocks():
    """The F-012 shape: a cavity wall (brick, block) drawn on detail D1, internal block walls from a spec item."""
    return [_e("x1", "ext_wall.brick", page="T01", label="D1", loc=("T01", "D1")),
            _e("x2", "ext_wall.block", page="T01", label="D1", loc=("T01", "D1")),
            _e("x3", "int_wall.block", page="S10", label="Blockwork type 1")]


def _pairs(ks):
    return [(c["keep"], c["drop"]) for c in K.conflicts(ks, DIC)]


def test_w198_a_lining_on_the_block_walls_detail_stays_listed():
    """Old code: ('p2', 'f1') and ('p2', 'f2'), both finishes counted in the partition board."""
    ks = {"entries": _studs() + _blocks() + [
        _e("f1", "wall_finish.plasterboard_finish", page="T01", label="D1", loc=("T01", "D1")),   # cites D1
        _e("f2", "wall_finish.plasterboard_board", storeys=("all",), page="S20", label="Board backing")]}
    assert _pairs(ks) == []
    assert K.resolve_conflicts(ks, DIC) == []
    assert {e["id"]: e["outcome"] for e in ks["entries"]}["f1"] == "listed"


def test_w198_a_finish_naming_masonry_stays_listed_even_without_block_walls():
    ks = {"entries": _studs() + [_e("f1", "wall_finish.plasterboard_finish", page="T05", label="Dry lining")]}
    assert _pairs(ks) == []


def test_w198_control_the_f008_shape_still_joins():
    """No masonry wall in the building: the only internal walls are the studs; the finish is their board."""
    ks = {"entries": _studs() + [_e("f1", "wall_finish.plasterboard_finish", page="T07", label="Detail 12")]}
    assert _pairs(ks) == [("p2", "f1")]
    done = K.resolve_conflicts(ks, DIC)
    f1 = next(e for e in ks["entries"] if e["id"] == "f1")
    assert [c["drop"] for c in done] == ["f1"] and f1["outcome"] == "question" and f1["counted_in"] == "p2"


@pytest.mark.parametrize("how", ["code", "place", "words"])
def test_w198_control_a_finish_on_the_same_studs_joins_beside_block_walls(how):
    f = _e("f1", "wall_finish.plasterboard_finish", page="T09", label="Finish")
    if how == "code":
        f["type"]["codes"] = ["WT-1"]                                     # the partition's wall type code
    elif how == "place":
        f["type"]["page"], f["type"]["label"] = "T03", "WT-1"             # the partition's own detail
    else:
        f["type"]["label"] = "Board to stud partitions"
    ks = {"entries": _studs() + _blocks() + [f]}
    assert _pairs(ks) == [("p2", "f1")]


def test_w198_block_walls_on_other_storeys_or_buildings_do_not_split():
    blocks = copy.deepcopy(_blocks())[2:]
    blocks[0]["storeys"] = ["sf"]
    ks = {"entries": _studs() + blocks + [_e("f1", "wall_finish.plasterboard_finish", page="T07", label="D12")]}
    assert _pairs(ks) == [("p2", "f1")]
    blocks[0]["storeys"], blocks[0]["buildings"] = ["gf"], ["B2"]
    assert _pairs(ks) == [("p2", "f1")]


def _frozen_old(extra):
    """An inventory frozen under the old rule: the finish a question counted in the partition board."""
    ks = {"entries": _studs() + extra, "questions": [
        {"id": "q1", "entry": "x3", "node": "int_wall.block", "kind": "locator", "page": "S10", "text": "where?"}]}
    f = next(e for e in ks["entries"] if e["id"] == "f1")
    f["outcome"], f["counted_in"] = "question", "p2"
    ks["questions"].append({"id": "q2", "entry": "f1", "node": f["node"], "kind": "other", "page": None,
                            "text": "counted in p2 (int_wall.stud_partition_board)? Both name board at the "
                                    "wall_lining, storeys ['all']; kept p2, this one is not measured unless you say "
                                    "it is apart"})
    return ks


def test_w198_the_conflicts_rebuild_lists_again_a_drop_the_rule_no_longer_makes():
    ks = _frozen_old(_blocks() + [_e("f1", "wall_finish.plasterboard_board", storeys=("all",), page="S20",
                                     label="Board backing")])
    fn, _ = K.REBUILDS["conflicts"]
    assert fn(ks, DIC) == ["f1"]                                          # old code: [] (stays counted in p2)
    f1 = next(e for e in ks["entries"] if e["id"] == "f1")
    assert f1["outcome"] == "listed" and "counted_in" not in f1
    assert [(q["id"], q["entry"], q["kind"]) for q in ks["questions"]] == [("q1", "x3", "locator"),
                                                                            ("q2", "f1", "locator")]
    assert fn(ks, DIC) == []                                              # once only


def test_w198_control_a_drop_the_rule_still_makes_stays_counted_in():
    ks = _frozen_old([_e("f1", "wall_finish.plasterboard_finish", page="T07", label="D12")])
    before = json.dumps(ks, sort_keys=True)
    fn, _ = K.REBUILDS["conflicts"]
    assert fn(ks, DIC) == [] and json.dumps(ks, sort_keys=True) == before
