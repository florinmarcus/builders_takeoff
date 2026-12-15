"""The judge's groups mended in code (ADR 0081, replacing ADR 0076's rule; judge_flow.code_pull): our unmatched lines
join the group of their item family (node stem or alias, one NRM 1 element), and a firm group with no line of ours
takes the one candidate of its sub-code and unit. Synthetic lines only (W1.61, from the F-007 deep dive)."""
from evals import judge_flow as F


def firm(ref, code="5.8.2", unit="nr", q=6, **kw):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q} | kw


def ours(ref, code="5.8.2", unit="nr", q=6, node="power.twin_socket_nr", **kw):
    return {"ref": ref, "code": code, "unit": unit, "quantity": q, "node": node} | kw


def totals(lines, refs):
    by = {x["ref"]: x for x in lines}
    return dict(F.side_total([by[r] for r in refs], once=True))


def test_sub_code_and_element_code():
    assert F.sub_code("5.8.2") == "5.8.2" and F.sub_code("5.8.2.1 sockets") == "5.8.2"
    assert F.sub_code("5.8") is None and F.sub_code(None) is None and F.sub_code("socket") is None
    assert F.element_code("5.6.1") == "5.6" and F.element_code("5.6") == "5.6" and F.element_code("5") is None


def test_family_is_the_node_stem_or_its_alias_and_never_a_generic_node():
    assert F.family("heating.towel_rail_nr") == F.family("local_heat.towel_warmer_nr") == "towel_rail"
    assert F.family("sanitary.level_shower_nr") == F.family("sanitary.shower_tray_nr") == "shower_tray"
    assert F.family("san_anc.shower_screen_nr") == "shower_screen" and F.family("heating.radiator_nr") == "radiator"
    assert F.family("low_floor.build_up_m2") == "build_up"
    assert [F.family(n) for n in (None, "", "5.6.other", "heating.general_item", "heating.general_m2")] == [None] * 5


# C4 (F-007: radiators, thermostats and a programmer pulled into the towel rail group; a shower screen into the
# shower group). Same sub-code is not the same item.
C4_FIRM = [firm("F1", "5.6.1", q=3, description="towel rail"), firm("F2", "5.1.2", q=3, description="shower")]
C4_OURS = [ours("T1", "5.6.1", q=2, node="heating.towel_rail_nr"),
           ours("T2", "5.6.2", q=1, node="local_heat.towel_warmer_nr"),
           ours("RAD", "5.6.1", q=6, node="heating.radiator_nr"),
           ours("STAT", "5.6.1", q=6, node="heating.room_thermostat_nr"),
           ours("PROG", "5.6.1", q=1, node="heating.programmer_nr"),
           ours("S1", "5.1.1", q=2, node="sanitary.shower_tray_nr"),
           ours("S2", "5.1.1", q=1, node="sanitary.level_shower_nr"),
           ours("SCR", "5.1.2", q=1, node="san_anc.shower_screen_nr")]
C4_GROUPS = [{"firm": ["F1"], "ours": ["T1"]}, {"firm": ["F2"], "ours": ["S1"]}]


def test_c4_pull_takes_the_item_family_not_items_that_share_the_sub_code():
    got, log = F.code_pull(C4_FIRM, C4_OURS, C4_GROUPS)
    assert got == [{"firm": ["F1"], "ours": ["T1", "T2"]}, {"firm": ["F2"], "ours": ["S1", "S2"]}]
    assert totals(C4_OURS, got[0]["ours"]) == {"nr": 3.0}            # old rule: 2 + 6 + 6 + 1 = 15 (radiators, stats, programmer)
    assert totals(C4_OURS, got[1]["ours"]) == {"nr": 3.0}            # tray + level shower, not tray + screen
    assert [(p["ref"], p["group"]) for p in log["pulled"]] == [("T2", 0), ("S2", 1)]
    assert log["pulled"][0]["why"] == "unmatched; family towel_rail of 5.6 in nr"
    assert log["paired"] == [] and log["left_out"] == []


def test_another_unit_element_or_a_line_with_no_family_is_not_pulled():
    g = [{"firm": ["R1"], "ours": ["L1"]}]
    got, log = F.code_pull([firm("R1")], [ours("L1"), ours("L2", unit="m"), ours("L3", code="5.7.2"),
                                          ours("L4", node=None), ours("L5", q=None), ours("L6", node="power.other"),
                                          ours("L7", node="power.general_item")], g)
    assert got == g and log == {"pulled": [], "paired": [], "left_out": []}


def test_a_line_in_another_group_never_moves_and_firm_lines_never_move():
    g = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": ["L2"]}]
    got, log = F.code_pull([firm("R1"), firm("R2", code="5.8.3")], [ours("L1"), ours("L2")], g)
    assert got == g and log["pulled"] == []


def test_two_groups_of_the_family_the_line_stays_out_and_is_logged():
    g = [{"firm": ["R1"], "ours": ["L1"]}, {"firm": ["R2"], "ours": ["L2"]}]
    got, log = F.code_pull([firm("R1"), firm("R2")], [ours("L1"), ours("L2"), ours("L3")], g)
    assert got == g and log["pulled"] == []
    assert log["left_out"] == [{"ref": "L3", "groups": [0, 1],
                                "why": "unmatched; family twin_socket of 5.8 in nr in 2 groups"}]


# C5 (the judge leaves a pair). Synthetic 2: a firm group with no line of ours, and exactly one unmatched line of ours
# of its sub-code and unit (and room): they pair.
def test_c5_a_firm_group_with_no_line_of_ours_takes_the_one_candidate():
    f = [firm("D", "1.1.3", "m2", 20.0, description="new floor build-up to room X", room="Room X")]
    o = [ours("B1", "1.1.3", "m2", 18.5, node="low_floor.build_up_m2", room="room x")]
    got, log = F.code_pull(f, o, [{"firm": ["D"], "ours": []}])
    assert got == [{"firm": ["D"], "ours": ["B1"]}] and totals(o, ["B1"]) == {"m2": 18.5}
    assert log["paired"] == [{"ref": "B1", "group": 0, "why": "no line of ours; the one candidate of 1.1.3 in m2"}]
    assert F.band_of(18.5, 20.0) == "b10"


def test_c5_never_two_candidates_another_room_or_a_line_two_groups_want():
    f = [firm("D", "1.1.3", "m2", 20.0, room="Room X", description="floor build-up")]
    two = [ours("B1", "1.1.3", "m2", 18.5, node="low_floor.build_up_m2"),
           ours("B2", "1.1.3", "m2", 9.0, node="low_floor.build_up_m2")]
    got, log = F.code_pull(f, two, [{"firm": ["D"], "ours": []}])
    assert got == [{"firm": ["D"], "ours": []}] and log["paired"] == []
    assert log["left_out"] == [{"ref": None, "groups": [0], "why": "no line of ours; 2 candidates of 1.1.3/m2: B1, B2"}]
    other_room = [ours("B1", "1.1.3", "m2", 18.5, node="low_floor.build_up_m2", room="Room Y")]
    assert F.code_pull(f, other_room, [{"firm": ["D"], "ours": []}])[0] == [{"firm": ["D"], "ours": []}]
    both = [firm("D", description="twin socket"), firm("E", description="twin sockets")]
    got, log = F.code_pull(both, [ours("L1")], [{"firm": ["D"], "ours": []}, {"firm": ["E"], "ours": []}])
    assert [g["ours"] for g in got] == [[], []] and log["left_out"][0]["groups"] == [0, 1]


def test_c5_remote_panel_pair_is_left_to_the_judge_and_code_forces_nothing():
    """Synthetic 1: firm A remote control panel, B remote switched sockets (3), C double sockets (8). The judge groups
    our panel with A + B and leaves our single sockets (3, 'controlled by the remote panel') and USB sockets (8)
    unmatched. Right answer {A, B: 1 + 3}: only the judge can see it (the prompt bench, parking lot). Code must not
    pull a socket into the panel's group, nor pick one of two candidates for C."""
    f = [firm("A", q=1, description="remote control panel"), firm("B", q=3, description="remote switched socket"),
         firm("C", q=8, description="double socket")]
    o = [ours("P", q=1, node="power.remote_switch_panel_nr"), ours("SS", q=3, node="power.single_socket_nr"),
         ours("USB", q=8, node="power.usb_socket_nr")]
    g = [{"firm": ["A", "B"], "ours": ["P"]}, {"firm": ["C"], "ours": []}]
    got, log = F.code_pull(f, o, g)
    assert got == g and log["pulled"] == [] and log["paired"] == []
    assert log["left_out"] == [{"ref": None, "groups": [1], "why": "no line of ours; 2 candidates of 5.8.2/nr: SS, USB"}]


def test_a_group_the_judge_found_nothing_for_stays_not_found_unless_one_candidate():
    g = [{"firm": ["R1"], "ours": []}]
    got, log = F.code_pull([firm("R1", description="USB socket"), firm("R2")],
                           [ours("L1", node="power.usb_socket_nr"), ours("L2")], g + [{"firm": ["R2"], "ours": ["L2"]}])
    assert got[0] == {"firm": ["R1"], "ours": ["L1"]} and log["paired"][0]["ref"] == "L1"
    got, log = F.code_pull([firm("R1", description="socket")], [ours("L1"), ours("L2")], g)
    assert got == g and log["paired"] == []


def test_mode_stamp_records_the_pull():
    assert F.mode_stamp(None, None, False, pull=True)["count_mode"] == "plain+pull"
    assert F.mode_stamp(None, None, False, join=True, pull=True)["count_mode"] == "plain+join+pull"


def test_w163_one_candidate_needs_a_node_of_the_firm_element():
    """W1.63: code and unit alone joined our DPC (ext_wall.dpc_m, 2.5, written under 1.1.1) to a strip foundation."""
    f = [firm("R3", "1.1.1", "m", 77.45, description="strip foundation")]
    dpc = [ours("DPC", "1.1.1", "m", 104.45, node="ext_wall.dpc_m")]
    got, log = F.code_pull(f, dpc, [{"firm": ["R3"], "ours": []}])
    assert got == [{"firm": ["R3"], "ours": []}] and log == {"pulled": [], "paired": [], "left_out": []}
    for node in (None, "1.1.other", "fnd.general_m", "fnd.invented_m"):       # no node of an item: no pair either
        assert F.code_pull(f, [ours("X", "1.1.1", "m", 77.0, node=node)], [{"firm": ["R3"], "ours": []}])[1]["paired"] == []
    strip = [ours("S", "1.1.1", "m", 77.0, node="fnd.strip_m")]
    assert F.code_pull(f, strip, [{"firm": ["R3"], "ours": []}])[0] == [{"firm": ["R3"], "ours": ["S"]}]


def test_w165_one_candidate_needs_its_item_named_in_the_firm_text():
    """W1.65: F-007 v3 put our DPC on fnd.dpc_m, in 1.1.1 beside the strip foundation. Element and sub-code agree;
    the firm text must name the item (judge_flow.names_item, plain word match)."""
    f = [firm("R3", "1.1.1", "m", 77.45, description="Concrete strip foundation")]
    got, log = F.code_pull(f, [ours("DPC", "1.1.1", "m", 104.45, node="fnd.dpc_m")], [{"firm": ["R3"], "ours": []}])
    assert got == [{"firm": ["R3"], "ours": []}] and log == {"pulled": [], "paired": [], "left_out": []}
    named = [firm("R4", "1.1.1", "m", 100.0, description="Damp proof course to inner leaf")]
    got, _ = F.code_pull(named, [ours("DPC", "1.1.1", "m", 104.45, node="fnd.dpc_m")], [{"firm": ["R4"], "ours": []}])
    assert got == [{"firm": ["R4"], "ours": ["DPC"]}]
    assert F.names_item("fnd.dpc_m", "DPC to walls") and not F.names_item("fnd.dpc_m", "strip foundation")
    assert F.names_item("low_floor.build_up_m2", "Ground floor build-up")
    assert not F.names_item("low_floor.build_up_m2", "Make up levels")                  # "up" alone proves nothing
    assert F.names_item("upper_floor.mineral_wool_insulation", "Upper floor insulation between joists")
    assert F.names_item("local_heat.towel_warmer_nr", "Heated towel rails")             # family word, plural
    assert not F.names_item("fnd.dpc_m", None) and not F.names_item(None, "DPC")
