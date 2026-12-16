"""Technical golden set, W1.110: an implied entry cites its parents' sheets (cause K46; tech-golden.md, golden bug
register; ADR 0066, ADR 0079 IMPLIED). An invented bench house; node ids only: no firm's text, no model.

T-W1110  every row of implies.v1.json (I1 to I16) fired by one parent that cites its sheet only by `page` (a wall
         listed from a plan), or only by a schedule row. On main the companion copied the first parent's type page
         alone, so it cited no sheet and test 1 said "has no source sheet" (W1.109, F-007 e163, I15 moisture board);
         the house then refused the inventory unless the miss was accepted by hand.
"""
import json

import pytest

from extract import fillcheck as F
from extract import keyset as K
from extract import keyset_implies as I

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)
ROWS = I.load()


def _entry(eid, node, storeys=("all",), buildings=("B1",), page=None, rows=()):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "type": {"status": "to_confirm", "page": None, "label": None, "rung": "plan_label", "codes": [],
                     "axes": dict(n.get("type") or {})},
            "locator": None, "buildings": list(buildings), "storeys": list(storeys), "rooms": [],
            "rows": list(rows), "unit": n["unit"], "flags": [], "page": page, "expect_count": None}


def _ks(entries):
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "site"}], "schedules": [],
            "entries": list(entries), "questions": []}


def _bench(row, by_row=False):
    """One parent on the row's first parent node, citing P007 by `page` (or schedule row R1 on P008), on the
    ground floor of B1 (a site wall on `site`), and an entry on the row's first `on` node where it has one."""
    parent = row["parents"][0]
    site = parent.startswith(("bnd_wall.", "water_main."))
    cite = {"rows": ["R1"]} if by_row else {"page": "P007"}
    es = [_entry("e1", parent, ("gf",), ("site",) if site else ("B1",), **cite)]
    if row.get("on"):
        es.append(_entry("e2", row["on"][0], ("gf",), page="P009"))
    if row.get("needs"):                               # W1.130: a row that needs a tile finish drawn somewhere
        es.append(_entry("e3", row["needs"][0], ("gf",), page="P009"))
    return _ks(es)


INP = {"rows": {"rows": [{"id": "R1", "page": "P008"}]}}


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
@pytest.mark.parametrize("by_row", [False, True], ids=["page", "schedule row"])
def test_w1110_every_implied_entry_cites_its_parents_sheet(row, by_row):
    ks = _bench(row, by_row)
    added = I.implied_companions(ks, DIC, INP, rows=[row])
    assert len(added) == 1, f"{row['id']}: the row must fire on the bench"
    e = next(x for x in ks["entries"] if x["id"] == added[0])
    want = "P008" if by_row else "P007"
    row_page = {r["id"]: r["page"] for r in INP["rows"]["rows"]}
    assert F._sources(e, row_page) == {want}            # test 1's own reader: a source sheet, no miss
    assert e["implied"]["pages"] == [want] and e["implied"]["reason"] == f"implied by e1 ({row['parents'][0]})"


def test_w1110_parents_pages_are_all_kept_in_order_once():
    row = next(r for r in ROWS if r["id"] == "I6")
    ks = _ks([_entry("e1", "ext_wall.brick", ("gf",), page="P004"),
              _entry("e2", "ext_wall.block", ("gf",), page="P003", rows=["R1"]),
              _entry("e3", "ext_wall.cavity_masonry", ("gf",), page="P004")])
    added = I.implied_companions(ks, DIC, INP, rows=[row])
    e = next(x for x in ks["entries"] if x["id"] == added[0])
    assert e["type"]["page"] == "P004" and e["implied"]["pages"] == ["P004", "P003", "P008"]


def test_w1110_test1_stays_strict_for_an_entry_that_cites_nothing():
    """The fix is in the rebuild, not in test 1: a listed entry with no sheet is still a miss."""
    e = _entry("e9", "ext_wall.brick", ("gf",))
    assert F._sources(e, {}) == set()
