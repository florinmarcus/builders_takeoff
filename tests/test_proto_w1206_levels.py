"""W1.215 scratch prototype: heights from printed numbers (proto/w1206/levels.py) and the no-stand-in rule
(proto/w1206/storeys.py). Made-up input only; no firm data."""
import pytest

from proto.w1206 import levels as L, storeys as ST

SHEET = {"X1": "SECTION A-A  GF FFL 10.000  FF FFL 12.850  parapet 2,750 above floor  3125  yard -0.450  1:50",
         "X2": ""}


def h(read, mm, sheet=None, texts=None, storey="ground", level=0):
    return dict(storey=storey, floor_level_mm=level, height_mm=mm, to="next floor level", read=read,
                printed=None if texts is None else dict(sheet=sheet, texts=texts))


def test_numbers_are_whole_and_lose_sign_and_thousands_comma():
    n = L.numbers("FFL +10.250, wall 2,750 high; 12750 mm; 1:50")
    assert {"10.250", "2750", "12750", "1", "50"} <= n
    assert "750" not in n and "250" not in n


def test_printed_levels_found_in_the_text_give_the_height():
    c = L.confirm(h("printed levels", 2850, "X1", ["10.000", "12.850"]), SHEET)
    assert c["basis"] == L.PRINTED and c["height_mm"] == pytest.approx(2850)


def test_a_chain_of_printed_dimensions_adds_up():
    c = L.confirm(h("printed dimension", 2750, "X1", ["2,750"]), SHEET)
    assert c["basis"] == L.PRINTED and c["height_mm"] == 2750
    c = L.confirm(h("printed dimension", 5875, "X1", ["2750", "3125"]), SHEET)
    assert c["basis"] == L.PRINTED and c["height_mm"] == 5875


def test_a_level_below_the_datum_keeps_its_sign():
    """Yard at -0.450, floor above at 10.000 is no real pair; -0.450 up to 2.400 is 2850, not 1950."""
    sheet = {"X1": "lower ground FFL -0.450  ground FFL 2.400  and some more text"}
    assert L.mm("-0.450") == -450 and L.mm("\u22120.450") == -450 and L.mm("+2.400") == 2400
    c = L.confirm(h("printed levels", 2850, "X1", ["-0.450", "2.400"]), sheet)
    assert c["basis"] == L.PRINTED and c["height_mm"] == pytest.approx(2850)
    c = L.confirm(h("printed levels", 1950, "X1", ["-0.450", "2.400"]), sheet)
    assert c["basis"] == L.ASSUMED and "give 2850" in c["why"]


def test_a_number_that_is_not_in_the_sheets_text_is_not_printed():
    c = L.confirm(h("printed dimension", 2700, "X1", ["2700"]), SHEET)
    assert c["basis"] == L.ASSUMED and "not found" in c["why"] and c["height_mm"] == 2700


def test_pointed_numbers_that_do_not_give_the_height_are_not_printed():
    c = L.confirm(h("printed levels", 3000, "X1", ["10.000", "12.850"]), SHEET)
    assert c["basis"] == L.ASSUMED and "give 2850" in c["why"]


def test_a_sheet_with_no_text_cannot_confirm():
    c = L.confirm(h("printed levels", 2850, "X2", ["10.000", "12.850"]), SHEET)
    assert c["basis"] == L.ASSUMED and "no text" in c["why"]


def test_scaled_is_assumed_and_not_shown_is_missing():
    assert L.confirm(h("scaled", 4500), SHEET)["basis"] == L.ASSUMED
    c = L.confirm(h("not shown", None), SHEET)
    assert c["basis"] == L.MISSING and c["height_mm"] is None


def test_parts_keep_their_ids_and_never_their_old_heights():
    saved = [dict(id="P1", name="main", heights=[dict(storey="ground", height_mm=2600, judgement=True)]),
             dict(id="P2", name="wing", heights=[dict(storey="ground", height_mm=9999)]),
             dict(id="P3", name="store", heights=[dict(storey="ground", height_mm=5000)])]
    ans = dict(parts=[dict(id="P1", heights=[h("printed levels", 2850, "X1", ["10.000", "12.850"]),
                                             h("not shown", None, storey="first", level=2850),
                                             h("scaled", 2400, storey="second", level=5250)]),
                      dict(id="P2", heights=[h("scaled", 3100)]),
                      dict(id="P3", heights=[])])
    parts, rows = L.parts_for_model(saved, ans, SHEET)
    by = {p["id"]: p for p in parts}
    assert [x["height_mm"] for x in by["P1"]["heights"]] == [2850]         # stops at the missing first storey
    assert by["P1"]["heights"][0]["judgement"] is False
    assert by["P2"]["heights"][0]["height_mm"] == 3100 and by["P2"]["heights"][0]["judgement"] is True
    assert by["P3"]["heights"] == []                                        # the old 5000 is not a stand-in
    t = L.tally(rows)
    assert (t[L.PRINTED], t[L.ASSUMED], t[L.MISSING]) == (1, 2, 2)
    assert [r["used"] for r in rows if r["part"] == "P1"] == [True, False, False]


def _box(x0, y0, x1, y1, t=0.3):
    outer = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    inner = [(x0 + t, y0 + t), (x1 - t, y0 + t), (x1 - t, y1 - t), (x0 + t, y1 - t)]
    return outer, inner


def test_without_a_stand_in_a_part_with_no_height_has_no_area_and_is_listed():
    """A 10 x 8 m block: three walls of P1 (2.9 m, printed) and one wall of P2, a part with no height read."""
    outer, inner = _box(0, 0, 10, 8)
    parts = [dict(id="P1", heights=[dict(storey="ground", height_mm=2900, floor_level_mm=0, source="printed dimension", judgement=False)]),
             dict(id="P2", heights=[])]
    floors = {0: dict(outer=outer, inner=inner, basis=["measured"] * 4, parts=["P1", "P1", "P1", "P2"])}
    old = ST.to_storey_model(parts, floors, 5.4)                            # W1.213: the building's 5.4 m stands in
    new = ST.to_storey_model(parts, floors, None, stand_in=False)
    assert old["fallback_walls"] == 1 and old["gross"] == pytest.approx((10 + 8 + 10) * 2.9 + 8 * 5.4)
    assert new["fallback_walls"] == 0 and new["walls_without_area"] == 1
    assert new["gross"] == pytest.approx((10 + 8 + 10) * 2.9)
    assert new["not_measured"] == [dict(storey=0, wall=3, part="P2", length=8.0)] and new["not_measured_m"] == 8.0


def test_without_a_stand_in_the_fallback_height_is_ignored_even_if_given():
    outer, inner = _box(0, 0, 6, 4)
    floors = {0: dict(outer=outer, inner=inner, basis=["measured"] * 4, parts=[None] * 4)}
    new = ST.to_storey_model([], floors, 5.0, stand_in=False)
    assert new["gross"] == 0 and new["walls_without_area"] == 4 and new["not_measured_m"] == 20.0


def test_without_a_stand_in_an_upper_wall_takes_no_height_from_the_main_part():
    """Two storeys of a 10 x 8 m block. P1 has both storey heights; P2 has none and holds one first-floor wall."""
    outer, inner = _box(0, 0, 10, 8)
    hs = [dict(storey="ground", height_mm=2900, floor_level_mm=0, source="printed dimension", judgement=False),
          dict(storey="first", height_mm=2700, floor_level_mm=2900, source="printed dimension", judgement=False)]
    parts = [dict(id="P1", heights=hs), dict(id="P2", heights=[])]
    floors = {0: dict(outer=outer, inner=inner, basis=["measured"] * 4, parts=["P1"] * 4),
              1: dict(outer=outer, inner=inner, basis=["measured"] * 4, parts=["P1", "P1", "P1", "P2"])}
    old = ST.to_storey_model(parts, floors, None)                   # W1.213: the main part's first storey stands in
    new = ST.to_storey_model(parts, floors, None, stand_in=False)
    assert old["gross"] == pytest.approx(36 * 2.9 + 36 * 2.7) and old["fallback_walls"] == 1
    assert new["gross"] == pytest.approx(36 * 2.9 + 28 * 2.7) and new["fallback_walls"] == 0
    assert new["not_measured"] == [dict(storey=1, wall=3, part="P2", length=8.0)]
    assert new["faces"][(1, 3)]["area"] is None


def test_a_missing_upper_storey_with_no_traced_plan_is_said_not_swallowed():
    """Ground storey printed, first storey 'not shown', only the ground floor plan traced: the ground walls keep
    their own area, each gets a question, and the 36 m of wall above them is listed as not measured."""
    saved = [dict(id="P1", name="main")]
    ans = dict(parts=[dict(id="P1", heights=[h("printed dimension", 2750, "X1", ["2750"]),
                                             h("not shown", None, storey="first", level=2750)])])
    parts, _ = L.parts_for_model(saved, ans, SHEET)
    assert parts[0]["missing_above"] == 1 and len(parts[0]["heights"]) == 1
    outer, inner = _box(0, 0, 10, 8)
    floors = {0: dict(outer=outer, inner=inner, basis=["measured"] * 4, parts=["P1"] * 4)}
    x = ST.to_storey_model(parts, floors, None, stand_in=False)
    assert x["gross"] == pytest.approx(36 * 2.75) and x["not_measured"] == []
    assert x["above_not_measured_m"] == 36.0 and {w["storey"] for w in x["above_not_measured"]} == {1}
    assert any(q[0] == ST.Q_ABOVE and q[2] == 4 for q in x["questions"])
    whole = [dict(id="P1", heights=parts[0]["heights"], missing_above=0)]      # a one-storey part: nothing above
    assert ST.to_storey_model(whole, floors, None, stand_in=False)["above_not_measured"] == []
