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
