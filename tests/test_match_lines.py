"""The matching of a list with calibrated lines (proto/w1294/match.py), on made-up lines: what is refused, whose number, and the bands."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from proto.w1294 import match

CAL = {"lines": [{"id": i, "node": n, "storey": s, "quantity": q, "unit": u, "source": w, "confidence": "high", "how": "made up"} for i, n, s, q, u, w in (
    ("X1", "floor.a", "gf", 60.0, "m2", "firm"), ("X2", "floor.a", "ff", 40.0, "m2", "ours"), ("X3", "ceiling.a", "all", 80.0, "m2", "firm"),
    ("X4", "skirting.a", "all", 50.0, "m", "ours"), ("X5", "door.a", "all", 3.0, "nr", "firm"), ("X6", "door.b", "all", None, "nr", "firm"))]}


def row(item, lines, storey="whole house", verdict="same"):
    return {"item": item, "storey": storey, "verdict": verdict, "lines": lines, "measured": "", "differs": "said why", "other_choice": ""}


GOOD = [row("floor", ["X1", "X2"]), row("ceiling", ["X3"]), row("skirting", ["X4"], verdict="other way"), row("doors", [], verdict="cannot")]


def test_whose_number_a_row_holds_is_read_from_its_lines():
    got = match.checked("Here: " + json.dumps({"rows": GOOD}), CAL, ["ground floor"])
    assert [r["whose"] for r in got["rows"]] == [["firm", "ours"], ["firm"], ["ours"], []]


def test_an_id_cut_short_is_taken_only_when_one_line_begins_so():
    by = {"TR1.B1.gf": 0, "TR2.B1.gf": 0, "TR2.B1.ff": 0, "TR10.B1.gf": 0}
    assert [match.whole_id(i, by) for i in ("TR1", "TR10.B1.gf")] == ["TR1.B1.gf", "TR10.B1.gf"]
    for wrong in ("TR2", "TR3", "TR"):
        with pytest.raises(KeyError):
            match.whole_id(wrong, by)


@pytest.mark.parametrize("bad", [
    GOOD[:3], [*GOOD, GOOD[0]], [row("floor", ["X1"], storey="attic"), *GOOD[1:]], [row("floor", []), *GOOD[1:]], [*GOOD[:3], row("doors", ["X5"], verdict="cannot")],
    [row("floor", ["X9"]), *GOOD[1:]], [row("floor", ["X4"]), *GOOD[1:]], [*GOOD[:3], row("doors", ["X6"])], [row("floor", ["X1", "X1"]), *GOOD[1:]]])
def test_an_answer_not_in_the_form_is_refused(bad):
    with pytest.raises((ValueError, KeyError)):
        match.checked(json.dumps({"rows": bad}), CAL, ["ground floor"])


@pytest.mark.parametrize("us, says", [(110, "within 10%"), (90, "within 10%"), (111, "within 25%"), (74, "within 50%"), (151, "over 50%")])
def test_the_bands_are_shares_of_the_calibrated_number(us, says):
    assert match.band(us, 100) == says


def test_the_lists_own_totals_are_compared_and_only_with_the_frozen_match(tmp_path: Path):
    def line(storey, item, what, q):
        return {"storey": storey, "item": item, "what": what, "quantity": q}
    lines = [line("Ground floor", "Floor area", "Hall", 50.0), line("Ground floor", "Floor area", match.ALL, 50.0), line("Whole house", "Floor area", match.ALL, 95.0),
             line("Ground floor", "Inside door", "a", 2), line("First floor", "Inside door", "a", 2), line("First floor", "Outside door", "a", 1)]
    (tmp_path / "list.json").write_text(json.dumps({"lines": lines}))
    rows = [*GOOD[:3], row("doors", ["X5"])]
    (tmp_path / "match.json").write_text(json.dumps(match.checked(json.dumps({"rows": rows}), CAL, [])))
    match.freeze(tmp_path)
    assert [(r["ours"], r["theirs"], r["band"]) for r in match.compare(CAL, tmp_path, tmp_path)] == [
        (95.0, 100.0, "within 10%"), (None, 80.0, "cannot be compared: our list has no such line"), (None, 50.0, "cannot be compared: our list has no such line"), (4, 3.0, "within 50%")]
    assert match.ours(lines, "doors", "first floor".capitalize()) == 2
    (tmp_path / "match.json").chmod(0o644)
    (tmp_path / "match.json").write_text(json.dumps({"rows": rows[:1]}))
    with pytest.raises(SystemExit, match="frozen"):
        match.compare(CAL, tmp_path, tmp_path)
