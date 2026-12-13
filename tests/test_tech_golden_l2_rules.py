"""Technical golden set, level 2: one case per key set rebuild rule, on the invented job T-L2 (tech-golden.md).

Each case builds the canned key set (an edit planted where the rule needs one), freezes it, runs the rules named
through `keyset.rebuild` (the change log path a real job takes), and asserts the exact entries. No model.
"""
import json

import pytest

from extract import keyset as KS
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]


def _run(tmp, rules, edit=None, after_freeze=None):
    out = T.scan(tmp)
    # one canned whole answer, so the one-call prompt (v1): a line added after freeze then meets the rule. The split
    # first round (v2) drops a general entry with a typed twin at build: tests/test_split_calls.py
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0,
                            prompt=KS.PROMPT_V1)
    f = KS.freeze(KS.run_folder(out, T.DIC, KS.PROMPT_V1), ks, probs)
    if after_freeze:
        after_freeze(out)
    for rule in rules:
        assert KS.rebuild(out, f.parent, T.DIC, rule) == 0, rule
    return json.loads(f.read_text(encoding="utf-8"))


def _doors(ks):
    return sorted((e["node"], e["rows"], e["type"].get("mark"), e["type"].get("codes"), e.get("expect_count"))
                  for e in ks["entries"] if e["node"].startswith("int_door."))


def test_l2_pertype_one_entry_per_door_type_named_by_its_mark(tmp_path):
    """The door schedule's mark column is headed "Door Ref": the mark, not a type. Types by size and rating: room
    doors 726 (1D07) and 826 (D01, D04); fire doors 826 FD30 (D02, D06); cupboards 626 (D03, D05). P141."""
    ks = _run(tmp_path, ("rung5", "pertype"))
    assert _doors(ks) == [
        ("int_door.cupboard_or_store_none", ["sch1.r4", "sch1.r6"], None, ["D03", "D05"], 2),
        ("int_door.room_fd30", ["sch1.r3", "sch1.r7"], None, ["D02", "D06"], 2),
        ("int_door.room_none", ["sch1.r1"], "1D07", ["1D07"], 1),
        ("int_door.room_none", ["sch1.r2", "sch1.r5"], "D01", ["D01", "D04"], 2)]


def _usual(a, i, node):
    e = T.entry([i, node, ["gf"], "usual", None, None, [], None])
    e["outcome"] = "question"
    a["entries"].append(e)
    a["questions"].append({"id": f"q{i}", "entry": i, "node": node, "kind": "other", "q": "a usual item?",
                           "text": "a usual item?"})


def test_l2_named_a_usual_item_is_one_nothing_names(tmp_path):
    """Rule `named` (E80): two usual items frozen; a notes line then names the manifold (head noun and a qualifier).
    It is listed again, citing that page, type to confirm, with type and locator questions; the fire seal, named
    nowhere, stays a usual question."""
    def edit(a):
        _usual(a, "e21", "heating.ufh_manifold_nr")
        _usual(a, "e22", "int_door.fire_seal_m")

    def note(out):
        p = out / "transcripts" / "P002.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "## Notes\nnone", "## Notes\n- Underfloor heating manifold in the utility cupboard"), encoding="utf-8")
    ks = _run(tmp_path, ("named",), edit, note)
    e = {x["id"]: x for x in ks["entries"]}
    assert (e["e21"]["outcome"], e["e21"]["page"], e["e21"]["type"]["rung"], e["e21"]["type"]["status"]) == \
           ("listed", "P002", "plan_label", "to_confirm")
    assert (e["e22"]["outcome"], e["e22"]["type"]["rung"]) == ("question", "usual")
    assert sorted((q["entry"], q["kind"]) for q in ks["questions"] if q["entry"] in ("e21", "e22")) == \
           [("e21", "locator"), ("e21", "type"), ("e22", "other")]


def test_l2_legendnr_a_legend_row_counts_symbols_on_an_nr_node(tmp_path):
    """Rule `legendnr` (E80): the downlight legend row planted on an item node (strip lighting, one sum). It moves
    to the downlight nr node; the item entry is retired into it (a question, counted_in)."""
    def edit(a):
        e = next(x for x in a["entries"] if x["id"] == "e6")
        e.update({"node": "lighting.strip_item", "unit": "item",
                  "legend": [{"row": "sch2.r4", "item": 1, "symbol": "", "text": "Downlight"}]})
        e["type"].update({"rung": "legend", "axes": dict(T.NODES["lighting.strip_item"]["type"])})
    ks = _run(tmp_path, ("legendnr",), edit)
    e = {x["id"]: x for x in ks["entries"]}
    assert (e["e6"]["outcome"], e["e6"]["counted_in"], e["e6"].get("legend")) == ("question", "e21", None)
    assert (e["e21"]["node"], e["e21"]["outcome"], [x["row"] for x in e["e21"]["legend"]]) == \
           ("lighting.downlight_nr", "listed", ["sch2.r4"])


def test_l2_finishrows_a_setting_out_row_is_not_ours(tmp_path):
    """Rule `finishrows` (E64): a finish schedule row that is no work (a setting-out datum) held by the catch-all
    goes to rows_not_ours with its reason; the catch-all, left with no rows, becomes a question. check_keyset
    still passes (the row is used once, as not ours)."""
    def pre(out):
        p = out / "transcripts" / "P006.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            '"Plasterboard and skim"]]', '"Plasterboard and skim"], ["Datum", "Ground", "Setting out datum, see '
                                         'drawing", "", ""]]'), encoding="utf-8")

    def edit(a):
        a["entries"].append(T.entry(["e21", "3.2.other", ["gf"], "schedule_column", "P006", "Datum", ["sch3.r5"]]))
    out = T.scan(tmp_path)
    pre(out)
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0)
    f = KS.freeze(KS.run_folder(out, T.DIC), ks, probs)
    assert KS.rebuild(out, f.parent, T.DIC, "finishrows") == 0
    ks = json.loads(f.read_text(encoding="utf-8"))
    assert ks["rows_not_ours"] == [{"row": "sch3.r5", "reason": "no work: a key or a setting-out mark on the "
                                                                "finishes schedule"}]
    assert [(e["outcome"], e["rows"]) for e in ks["entries"] if e["id"] == "e21"] == [("question", [])]


def test_l2_also_a_second_unit_where_the_drawings_give_it(tmp_path):
    """Rule `also` (E62): an entry on a node with also_units takes a second quantity where the drawings give it:
    windows (m2) counted too, drawn on the elevation; walls and partitions measured in m too, drawn to scale. A
    node with no also_units (doors, WC) takes none."""
    ks = _run(tmp_path, ("also",))
    got = {e["node"]: [(x["unit"], x["count"]) for x in e["also"]] for e in ks["entries"] if e.get("also")}
    assert got == {"ext_wall.brick": [("m", None)], "roof_cover.clay_tile": [("nr", None)],
                   "ext_window.pvcu_m2": [("nr", None)], "int_wall.stud_partition": [("m", None)]}


def test_l2_check_refuses_a_usual_item_a_line_names(tmp_path):
    """check_keyset (E80): a usual question on a node a notes line names fails the build, by name; never frozen."""
    out = T.scan(tmp_path)
    p = out / "transcripts" / "P002.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "## Notes\nnone", "## Notes\n- Underfloor heating manifold in the utility cupboard"), encoding="utf-8")
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(lambda a: _usual(a, "e21", "heating.ufh_manifold_nr"))),
                            T.DIC, "canned", retries=0)
    assert probs == ["e21: usual, but a line on P002 names heating.ufh_manifold_nr: listed, citing that page"]
    with pytest.raises(ValueError):
        KS.freeze(KS.run_folder(out, T.DIC), ks, probs)


def test_l2_typewords_a_general_entry_takes_the_type_a_line_prints(tmp_path):
    """P142 (rule `typewords`): the model put the external wall and the roof covering on general nodes. A notes line
    names the wall and both leaves. The brick leaf already has its entry, so the general entry moves to the
    block node only. A note is no rung (N4), so the type stays to confirm, its question quoting the note. Nothing
    prints the roof covering: it stays general, with its type question."""
    def edit(a):
        a["entries"] += [T.entry(["e30", "ext_wall.general_m2", ["gf"], "plan_label", "P002", "First floor plan", []]),
                         T.entry(["e31", "roof_cover.unspecified_m2", ["roof"], "plan_label", "P002",
                                  "First floor plan", []])]

    def note(out):
        p = out / "transcripts" / "P002.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "## Notes\nnone", "## Notes\n- External walls: cavity wall, facing brick outer leaf, block inner leaf."),
            encoding="utf-8")
    ks = _run(tmp_path, ("typewords",), edit, note)
    mine = [e for e in ks["entries"] if e["node"].startswith(("ext_wall.", "roof_cover."))]
    assert sorted((e["node"], e["type"]["status"]) for e in mine) == [
        ("ext_wall.block", "to_confirm"), ("ext_wall.brick", "confirmed"), ("roof_cover.clay_tile", "confirmed"),
        ("roof_cover.unspecified_m2", "to_confirm")]
    asked = {q["node"]: q["text"] for q in ks["questions"] if q.get("kind") == "type"
             and q["node"].startswith(("ext_wall.", "roof_cover."))}
    assert sorted(asked) == ["ext_wall.block", "roof_cover.unspecified_m2"]
    assert "facing brick outer leaf, block inner leaf" in asked["ext_wall.block"]
    assert "The documents do not say" in asked["roof_cover.unspecified_m2"]


def test_l2_typewords_a_label_confirms_the_type(tmp_path):
    """P142: the same words as a printed label (## Tags and labels) are a rung: the type is confirmed, plan_label."""
    def edit(a):
        a["entries"].append(T.entry(["e30", "ext_wall.general_m2", ["gf"], "plan_label", "P002",
                                     "First floor plan", []]))

    def label(out):
        p = out / "transcripts" / "P002.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "- Stud partition", "- Stud partition\n- External wall: block inner leaf"), encoding="utf-8")
    ks = _run(tmp_path, ("typewords",), edit, label)
    assert [(e["node"], e["type"]["status"], e["type"]["rung"], e["type"]["label"]) for e in ks["entries"]
            if e["node"] == "ext_wall.block"] == [("ext_wall.block", "confirmed", "plan_label",
                                                   "External wall: block inner leaf")]


def test_l2_finish_rules_leave_an_outside_row_on_site(tmp_path):
    """Rules `rung5` and `finishrows` (E90, F-011): the key set may call a schedule with outside rows `finish` (F-011's
    split key set did). A paving row held by the site catch-all (8.2.other) stays there: no floor finish entry on
    `site`, so check_keyset passes and both rules apply."""
    def pre(out):
        p = out / "transcripts" / "P006.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            '"Plasterboard and skim"]]', '"Plasterboard and skim"], ["Patio", "External", "Concrete block paving", '
                                         '"", ""]]'), encoding="utf-8")

    def edit(a):
        a["entries"].append(T.entry(["e21", "8.2.other", ["all"], "schedule_column", "P006", "Patio", ["sch3.r5"]])
                            | {"buildings": ["site"]})
    out = T.scan(tmp_path)
    pre(out)
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0,
                            prompt=KS.PROMPT_V1)
    assert probs == []
    f = KS.freeze(KS.run_folder(out, T.DIC, KS.PROMPT_V1), ks, probs)
    for rule in ("rung5", "finishrows"):
        assert KS.rebuild(out, f.parent, T.DIC, rule) == 0, rule
    ks = json.loads(f.read_text(encoding="utf-8"))
    assert [(e["node"], e["buildings"], e["rows"]) for e in ks["entries"] if "sch3.r5" in e["rows"]] == \
           [("8.2.other", ["site"], ["sch3.r5"])]
    assert not [e for e in ks["entries"] if e["group"].startswith("3.") and "site" in e["buildings"]]
