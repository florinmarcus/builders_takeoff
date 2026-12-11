"""Quantities by group (P131): groups parsed strictly, totals compared per unit, saved groups reused."""
import json

from evals import qty_groups as Q


def _f(ref, code, unit, qty, text="x"):
    return {"ref": ref, "code": code, "unit": unit, "quantity": qty, "description": text}


FIRM = [_f("R1", "2.5.1", "m2", 10, "kitchen tiles"), _f("R2", "2.5.1", "m2", 5, "wc tiles"),
        _f("R3", "2.8.1", "nr", 4, "internal doors")]
OURS = [_f("R10", "2.5.1", "m2", 15.2, "floor tiles"), _f("R11", "2.8.1", "nr", 3, "door type A"),
        _f("R12", "2.8.1", "nr", 3, "door type B")]


def test_parse_drops_unknown_reused_and_one_sided():
    text = json.dumps({"groups": [{"firm": ["R1", "R9"], "ours": ["R10"]}, {"firm": ["R1"], "ours": ["R11"]},
                                  {"firm": ["R2"], "ours": []}]})
    assert Q.parse(text, {"R1", "R2"}, {"R10", "R11"}) == [{"firm": ["R1"], "ours": ["R10"]}]


def test_totals_compare_splits_on_both_sides():
    made = {"2.5": {"sig": "a", "groups": [{"firm": ["R1", "R2"], "ours": ["R10"]}]},
            "2.8": {"sig": "b", "groups": [{"firm": ["R3"], "ours": ["R11", "R12"]}]}}
    res = Q.compare(FIRM, OURS, made)
    assert res["counts"]["within tolerance"] == 1          # 15.2 against 15 m2: within 5%
    assert res["counts"]["too high"] == 1                  # 6 doors against 4
    assert res["firm_lines_compared"] == 3


def test_item_only_group_is_not_comparable():
    firm = [_f("R1", "2.5.1", "item", 1)]
    ours = [_f("R10", "2.5.1", "item", 1)]
    res = Q.compare(firm, ours, {"2.5": {"sig": "a", "groups": [{"firm": ["R1"], "ours": ["R10"]}]}})
    assert res["counts"]["not comparable"] == 1 and res["compared"] == 0


def test_saved_groups_reused_new_group_asked_once():
    calls = []

    def call(text):
        calls.append(text)
        return json.dumps({"groups": [{"firm": ["R3"], "ours": ["R11", "R12"]}]}), 0.01
    fg, og = Q.by_group(FIRM), Q.by_group(OURS)
    saved = {"2.5": {"sig": Q._sig(fg["2.5"], og["2.5"]), "groups": [{"firm": ["R1", "R2"], "ours": ["R10"]}]}}
    made, cost = Q.make_groups(FIRM, OURS, call, saved)
    assert len(calls) == 1 and set(made) == {"2.5", "2.8"} and cost == 0.01
    assert made["2.5"] == saved["2.5"]


def test_attach_alt_reads_draft_and_house_beside_the_takeoff(tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"lines": [
        {"description": "Sash window 1023 x 1950", "unit": "m2", "quantity": 11.97, "qty": "6 * 1.023 * 1.95"}]}))
    (tmp_path / "house.json").write_text(json.dumps({"quantities": []}))
    ours = [{"ref": "O1", "description": "Sash  window 1023 x 1950", "unit": "m2", "quantity": 11.97},
            {"ref": "O2", "description": "Other", "unit": "m", "quantity": 3}]
    assert Q.attach_alt(ours, tmp_path) == 1 and ours[0]["also"] == {"nr": 6.0} and "also" not in ours[1]
    assert Q.attach_alt(ours, tmp_path / "none") == 0
