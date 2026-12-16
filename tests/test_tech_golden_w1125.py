"""Technical golden set, W1.125 (ADR 0066; causes.md K56): rule `implies` made a twin the inventory check refuses.

Golden bug (W1.120 on F-007, main 78dc22e; numbers only):
  K56  W1.120 made I13 (tray -> screen) per storey. F-007 holds a screen entry on gf (e76) and trays on ff: the
       rebuild added a second screen entry on ff (e164), and the inventory check refused it ("node
       san_anc.shower_screen_nr twice in building B1"), so `--rebuild implies` failed on F-007. The fix widens the
       entry already on the companion node (ff added, id kept, `widened` names the row and parents, an `other`
       question asks); a node absent from the building still gets an entry of its own (control).

Bench T-W1125 (invented, no firm data, no model).
"""
from extract import dictionary as DI
from extract import keyset as K
from extract import keyset_implies as KI

DIC = DI.load()
NODES = K.dict_nodes(DIC)
I13 = [r for r in KI.load() if r["id"] == "I13"]


def _e(i, node, storeys, **kw):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "unit": n["unit"], "buildings": ["B1"], "storeys": list(storeys), "rooms": [], "page": None,
            "type": {"status": "confirmed", "codes": [], "page": "P003"}, "rows": [], "flags": [],
            "locator": {"page": "P003", "label": "x"}} | kw


def _ks(screen=True):
    es = [_e("e10", "sanitary.shower_tray_nr", ["ff"], page="P004")]
    if screen:
        es.append(_e("e76", "san_anc.shower_screen_nr", ["gf"]))
    return {"job": "T-W1125", "buildings": [{"id": "B1"}, {"id": "site"}], "questions": [], "schedules": [],
            "entries": es}


def _twins(ks):
    return [p for p in K.check_keyset(ks, DIC, {"schedules": [], "rows": []}, {}) if "twice in building" in p]


def test_w1125_a_screen_on_another_storey_is_widened_not_twinned():
    """Fails on main: a second screen entry on ff, refused by the check as one node twice in B1."""
    ks = _ks()
    got = KI.implied_companions(ks, DIC, rows=I13)
    screens = [e for e in ks["entries"] if e["node"] == "san_anc.shower_screen_nr"]
    assert got == ["e76"]
    assert [(e["id"], e["storeys"]) for e in screens] == [("e76", ["gf", "ff"])]
    assert _twins(ks) == []
    w = screens[0]["widened"]
    assert [(x["rule"], x["by"], x["storeys"]) for x in w] == [("I13", ["e10"], ["ff"])]
    assert w[0]["pages"] == ["P003", "P004"]                  # type page, then its own page; once each
    assert screens[0]["type"]["status"] == "confirmed" and "quantity" not in screens[0]
    q = [q for q in ks["questions"] if q["entry"] == "e76"]
    assert [x["kind"] for x in q] == ["other"] and "on ff: implied by e10" in q[0]["text"]


def test_w1125_a_second_rebuild_changes_nothing():
    ks = _ks()
    KI.implied_companions(ks, DIC, rows=I13)
    assert KI.implied_companions(ks, DIC, rows=I13) == []


def test_w1125_control_a_node_absent_from_the_building_gets_its_own_entry():
    ks = _ks(screen=False)
    got = KI.implied_companions(ks, DIC, rows=I13)
    made = [e for e in ks["entries"] if e["id"] in got]
    assert [(e["node"], e["storeys"], e["implied"]["rule"]) for e in made] == [
        ("san_anc.shower_screen_nr", ["ff"], "I13")]
    assert "widened" not in made[0] and _twins(ks) == []


def test_w1125_control_an_unless_node_held_elsewhere_still_adds_the_companion():
    """I6: a gf wall, a foundation base (an `unless` node) held on ff only: the strip foundation is another node,
    so it gets its own entry on gf; nothing is widened."""
    rows = [r for r in KI.load() if r["id"] == "I6"]
    wall = rows[0]["parents"][0]
    base = rows[0]["unless"][0]
    ks = {"job": "T-W1125", "buildings": [{"id": "B1"}, {"id": "site"}], "questions": [], "schedules": [],
          "entries": [_e("e1", wall, ["gf"]), _e("e2", base, ["ff"])]}
    got = KI.implied_companions(ks, DIC, rows=rows)
    made = [e for e in ks["entries"] if e["id"] in got]
    assert [(e["node"], e["storeys"]) for e in made] == [(rows[0]["companion"], ["gf"])]
    assert all("widened" not in e for e in ks["entries"])
