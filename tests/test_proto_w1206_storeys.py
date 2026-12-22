"""W1.213 prototype (scratch): outside walls per storey in one BIM model, on a made-up building.

A 10 x 8 m main block of 2 storeys (2.7 m + 2.5 m to the eaves) with a 4 x 3 m single-storey wing on its east side,
3.1 m high: taller than the main block's ground storey. The first floor's outline is the main block alone, so 3 m of
its east wall stands above the wing's roof, on no ground-floor wall. No firm data: every number here is invented.
"""
from proto.w1206 import heights as H
from proto.w1206 import storeys as ST

T = 0.3
GROUND = [(0, 0), (10, 0), (10, 2), (14, 2), (14, 5), (10, 5), (10, 8), (0, 8)]
GROUND_IN = [(T, T), (10 - T, T), (10 - T, 2 + T), (14 - T, 2 + T), (14 - T, 5 - T), (10 - T, 5 - T), (10 - T, 8 - T),
             (T, 8 - T)]
GROUND_PARTS = ["P1", "P1", "P2", "P2", "P2", "P1", "P1", "P1"]
FIRST = [(0, 0), (10, 0), (10, 8), (0, 8)]
FIRST_IN = [(T, T), (10 - T, T), (10 - T, 8 - T), (T, 8 - T)]


def h(storey, mm, **kw):
    return {"storey": storey, "height_mm": mm, "source": "printed dimension", "judgement": False, **kw}


MAIN = {"id": "P1", "name": "main block", "heights": [h("ground", 2700), h("first", 2500, to="eaves")]}
WING = {"id": "P2", "name": "wing", "heights": [h("ground", 3100, to="parapet top")]}


def floor(outer, inner, parts):
    return dict(outer=outer, inner=inner, basis=["measured"] * len(outer), parts=parts)


G = floor(GROUND, GROUND_IN, GROUND_PARTS)
F = floor(FIRST, FIRST_IN, ["P1"] * 4)


def test_each_storey_brings_its_own_walls_in_one_bim_model():
    r = ST.to_storey_model([MAIN, WING], {0: G, 1: F}, None)
    assert not r["refused"] and r["closed"]                       # one BIM model, the ground floor closes across parts
    assert r["storeys"] == {"P1": {0: "added", 1: "added"}, "P2": {0: "added"}}
    assert r["per_storey"][0]["area"] == round(33 * 2.7 + 11 * 3.1, 2)      # ground: main 33 m, wing 11 m
    assert r["per_storey"][1]["area"] == round(36 * 2.5, 2)                 # first floor: its own 36 m
    assert r["gross"] == round(33 * 2.7 + 11 * 3.1 + 36 * 2.5, 2)           # 213.2 m2
    assert r["centre_from_model"] == round(44 - 6 * T + 2 * T, 2)           # 44 m outer girth, 6 outer and 2 inner corners
    assert r["girth_from_model"] == 44.0


def test_the_first_floor_wall_above_the_wing_was_missing_before():
    stretched = ST.to_storey_model([MAIN, WING], {0: G}, None)["gross"]
    per_storey = ST.to_storey_model([MAIN, WING], {0: G, 1: F}, None)["gross"]
    assert stretched == round(33 * 5.2 + 11 * 3.1, 2)             # the old way: ground walls stretched to the eaves
    assert round(per_storey - stretched, 2) == round(3 * 2.5, 2)  # 3 m of first-floor wall above the wing's roof


def test_the_ground_floor_alone_gives_the_old_stretched_area():
    one = ST.to_storey_model([MAIN, WING], {0: G}, None)
    old = H.to_part_models(GROUND, GROUND_IN, ["measured"] * 8, GROUND_PARTS, [MAIN, WING])
    assert one["gross"] == old["gross_from_model"] and one["closed"]
    assert one["faces"][(0, 0)]["height"] == 5.2                  # main wall: both storeys, no first floor traced


def test_a_storey_with_no_traced_plan_is_carried_by_the_walls_below():
    three = {"id": "P1", "heights": [h("ground", 2700), h("first", 2600), h("second", 2500, to="eaves")]}
    assert ST.carried(three, 0, {0, 1}) == (2.7, H.Basis.DIMENSIONED, 1)
    assert ST.carried(three, 1, {0, 1}) == (5.1, H.Basis.CALCULATED, 2)     # the second floor has no traced plan
    assert ST.carried(three, 0, {0}) == (7.8, H.Basis.CALCULATED, 3)
    assert ST.carried(WING, 1, {0, 1}) is None                    # the wing has no first floor
    roof = {"id": "P1", "heights": [h("ground", 2700), h("first", 2500), h("second", 80, to="eaves")]}
    assert not ST.reaches(roof, 2) and ST.reaches(roof, 1)        # a storey 80 mm to the eaves has no wall to trace


def test_an_upper_wall_with_no_part_takes_the_main_storey_height_as_a_marked_guess():
    f = floor(FIRST, FIRST_IN, ["P1", None, "P1", "P1"])          # the 8 m east wall has no part
    r = ST.to_storey_model([MAIN, WING], {0: G, 1: f}, None)
    assert r["fallback_walls"] == 1 and r["fallback_area"] == 8 * 2.5 and r["gross_basis"] == "assumed"
    assert (ST.Q_UP, "(no part) ground", 1) in r["questions"]
    assert r["gross"] == round(33 * 2.7 + 11 * 3.1 + 36 * 2.5, 2)           # counted, not dropped


def test_a_ground_wall_of_a_part_with_no_height_keeps_the_stand_in():
    wing = {"id": "P2", "name": "wing", "heights": []}
    r = ST.to_storey_model([MAIN, wing], {0: G, 1: F}, 5.2)
    assert r["fallback_walls"] == 3 and r["fallback_area"] == round(11 * 5.2, 2)
    assert ST.to_storey_model([MAIN, wing], {0: G, 1: F}, None)["walls_without_area"] == 3    # no stand-in: no area, not guessed


def test_an_upper_plan_is_moved_onto_the_ground_floors_frame():
    moved = [(x + 17.3, y - 4.2) for x, y in FIRST]               # the first floor plan drawn elsewhere on its page
    shift, share = ST.register(moved, GROUND)
    assert shift == (-17.3, 4.2)
    assert share == round(33 / 36, 3)                             # all but the 3 m above the wing stands on ground walls
    on = ST.stands_on(ST.shifted(moved, shift), GROUND)
    assert on[0] == (0, 10.0) and on[2] == (6, 10.0) and on[3] == (7, 8.0)
    assert on[1][1] == 5.0                                        # east wall: 2 m + 3 m on ground walls, 3 m on none


def wall(key, a, b, height, on=None, part="P1", top=False):
    d = dict(key=key, a=a, b=b, height=height, in_model=True)
    return {**d, "on": on} if on is not None else {**d, "part": part, "top": top}


def test_an_opening_goes_to_the_storey_its_height_says():
    ground = {1: wall(("g", 1), (0, 0), (10, 0), 2.7)}
    uppers = {1: {0: wall(("u", 1, 0), (0, 0), (10, 0), 2.5, on=10.0), 1: wall(("u", 1, 1), (10, 3), (10, 6), 2.5, on=0.0)}}
    ops = [dict(id="O1", wall=1, width=1.2, height=1.35, along=3.0, base=0.9),       # ground floor window
           dict(id="O2", wall=1, width=1.2, height=1.2, along=3.0, base=3.6),        # the window above it
           dict(id="O3", wall=None, width=0.9, height=1.2, along=1.0, base=3.6),     # first floor, no fixed wall named
           dict(id="O4", wall=None, width=0.9, height=1.2, along=1.0, base=0.9),     # ground floor, no fixed wall named
           dict(id="O5", wall=7, width=0.9, height=1.2, along=1.0, base=0.9),        # a wall number that does not exist
           dict(id="O6", wall=1, width=None, height=None, along=1.0, base=0.9)]
    placed, group, refused = ST.hang(ops, ground, uppers, {"P1": MAIN}, MAIN)
    assert [(o["id"], o["wall"], o["along"], o["base"]) for o in placed] == [("O1", ("g", 1), 3.0, 0.9), ("O2", ("u", 1, 0), 3.0, 0.9)]
    assert [(o["id"], o["storey"], o["base"], o["question"]) for o in group] == [("O3", 1, 0.9, ST.Q_GROUP)]
    assert [(i, rule) for i, rule, _ in refused] == [("O4", "opening-no-wall"), ("O5", "opening-no-wall"), ("O6", "opening-no-size")]


def test_an_upper_opening_with_no_wall_over_its_ground_wall_is_refused():
    ground = {1: wall(("g", 1), (0, 0), (10, 0), 2.7)}
    uppers = {1: {0: wall(("u", 1, 0), (0, 2), (10, 2), 2.5, on=4.0)}}     # the first floor is set back 2 m here; 6 m of it free
    placed, group, refused = ST.hang([dict(id="O1", wall=1, width=1.2, height=1.2, along=3.0, base=3.6)], ground, uppers, {"P1": MAIN}, MAIN)
    assert not placed and not group and refused[0][:2] == ("O1", "opening-no-wall-on-storey")
    wide = dict(id="O2", wall=None, width=6.5, height=1.2, along=None, base=3.6)        # wider than the 6 m set-back stretch
    tall = dict(id="O3", wall=None, width=1.0, height=2.4, along=None, base=3.6)
    assert [r[1] for r in ST.hang([wide, tall], ground, uppers, {"P1": MAIN}, MAIN)[2]] == ["opening-wider", "opening-above-wall"]


def test_a_wall_stretched_over_untraced_storeys_keeps_its_upper_openings():
    ground = {1: wall(("g", 1), (0, 0), (10, 0), 5.2, top=True)}           # no first floor plan traced for its part
    placed, _, refused = ST.hang([dict(id="O1", wall=1, width=1.2, height=1.2, along=3.0, base=3.6)], ground, {}, {"P1": MAIN}, MAIN)
    assert placed[0]["wall"] == ("g", 1) and placed[0]["base"] == 3.6 and not refused


def test_group_openings_cannot_take_more_than_the_set_back_walls_hold():
    group = [dict(id="O1", storey=1, width=2.0, height=2.0), dict(id="O2", storey=1, width=2.0, height=2.0)]
    off, refused = ST.group_net({1: 7.5}, group)
    assert off == 4.0 and [(i, rule) for i, rule, _ in refused] == [("O2", "opening-overlap")]


def test_a_wall_the_bim_model_refuses_is_counted_with_its_length_not_hidden():
    skew = [(T, T), (10 - T, T + 0.2), (10 - T, 8 - T), (T, 8 - T)]         # the north wall's faces are not parallel
    r = ST.to_storey_model([MAIN, WING], {0: G, 1: floor(FIRST, skew, ["P1"] * 4)}, None)
    assert len(r["refused"]) == 1 and "faces-parallel" in r["refused"][0]
    assert r["per_storey"][1]["refused"] == 1 and r["per_storey"][1]["refused_m"] == 10.0
    assert r["per_storey"][1]["area"] == round(26 * 2.5, 2)                 # the refused 10 m adds no area
