"""Our unmatched lines join the judge's group of their NRM 1 sub-code and unit (ADR 0076, judge_flow.code_pull)."""
from evals import judge_flow as F


def firm(ref, code="5.8.2", unit="nr", q=6):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q}


def ours(ref, code="5.8.2", unit="nr", q=6):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q}


def test_sub_code_is_three_levels():
    assert F.sub_code("5.8.2") == "5.8.2" and F.sub_code("5.8.2.1 sockets") == "5.8.2"
    assert F.sub_code("5.8") is None and F.sub_code(None) is None and F.sub_code("socket") is None


def test_an_unmatched_line_of_the_sub_code_and_unit_joins_and_is_logged():
    got, log = F.code_pull([firm("R1")], [ours("L1", q=2), ours("L2")], [{"firm": ["R1"], "ours": ["L1"]}])
    assert got == [{"firm": ["R1"], "ours": ["L1", "L2"]}]
    assert log["pulled"] == [{"ref": "L2", "group": 0, "why": "unmatched; firm line of 5.8.2 in nr"}]
    assert log["left_out"] == []


def test_another_unit_or_sub_code_is_not_pulled():
    g = [{"firm": ["R1"], "ours": ["L1"]}]
    got, log = F.code_pull([firm("R1")], [ours("L1"), ours("L2", unit="m"), ours("L3", code="5.8.3"),
                                          ours("L4", code="5.8"), ours("L5", q=None)], g)
    assert got == g and log == {"pulled": [], "left_out": []}


def test_a_line_in_another_group_never_moves_and_firm_lines_never_move():
    g = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": ["L2"]}]
    got, log = F.code_pull([firm("R1"), firm("R2", code="5.8.3")], [ours("L1"), ours("L2")], g)
    assert got == g and log["pulled"] == []


def test_two_groups_qualify_the_line_stays_out_and_is_logged():
    g = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": ["L2"]}]
    got, log = F.code_pull([firm("R1"), firm("R2")], [ours("L1"), ours("L2"), ours("L3")], g)
    assert got == g and log["pulled"] == []
    assert log["left_out"] == [{"ref": "L3", "groups": [0, 1], "why": "unmatched; firm line of 5.8.2 in nr in 2 groups"}]


def test_a_group_the_judge_found_nothing_for_stays_not_found():
    g = [{"firm": ["R1"], "ours": []}]
    got, log = F.code_pull([firm("R1")], [ours("L1")], g)
    assert got == g and log["pulled"] == []


def test_mode_stamp_records_the_pull():
    assert F.mode_stamp(None, None, False, pull=True)["count_mode"] == "plain+pull"
    assert F.mode_stamp(None, None, False, join=True, pull=True)["count_mode"] == "plain+join+pull"
