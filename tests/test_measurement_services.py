"""W1.55: the house's services counts against the scan (extract/measurement/services.py). Plain code, invented
rooms and legends only: no firm data, no model."""
from extract.measurement import services as S

NODES = {"sanitary.basin_nr": {"group": "5.1", "unit": "nr"}, "heating.radiator_nr": {"group": "5.6", "unit": "nr"},
         "lighting.switch_nr": {"group": "5.8", "unit": "nr"}, "int_wall.block": {"group": "2.7", "unit": "m2"}}
KS = {"entries": [{"id": "e1", "node": "sanitary.basin_nr"}, {"id": "e2", "node": "heating.radiator_nr"},
                  {"id": "e3", "node": "lighting.switch_nr",
                   "legend": [{"row": "r1", "item": 1, "symbol": "S1", "text": "One gang switch"}]}]}
RS = {"RS-P1": {"rooms": [{"id": "RS-P1/r1", "name": "Bathroom"}, {"id": "RS-P1/r2", "name": "Bedroom"},
                          {"id": "RS-P1/r3", "name": "En-Suite 1"}],
                "sum": {"id": "RS-P1-SUM", "not_sized": ["WC"]}}}


def q(entry, value, unit="nr", room=None, refs=("RS-P1",), basis="drawn", storey="ff"):
    return {"entry": entry, "value": value, "unit": unit, "room": room, "refs": list(refs), "basis": basis,
            "storey": storey}


def test_wet_rooms_come_from_the_room_list_sized_or_not():
    assert S.wet_rooms(RS) == {"bathroom": 1, "en suite 1": 1, "wc": 1}


def test_wet_rooms_fall_back_to_the_symbol_rooms_without_room_sizes():
    sym = {"SYM-P5": {"rooms": [{"room": "KITCHEN"}, {"room": "external"}, {"room": "Shower Room"}]}}
    assert S.wet_rooms(sym) == {"kitchen": 1, "shower room": 1}


def test_a_wet_room_no_count_names_is_a_finding_naming_the_room():
    house = {"quantities": [q("e1", 1, room="BATHROOM"), q("e2", 1, room="WC")]}
    f = S.wet_rooms_unserved(KS, house, NODES, RS)
    assert [x.entry for x in f] == [None] and "'en suite 1'" in f[0].text and "shows 1" in f[0].text


def test_a_wet_room_named_in_a_basis_or_a_question_is_served():
    house = {"quantities": [q("e1", 1, room="BATHROOM"), q("e2", 2, basis="radiators in the WC and en-suite 1")]}
    assert S.wet_rooms_unserved(KS, house, NODES, RS) == []
    house = {"quantities": [q("e1", 1, room="BATHROOM"), q("e2", 1, room="WC")],
             "questions": [{"entry": "e1", "text": "En suite 1: is a basin drawn?"}]}
    assert S.wet_rooms_unserved(KS, house, NODES, RS) == []


def test_two_rooms_of_one_name_need_two_counts():
    rs = {"RS-P1": {"rooms": [{"name": "WC"}]}, "RS-P2": {"rooms": [{"name": "WC"}]}}
    one = {"quantities": [q("e1", 1, room="WC", storey="gf")]}
    two = {"quantities": [q("e1", 1, room="WC", storey="gf"), q("e1", 1, room="WC", storey="ff")]}
    assert len(S.wet_rooms_unserved(KS, one, NODES, rs)) == 1 and S.wet_rooms_unserved(KS, two, NODES, rs) == []


def test_no_services_count_or_no_wet_room_checks_nothing():
    assert S.wet_rooms_unserved(KS, {"quantities": [q("e1", 1, unit="item")]}, NODES, RS) == []
    assert S.wet_rooms_unserved(KS, {"quantities": [q("e1", 1, room="X")]}, NODES,
                                {"RS-P1": {"rooms": [{"name": "Lounge"}]}}) == []


SYM = {"SYM-P3": {"legend": [{"symbol": "S1", "meaning": "One gang switch"}, {"symbol": "S2", "meaning": "Two gang"},
                             {"symbol": "dimmer", "meaning": "Dimmer switch"}],
                  "totals": {"S1": 10, "S2": 4, "dimmer": 2}}}


def test_a_count_over_its_legend_kinds_symbols_is_a_finding_with_both_numbers():
    house = {"quantities": [q("e3", 9, refs=["SYM-P3"], storey="gf"), q("e3", 5, refs=["SYM-P3"], storey="ff")]}
    f = S.symbol_counts(KS, house, SYM)
    assert [x.entry for x in f] == ["e3"] and "counts 14" in f[0].text and "finds 10" in f[0].text


def test_a_basis_naming_another_legend_kind_is_a_merge():
    house = {"quantities": [q("e3", 8, refs=["SYM-P3"], basis="S1 6 and dimmer 2")]}
    f = S.symbol_counts(KS, house, SYM)
    assert len(f) == 1 and "['dimmer']" in f[0].text and "one entry per legend kind" in f[0].text


def test_own_kind_counts_pass_and_an_unmatched_legend_or_no_symbol_ref_is_left_alone():
    assert S.symbol_counts(KS, {"quantities": [q("e3", 10, refs=["SYM-P3"], basis="one gang switch symbols")]},
                           SYM) == []
    assert S.symbol_counts(KS, {"quantities": [q("e3", 99, refs=["P3"])]}, SYM) == []
    other = {"entries": [{"id": "e3", "node": "lighting.switch_nr", "legend": [{"text": "Fan isolator"}]}]}
    assert S.symbol_counts(other, {"quantities": [q("e3", 99, refs=["SYM-P3"])]}, SYM) == []


# W1.60 C1 part c: two legend kinds mapped to one nr node (golden bug: 11 + 1 symbols, house 1). Invented legend.
SOCK = {"SYM-P1": {"legend": [{"symbol": "worktop double", "meaning": "Double switched socket outlet above worktop"},
                              {"symbol": "low double", "meaning": "Double switched socket outlet at low level"}],
                   "totals": {"worktop double": 6, "low double": 4}}}
KS_SOCK = {"entries": [{"id": "e1", "node": "power.twin_socket_nr", "legend": [
    {"row": "r1", "item": 1, "text": "Double switched socket outlet above worktop"},
    {"row": "r1", "item": 2, "text": "Double switched socket outlet at low level"}]}]}


def test_a_node_short_of_the_symbols_of_every_legend_kind_mapped_to_it_is_a_finding():
    house = {"quantities": [q("e1", 4, refs=["SYM-P1"], storey="gf", basis="double sockets")]}
    f = S.services_findings(KS_SOCK, house, {"power.twin_socket_nr": {"group": "5.8", "unit": "nr"}}, SOCK)
    assert [x.entry for x in f] == ["e1"] and "symbols 10, house 4" in f[0].text
    assert "never" in f[0].text                                     # the house counts, the check never does


def test_kinds_split_over_two_entries_of_one_node_are_summed_per_node():
    ks = {"entries": [{"id": "e1", "node": "power.twin_socket_nr", "legend": [KS_SOCK["entries"][0]["legend"][0]]},
                      {"id": "e2", "node": "power.twin_socket_nr", "legend": [KS_SOCK["entries"][0]["legend"][1]]}]}
    ok = {"quantities": [q("e1", 6, refs=["SYM-P1"]), q("e2", 4, refs=["SYM-P1"])]}
    assert S.node_symbols_short(ks, ok, SOCK) == []
    short = {"quantities": [q("e1", 6, refs=["SYM-P1"]), q("e2", 1, refs=["SYM-P1"])]}
    assert ["symbols 10, house 7" in x.text for x in S.node_symbols_short(ks, short, SOCK)] == [True]


# W1.60 C3: wet rooms differ between fitting nodes in one svc answer (golden bug: a WC with a pan and a shower and
# no basin). Invented rooms.
SAN = {"sanitary.wc_nr": {"group": "5.1", "unit": "nr"}, "sanitary.basin_nr": {"group": "5.1", "unit": "nr"},
       "sanitary.level_shower_nr": {"group": "5.1", "unit": "nr"}}
KS_SAN = {"entries": [{"id": "w", "node": "sanitary.wc_nr"}, {"id": "b", "node": "sanitary.basin_nr"},
                      {"id": "s", "node": "sanitary.level_shower_nr"}]}


def test_a_room_with_a_wc_pan_and_no_basin_is_a_finding_naming_the_room():
    house = {"quantities": [q("w", 1, room="WC", storey="gf"), q("w", 1, room="En-suite 1"),
                            q("w", 1, room="En-suite 2"), q("s", 1, room="WC", storey="gf"),
                            q("b", 1, room="En-suite 1"), q("b", 1, room="En-suite 2", basis="WC x2, Sink x2 tags")]}
    f = S.room_sets_differ(KS_SAN, house, SAN)
    assert len(f) == 1 and f[0].entry == "b" and "'wc'" in f[0].text and "gf" in f[0].text
    assert "no basin" in f[0].text and f[0] in S.services_findings(KS_SAN, house, SAN, {})


def test_a_basin_in_the_room_or_a_question_about_it_settles_the_room():
    full = {"quantities": [q("w", 1, room="WC", storey="gf"), q("b", 1, room="WC", storey="gf")]}
    assert S.room_sets_differ(KS_SAN, full, SAN) == []
    asked = {"quantities": [q("w", 1, room="WC", storey="gf"), q("b", 1, room="Bathroom")],
             "questions": [{"entry": "b", "text": "WC: is a basin drawn?"}]}
    assert S.room_sets_differ(KS_SAN, asked, SAN) == []


def test_basins_named_by_no_room_or_another_building_check_nothing():
    flat = {"quantities": [q("w", 1, room="WC"), q("b", 2)]}            # basins counted with no room: no set
    assert S.room_sets_differ(KS_SAN, flat, SAN) == []
    two = {"quantities": [q("w", 1, room="WC") | {"building": "B2"}, q("b", 1, room="WC") | {"building": "B1"}]}
    assert len(S.room_sets_differ(KS_SAN, two, SAN)) == 1


# W1.92: no less than, per legend item (golden bug: 3 socket items in one entry, the house counted 1). Invented.
ITEMS = [{"text": "Twin socket"}, {"text": "Twin socket above worktop"}, {"text": "USB socket", "symbol": "U"}]
KS_ITEMS = {"entries": [{"id": "e1", "node": "power.twin_socket_nr", "legend": ITEMS}]}
SYM_ANY = {"SYM-P1": {"legend": [], "totals": {}}}


def test_a_longer_item_named_never_also_names_the_shorter_one_inside_it():
    f = S.legend_items_uncounted(KS_ITEMS, {"quantities": [q("e1", 11, refs=["SYM-P1"],
                                                             basis="twin sockets above worktop 11, U 2")]}, SYM_ANY)
    assert len(f) == 1 and "not counted: ['Twin socket']" in f[0].text


def test_items_are_named_by_words_plurals_symbol_ref_or_own_word():
    house = {"quantities": [q("e1", 16, refs=["SYM-P1:U"], basis="twin sockets 4 + worktop 11")]}
    assert S.legend_items_uncounted(KS_ITEMS, house, SYM_ANY) == []


def test_an_item_named_by_a_sheet_kind_it_matches_is_counted():
    sym = {"SYM-P1": {"legend": [{"symbol": "DU", "meaning": "USB socket"}], "totals": {"DU": 3}}}
    house = {"quantities": [q("e1", 18, refs=["SYM-P1"], basis="twin socket 4, twin socket above worktop 11, DU 3")]}
    assert S.legend_items_uncounted(KS_ITEMS, house, sym) == []


def test_a_question_naming_the_item_settles_it_but_a_code_question_does_not():
    base = [q("e1", 15, refs=["SYM-P1"], basis="twin socket 4 + twin socket above worktop 11")]
    asked = {"quantities": base, "questions": [{"entry": None, "text": "USB socket: none found", "by": "svc"}]}
    assert S.legend_items_uncounted(KS_ITEMS, asked, SYM_ANY) == []
    code = {"quantities": base, "questions": [{"entry": "e1", "text": "USB socket short", "by": "code-services"}]}
    assert len(S.legend_items_uncounted(KS_ITEMS, code, SYM_ANY)) == 1


def test_one_item_or_no_symbols_sheet_cited_checks_nothing():
    one = {"entries": [{"id": "e1", "node": "power.twin_socket_nr", "legend": ITEMS[:1]}]}
    assert S.legend_items_uncounted(one, {"quantities": [q("e1", 1, refs=["SYM-P1"])]}, SYM_ANY) == []
    assert S.legend_items_uncounted(KS_ITEMS, {"quantities": [q("e1", 1, refs=["P1"])]}, SYM_ANY) == []
    assert S.legend_items_uncounted(KS_ITEMS, {"quantities": [q("e1", 1, refs=["SYM-P9"])]}, SYM_ANY) == []
