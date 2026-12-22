"""W1.204: dictionary 2.8 adds nodes for firm lines our item list could not place (no-node holes, ADR 0110), only
where the NRM 1 element already exists; each is marked `since: 2.8`, so `as_of(dic, "2.7")` gives the old list back
for the old prompt-bench records."""
from evals import dictionary as DI
from evals import nrm2 as N2

NEW = {"fnd.steel_encasement_m3": ("1.1.1", "m3"), "kitchen.units_m": ("4.1.2", "m"),
       "kitchen.utility_units_m": ("4.1.2", "m"), "fittings.wardrobe_m": ("4.1.1", "m"),
       "fittings.media_wall_m": ("4.1.1", "m"), "ext_window.decoration_nr": ("2.6.1", "nr"),
       "ext_wall.dressing_paint_m": ("2.5.1", "m"), "int_trim.paint_m": ("3.1.1", "m"),
       "int_wall.niche_nr": ("2.7.1", "nr"), "int_wall.false_chimney_breast_nr": ("2.7.1", "nr")}


def test_the_added_nodes_sit_in_existing_elements_and_pass_the_checks():
    dic = DI.load()
    assert DI.check_schema(dic) == []
    by = {n["id"]: n for n in DI.nodes(dic)}
    for nid, (el, unit) in NEW.items():
        assert by[nid]["element"] == el and by[nid]["unit"] == unit, nid


def test_the_list_as_of_an_older_version_leaves_out_exactly_the_later_nodes():
    now = DI.load()
    old, mid = DI.as_of(now, "2.7"), DI.as_of(now, "2.8")
    assert old["version"] == "2.7" and DI.check_schema(old) == [] and DI.check_schema(mid) == []
    assert {n["id"] for n in DI.nodes(mid)} - {n["id"] for n in DI.nodes(old)} == set(NEW)
    assert all(n.get("since") == "2.8" for n in DI.nodes(now) if n["id"] in NEW)
    later = {n["id"] for n in DI.nodes(now)} - {n["id"] for n in DI.nodes(mid)}
    assert later and all(n.get("since") == "2.9" for n in DI.nodes(now) if n["id"] in later)


def test_the_new_trade_nodes_have_an_nrm2_section():
    nodes = N2.load()["nodes"]
    for nid in ("fittings.wardrobe_m", "fittings.media_wall_m", "ext_window.decoration_nr",
                "ext_wall.dressing_paint_m", "int_trim.paint_m", "int_wall.niche_nr", "int_wall.false_chimney_breast_nr"):
        assert nodes[nid]["section"] in ("20", "22", "29"), nid


def test_nodes_whose_nrm2_unit_differs_are_added_beside_the_old_ones():
    """W1.205: NRM 2 measures fair ends (section 20) and architraves (section 22) by length, and skirting paint
    (section 29) by girth band; new nodes in m sit beside the old ones, which stay for the keys that use them."""
    by = {n["id"]: n for n in DI.nodes(DI.load())}
    for old, new in (("int_wall.fair_end_nr", "int_wall.fair_end_m"), ("int_door.trim_nr", "int_door.trim_m"),
                     ("floor_finish.skirting_paint_m2", "floor_finish.skirting_paint_m")):
        assert by[new]["unit"] == "m" and by[new]["element"] == by[old]["element"] and by[new]["since"] == "2.9"


def test_no_retired_alias_is_also_a_live_node():
    dic = DI.load()
    assert DI.check_schema(dic) == []
    assert any("is also a live node" in p for p in DI.check_schema(dic | {"merged": {"int_door.trim_m": "x"}}))
