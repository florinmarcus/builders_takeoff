"""Golden bug W1.63 B (tech-golden.md, golden bug register; ADR 0066): one drawn consumer unit held by two nodes of
the inventory (power.consumer_unit_nr 5.8.2 and mains_dist.consumer_unit_nr 5.8.1); F-007 ours 2, drawn 1. The
inventory keeps one and makes the other a question 'counted in'; a frozen inventory with both listed fails its check.
Node ids and the real dictionary only: no firm's text, no model."""
import copy

from extract import dictionary as DI
from extract import keyset as K
from tests.test_keyset import _good, job  # noqa: F401  (the fixture)

DIC = DI.load()


def _cu(i, node, el, storeys, building="B1"):
    return {"id": i, "node": node, "group": "5.8", "element": el,
            "type": {"status": "to_confirm", "codes": [], "rung": None}, "locator": None, "buildings": [building],
            "storeys": storeys, "rows": [], "outcome": "listed", "flags": [], "unit": "nr"}


def _box():
    """A box house's services: one consumer unit drawn on the ground floor plan, listed on both nodes."""
    return {"entries": [_cu("cu1", "power.consumer_unit_nr", "5.8.2", ["gf"]),
                        _cu("cu2", "mains_dist.consumer_unit_nr", "5.8.1", ["all"]),
                        _cu("s1", "power.twin_socket_nr", "5.8.2", ["gf"])], "questions": []}


def test_w163_one_consumer_unit_on_two_nodes_is_one_item_counted_twice():
    ks = _box()
    assert [(c["keep"], c["drop"]) for c in K.conflicts(ks, DIC)] == [("cu2", "cu1")]      # old code: none
    done = K.resolve_conflicts(ks, DIC)
    assert [c["drop"] for c in done] == ["cu1"]
    cu1 = ks["entries"][0]
    assert cu1["outcome"] == "question" and cu1["counted_in"] == "cu2"
    assert ks["questions"][0]["entry"] == "cu1" and ks["questions"][0]["text"].startswith(
        "counted in cu2 (mains_dist.consumer_unit_nr)? Both name consumer unit at the same building")
    listed = [e["node"] for e in ks["entries"] if e["outcome"] == "listed"]
    assert listed.count("mains_dist.consumer_unit_nr") + listed.count("power.consumer_unit_nr") == 1
    assert K.twins(ks, DIC) == [] and K.resolve_conflicts(ks, DIC) == []                         # once only


def test_w163_two_buildings_or_two_storeys_are_two_consumer_units():
    ks = _box()
    ks["entries"][1]["buildings"] = ["B2"]                       # a garage's own board
    assert K.twins(ks, DIC) == []
    ks = _box()
    ks["entries"][1]["storeys"] = ["ff"]
    assert K.twins(ks, DIC) == []


def test_w163_check_refuses_an_inventory_with_both_listed(job):  # noqa: F811
    _, inp = job
    dic = copy.deepcopy(DIC)
    ks = _good()
    ks["entries"] += _box()["entries"][:2]
    probs = K.check_keyset(ks, dic, inp["rows"], inp["texts"])
    assert any(p.startswith("cu1: one consumer unit on two nodes, listed in cu2 too") for p in probs), probs
