"""Inside doors found on held walls (W1.254 part B): swings, breaks, tags, the door schedule and a second sheet. Every case is a small plan
or table drawn here in metres or paper mm; no firm's sheet. Design: architecture/design/bim-reader-job.md, "Inside doors"."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.reader.job.door_schedule import Row, read_schedule
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.door_tags import Named, Tag, give_tags, printed_size, rooms_agree, tags_on
from bim.reader.job.doors import FACE_M, Host, candidates, swings
from bim.reader.job.sheet_fit import fit


def arc(c, r, a0, a1, n=12):
    """A curve drawn as joined short lines, from angle a0 to a1 in degrees."""
    ps = [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
          for i in range(n + 1)]
    return list(zip(ps, ps[1:]))


def level(y0, y1, *stretches):
    """The two faces of a level wall, drawn only along the stretches, with its cut ends."""
    out = []
    for a, b in stretches:
        out += [((a, y0), (b, y0)), ((a, y1), (b, y1)), ((a, y0), (a, y1)), ((b, y0), (b, y1))]
    return out


W = Host("W1", ((0, 0), (6, 0)), ((0, 0.1), (6, 0.1)))                                  # a level wall 6 m long, 100 mm thick
GAP = level(0, 0.1, (0, 2), (2.9, 6))                                                    # with a doorway 0.9 m wide
SWING = arc((2.03, 0.1), 0.84, 0, 90)                                                    # hinge on the left, shut to the right
LEAF = [((2.03, 0.1), (2.03, 0.94))]


def places(walls, drawn):
    return candidates(walls, swings(drawn), lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn))


def found(walls, drawn):
    return [(c.wall, c.how, c.leaves, round(c.start, 1), round(c.end, 1)) for c in places(walls, drawn)]


# ---- the swing ------------------------------------------------------------------------------------------------

def test_a_door_of_joined_short_lines_is_one_leaf_with_its_hole():
    [c] = places([W], GAP + SWING + LEAF)
    assert (c.wall, c.how, c.leaves, c.broken) == ("W1", "swing", 1, True)
    assert (round(c.start, 2), round(c.end, 2)) == (2.03, 2.87) and c.hole == pytest.approx((2.0, 2.9), abs=0.05)


def test_a_swing_past_square_is_a_door():                                                  # the leaf stands open at 135 degrees
    assert found([W], GAP + arc((2.03, 0.1), 0.84, 0, 135)) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_pair_is_one_door_with_two_leaves():
    drawn = level(0, 0.1, (0, 2), (3.4, 6)) + arc((2.0, 0.1), 0.7, 0, 90) + arc((3.4, 0.1), 0.7, 180, 90)
    assert found([W], drawn) == [("W1", "swing", 2, 2.0, 3.4)]


def test_two_doors_side_by_side_are_not_a_pair():                                           # shut ends apart; and hinges back to back
    apart = level(0, 0.1, (0, 1), (1.8, 2.2), (3.0, 6)) + arc((1, 0.1), 0.8, 0, 90) + arc((3, 0.1), 0.8, 180, 90)
    assert [c[2] for c in found([W], apart)] == [1, 1]
    back = level(0, 0.1, (0, 1.2), (2.0, 2.1), (2.9, 6)) + arc((2.0, 0.1), 0.8, 180, 90) + arc((2.1, 0.1), 0.8, 0, 90)
    assert [c[2] for c in found([W], back)] == [1, 1]


def test_a_pair_that_opens_to_two_sides_is_not_made_one():
    drawn = level(0, 0.1, (0, 2), (3.4, 6)) + arc((2.0, 0.1), 0.7, 0, 90) + arc((3.4, 0), 0.7, 180, 270)
    assert [c[2] for c in found([W], drawn)] == [1, 1]


def test_a_door_in_a_corner_goes_to_the_wall_it_shuts_in_not_the_one_it_opens_against():
    side = Host("W2", ((1.9, 0.1), (1.9, 3)), ((2.0, 0.1), (2.0, 3)))                       # the open leaf lies along it
    drawn = GAP + SWING + LEAF + [((1.9, 0.1), (1.9, 3)), ((2.0, 0.1), (2.0, 3))]
    assert found([side, W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


@pytest.mark.parametrize("curve, why", [
    (arc((3, 0.1), 0.2, 0, 90), "a basin's corner"),
    (arc((3, 1.1), 0.75, 0, 330, 40), "a turning circle"),
    (arc((3, 1.0), 0.84, 0, 90), "an arc away from the wall"),
    (arc((3, 0.1), 1.9, 0, 90), "a curved stair"),
    (arc((3, 0.1), 0.84, 0, 20), "a scrap of a curve"),
])
def test_what_is_no_swing_on_a_wall(curve, why):
    assert found([W], level(0, 0.1, (0, 6)) + curve) == [], why


def test_an_arc_on_a_wall_drawn_through_is_offered_as_not_broken():                         # a WC pan or a seat; the AI and a question decide
    drawn = level(0, 0.1, (0, 6)) + SWING
    [c] = places([W], drawn)
    assert not c.broken and c.hole is None


def test_two_curves_that_cross_at_a_joint_are_both_whole():
    other = arc((2.87, 0.1), 0.84, 180, 90)                                                 # 12 pieces each: they cross at a joint
    assert sorted(round(math.degrees(2 * math.asin(math.dist(*s.ends) / 2 / s.radius))) for s in swings(SWING + other)) == [90, 90]


def test_a_curve_cut_by_a_leaf_drawn_over_it_is_whole():
    [s] = swings(SWING[:2] + SWING[3:])                                                     # one piece hidden, 0.11 m
    assert s.ends[0][1] == pytest.approx(0.1, abs=0.001) or s.ends[1][1] == pytest.approx(0.1, abs=0.001)
    assert found([W], GAP + SWING[:2] + SWING[3:]) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_swing_stands_for_the_break_it_lies_over_even_when_a_label_fills_part_of_it():
    label = [((2.0 + i * 0.05, 0.1), (2.0 + i * 0.05, 0.12)) for i in range(7)]             # letters at one end of the doorway
    drawn = GAP + SWING + label
    assert found([W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_threshold_drawn_along_one_face_does_not_close_the_doorway():
    drawn = GAP + SWING + [((2, 0), (2.9, 0))]
    [c] = places([W], drawn)
    assert c.broken


def test_a_curve_drawn_twice_is_one_door():
    assert len(found([W], GAP + SWING + [((a[0] + 0.002, a[1]), (b[0] + 0.002, b[1])) for a, b in SWING])) == 1


def test_a_straight_jamb_that_runs_on_from_the_curve_is_not_part_of_it():
    end = SWING[0][0]
    jamb = [(end, (end[0] - 0.002, end[1] - 0.3))]
    [s] = swings(jamb + SWING)
    assert s.radius == pytest.approx(0.84, abs=0.005) and max(p[1] for p in s.ends) - min(p[1] for p in s.ends) == pytest.approx(0.84, abs=0.01)


def test_a_door_in_a_leaning_wall():
    t = math.radians(30)

    def turn(p):
        return (p[0] * math.cos(t) - p[1] * math.sin(t), p[0] * math.sin(t) + p[1] * math.cos(t))
    drawn = [(turn(a), turn(b)) for a, b in GAP + SWING]
    host = Host("W1", *[tuple(turn(p) for p in f) for f in (W.face_a, W.face_b)])
    assert found([host], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


# ---- a break with no swing ------------------------------------------------------------------------------------

def test_a_door_wide_break_with_no_swing_is_offered():
    assert found([W], GAP) == [("W1", "break", 0, 2.0, 2.9)]


def test_a_narrow_break_and_a_long_one_are_not_offered():
    assert found([W], level(0, 0.1, (0, 2), (2.3, 6))) == [] and found([W], level(0, 0.1, (0, 1), (4.5, 6))) == []


def test_a_break_in_one_face_only_is_no_doorway():                                          # a cupboard front or a niche
    drawn = GAP + [((2, 0), (2.9, 0))]
    assert found([W], drawn) == []


def test_a_wardrobe_front_away_from_a_wall_is_nothing():
    assert found([W], level(0, 0.1, (0, 6)) + level(1.5, 1.52, (1, 1.8), (1.8, 2.6))) == []


# ---- the schedule -----------------------------------------------------------------------------------------------

def table(heads, rows, title="Door Schedule", x0=10, y0=20, wide=30, high=8, ruled=True):
    """Words and rules of a table in paper mm: a title, a heading row, then the rows; a cell's lines are parted by a new line."""
    words, rules, y = [], [], y0
    n = len(heads)

    def put(text, x, y):
        for j, ln in enumerate(text.split("\n")):
            at = x + 1
            for w in ln.split():
                words.append((w, (at, y + 1 + 3 * j, at + 1.6 * len(w), y + 3 + 3 * j)))
                at += 1.6 * len(w) + 1
    put(title, x0 + wide, y0 - 6)
    for r in (heads, *rows):
        for i, cell in enumerate(r):
            put(cell, x0 + i * wide, y)
        if ruled:
            rules += [((x0 + i * wide, y), (x0 + i * wide, y + high)) for i in range(n + 1)]
            rules += [((x0, y), (x0 + n * wide, y)), ((x0, y + high), (x0 + n * wide, y + high))]
        y += high
    return words, rules


FULL = ["Ref", "Location", "Structural Width", "Structural Height", "Frame Width", "Door Leaf Width", "Door Leaf Height", "Fire Rating"]


def test_the_heading_says_which_number_is_the_hole_the_frame_and_the_leaf():
    rows = [["D1", "Hall", "915", "2030", "906", "838", "1981", "FD30S"], ["D2", "Snug", "1605", "2030", "830", "762", "1981", "-"]]
    s = read_schedule(*table(FULL, rows))
    a, b = s.rows["D1"], s.rows["D2"]
    assert (a.hole_w, a.hole_h, a.leaves, a.fire, a.rooms) == (0.915, 2.030, ((0.838, 1.981),), "FD30S", ("Hall",))
    assert (b.hole_w, b.leaves, b.fire) == (1.605, ((0.762, 1.981),), "none")


def test_the_columns_in_another_order_give_the_same_sizes():
    order = [6, 4, 0, 2, 5, 3, 1, 7]
    row = ["D1", "Hall", "915", "2030", "906", "838", "1981", "FD30S"]
    s = read_schedule(*table([FULL[i] for i in order], [[row[i] for i in order]] * 1 + [[("D2" if i == 0 else row[i]) for i in order]]))
    assert (s.rows["D1"].hole_w, s.rows["D1"].leaves) == (0.915, ((0.838, 1.981),))


def test_the_clear_way_is_never_the_leaf_and_a_size_cell_gives_both_leaves():
    heads = ["Mark", "From Room", "To Room", "Min. clear\nwidth", "SO Width", "SO Height", "Finish Leaf Size"]
    s = read_schedule(*table(heads, [["A.1", "Hall", "Store", "1200", "1339", "2087", "626 x (2040-5)\nx 44,"], ["A.2", "Hall", "WC", "775", "910", "2087", "826 x 2040 x 44"]]))
    assert s.rows["A.2"].leaves == ((0.826, 2.040),) and s.rows["A.2"].rooms == ("Hall", "WC") and s.rows["A.2"].hole_w == 0.910
    assert s.rows["A.1"].leaves == ((0.626, 2.035),)
    two = read_schedule(*table(heads, [["A.1", "Hall", "Store", "1200", "1339", "2087", "626 x 2040,\n626 x 2040"], ["A.2", "", "", "", "", "", ""]]))
    assert two.rows["A.1"].leaves == ((0.626, 2.040), (0.626, 2.040))


def test_numbers_under_no_known_heading_give_no_size():
    s = read_schedule(*table(["Ref", "Width", "W2"], [["D1", "915", "838"], ["D2", "840", "762"]]))
    assert s.rows["D1"].hole_w is None and s.rows["D1"].leaves == ()
    assert "D1" in s.rows and s.rows["D1"].unread                                          # it holds numbers nobody can name


def test_a_table_with_no_rules_and_one_of_windows_give_no_rows():
    rows = [["D1", "Hall", "915", "2030", "906", "838", "1981", "-"], ["D2", "Hall", "915", "2030", "906", "838", "1981", "-"]]
    assert read_schedule(*table(FULL, rows, ruled=False)).rows == {}
    windows = ["Ref", "Location", "Structural Width", "Structural Height"]
    assert read_schedule(*table(windows, [["W1", "Hall", "915", "2030"], ["W2", "Hall", "915", "1050"]], title="Window Schedule")).rows == {}


def test_a_mark_printed_twice_in_the_schedule_with_two_sizes_is_doubtful():
    a = ["D1", "Hall", "915", "2030", "906", "838", "1981", "-"]
    s = read_schedule(*table(FULL, [a, ["D1", "Hall", "840", "2030", "830", "762", "1981", "-"]]))
    assert s.rows["D1"].unread


# ---- the size a door is held with ---------------------------------------------------------------------------------

def row(**kw):
    return Row(**{"mark": "D1", "rooms": (), "hole_w": None, "hole_h": None, "leaves": (), "leaf_is": "one leaf", "fire": "not said", "unread": "", **kw})


def test_a_pair_printed_as_one_leaf_is_held_as_both():
    s = printed_size(row(hole_w=1.605, leaves=((0.762, 1.981),)), 2, 1.52)
    assert (s.leaf_w, s.leaf_h, s.doubts) == (1.524, 1.981, ())


def test_a_pair_printed_as_two_leaves_is_their_sum():
    assert printed_size(row(hole_w=1.339, leaves=((0.726, 2.04), (0.526, 2.04))), 2, 1.25).leaf_w == 1.252


@pytest.mark.parametrize("r, leaves, drawn, word", [
    (row(leaves=((0.838, 1.981),)), 1, 0.60, "drawn"),                                      # the row of another door
    (row(leaves=((0.762, 1.981), (0.762, 1.981))), 1, 0.76, "leaves"),                       # two leaves printed, one drawn
    (row(hole_w=0.915, leaves=((0.838, 1.981),)), 2, 1.6, "hole"),                          # twice the leaf does not fit the hole
    (row(leaves=((1.524, 1.981),), leaf_is="not told"), 2, 1.52, "one leaf or both"),
    (row(leaves=((0.838, 1.981),), unread="two rows"), 1, 0.84, "two rows"),
    (row(), 1, 0.84, "no size"),
])
def test_a_size_that_may_be_wrong_is_a_question(r, leaves, drawn, word):
    assert any(word in d for d in printed_size(r, leaves, drawn).doubts)


# ---- tags --------------------------------------------------------------------------------------------------------

def test_a_tag_goes_to_the_one_door_clearly_nearest():
    got = give_tags([Tag("D1", (2.4, 0.5)), Tag("D2", (9.0, 0.4))], {"K1": (2.45, 0.05), "K2": (9.1, 0.05)})
    assert got.given == {"K1": "D1", "K2": "D2"} and got.doubts == {} and got.no_door == ()


def test_a_tag_between_two_doors_goes_to_neither():
    got = give_tags([Tag("D1", (2.4, 0.5))], {"K1": (2.0, 0.05), "K2": (2.9, 0.05)})
    assert got.given == {} and set(got.doubts) == {"K1", "K2"}


def test_two_tags_for_one_door_and_one_tag_for_two_doors_are_questions():
    two = give_tags([Tag("D1", (2.4, 0.5)), Tag("D2", (2.5, 0.4))], {"K1": (2.45, 0.05)})
    assert two.given == {} and "K1" in two.doubts
    same = give_tags([Tag("D1", (2.4, 0.5)), Tag("D1", (9.0, 0.4))], {"K1": (2.45, 0.05), "K2": (9.1, 0.05)})
    assert same.given == {} and set(same.doubts) == {"K1", "K2"}


def test_a_tag_inside_one_doors_swing_is_that_doors_only_on_its_own_sheet():
    doors = {"K1": (2.45, 0.05), "K2": (3.0, 0.5)}
    swept = {"K1": [[(2.03, 0.1), (2.87, 0.1), (2.03, 0.94)]], "K2": [[(3.0, 0.9), (3.0, 0.1), (3.8, 0.9)]]}
    assert give_tags([Tag("D1", (2.5, 0.4), own=True)], doors, swept).given == {"K1": "D1"}
    assert give_tags([Tag("D1", (2.5, 0.4))], doors, swept).given == {}
    both = {**swept, "K2": swept["K1"]}
    assert give_tags([Tag("D1", (2.5, 0.4), own=True)], doors, both).given == {}


def test_a_tag_far_from_a_door_that_has_its_own_does_not_make_it_a_question():       # its own door was not found
    got = give_tags([Tag("D1", (2.45, 0.06)), Tag("D2", (3.4, 0.06))], {"K1": (2.45, 0.05)})
    assert got.given == {"K1": "D1"} and got.doubts == {} and got.no_door == ("D2",)


def test_a_tag_with_no_door_is_listed_never_held():
    got = give_tags([Tag("D7", (20, 20))], {"K1": (2.45, 0.05)})
    assert got.no_door == ("D7",) and got.given == {}


def test_a_tag_whose_text_is_split_in_two_is_still_read():
    words = [("I.DR-0", (10, 10, 18, 13)), ("5.1.D", (18.4, 10, 25, 13)), ("D2", (40, 10, 44, 13)), ("D20", (60, 10, 66, 13))]
    assert sorted((t.mark, round(t.at[0], 1)) for t in tags_on(words, {"I.DR-05.1.D", "D2"})) == [("D2", 42.0), ("I.DR-05.1.D", 17.5)]


@pytest.mark.parametrize("printed, sides, says", [
    (("Hallway", "Store 1"), (Named(("Store 1",)), Named(("Hallway",))), "agree"),
    (("Hallway", "Store 1"), (Named(("Store 2",)), Named(("Hallway",))), "disagree"),
    (("Hallway", "Kitchen"), (Named(("Living area", "Kitchen")), Named(("Hallway",))), "agree"),
    (("Hallway", "Hallway"), (Named(("Hallway",)), Named(("Store 1",))), "disagree"),
    (("Hallway", "Store 1"), (Named(()), Named(("Hallway",))), "cannot be read"),
    (("Snug",), (Named(("Lounge",)), Named(("SNUG",))), "agree"),
    ((), (Named(("Lounge",)), Named(("Snug",))), "cannot be read"),
])
def test_the_schedules_rooms_check_the_tag(printed, sides, says):
    assert rooms_agree(printed, sides) == says


# ---- two sheets --------------------------------------------------------------------------------------------------

GRID = [(str(i).zfill(2), (4.0 * i, 12.0)) for i in range(1, 6)] + [(c, (0.0, 3.0 * i)) for i, c in enumerate("ABCD")]
WALLS = [((4, 0), (20, 0)), ((4, 0.3), (20, 0.3)), ((7.3, 0.3), (7.3, 8)), ((7.4, 0.3), (7.4, 8)), ((4, 8), (20, 8)), ((11.9, 0.3), (11.9, 8))]


def moved(things, dx, dy):
    if isinstance(things[0][0], str):
        return [(t, (p[0] + dx, p[1] + dy)) for t, p in things]
    return [tuple((p[0] + dx, p[1] + dy) for p in s) for s in things]


def test_two_sheets_line_up_by_their_grid_and_their_walls():
    f = fit(GRID, WALLS, moved(GRID, 30.04, -7.03), moved(WALLS, 30, -7))                    # the numbers stand a little off
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011) and f.share > 0.95


def test_one_wall_read_far_off_the_plan_does_not_let_the_title_block_in():
    walls = [((4 + i % 7, 0.3), (4 + i % 7, 8)) for i in range(30)] + WALLS
    title = [(f"note {i}", (-60 + i % 3, 3.0 * (i % 5))) for i in range(20)]
    f = fit(GRID + title, [*walls, ((-400, 4), (8, 4))], moved(GRID, 30, -7) + moved(title, 5, 2), moved(walls, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


def test_words_of_the_title_block_do_not_pull_the_sheets_apart():
    title = [(f"note {i}", (60 + i % 3, 3.0 * i)) for i in range(20)]
    f = fit(GRID + title, WALLS, moved(GRID, 30, -7) + moved(title, 5, 2), moved(WALLS, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


@pytest.mark.parametrize("grid, walls, why", [
    (moved(GRID, 30, -7), moved([((4, 1), (20, 1)), ((9.1, 0.3), (9.1, 8)), ((4, 5), (20, 5))], 30, -7), "the walls are not there"),
    (moved(GRID[:2] + GRID[5:7], 30, -7), moved(WALLS, 30, -7), "too few grid lines in common"),
    ([(t, (1.5 * p[0], 1.5 * p[1])) for t, p in GRID], [tuple((1.5 * p[0], 1.5 * p[1]) for p in s) for s in WALLS], "drawn at another scale"),
    ([], moved(WALLS, 30, -7), "no grid"),
    (moved(GRID, 30, -7) + moved(GRID, 38, -13), moved(WALLS, 30, -7) + moved(WALLS, 38, -13), "two places fit as well"),
])
def test_sheets_that_do_not_fit_carry_nothing(grid, walls, why):
    f = fit(GRID, WALLS, grid, walls)
    assert not f.ok and f.why, why


# ---- the page ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("turn", [0, 90])
def test_a_true_curve_on_a_page_is_a_swing_as_joined_lines_are(tmp_path, turn):
    pymupdf = pytest.importorskip("pymupdf")
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4
    k = 0.05                                                                               # 1:50, so 1 mm of paper is 50 mm
    at = lambda x, y: pymupdf.Point((20 + x / k) * pt, (100 - y / k) * pt)                 # noqa: E731
    for a, b in GAP:
        page.draw_line(at(*a), at(*b))
    q = 0.5523 * 0.84                                                                      # a quarter circle as one curve
    page.draw_bezier(at(2.87, 0.1), at(2.87, 0.1 + q), at(2.03 + q, 0.94), at(2.03, 0.94))
    page.insert_text(at(2.3, 0.5), "D1", fontsize=6)
    page.set_rotation(turn)
    doc.save(tmp_path / "a.pdf")
    sheet = read_door_sheet(tmp_path / "a.pdf")
    [s] = swings(sheet.lines(50))
    assert s.radius == pytest.approx(0.84, abs=0.005)
    [d1] = tags_on(sheet.words, {"D1"})
    got = (d1.at[0] * k, -d1.at[1] * k)
    assert math.dist(got, s.hinge) == pytest.approx(0.6, abs=0.15)


def test_a_doorway_painted_over_a_solid_wall_is_a_break(tmp_path):
    """A wall is one dark bar; a room's colour is painted over the doorway, and another colour beside the wall, up to its face."""
    pymupdf = pytest.importorskip("pymupdf")
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4

    def bar(x0, y0, x1, y1, fill):
        page.draw_rect(pymupdf.Rect((20 + x0 / 0.05) * pt, (100 - y1 / 0.05) * pt, (20 + x1 / 0.05) * pt, (100 - y0 / 0.05) * pt), color=None, fill=fill)
    bar(0, 0, 6, 0.1, (0, 0, 0))
    bar(0, 0.1, 6, 2, (0.8, 0.9, 0.9))
    bar(2, 0, 2.9, 0.1, (1, 1, 1))
    doc.save(tmp_path / "a.pdf")
    wall = Host("W1", ((1, -5), (7, -5)), ((1, -4.9), (7, -4.9)))
    [c] = candidates([wall], [], read_door_sheet(tmp_path / "a.pdf").ink(50))
    assert (c.how, c.start, c.end) == ("break", pytest.approx(2.0, abs=0.05), pytest.approx(2.9, abs=0.05))
