"""Golden bug W1.84 (tech-golden.md, golden bug register; ADR 0066), cause K28 tightened: W1.83 let any entry on the
same NRM item code (x.y.z) hold a key item, so a real services key typed not_takeoff was quiet again: twin and
shaver sockets "held" by single and USB sockets (5.8.2), downlights and wall lights by a pendant point (5.8.3).
An item is held only by an entry on its own node or one citing its row or legend line. Invented job; node ids and
made-up words only: no firm's text, no model.
"""
import pytest

from tests.test_tech_golden_w181 import FINISHES, SKIRTING, _entry, _job, _key_rows

pytestmark = [pytest.mark.techgolden]

KEY = ["Twin switched socket outlet", "Shaver socket", "Downlight", "Wall light"]
SIBLINGS = [_entry("n1", "power.single_socket_nr"), _entry("n2", "power.usb_socket_nr"),
            _entry("n3", "lighting.pendant_point_nr")]
NOT_TAKEOFF = [{"id": "s9", "kind": "not_takeoff", "reason": "services key"}]


def test_w184_sibling_nodes_of_the_same_nrm_item_hold_no_key_item():
    rep = _job(schedules=NOT_TAKEOFF, rows=_key_rows("s9", KEY), entries=FINISHES + SKIRTING + SIBLINGS)
    assert rep["hidden_keys"] == {"s9": 4}                                    # old code: {} (5.8.2, 5.8.3 held)
    assert "key s9 on P001 typed not_takeoff but holds 4 take-off items" in rep["misses"] and not rep["passes"]


def test_w184_own_node_or_a_cited_row_still_holds():
    own = [_entry("o1", "power.twin_socket_nr"), _entry("o2", "power.shaver_socket_nr", outcome="question"),
           _entry("o3", "lighting.downlight_nr"), _entry("o4", "lighting.pendant_point_nr") | {"rows": ["s9.r4"]}]
    rep = _job(schedules=NOT_TAKEOFF, rows=_key_rows("s9", KEY), entries=FINISHES + SKIRTING + SIBLINGS + own)
    assert rep["hidden_keys"] == {}
