"""Rung-5 key set rules (W1.34, E53): legend items, sanitary by kind, doors by mark, floor finishes. Made-up rows."""
import json

from extract import keyset as K
from extract import keyset_rules as R

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)


def _ks(entries, schedules):
    return {"version": 1, "buildings": [{"id": "B1"}], "schedules": schedules, "entries": entries, "questions": []}


def _held(eid, node, rows, **kw):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"],
            "type": {"status": "confirmed", "codes": [], "rung": "schedule_column", "axes": dict(n.get("type") or {}),
                     "page": "P1", "label": "x"}, "locator": {"page": "P1", "what": "tag", "label": "x"},
            "buildings": ["B1"], "storeys": ["all"], "rooms": [], "rows": list(rows), "outcome": "listed",
            "flags": [], "unit": n["unit"], "page": None, "expect_count": None} | kw


def test_pick_node_reads_the_item_not_its_detail():
    corpus = R._corpus(DIC, R.LEGEND_GROUPS)
    assert R.pick_node("Shaver socket", corpus)[0] == "power.shaver_socket_nr"
    assert R.pick_node("SMOKE DETECTOR - SEPARATE CIRCUIT WITH BATTERY", corpus)[0] == "comms.smoke_detector_nr"
    assert R.pick_node("EXTERIOR IP66 DOUBLE SWITCHED WALL SOCKET IN ENCLOSURE", corpus)[0] == "power.twin_socket_nr"
    assert R.pick_node("FLEXIBLE CONNECTION", corpus)[0] is None          # no node: no entry, not a guess


def test_legend_entry_per_item_not_already_listed():
    rows = {"rows": [{"id": "r1", "schedule": "s1", "page": "P5", "tag": None,
                      "cells": {"Symbol 1": "a", "Description 1": "Shaver socket",
                                "Symbol 2": "b", "Description 2": "Cooker switch"}}]}
    ks = _ks([_held("e1", "power.cooker_switch_nr", [])], [{"id": "s1", "kind": "me_legend"}])
    texts = {"P5": {"text": "legend: shaver socket, cooker switch", "notes": ""}}
    added = R.legend_entries(ks, DIC, rows, texts)
    assert [e["node"] for e in ks["entries"] if e["id"] in added] == ["power.shaver_socket_nr"]
    e = ks["entries"][-1]
    assert e["type"]["rung"] == "legend" and e["type"]["status"] == "confirmed" and e["rows"] == []
    assert e["legend"][0]["row"] == "r1" and e["locator"] is None
    assert any(q["entry"] == e["id"] and q["kind"] == "locator" for q in ks["questions"])


def test_doors_by_fire_and_kind():
    def row(fire, room, note=""):
        return {"axes": {"fire": fire, "location": room}, "cells": {"ROOM": room, "COMMENTS": note,
                                                                     "Door Handing": "outward opening"}}
    assert R.door_node(row("FD20", "BED 1")) == "int_door.room_fd20"
    assert R.door_node(row("FD30S", "Riser Cpd")) == "int_door.riser_fd30"
    assert R.door_node(row("-", "Cup'd")) == "int_door.cupboard_or_store_none"
    assert R.door_node(row("", "LOUNGE", "SPECIALIST POCKET DOOR")) == "int_door.room_pocket_none"
    assert R.door_node(row("N/A", "Store 1")) == "int_door.cupboard_or_store_none"   # "opening" is a handing column
    # the schedule only names a room: the kind the key set read from the plans stays, at the schedule's rating
    assert R._keep_kind("int_door.room_fd20", "int_door.cupboard_or_store_none", NODES) == \
        "int_door.cupboard_or_store_fd20"


def test_door_rows_move_and_a_mark_sits_in_one_entry():
    rows = {"rows": [{"id": f"r{i}", "schedule": "d", "page": "P1", "tag": t, "axes": {"fire": f, "location": "BED"},
                      "cells": {"REF": t, "ROOM": "BED"}} for i, (t, f) in enumerate([("D1", "FD20"), ("D2", "")])]}
    other = _held("e1", "2.8.other", ["r0", "r1"])
    ks = _ks([other], [{"id": "d", "kind": "door"}])
    R.door_entries(ks, DIC, rows)
    by = {e["node"]: e for e in ks["entries"]}
    assert by["int_door.room_fd20"]["rows"] == ["r0"] and by["int_door.room_none"]["rows"] == ["r1"]
    assert other["outcome"] == "question" and other["counted_in"] in (by["int_door.room_fd20"]["id"],
                                                                      by["int_door.room_none"]["id"])
    assert R.door_marks_twice(ks, rows, {"d": "door"}) == []
    by["int_door.room_none"]["type"]["codes"] = ["D1"]
    assert R.door_marks_twice(ks, rows, {"d": "door"}) == [f"{by['int_door.room_none']['id']}: door mark D1 is "
                                                          f"also in {by['int_door.room_fd20']['id']}"]


def test_finishes_one_entry_per_finish_node():
    assert R.finish_node("Luxury Vinyl plank Flooring Herringbone") == "floor_finish.vinyl_finish"
    assert R.finish_node("Marble/stone floor Tile") == "floor_finish.stone_tile"
    assert R.finish_node("Carpet runner with stair rods") is None
    rows = {"rows": [{"id": "f1", "schedule": "fs", "page": "P9", "cells": {"CODE": "FF-01", "FINISH": "Carpet"}},
                     {"id": "f2", "schedule": "fs", "page": "P9", "cells": {"CODE": "FF-02", "FINISH": "Micro cement"}}]}
    other = _held("e1", "3.2.other", ["f1", "f2"])
    ks = _ks([other], [{"id": "fs", "kind": "finish"}])
    R.finish_entries(ks, DIC, rows, {"P9": {"text": "ff-01 carpet ff-02 micro cement", "notes": ""}})
    nodes = {e["node"]: e for e in ks["entries"]}
    assert nodes["floor_finish.carpet_finish"]["finishes"] == ["Carpet"]
    assert nodes["floor_finish.microcement_finish"]["rows"] == ["f2"]
    assert other["outcome"] == "question"


def test_sanitary_split_from_a_lump_only_when_the_plans_show_the_rooms():
    lump = _held("e1", "sanitary.fittings_item", [])
    ks = _ks([lump], [])
    pages = [{"ref": "P2", "kind": "plan"}]
    added = R.sanitary_entries(ks, DIC, pages, {"P2": {"text": "BATHROOM  EN-SUITE  WC  KITCHEN"}})
    nodes = [e["node"] for e in ks["entries"] if e["id"] in added and e is not lump]
    assert nodes == ["sanitary.bath_nr", "sanitary.basin_nr", "sanitary.wc_nr", "sanitary.shower_tray_nr"]
    assert all(e["type"]["status"] == "to_confirm" for e in ks["entries"] if e is not lump)
    assert lump["outcome"] == "question" and lump["counted_in"] == ks["entries"][1]["id"]
    # no lump, no split
    ks2 = _ks([_held("e1", "sanitary.wc_nr", [])], [])
    assert R.sanitary_entries(ks2, DIC, pages, {"P2": {"text": "BATHROOM"}}) == []


def test_finish_layers_named_beside_their_surface():
    from extract import keyset_layers as L
    pages = [{"ref": "P3", "kind": "section", "title": "Section A-A", "file": "s.pdf",
              "notes": "Ceiling: 12.5mm plasterboard and skim\nRoof tiles on battens\nWalls tiled to 1.2m", "tags": "",
              "what": ""},
             {"ref": "P9", "kind": "plan", "title": "First Floor Electrical Layout", "file": "e.pdf",
              "notes": "floor boxes, painted walls", "tags": "", "what": ""}]
    got = {(n, p) for n, p, _ in L.named_layers(pages, NODES)}
    assert ("ceiling.plasterboard_board", "P3") in got and ("ceiling.plaster_skim", "P3") in got
    assert ("wall_finish.tiles_tile", "P3") in got
    assert not any(n.startswith("roof") for n, _ in got)               # roof tiles name no finish surface
    assert not any(p == "P9" for _, p in got)                           # a services plan yields no finishes
    texts = {"P3": {"text": "ceiling: 12.5mm plasterboard and skim walls tiled to 1.2m", "notes": ""}}
    ks = _ks([_held("e1", "wall_finish.tiles_tile", [])], [])
    changed = L.layer_entries(ks, DIC, {"pages": pages, "texts": texts, "rows": {"rows": []}})
    nodes = [e["node"] for e in ks["entries"] if e["id"] in changed]
    assert nodes == ["ceiling.plasterboard_board", "ceiling.plaster_skim"]   # walls' tiles already listed
    assert all(e["page"] == "P3" for e in ks["entries"] if e["id"] in changed)


def test_legend_symbols_counted_once():
    rows = {"rows": [{"id": "r1", "schedule": "s1", "page": "P5", "tag": None,
                      "cells": {"Symbol 1": "a", "Description 1": "Shaver socket", "Symbol 2": "b",
                                "Description 2": "Cooker switch"}},
                     {"id": "r2", "schedule": "s1", "page": "P5", "tag": None,
                      "cells": {"Symbol 1": "c", "Description 1": "Smoke detector", "Symbol 2": "", "Description 2": ""}}]}
    lump = _held("e1", "5.8.other", ["r1"])
    single = _held("e2", "comms.heat_detector_nr", ["r2"])
    ks = _ks([lump, single], [{"id": "s1", "kind": "me_legend"}])
    texts = {"P5": {"text": "shaver socket cooker switch smoke detector", "notes": ""}}
    R.legend_entries(ks, DIC, rows, texts)
    R.legend_lumps(ks, DIC, {"rows": rows})
    assert lump["outcome"] == "question"                         # both its items have their own entries
    smoke = next(e for e in ks["entries"] if e["node"] == "comms.smoke_detector_nr")
    assert single["outcome"] == "listed"                         # the key set read r2 in context: it stays
    assert smoke["outcome"] == "question" and smoke["counted_in"] == "e2"


def test_entry_with_no_source_gets_a_page_or_becomes_a_question():
    shown = _held("e1", "heat_source.boiler_nr", [])
    unseen = _held("e2", "cold_water.softener_nr", [])
    for e in (shown, unseen):
        e["type"] = {"status": "to_confirm", "rung": None, "page": None, "label": None, "axes": {}}
        e["locator"] = None
    ks = _ks([shown, unseen], [])
    inp = {"rows": {"rows": []}, "specs": [],
           "pages": [{"ref": "P7", "kind": "plan", "title": "Electrical and heating layout", "file": "x.pdf"}],
           "texts": {"P7": {"text": "gas boiler in utility", "notes": ""}}}
    R.entry_sources(ks, DIC, inp)
    assert shown["outcome"] == "listed" and shown["page"] == "P7"
    assert unseen["outcome"] == "question" and unseen["type"]["rung"] == "usual"


def test_wall_parts_and_two_surfaces_on_one_line():
    from extract import keyset_layers as L
    nodes = K.dict_nodes(DIC)
    pages = [{"ref": "P3", "kind": "section", "title": "Section A-A", "file": "x.pdf",
              "notes": "Concrete padstone under beam\nPlasterboard to walls and ceilings", "tags": "", "what": ""}]
    got = {n for n, _, _ in L.named_parts(pages, nodes)}
    assert got == {"ext_wall.padstone_nr"}
    layers = {n for n, _, _ in L.all_surface_layers(pages, nodes)}
    assert {"ceiling.plasterboard_board", "wall_finish.plasterboard_board"} <= layers


def test_unit_twins_merge_into_one_node_and_entries_fold():
    from extract import dictmerge as D
    cards = {c["code"]: c["unit"] for c in json.loads(D.RULES.read_text(encoding="utf-8"))["cards"]}
    d24, moved, _ = (DIC, DIC["merged"], 0) if DIC.get("merged") else D.merge(DIC, cards)   # live 2.4, or built
    nodes24 = K.dict_nodes(d24)
    old, new = next(iter(moved.items()))
    assert D.canon(d24, old) == new and old not in nodes24 and new in nodes24 and nodes24[new]["also_units"]
    a, b = _held("e1", new, ["r1"]), _held("e2", new, ["r2"])
    a["node"] = old
    ks = _ks([a, b], [])
    D.remap_keyset(ks, d24)
    assert [e["id"] for e in ks["entries"]] == ["e1"] and ks["entries"][0]["rows"] == ["r1", "r2"]
    assert ks["entries"][0]["node"] == new


def test_finish_rows_leave_the_catch_all():
    rows = {"rows": [
        {"id": "s1.r1", "schedule": "s1", "page": "P9", "tag": None, "count": 1,
         "cells": {"Symbol": "SOP", "Description": "Setting Out Point"}},
        {"id": "s1.r2", "schedule": "s1", "page": "P9", "tag": None, "count": 1,
         "cells": {"Symbol": "hatch", "Description": "Carpet runner with stair rods"}},
        {"id": "s1.r3", "schedule": "s1", "page": "P9", "tag": None, "count": 1,
         "cells": {"Symbol": "FF 07", "Description": "Finish to be agreed"}}]}
    lump = _held("e1", "3.2.other", ["s1.r1", "s1.r2", "s1.r3"])
    ks = _ks([lump], [{"id": "s1", "kind": "finish"}])
    texts = {"P9": {"text": "setting out point carpet runner with stair rods finish to be agreed", "notes": ""}}
    R.finish_rows(ks, DIC, {"rows": rows, "texts": texts})
    assert ks["rows_not_ours"] == [{"row": "s1.r1", "reason": ks["rows_not_ours"][0]["reason"]}]
    by = {e["node"]: e for e in ks["entries"]}
    from extract.dictmerge import canon
    assert by[canon(DIC, "stair_finish.carpet_finish_m2")]["rows"] == ["s1.r2"]
    assert by["floor_finish.unspecified_finish"]["type"]["status"] == "to_confirm"
    assert lump["outcome"] == "question"


def test_not_ours_sheets_by_file():
    from extract import sheetmap as M
    assert M.skip_reason("Copyright Notice.pdf") and M.skip_reason("INV004512.PDF")
    assert M.skip_reason("Planting Palette.pdf") and not M.skip_reason("Planting Plan.pdf")


def test_openings_take_the_schedule_rows_and_carry_count_and_area():
    nodes = K.dict_nodes(DIC)
    loose_id = next(k for k, n in nodes.items() if k.startswith("ext_window.unstated"))
    typed_id = next(k for k, n in nodes.items() if k.startswith("ext_window.timber") and n["unit"] == nodes[loose_id]["unit"])
    rows = {"rows": [{"id": f"s1.r{i}", "schedule": "s1", "page": "P2", "tag": f"W0{i}", "count": 1,
                      "cells": {"REF": f"W0{i}", "STRUCTURAL OPENING WIDTH": "1200", "STRUCTURAL OPENING HEIGHT": "1000"}}
                     for i in (1, 2)]}
    loose = _held("e1", loose_id, ["s1.r1", "s1.r2"])
    typed = _held("e2", typed_id, [])
    typed["type"].update(status="confirmed", rung="spec_item", page="S9")
    ks = _ks([loose, typed], [{"id": "s1", "kind": "window"}])
    R.openings(ks, DIC, {"rows": rows, "texts": {}, "pages": []})
    assert typed["rows"] == ["s1.r1", "s1.r2"] and loose["outcome"] == "question"
    assert typed["quantities"]["nr"] == 2 and typed["quantities"]["m2"] == 2.4


def test_legend_match_reads_aka_words_and_skips_generic_head_nouns():
    corpus = R._corpus(DIC, R.LEGEND_GROUPS)
    assert R.pick_node("MANUAL CALL POINT", corpus)[0] == "comms.call_point_nr"
    assert R.pick_node("Directional recessed light fitting", corpus)[0] == "lighting.downlight_nr"
    assert R.pick_node("LED BATTEN LIGHT", corpus)[0] == "lighting.batten_nr"
    assert R.NOT_ITEM.search("RED - HEATING (FLOW AND RETURN)")


def test_title_skip_and_opening_sheets_and_views_cite_without_new_entries():
    from extract import sheetmap as M
    assert M.title_kind({"title": "CCTV Drainage Survey"}) == "drainage_survey"
    assert M.title_kind({"title": "EXISTING ELEVATIONS"}) == "existing"
    assert not M.title_kind({"title": "PROPOSED ELEVATIONS"})
    assert M.sheet_kind({"title": "Project Summary", "kind": "schedule"}) == "drainage_survey"
    assert M.role("existing", "7.1.1") == "source" and M.role("existing", "2.5.1") == "check"
    assert M.role("planning_image", "2.5.1") == "materials"
    ks = {"entries": [{"id": "e1", "node": "int_door.room_fd30", "outcome": "listed", "rows": ["r1"], "page": "P1"},
                      {"id": "e2", "node": "ext_window.timber_m2", "outcome": "listed", "rows": ["r2"]}]}
    inp = {"pages": [{"ref": "P9", "title": "Internal Door Elevations", "kind": "elevation"}], "texts": {}}
    assert R.opening_sheets(ks, DIC, inp) == ["e1"]
    assert ks["entries"][0]["checks"] == [{"page": "P9", "what": "quantity"}] and "checks" not in ks["entries"][1]
    assert len(ks["entries"]) == 2


def test_sheet_roles_drop_a_duplicate_view_and_turn_cited_into_checks():
    ks = {"entries": [{"id": "e1", "node": "int_door.room_fd30", "outcome": "listed", "page": "P1", "cited": ["P2"]}]}
    words = "door frame lining leaf ironmongery hall kitchen bedroom landing"
    inp = {"pages": [{"ref": "P2", "title": "Proposed Plans", "kind": "plan"},
                     {"ref": "P3", "title": "Proposed Plans (r1c2)", "kind": "plan"}],
           "texts": {"P2": {"text": words}, "P3": {"text": words}}, "rows": {"rows": []}}
    R.sheet_roles(ks, DIC, inp)
    e = ks["entries"][0]
    assert "cited" not in e and e["checks"] == [{"page": "P2", "what": "quantity"}]
    assert ks["sheets_dropped"] == [{"page": "P3", "same_as": "P2", "reason": "same view as P2: a duplicate revision"}]


def test_report_pages_picked_by_file_and_page_words():
    from extract import reports as RP
    assert RP.pick("Asbestos Survey.pdf", "anything") == ("asbestos_survey", "asbestos survey report")
    assert RP.pick("CCTV Drainage Survey.pdf", "x") == ("drainage_survey", "drainage survey report")
    assert RP.pick("Topographical Survey.pdf", "levels and trees") is None
    assert RP.pick("Site Investigation Report.pdf", "page 9 comments on the ground conditions") == \
        ("ground_report", "ground report summary")
    assert RP.pick("Site Investigation Report.pdf", "laboratory testing of samples") is None


def test_existing_plans_with_changed_rooms_give_one_strip_out_entry_to_confirm():
    ks = {"buildings": [{"id": "b1"}], "entries": [], "questions": []}
    inp = {"pages": [{"ref": "P1", "title": "Existing Floor Plans", "kind": "plan", "notes": ""},
                     {"ref": "P2", "title": "Proposed Floor Plans", "kind": "plan", "notes": ""}],
           "texts": {"P1": {"text": "KITCHEN 12 m2 DINING ROOM 14 m2"}, "P2": {"text": "KITCHEN / DINING 30 m2"}},
           "rows": {"rows": []}}
    R.existing_works(ks, DIC, inp)
    (e,) = ks["entries"]
    assert e["node"] == "alter.strip_out_item" and e["type"]["status"] == "to_confirm" and e["page"] == "P1"
    assert e["checks"] == [{"page": "P2", "what": "quantity"}]


def test_a_usual_item_a_key_line_names_is_listed_again_and_the_check_catches_it():
    e = _held("e1", "local_vent.fan_nr", [], outcome="question", locator=None)
    e["type"].update(status="to_confirm", rung="usual", page=None, label=None)
    ks = _ks([e], [])
    R._ask(ks, "e1", e["node"], "other", "usual item")
    texts = {"P2": {"text": "KEY\nextract fan to wet rooms", "notes": ""}}
    assert K.named_on(NODES["local_vent.fan_nr"], texts) == "P2"
    assert K.named_on(NODES["local_vent.fan_nr"], {"P2": {"text": "cooker hood\nfan coil", "notes": ""}}) is None
    R.named_again(ks, DIC, {"texts": texts, "rows": {"rows": []}, "pages": []})
    assert e["outcome"] == "listed" and e["page"] == "P2" and e["type"]["status"] == "to_confirm"
    assert {q["kind"] for q in ks["questions"]} == {"type", "locator"}


def test_legend_rows_go_to_nr_nodes_and_outlets_to_the_outlet():
    assert R.pick_legend("TV aerial outlet", DIC)[0] == "comms.tv_outlet_nr"
    assert R.pick_legend("Strip light", DIC)[0] == "lighting.batten_nr"
    assert NODES[R.pick_legend("Underfloor heating system by others", DIC)[0]]["unit"] != "nr"


def test_openings_one_entry_per_type_rows_alike_but_mark_and_room_are_one_type():
    node = "int_door.room_none"
    cells = lambda m, w, room: {"REF": m, "STRUCTURAL OPENING WIDTH": w, "STRUCTURAL OPENING HEIGHT": "2100",
                                "ROOM": room}
    rows = {"rows": [{"id": f"s1.r{i}", "schedule": "s1", "page": "P2", "tag": m, "count": 1, "cells": cells(m, w, r)}
                     for i, (m, w, r) in enumerate([("D1", "900", "Bed 1"), ("D2", "900", "Bed 2"),
                                                    ("D3", "800", "WC")])]}
    for r in rows["rows"]:
        r["axes"] = {}
    e = _held("e1", node, ["s1.r0", "s1.r1", "s1.r2"])
    ks = _ks([e], [{"id": "s1", "kind": "door"}])
    R.per_type(ks, DIC, {"rows": rows, "texts": {}, "pages": []})
    got = sorted((x["type"]["mark"], x["type"]["codes"], x["quantities"]["nr"]) for x in ks["entries"])
    assert got == [("D1", ["D1", "D2"], 2), ("D3", ["D3"], 1)]
    assert not [p for p in K.check_keyset(ks, DIC, {"schedules": [{"id": "s1"}], **rows}, {}) if "twice" in p]
