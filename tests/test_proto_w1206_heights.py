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


# ---- W1.209 step 2: one BIM model per part -------------------------------------------------------------------

def test_part_models_give_the_same_area_as_one_model_when_the_wing_is_lower():
    r = H.to_part_models(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, WING])
    assert r["accepted"] == 8 and not r["refused"] and r["gross_from_model"] == 198.0
    assert r["parts"]["P1"]["area"] == round(33 * 5.2, 2) and r["parts"]["P2"]["area"] == round(11 * 2.4, 2)
    assert r["fallback_walls"] == 0 and r["gross_basis"] == "calculated"
    assert r["axis_sum"] == round(44 - 4 * T, 2)   # 6 outward corners less 2 inward: 4 x T off the outer 44 m
    assert not r["closed"]                    # a part's outside walls are not a loop on their own


def test_a_one_storey_wing_taller_than_the_main_ground_storey_is_kept():
    tall = {**WING, "heights": [h("ground", 3065, to="parapet top")]}      # taller than the main block's 2.7 m ground storey
    one = H.to_model(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, tall])
    assert len(one["refused"]) == 3 and all(x.startswith("wall-taller") for x in one["refused"])   # the single model loses them
    r = H.to_part_models(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, tall])
    assert not r["refused"] and r["gross_from_model"] == round(33 * 5.2 + 11 * 3.065, 2)


def test_a_wall_with_no_part_takes_the_one_height_as_a_marked_guess():
    parts_of = PARTS_OF[:3] + [None] + PARTS_OF[4:]                         # the wing's 3 m east wall
    r = H.to_part_models(OUTER, INNER, MEASURED, parts_of, [MAIN, WING], fallback_m=5.2)
    assert r["accepted"] == 8 and r["fallback_walls"] == 1 and r["fallback_area"] == round(3 * 5.2, 2)
    assert r["gross_from_model"] == round(33 * 5.2 + 8 * 2.4 + 3 * 5.2, 2) and r["gross_basis"] == "assumed"
    assert (H.NO_PART, H.Q_FALLBACK, 1) in r["questions"]


def test_a_part_with_no_height_takes_the_one_height_and_without_one_has_no_area():
    wing = {**WING, "heights": []}
    r = H.to_part_models(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, wing], fallback_m=5.2)
    assert r["fallback_walls"] == 3 and r["gross_from_model"] == round(44 * 5.2, 2)
    r = H.to_part_models(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, wing])
    assert r["walls_without_area"] == 3 and r["gross_from_model"] == round(33 * 5.2, 2)


def test_one_part_alone_closes_and_gives_the_centre_line():
    r = H.to_part_models(OUTER, INNER, MEASURED, ["P1"] * 8, [MAIN, WING])
    assert r["closed"] and r["centre_from_model"] == round(44 - 4 * T, 2) == r["axis_sum"]


# ---- W1.210: openings beside the BIM model (plain code, made-up numbers) --------------------------------------

from proto.w1206 import openings as OP

WALLS = {1: {"length": 10.0, "height": 5.2, "in_model": True}, 2: {"length": 3.0, "height": 2.4, "in_model": True},
         3: {"length": 4.0, "height": None, "in_model": True}, 4: {"length": 2.0, "height": 2.4, "in_model": False}}


def op(i, wall, w, h, along, base):
    return {"id": i, "wall": wall, "width": w, "height": h, "along": along, "base": base}


def test_an_opening_in_its_wall_is_taken_off_that_wall_only():
    r = H.to_part_models(OUTER, INNER, MEASURED, PARTS_OF, [MAIN, WING])
    faces = r["wall_faces"]
    assert faces[0] == {"part": "P1", "length": 10.0, "height": 5.2, "area": 52.0} and round(faces[3]["area"], 6) == 7.2
    acc, ref = OP.check([op("O1", 0, 1.2, 1.35, 2.0, 0.9), op("O2", 0, 1.2, 1.35, 2.0, 3.6), op("O3", 3, 0.9, 2.1, 1.5, 0.0)],
                        {k: {"length": f["length"], "height": f["height"], "in_model": True} for k, f in faces.items()})
    assert len(acc) == 3 and not ref                       # O2 is above O1 on the upper storey: no overlap
    n = OP.net({k: round(f["area"], 6) for k, f in faces.items()}, acc)
    assert n["per_wall"][0] == round(52.0 - 2 * 1.2 * 1.35, 3) and n["per_wall"][3] == round(7.2 - 0.9 * 2.1, 3)
    assert n["openings"] == round(2 * 1.2 * 1.35 + 0.9 * 2.1, 2) and n["net"] == round(198.0 - n["openings"], 2) and n["over"] == 0


def test_openings_that_cannot_be_in_the_wall_are_refused_with_a_reason():
    ops = [op("ok", 1, 1.2, 1.35, 5.0, 0.9),
           op("wide", 2, 3.6, 1.0, 1.5, 0.9),              # wider than its 3 m wall
           op("high", 2, 1.0, 1.2, 1.5, 1.6),              # head at 2.8 m in a 2.4 m wall: a roof window
           op("low", 1, 1.0, 1.0, 8.0, -0.8),
           op("off", 1, 2.0, 1.0, 9.6, 0.9),               # runs 0.6 m past the wall's end
           op("lap", 1, 1.2, 1.35, 5.5, 1.0),              # over "ok"
           op("nowall", 9, 1.0, 1.0, 1.0, 0.9), op("refused", 4, 1.0, 1.0, 1.0, 0.9), op("noheight", 3, 1.0, 1.0, 1.0, 0.9),
           op("nosize", 1, None, 1.0, 1.0, 0.9), op("noplace", 1, 1.0, 1.0, None, 0.9)]
    acc, ref = OP.check(ops, WALLS)
    assert [o["id"] for o in acc] == ["ok"]
    assert [(i, rule) for i, rule, _ in ref] == [
        ("wide", "opening-wider"), ("high", "opening-above-wall"), ("low", "opening-below-wall"), ("off", "opening-off-wall"),
        ("lap", "opening-overlap"), ("nowall", "opening-no-wall"), ("refused", "opening-wall-refused"),
        ("noheight", "opening-wall-no-height"), ("nosize", "opening-no-size"), ("noplace", "opening-no-place")]
    assert all(reason for _, _, reason in ref)             # never dropped silently


def test_side_by_side_openings_do_not_overlap_and_a_wall_cannot_go_below_zero():
    acc, ref = OP.check([op("a", 1, 1.2, 1.35, 2.0, 0.9), op("b", 1, 1.2, 1.35, 3.3, 0.9)], WALLS)   # 0.1 m apart
    assert len(acc) == 2 and not ref
    n = OP.net({2: 7.2}, [op("big", 2, 3.0, 2.6, 1.5, 0.0)])
    assert n["per_wall"][2] == 0 and n["over"] == round(7.8 - 7.2, 2) and n["openings"] == 7.2


def rect(x0, y0, x1, y1):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(c[i], c[(i + 1) % 4]) for i in range(4)]


def test_size_is_measured_on_the_drawn_lines_around_the_ais_box():
    drawn = rect(10.0, 5.0, 11.2, 6.35) + rect(10.07, 5.07, 11.13, 6.28)        # the opening and its frame inside
    courses = [((0.0, y / 10), (30.0, y / 10)) for y in range(40, 80)]         # brick courses run long: not edges
    o = {"box": [10.1, 5.1, 11.1, 6.3], "width_mm": 1000, "height_mm": 1200}
    assert OP.snap(o["box"], drawn + courses) == (1.2, 1.35)                    # the outermost drawn edge, not the frame
    assert OP.size(o, drawn + courses)[:3] == (1.2, 1.35, "scaled")
    assert OP.snap(o["box"], courses) is None
    assert OP.size(o, courses)[:3] == (1.0, 1.2, "assumed")                     # not measured: the AI's size, a question
    assert OP.size({"box": [10.1, 5.1, 11.1, 6.3]}, [])[2] == "assumed" and OP.size({}, [])[2] == "missing"


def test_a_printed_size_counts_only_when_code_finds_it_in_the_sheets_text():
    o = {"box": [10.1, 5.1, 11.1, 6.3], "width_mm": 1200, "height_mm": 1300,
         "printed": {"file": "S1", "width_mm": 1210, "height_mm": 1350, "text": "1210 x 1350"}}
    assert OP.size(o, [], "W01  Bedroom  1210 x 1350  uPVC")[:3] == (1.21, 1.35, "printed")
    assert OP.size(o, [], "W01  Bedroom  1210 x 2350  uPVC")[:3] == (1.2, 1.3, "assumed")     # 1350 is not printed there
    assert not OP.printed_ok("12100 x 1350", 1210, 1350) and not OP.printed_ok("", 1210, 1350)


def test_a_foreshortened_view_is_not_measured():
    drawn = rect(10.0, 5.0, 10.43, 6.35)                       # a splayed bay face seen at 45 degrees
    o = {"box": [10.0, 5.0, 10.43, 6.35], "width_mm": 600, "height_mm": 1350}
    assert OP.skew(o) and OP.size(o, drawn)[:3] == (0.6, 1.35, "assumed")
    assert not OP.skew({"box": [10.0, 5.0, 10.58, 6.35], "width_mm": 600})
