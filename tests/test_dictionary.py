"""Dictionary v2 (W1.34, ADR 0057, dictionary/build.md): schema, merges and text leak, on made-up words; the real
dictionary.v2.json passes its schema and keys.py reads its enums from it. No firm text here."""
import copy

from extract import dictbuild as B
from extract import dictionary as DI
from extract import keys as KY

MINI = {"schema": "dictionary.v2", "enums": B.enums(), "groups": [
    {"nrm": "2.8", "name": "internal doors", "other": "2.8.other", "elements": [
        {"nrm": "2.8.1", "name": "internal doors", "axes": ["location", "fire"],
         "types": [{"location": "room", "fire": "none"}, {"location": "any", "fire": "any"}],
         "nodes": [
             {"id": "int_door.room_none", "type": {"location": "room", "fire": "none"}, "layer": "whole", "unit": "nr",
              "faces": "opening", "measured_at": "storey", "line_at": "building", "what": "room door set, each"},
             {"id": "int_door.trim_m", "type": {"location": "any", "fire": "any"}, "layer": "finish", "unit": "m",
              "faces": "opening", "measured_at": "storey", "line_at": "building", "what": "trim around openings"}]}]}]}


def test_schema_passes_and_names_what_is_wrong():
    assert DI.check_schema(MINI) == []
    bad = copy.deepcopy(MINI)
    n = bad["groups"][0]["elements"][0]["nodes"][0]
    n["unit"], n["type"] = "each", {"location": "hall", "fire": "none"}
    errs = DI.check_schema(bad)
    assert any("unit 'each'" in e for e in errs) and any("location 'hall'" in e for e in errs)


def test_merge_keeps_one_element_and_one_unit():
    lines = {"a": {"code": "2.8.1", "unit": "nr"}, "b": {"code": "2.8.1", "unit": "m2"},
             "c": {"code": "2.6.2", "unit": "nr"}, "d": {"code": "2.8", "unit": "m"}, "e": {"code": "3.1.1", "unit": "m2"}}
    placed = {"a": "int_door.room_none", "b": "int_door.room_none", "c": "int_door.room_none",
              "d": "int_door.trim_m", "e": "2.8.other"}
    errs = DI.check_merges(MINI, placed, lines)
    assert [e.split(":")[0] for e in errs] == ["b", "c", "e"]


def test_text_leak_blocks_a_product_word():
    firm = ["Supply and fit Zorbex door set to bedroom", "door trim to openings"]
    common = {"door", "set", "room", "each", "trim", "around", "openings", "int", "none", "any", "internal", "doors",
              "whole", "finish", "m"}
    assert DI.check_text_leak(MINI, firm, common) == []
    bad = copy.deepcopy(MINI)
    bad["groups"][0]["elements"][0]["nodes"][0]["what"] = "zorbex door set, each"
    assert DI.check_text_leak(bad, firm, common) == ["int_door.room_none: 'zorbex'"]


def test_real_dictionary_v2_passes_and_keys_reads_it():
    dic = DI.load()
    assert DI.check_schema(dic) == []
    assert KY.DICTIONARY == DI.DICTIONARY
    assert KY.UNITS == tuple(dic["enums"]["units"]) and "item" in KY.UNITS and KY.STOREYS[-1] == "all"
    assert KY.KEYSET_OUTCOMES == ("listed", "question", "not_on_job") and KY.HOUSE_OUTCOMES == ("measured", "question")
    ns = DI.nodes(dic)
    assert len(ns) > 100 and all(n["element"].startswith(n["group"] + ".") for n in ns)
    assert {"9.other", "2.8.other"} <= DI.ids(dic)
    words = DI.common_words()
    assert words and all(w == w.lower() and " " not in w for w in words)


def test_coverage_places_on_frozen_nodes_only(tmp_path):
    """The holdout check (extract/dictcover.py): a placement on a node of another unit, or on a node the dictionary
    does not have, falls to other; prelims never reach the model; the dictionary is not changed."""
    import json

    from extract import dictcover as C
    union = [{"uid": "X:f0", "job": "X", "side": "firm", "code": "2.8.1", "kind": None, "unit": "nr", "text": "door a"},
             {"uid": "X:f1", "job": "X", "side": "firm", "code": "2.8.1", "kind": None, "unit": "m2", "text": "door b"},
             {"uid": "X:f2", "job": "X", "side": "firm", "code": "2.8.1", "kind": None, "unit": "nr", "text": "door c"},
             {"uid": "X:f3", "job": "X", "side": "firm", "code": "9.2.1", "kind": None, "unit": "week", "text": "site"}]
    calls = []

    def call(prompt):
        calls.append(prompt)
        return json.dumps({"nodes": [{"id": "int_door.new_nr"}], "assign": {
            "0": "int_door.room_none", "1": "int_door.room_none", "2": "int_door.new_nr"}}), 0.0, 0.0
    before = json.dumps(MINI, sort_keys=True)
    by = C.place(MINI, union, tmp_path, call, 150, 1)
    assert by == {"X:f0": "int_door.room_none", "X:f1": "2.8.other", "X:f2": "2.8.other", "X:f3": "9.2.other"}
    assert len(calls) == 1 and json.dumps(MINI, sort_keys=True) == before
    cov, others = C.report(union, by)
    assert cov["X"]["counted"] == 3 and cov["X"]["on_a_node"] == 1 and others == {"X": {"2.8.1": 2}}


def test_every_card_element_has_a_general_node():
    """v2.1 (extract/dictgeneral.py): each NRM 1 element of the cards and the map, groups 9 to 13 aside, has a general
    node of type 'unspecified' in the card's unit and in 'item'; running it again adds nothing."""
    from extract import dictgeneral as G
    dic = DI.load()
    assert dic.get("version") in ("2.1", "2.2", "2.3", "2.4", "2.5", "2.6", "2.7")
    els = {e["nrm"]: e for g in dic["groups"] for e in g["elements"]}
    for code, c in G.cards().items():
        if B.NO_NODES.match(code):
            continue
        e = els[code]
        typ = {ax: "unspecified" for ax in e["axes"]}
        units = {n["unit"] for n in e["nodes"] if n["type"] == typ}
        assert "item" in units and (c["unit"] is None or c["unit"] in units), code
    again, added = G.add_general(dic)
    assert added == {} and DI.check_schema(again) == []
