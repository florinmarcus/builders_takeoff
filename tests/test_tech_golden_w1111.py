"""Technical golden set, W1.111 (ADR 0066; causes.md K47): a legend item is held by another entry only when that
entry's node name has 2+ words, sits in the item's element family (x.y) and carries more of the item's words than
the item's own node does.

Golden bug (W1.109, F-007 houses r1 and r2 on main 9bf5956; numbers only): W1.100's held_elsewhere gave the strip
light item to the strip foundation entry (node name one word, 'strip', 1.1 not 5.8) and the external PIR wall light
item to the internal wall light entry (its name 'wall light' inside the item, the own 'ext wall light' not); the
house asked instead of counting: R40 (2) and R41 (4) from within 10% to not found in both runs.
Bench (invented, no firm data): entries as F-007's shape, node ids and legend words written here.
"""
import pytest

from extract.measurement import services as S

pytestmark = [pytest.mark.techgolden]


def _e(i, node, group, legend=()):
    return {"id": i, "node": node, "group": group, "outcome": "listed", "buildings": ["B1"],
            "legend": [{"text": t} for t in legend]}


STRIP = _e("e1", "lighting.batten_nr", "5.8", ["Strip light fitting"])
FOUND = _e("e2", "fnd.strip_m", "1.1")
EXT = _e("e3", "lighting.ext_wall_light_nr", "5.8",
         ["Wall mounted external low energy light fitting with passive infra-red sensor"])
INT = _e("e4", "lighting.wall_light_nr", "5.8", ["Internal wall mounted light"])
TWIN = _e("e5", "power.twin_socket_nr", "5.8",
          ["Double switched socket outlet at low level", "Double switched socket outlets with integral USB charger socket"])
USB = _e("e6", "power.usb_socket_nr", "5.8")
ALL = [STRIP, FOUND, EXT, INT, TWIN, USB]


def test_w1111_a_strip_light_is_never_the_strip_foundations():
    """Fails on main 79a3537: held by e2 (one word 'strip', another element family)."""
    assert S.held_elsewhere(STRIP["legend"][0], STRIP, ALL) is None


def test_w1111_the_external_wall_light_stays_on_its_own_entry():
    """Fails on main: held by e4 ('wall light' inside the item; 'ext' is not a word of it)."""
    assert S.held_elsewhere(EXT["legend"][0], EXT, ALL) is None


def test_w1111_one_word_names_and_other_families_never_hold():
    two_words_other_family = _e("e7", "fnd.strip_light_m", "1.1")
    assert S.held_elsewhere(STRIP["legend"][0], STRIP, [STRIP, two_words_other_family]) is None


def test_w1111_control_the_usb_item_is_still_the_usb_sockets():
    """W1.100's case kept: 'usb socket' (2 words, 5.8) carries more of the item than 'twin socket' (socket only)."""
    assert S.held_elsewhere(TWIN["legend"][1], TWIN, ALL)["id"] == "e6"
    assert S.held_elsewhere(TWIN["legend"][0], TWIN, ALL) is None
    assert [x["text"] for x in S.own_legend(TWIN, ALL)["legend"]] == ["Double switched socket outlet at low level"]
