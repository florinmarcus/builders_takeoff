"""W1.206 prototype (scratch): storeys and a height per wall through the BIM model, on a made-up building.

A 10 x 8 m main block of 2 storeys (2.7 m + 2.5 m to the eaves) with a 4 x 3 m single-storey wing (2.4 m) on its
east side; 300 mm walls. No firm data: every number here is invented.
"""
from proto.w1206 import heights as H

T = 0.3
# outer face, clockwise seen with y up negative (as the prototype's sheets): start top-left
OUTER = [(0, 0), (10, 0), (10, 2), (14, 2), (14, 5), (10, 5), (10, 8), (0, 8)]
INNER = [(T, T), (10 - T, T), (10 - T, 2 + T), (14 - T, 2 + T), (14 - T, 5 - T), (10 - T, 5 - T), (10 - T, 8 - T),
         (T, 8 - T)]
#          north   east-n  wing-n  wing-e  wing-s  east-s  south   west
PARTS_OF = ["P1", "P1", "P2", "P2", "P2", "P1", "P1", "P1"]
LENGTHS = [10, 2, 4, 3, 4, 3, 10, 8]


def h(storey, mm, **kw):
    return {"storey": storey, "height_mm": mm, "source": "printed dimension", "judgement": False, **kw}


MAIN = {"id": "P1", "name": "main block", "heights": [h("ground", 2700), h("first", 2500, to="eaves")]}
WING = {"id": "P2", "name": "wing", "heights": [h("ground", 2400, to="eaves")]}
MEASURED = ["measured"] * 8


def test_wing_walls_take_the_wings_height():
    r = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, WING])
    assert r["accepted"] == 8 and r["closed"] and not r["refused"]
    assert r["storeys"] == [("ground", "added"), ("first", "added")]
    main_len = sum(L for L, p in zip(LENGTHS, PARTS_OF) if p == "P1")      # 33 m
    wing_len = sum(L for L, p in zip(LENGTHS, PARTS_OF) if p == "P2")      # 11 m
    assert r["gross_by_part"] == {"P1": round(main_len * 5.2, 2), "P2": round(wing_len * 2.4, 2)}
    assert r["gross_from_model"] == round(main_len * 5.2 + wing_len * 2.4, 2)   # 198.0 m2
    assert r["gross_basis"] == "calculated" and r["walls_without_area"] == 0


def test_differs_from_one_height_by_the_wing_length_times_the_height_drop():
    per_wall = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, WING])["gross_from_model"]
    one_height = H.to_model(OUTER, INNER, MEASURED, ["P1"] * 8, [MAIN, WING])["gross_from_model"]
    assert one_height == round(44 * 5.2, 2)                                # the old way: 228.8 m2
    assert round(one_height - per_wall, 2) == round(11 * (5.2 - 2.4), 2)    # 30.8 m2, the wing overstated


def test_a_judged_height_is_assumed_with_a_question():
    wing = {**WING, "heights": [h("ground", 2400, judgement=True)]}
    r = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, wing])
    assert r["gross_basis"] == "assumed" and r["gross_from_model"] == 198.0
    assert [(c, n) for _, c, n in r["questions"]] == [(H.Q_HEIGHT, 3)]


def test_a_wall_with_no_part_has_no_area_and_a_question():
    parts_of = PARTS_OF[:3] + [None] + PARTS_OF[4:]                         # the wing's 3 m east wall
    r = H.to_model(OUTER, INNER, MEASURED, parts_of, [MAIN, WING])
    assert r["accepted"] == 8 and r["walls_without_area"] == 1
    assert r["gross_from_model"] == round(198.0 - 3 * 2.4, 2)
    assert [(c, n) for _, c, n in r["questions"]] == [(H.Q_PART, 1)]


def test_a_top_storey_too_low_for_a_storey_is_missing_not_forced():
    main = {**MAIN, "heights": [h("ground", 2700), h("first", 1500, to="eaves")]}   # a room in the roof
    r = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [main, WING])
    assert r["storeys"][0] == ("ground", "added") and r["storeys"][1][1].startswith("height missing (storey-height")
    assert r["gross_by_part"]["P1"] == round(33 * 4.2, 2)                   # the wall's own height still counts


def test_unmeasured_face_and_judged_thickness_stay_assumed():
    basis = MEASURED[:6] + ["ai_point"] + MEASURED[7:]
    r = H.to_model(OUTER, INNER, basis, PARTS_OF, [MAIN, WING])
    assert r["gross_basis"] == "assumed" and (H.Q_FACE, 1) in [(c, n) for _, c, n in r["questions"]]
    r = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, WING], t_judged=True)
    assert r["gross_basis"] == "assumed" and (H.Q_THICK, 8) in [(c, n) for _, c, n in r["questions"]]


def test_outline_joins_walls_in_line_only_within_one_part():
    from proto.w1206 import bim_add2 as B
    pts = OUTER[:7] + [(5, 8)] + OUTER[7:]                     # the south wall traced as two walls in line
    segs = [[pts[i], pts[(i + 1) % len(pts)]] for i in range(len(pts))]
    parts_of = PARTS_OF[:7] + ["P1", "P1"]
    oc, ic, basis, wall_parts, dropped = B.outline(segs, ["measured"] * 9, parts_of, [T] * 9)
    assert len(oc) == 8 and wall_parts == PARTS_OF and dropped == 0
    r = H.to_model(oc, ic, basis, wall_parts, [MAIN, WING])
    assert r["closed"] and r["gross_from_model"] == 198.0
    assert (r["centre_from_model"], r["girth_from_model"]) == (42.8, 44.0)   # outer face 44.0 m less 4 x 0.3 m
