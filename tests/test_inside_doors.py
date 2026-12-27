"""Inside doors found on held walls (W1.254 part B): swings, breaks, tags, the door schedule and a second sheet. Every case is a small plan
or table drawn here in metres or paper mm; no firm's sheet. Design: architecture/design/bim-reader-job.md, "Inside doors"."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Basis
from bim.reader.job.door_offer import doubts, kind_and_leaf, offset, sizes
from bim.reader.job.door_schedule import Row, read_schedule, together
from bim.reader.job.door_tags import (
    Named,
    Size,
    Tag,
    give_tags,
    printed_size,
    rooms_agree,
    tags_on,
)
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
    assert places([W], drawn)[0].hole == pytest.approx((2.0, 3.4), abs=0.05)                # the curves meet in the middle; the hole goes on


def test_two_leaves_hung_on_the_same_side_are_no_pair():
    drawn = GAP + SWING + arc((2.2, 0.1), 0.6, 0, 90)
    assert [c[2] for c in found([W], drawn)] == [1, 1]


def test_a_door_in_a_wide_break_does_not_take_all_of_it_for_its_hole():                    # a glazed front with a door in it
    [c] = places([W], level(0, 0.1, (0, 1.5), (4.0, 6)) + SWING)
    assert c.hole is None and c.broken


def test_a_leaf_that_would_shut_across_a_thick_wall_is_no_door_in_it():
    thick = Host("W1", ((0, 0), (6, 0)), ((0, 0.6), (6, 0.6)))
    assert found([thick], level(0, 0.6, (0, 2.5), (3.5, 6)) + arc((3, 0.1), 0.45, 45, 135)) == [("W1", "break", 0, 2.5, 3.5)]


def test_a_door_goes_to_the_wall_that_is_open_not_to_the_nearer_one():
    side = Host("W2", ((1.93, 0.1), (1.93, 3)), ((2.03, 0.1), (2.03, 3)))
    drawn = GAP + arc((2.03, 0.13), 0.84, 0, 90) + [((1.93, 0.1), (1.93, 3)), ((2.03, 0.1), (2.03, 3))]
    assert found([side, W], drawn) == [("W1", "swing", 1, 2.0, 2.9)]


def test_a_curve_goes_on_as_it_turned_where_a_flatter_line_leaves_it():
    joint, r = SWING[6][0], 1.9                                                             # at 45 degrees, where both run the same way
    c = (joint[0] - r * math.cos(math.radians(45)), joint[1] - r * math.sin(math.radians(45)))
    assert [round(s.radius, 2) for s in swings(SWING + arc(c, r, 45, 75, 6) + arc(c, r, 45, 15, 6))] == [0.84]


def test_a_curve_that_bends_back_after_the_door_is_not_part_of_it():
    assert [s.radius for s in swings(SWING + arc((2.03, 1.44), 0.5, -90, -150, 8))] [:1] == [pytest.approx(0.84, abs=0.02)]


def test_a_leaf_drawn_in_short_pieces_is_not_part_of_the_curve():
    leaf = [((2.03, 0.1 + 0.07 * i), (2.03, 0.17 + 0.07 * i)) for i in range(12)]
    [s] = swings(SWING + leaf)
    assert s.radius == pytest.approx(0.84, abs=0.005)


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
    (arc((3, 0.1), 0.84, 0, 270, 30), "most of a round table"),
    ([tuple((3 + (x - 3) * 0.6, y) for x, y in s) for s in arc((3, 0.1), 0.84, 0, 90)], "a bath's oval end"),
    (arc((3, 0.1), 0.84, 0, 45, 6) + arc((3 + 0.59 * math.sqrt(0.5), 0.1 + 0.59 * math.sqrt(0.5)), 0.25, 45, 90, 6), "a worktop's end, round in two sizes"),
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


@pytest.mark.parametrize("y", [0, 0.1])
def test_a_break_in_one_face_only_is_no_doorway(y):                                         # a cupboard front or a niche
    assert found([W], GAP + [((2, y), (2.9, y))]) == []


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
    rows = [["D1", "Lobby", "900", "2100", "880", "800", "2050", "FD30S"], ["D2", "Blue room", "1580", "2100", "780", "740", "2050", "-"]]
    s = read_schedule(*table(FULL, rows))
    a, b = s.rows["D1"], s.rows["D2"]
    assert (a.hole_w, a.hole_h, a.leaves, a.fire, a.rooms) == (0.900, 2.100, ((0.800, 2.050),), "FD30S", ("Lobby",))
    assert (b.hole_w, b.leaves, b.fire) == (1.580, ((0.740, 2.050),), "none")


def test_the_columns_in_another_order_give_the_same_sizes():
    order = [6, 4, 0, 2, 5, 3, 1, 7]
    row = ["D1", "Lobby", "900", "2100", "880", "800", "2050", "FD30S"]
    s = read_schedule(*table([FULL[i] for i in order], [[row[i] for i in order]] * 1 + [[("D2" if i == 0 else row[i]) for i in order]]))
    assert (s.rows["D1"].hole_w, s.rows["D1"].leaves) == (0.900, ((0.800, 2.050),))


def test_the_clear_way_is_never_the_leaf_and_a_size_cell_gives_both_leaves():
    heads = ["Mark", "From Room", "To Room", "Clear\nwidth", "SO Width", "SO Height", "Leaf Size"]
    s = read_schedule(*table(heads, [["A.1", "Lobby", "Den", "1250", "1370", "2110", "640 x (2060-5)\nx 45,"], ["A.2", "Lobby", "WC", "750", "890", "2110", "810 x 2060 x 45"]]))
    assert s.rows["A.2"].leaves == ((0.810, 2.060),) and s.rows["A.2"].rooms == ("Lobby", "WC") and s.rows["A.2"].hole_w == 0.890
    assert s.rows["A.1"].leaves == ((0.640, 2.055),)
    two = read_schedule(*table(heads, [["A.1", "Lobby", "Den", "1250", "1370", "2110", "640 x 2060,\n640 x 2060"], ["A.2", "", "", "", "", "", ""]]))
    assert two.rows["A.1"].leaves == ((0.640, 2.060), (0.640, 2.060))


def test_numbers_under_no_known_heading_give_no_size():
    s = read_schedule(*table(["Ref", "Width", "W2"], [["D1", "900", "800"], ["D2", "790", "740"]]))
    assert s.rows["D1"].hole_w is None and s.rows["D1"].leaves == ()
    assert "D1" in s.rows and s.rows["D1"].unread                                          # it holds numbers nobody can name


def test_a_table_with_no_rules_and_one_of_windows_give_no_rows():
    rows = [["D1", "Lobby", "900", "2100", "880", "800", "2050", "-"], ["D2", "Lobby", "900", "2100", "880", "800", "2050", "-"]]
    assert read_schedule(*table(FULL, rows, ruled=False)).rows == {}
    windows = ["Ref", "Location", "Structural Width", "Structural Height"]
    assert read_schedule(*table(windows, [["W1", "Lobby", "900", "2100"], ["W2", "Lobby", "900", "1000"]], title="Window Schedule")).rows == {}


def test_a_schedule_that_is_not_for_doors_gives_no_rows():
    rows = [["R1", "Lobby", "900", "2100"], ["R2", "Lobby", "900", "2100"]]
    heads = ["Ref", "Location", "Structural Width", "Structural Height"]
    assert read_schedule(*table(heads, rows, title="Hatch Schedule")).rows == {}
    assert read_schedule(*table(heads, rows, title="Windows, for doors see A2")).rows == {}
    assert set(read_schedule(*table(heads, rows, title="Doors")).rows) == {"R1", "R2"}


def test_the_mark_is_the_doors_not_its_types():
    s = read_schedule(*table(["Type Mark", "Mark", "Door Leaf Width"], [["T3", "D1", "800"], ["T3", "D2", "740"]]))
    assert set(s.rows) == {"D1", "D2"} and s.rows["D2"].leaves == ((0.740, None),)


@pytest.mark.parametrize("cell", ["2060 x 810", "810 x 9999", "640 x 2060, 640 x 2060, 640 x 2060", "800/740"])
def test_a_leaf_size_that_cannot_be_read_for_sure_says_so(cell):
    s = read_schedule(*table(["Mark", "Room", "Leaf Size"], [["D1", "Lobby", cell], ["D2", "Lobby", "810 x 2060"]], wide=70))
    assert s.rows["D1"].unread and not s.rows["D2"].unread


def test_a_width_no_door_has_is_not_read():
    s = read_schedule(*table(["Mark", "Room", "Door Leaf Width"], [["D1", "Lobby", "8000"], ["D2", "Lobby", "800"]]))
    assert s.rows["D1"].unread and s.rows["D1"].leaves == ()


def test_a_heading_that_says_both_leaves_is_not_doubled():
    s = read_schedule(*table(["Mark", "Room", "Width both leaves"], [["D1", "Lobby", "1480"], ["D2", "Lobby", "1480"]]))
    assert s.rows["D1"].leaf_is == "both leaves" and printed_size(s.rows["D1"], 2, 1.48).leaf_w == 1.480


def test_a_mark_printed_twice_in_the_schedule_with_two_sizes_is_doubtful():
    a = ["D1", "Lobby", "900", "2100", "880", "800", "2050", "-"]
    s = read_schedule(*table(FULL, [a, ["D1", "Lobby", "790", "2100", "780", "740", "2050", "-"]]))
    assert s.rows["D1"].unread


# ---- tables the reader was not made for ----------------------------------------------------------------------------
# Each: what it is, the tables on the sheet (title, headings, rows), the whole leaf width in mm of each real door (0: no door's mark), how many
# leaves it has, and what the reader should do: "right" (a sure size), "question" or "no rows".

UNSEEN = [
    ("a count of leaves beside the width of one", [("Door Schedule", ["Ref", "No. of Leaves", "Door Leaf Width"], [["D1", "2", "740"], ["D2", "1", "740"]])],
     {"D1": 1480, "D2": 740}, {"D1": 2}, "question"),
    ("a bare Leaves column", [("Door Schedule", ["Ref", "Leaves", "Leaf Width", "Structural Width"], [["D1", "2", "740", "1580"], ["D2", "1", "740", "840"]])],
     {"D1": 1480, "D2": 740}, {"D1": 2}, "question"),
    ("quantities, and hinges counted", [("Door Schedule", ["Mark", "Qty", "Leaf Width", "No. of Hinges"], [["D1", "3", "790", "3"]])], {"D1": 790}, {}, "right"),
    ("row numbers beside the marks", [("Door Schedule", ["No", "Door No", "Leaf Width"], [["1", "D1", "790"], ["2", "D2", "740"]])],
     {"D1": 790, "D2": 740, "1": 0, "2": 0}, {}, "right"),
    ("numbers that may be rows or doors", [("Door Schedule", ["No", "Leaf Width"], [["1", "790"], ["2", "740"]])], {"1": 0, "2": 0}, {}, "question"),
    ("a list of revisions", [("Door revisions", ["No", "Date", "Description"], [["1", "11", "door moved"], ["2", "12", "door wider"]])], {"1": 0, "2": 0}, {}, "no rows"),
    ("a table of door types", [("Door Types", ["Door Type", "Leaf Width", "Core"], [["T1", "790", "solid"], ["T2", "740", "solid"]])], {"T1": 0, "T2": 0}, {}, "no rows"),
    ("an ironmongery list", [("Door Ironmongery", ["Ref", "Item", "Plate Width", "Qty"], [["H1", "kick plate", "750", "4"], ["H2", "push plate", "300", "2"]])],
     {"H1": 0, "H2": 0}, {}, "no rows"),
    ("ironmongery by door, after the schedule", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"]]), ("Door Ironmongery", ["Ref", "Leaf Kick Plate Width"], [["D1", "750"]])],
     {"D1": 790}, {}, "right"),
    ("windows and doors in one table, holes only", [("Window and Door Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["W1", "1250"]])], {"W1": 0, "D1": 800}, {}, "no rows"),
    ("windows and doors in one table, with leaves", [("Window and Door Schedule", ["Ref", "Structural Width", "Leaf Width"], [["D1", "900", "790"], ["W1", "1250", ""]])],
     {"D1": 790, "W1": 0}, {}, "question"),
    ("windows under the doors, a title between, no new heading", [("Door Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["Window", "Schedule"], ["W1", "1250"]])],
     {"D1": 800, "W1": 0}, {}, "right"),
    ("windows under the doors, with their own heading", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"], ["Window Ref", "Leaf Width"], ["W1", "650"]])],
     {"D1": 790, "W1": 0}, {}, "right"),
    ("two heading rows, the sides below", [("Door Schedule", ["Ref", "Leaf", "", "Structural", ""], [["", "Width", "Height", "Width", "Height"], ["D1", "790", "2050", "900", "2100"]])],
     {"D1": 790}, {}, "question"),
    ("two heading rows, the marks below", [("Door Schedule", ["", "Leaf", "", "Structural", ""], [["Ref", "Width", "Height", "Width", "Height"], ["D1", "790", "2050", "900", "2100"]])],
     {"D1": 790}, {}, "question"),
    ("two heading rows, first leaf and second leaf", [("Door Schedule", ["Ref", "Leaf Width", ""], [["", "Leaf A", "Leaf B"], ["D1", "790", "440"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("a column for each leaf", [("Door Schedule", ["Ref", "Leaf 1 Width", "Leaf 2 Width"], [["D1", "790", "440"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("existing and new widths", [("Door Schedule", ["Ref", "Leaf Width", "Leaf Width"], [["D1", "690", "790"]])], {"D1": 790}, {}, "question"),
    ("the vision panel of a leaf", [("Door Schedule", ["Ref", "Leaf Vision Panel Width", "Structural Width"], [["D1", "310", "900"]])], {"D1": 790}, {}, "question"),
    ("frame and leaf in one heading", [("Door Schedule", ["Ref", "Frame / Leaf Width"], [["D1", "880"]])], {"D1": 790}, {}, "question"),
    ("height before width", [("Door Schedule", ["Ref", "Leaf Size (H x W)"], [["D1", "2050 x 790"]])], {"D1": 790}, {}, "question"),
    ("two unlike leaves in one size", [("Door Schedule", ["Ref", "Leaf Size"], [["D1", "790+440 x 2050"]])], {"D1": 1230}, {"D1": 2}, "question"),
    ("a count inside the size", [("Door Schedule", ["Ref", "Leaf Size"], [["D1", "2 no. 740 x 2050"]])], {"D1": 1480}, {"D1": 2}, "question"),
    ("centimetres and metres", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "79"], ["D2", "0.74"]])], {"D1": 790, "D2": 740}, {}, "question"),
    ("an opening that is the clear way", [("Door Schedule", ["Ref", "Opening Width"], [["D1", "750"]])], {"D1": 790}, {}, "question"),
    ("a door size, of leaf or hole", [("Door Schedule", ["Ref", "Door Size"], [["D1", "900 x 2100"]])], {"D1": 790}, {}, "question"),
    ("marks along the top", [("Door Schedule", ["Door No", "D1", "D2"], [["Leaf Width", "790", "740"], ["Leaf Height", "2050", "2050"]])], {"D1": 790, "D2": 740}, {}, "no rows"),
    ("two tables side by side", [("Door Schedule", ["Ref", "Leaf Width", "Ref", "Leaf Width"], [["D1", "790", "D2", "740"]])], {"D1": 790, "D2": 740}, {}, "no rows"),
    ("a pair's width, overall", [("Door Schedule", ["Ref", "Overall Leaf Width", "Structural Width"], [["D1", "740", "1580"]])], {"D1": 1480}, {"D1": 2}, "question"),
    ("both leaves said, one leaf meant", [("Door Schedule", ["Ref", "Width both leaves", "Structural Width"], [["D1", "740", "1580"]])], {"D1": 1480}, {"D1": 2}, "question"),
    # a second list, written when the reader had stopped changing; five of them got a sure size at first (their titles)
    ("leaves and width in one heading", [("Door Schedule", ["Ref", "Leaf Width (No. of leaves)"], [["D1", "740 (2)"]])],
     {"D1": 1480}, {"D1": 2}, "question"),
    ("a leaf's thickness", [("Door Schedule", ["Ref", "Leaf Thickness", "Structural Width"], [["D1", "444", "900"]])],
     {"D1": 790}, {}, "right"),
    ("size with thickness", [("Door Schedule", ["Ref", "Leaf Size (W x H x T)"], [["D1", "790 x 2050 x 44"]])],
     {"D1": 790}, {}, "question"),
    ("active leaf only", [("Door Schedule", ["Ref", "Active Leaf Width", "Structural Width"], [["D1", "790", "1330"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("a floor number as the mark", [("Door Schedule", ["Floor No", "Leaf Width"], [["1", "790"]])],
     {"1": 0}, {}, "no rows"),
    ("a room number as the mark", [("Door Schedule", ["Room No", "Leaf Width"], [["12", "790"]])],
     {"12": 0}, {}, "no rows"),
    ("drawing references", [("Door details", ["Drawing Ref", "Scale", "Leaf Width"], [["A1", "5", "790"]])],
     {"A1": 0}, {}, "no rows"),
    ("a plain ref list of types with sizes", [("Door Types", ["Ref", "Leaf Width"], [["T1", "790"]])],
     {"T1": 0}, {}, "question"),
    ("a cupboard door list", [("Kitchen Unit Doors", ["Ref", "Leaf Width", "Leaf Height"], [["K1", "597", "715"]])],
     {"K1": 0}, {}, "question"),
    ("a garage and gate schedule", [("Gate Schedule", ["Ref", "Leaf Width"], [["G1", "900"]])],
     {"G1": 0}, {}, "question"),
    ("frame sizes only", [("Door Schedule", ["Ref", "Frame Width", "Frame Height"], [["D1", "880", "2090"]])],
     {"D1": 790}, {}, "question"),
    ("imperial and metric", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "2'6\""]])],
     {"D1": 762}, {}, "question"),
    ("hatches in a door schedule", [("Door and Hatch Schedule", ["Ref", "Structural Width"], [["D1", "900"], ["H1", "600"]])],
     {"D1": 800, "H1": 0}, {}, "question"),
    ("removed doors in the same table", [("Doors to be removed", ["Ref", "Leaf Width"], [["D1", "790"]])],
     {"D1": 0}, {}, "question"),
    ("sizes of the lining", [("Door Schedule", ["Ref", "Lining Width", "Leaf Width"], [["D1", "132", "790"]])],
     {"D1": 790}, {}, "right"),
    # a third list, after that repair; the last of it got a sure size at first, where no leaf was drawn
    ("spare and stock doors", [("Stock Doors", ["Ref", "Leaf Width"], [["S1", "790"]])],
     {"S1": 0}, {}, "question"),
    ("door frames", [("Door Frame Schedule", ["Ref", "Structural Width"], [["F1", "900"]])],
     {"F1": 0}, {}, "question"),
    ("fire doors with intumescent", [("Fire Door Schedule", ["Ref", "Leaf Width", "Fire Rating"], [["D1", "790", "30"]])],
     {"D1": 790}, {}, "question"),
    ("order list", [("Door Schedule", ["Item No", "Door Ref", "Leaf Width", "Order Qty"], [["1", "D1", "790", "2"]])],
     {"D1": 790, "1": 0}, {}, "right"),
    ("wall opening widths", [("Door Schedule", ["Ref", "Wall Thickness", "Structural Opening Width"], [["D1", "125", "900"]])],
     {"D1": 800}, {}, "right"),
    ("glass size in a leaf column", [("Door Schedule", ["Ref", "Leaf", "Size"], [["D1", "glazed", "300 x 900"]])],
     {"D1": 790}, {}, "question"),
    ("size of handle", [("Door Schedule", ["Ref", "Leaf Width", "Handle Height"], [["D1", "790", "1050"]])],
     {"D1": 790}, {}, "right"),
    ("two leaves on two lines", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790\n440"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("leaf width in two units", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790 (2ft 7)"]])],
     {"D1": 790}, {}, "question"),
    ("a merged mark over two rows", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "790"], ["", "440"]])],
     {"D1": 1230}, {"D1": 2}, "question"),
    ("no title at all", [("", ["Ref", "Leaf Width"], [["X1", "790"]])],
     {"X1": 0}, {}, "question"),
    ("a height typed under the width", [("Door Schedule", ["Ref", "Leaf Width"], [["D1", "1981"]])], {"D1": 762}, {}, "question"),
]


@pytest.mark.parametrize("tables, true, leaves, want", [u[1:] for u in UNSEEN], ids=[u[0] for u in UNSEEN])
def test_no_table_the_reader_was_not_made_for_gives_a_sure_wrong_size(tables, true, leaves, want):
    words, rules = [], []
    for k, (title, heads, rows) in enumerate(tables):
        w, r = table(heads, rows, title=title, y0=20 + 60 * k, wide=45)
        words, rules = words + w, rules + r
    rows = read_schedule(words, rules).rows
    did = set()
    for mark, r in rows.items():
        for drawn in (None, true.get(mark, 0) / 1000 or None):
            s = printed_size(r, leaves.get(mark, 1), drawn)
            if s.doubts:
                did.add("question")
                continue
            assert true.get(mark), f"{mark} is no door, and has a sure size"
            assert s.leaf_w is None or s.leaf_w == true[mark] / 1000, f"{mark}: {s.leaf_w}"
            did.add("right")
    assert ("question" if "question" in did else "right" if did else "no rows") == want


# ---- the size a door is held with ---------------------------------------------------------------------------------

def row(**kw):
    return Row(**{"mark": "D1", "rooms": (), "hole_w": None, "hole_h": None, "leaves": (), "leaf_is": "one leaf", "fire": "not said", "unread": "", **kw})


def test_a_pair_printed_as_one_leaf_is_held_as_both():
    s = printed_size(row(hole_w=1.580, leaves=((0.740, 2.050),)), 2, 1.48)
    assert (s.leaf_w, s.leaf_h, s.doubts) == (1.480, 2.050, ())


def pair_row(head, width, hole=None):
    """The row of a pair as the schedule is read, not made by hand."""
    heads, cells = ["Mark", "Room", head], ["D1", "Lobby", width]
    if hole:
        heads, cells = [*heads, "Structural Width"], [*cells, hole]
    return read_schedule(*table(heads, [cells, ["D2", *cells[1:]]], wide=70)).rows["D1"]


@pytest.mark.parametrize("width", ["1480", "740"])
def test_a_heading_that_does_not_say_one_leaf_or_both_is_a_question(width):
    s = printed_size(pair_row("Door Leaf Width", width), 2, None)
    assert s.leaf_w == int(width) / 1000 and any("one leaf or both" in d for d in s.doubts)


# Headings and one row; what the row should hold: leaf widths in mm, one leaf or both, fire, and a word of its doubt ("" for none).
CELLS = [
    (["Ref", "Leaf Size", "Door Leaf Size"], ["D1", "790 x 2050", "740 x 2050"], [740], "not told", "not said", "two columns"),
    (["Ref", "Leaf Size", "Door Leaf Size"], ["D1", "790 x 2050", "790 x 2050"], [790], "not told", "not said", ""),
    (["Ref", "Width each leaf", "Width both leaves"], ["D1", "740", "740"], [740], None, "not said", "two columns"),
    (["Ref", "Leaf Width", "Each Leaf"], ["D1", "740", "solid"], [740], "not told", "not said", ""),
    (["Ref", "Leaf Width", "Fire Rating"], ["D1", "740", "-"], [740], "not told", "none", ""),
    (["Ref", "Leaf Width", "Fire Rating"], ["D1", "740", ""], [740], "not told", "not said", ""),
    (["Ref", "Leaf Width", "Glass Width"], ["D1", "740", "310"], [740], "not told", "not said", ""),
    (["Ref", "Structural Size", "Leaf"], ["D1", "900", "solid"], [], "not told", "not said", "hole size could not be read"),
    (["Ref", "Leaf Width", "Leaf Height"], ["D1", "2050", "790"], [2050], "not told", "not said", "wider than it is high"),
]


@pytest.mark.parametrize("heads, cells, widths, leaf_is, fire, doubt", CELLS)
def test_what_a_row_holds_and_doubts(heads, cells, widths, leaf_is, fire, doubt):
    r = read_schedule(*table(heads, [cells], wide=45)).rows["D1"]
    assert [round(1000 * w) for w, _ in r.leaves] == widths and r.fire == fire and leaf_is in (None, r.leaf_is)
    assert (doubt in r.unread) if doubt else r.unread == ""


def test_in_a_window_and_door_schedule_the_doubt_is_on_the_rows_with_no_leaf():
    rows = read_schedule(*table(["Ref", "Structural Width", "Leaf Width"], [["D1", "900", "790"], ["W1", "1250", ""]], title="Window and Door Schedule")).rows
    assert rows["D1"].unread == "" and "windows too" in rows["W1"].unread


def test_a_line_between_the_rows_is_no_second_heading_row():
    rows = read_schedule(*table(["Ref", "Leaf Width"], [["D1", "790"], ["", "Height"], ["D2", "740"]])).rows
    assert [rows[m].unread for m in ("D1", "D2")] == ["", ""]


def test_a_second_heading_row_that_changes_what_a_column_says_is_a_question():
    r = read_schedule(*table(["Ref", "Leaf Width", "Core"], [["", "in oak", ""], ["D1", "880", "solid"]])).rows["D1"]
    assert r.unread == ""                                                                    # it says nothing of a size
    r = read_schedule(*table(["Ref", "Leaf Width", "Core"], [["", "frame width", ""], ["D1", "880", "solid"]])).rows["D1"]
    assert r.unread == "the headings stand in two rows"


def test_a_title_that_names_another_thing_is_a_question_though_the_heading_says_door():
    assert "title" in read_schedule(*table(["Door Ref", "Leaf Width"], [["D1", "790"]], title="Gate Schedule")).rows["D1"].unread
    assert read_schedule(*table(["Door Ref", "Leaf Width"], [["D1", "790"]], title="Level 1")).rows["D1"].unread == ""
    assert read_schedule(*table(["Ref", "Leaf Width"], [["D1", "790"]], title="Door Schedule L77")).rows["D1"].unread == ""


def test_two_printed_leaves_fit_a_drawn_pair_and_not_a_single_door():
    two = row(hole_w=1.330, leaves=((0.790, 2.050), (0.440, 2.050)))
    assert printed_size(two, 2, 1.23).doubts == () and "two leaves" in " ".join(printed_size(two, 1, 1.23).doubts)


@pytest.mark.parametrize("drawn, sure", [(0.88, True), (0.95, False)])
def test_a_width_more_than_15_in_100_from_the_drawn_door_is_a_question(drawn, sure):
    assert (printed_size(row(hole_w=0.88, leaves=((0.780, 2.050),)), 1, drawn).doubts == ()) is sure


@pytest.mark.parametrize("width", ["1480", "740"])
def test_the_hole_and_the_drawn_pair_together_settle_one_leaf_or_both(width):
    s = printed_size(pair_row("Door Leaf Width", width, "1580"), 2, 1.5)
    assert (s.leaf_w, s.doubts) == (1.480, ()) and "by the printed hole and the pair as drawn" in s.how
    for hole, drawn in (("1580", None), (None, 1.5)):                                      # one of them alone settles nothing
        s = printed_size(pair_row("Door Leaf Width", width, hole), 2, drawn)
        assert any("one leaf or both" in d for d in s.doubts) and s.how == "", (hole, drawn)


def test_what_needs_no_settling_names_nothing_that_settled_it():
    assert printed_size(pair_row("Width each leaf", "740", "1580"), 2, 1.5).how == ""
    assert printed_size(pair_row("Door Leaf Width", "1480", "1580"), 1, 1.5).how == ""


def test_a_hole_much_wider_than_its_leaf_is_a_question():
    said = "the printed hole is much wider than the printed leaf"
    assert said in printed_size(row(hole_w=1.580, leaves=((0.740, 2.050),)), 1, 0.74).doubts
    assert said in printed_size(row(hole_w=0.980, leaves=((0.740, 2.050),)), 1, 0.74).doubts
    assert said not in printed_size(row(hole_w=0.930, leaves=((0.740, 2.050),)), 1, 0.74).doubts


def test_a_mark_in_two_schedules_with_two_rows_is_not_trusted():
    one, two = row(hole_w=0.9), row(hole_w=1.1)
    assert together([one, two])["D1"].unread and not together([one, one])["D1"].unread


def test_a_hole_and_a_drawn_pair_that_do_not_agree_settle_nothing():
    s = printed_size(pair_row("Door Leaf Width", "740", "1580"), 2, 0.75)
    assert any("one leaf or both" in d for d in s.doubts)


@pytest.mark.parametrize("head, whole", [("Width each leaf", 1.480), ("Width both leaves", 0.740)])
def test_a_heading_that_says_one_leaf_or_both_is_enough(head, whole):
    s = printed_size(pair_row(head, "740"), 2, None)
    assert (s.leaf_w, s.doubts) == (whole, ())


def test_a_pair_printed_as_two_leaves_is_their_sum():
    assert printed_size(row(hole_w=1.370, leaves=((0.740, 2.06), (0.500, 2.06))), 2, 1.24).leaf_w == 1.240


@pytest.mark.parametrize("r, leaves, drawn, word", [
    (row(leaves=((0.800, 2.050),)), 1, 0.60, "drawn"),                                      # the row of another door
    (row(leaves=((0.740, 2.050), (0.740, 2.050))), 1, 0.76, "leaves"),                       # two leaves printed, one drawn
    (row(hole_w=0.900, leaves=((0.800, 2.050),)), 2, 1.6, "hole"),                          # twice the leaf does not fit the hole
    (row(leaves=((1.480, 2.050),), leaf_is="not told"), 2, None, "one leaf or both"),
    (row(leaves=((0.800, 2.050),), unread="two rows"), 1, 0.80, "two rows"),
    (row(), 1, 0.84, "no size"),
    (row(hole_w=0.900), 1, 0.60, "drawn"),
    (row(leaves=((0.6, 2.04), (0.6, 1.98))), 2, 1.2, "heights"),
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


@pytest.mark.parametrize("near, far", [(0.8, 1.15), (0.05, 0.3)])
def test_a_little_nearer_is_not_clearly_nearer(near, far):
    assert give_tags([Tag("D1", (0, 0))], {"K1": (near, 0), "K2": (-far, 0)}).given == {}


def test_a_tag_as_near_to_a_door_that_has_its_own_is_still_a_question():
    got = give_tags([Tag("D1", (2.45, 0.5)), Tag("D2", (2.9, 0.05))], {"K1": (2.0, 0.5), "K2": (2.9, 0.1)})
    assert got.given == {"K2": "D2"} and "K1" in got.doubts


def test_a_tag_printed_again_in_a_list_is_not_a_tag_with_no_door():
    got = give_tags([Tag("D1", (2.4, 0.1)), Tag("D1", (40, 3))], {"K1": (2.45, 0.05)})
    assert got.given == {"K1": "D1"} and got.no_door == ()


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
    words = [("DOO", (10, 10, 18, 13)), ("R7", (18.4, 10, 25, 13)), ("D2", (40, 10, 44, 13)), ("D20", (60, 10, 66, 13))]
    assert sorted((t.mark, round(t.at[0], 1)) for t in tags_on(words, {"DOOR7", "D2"})) == [("D2", 42.0), ("DOOR7", 17.5)]


def test_marks_that_differ_only_in_where_the_sign_stands_are_two_marks():
    at = (10, 10, 18, 13)
    for marks in ({"QQ5.66", "QQ56.6"}, {"QQ5.66"}, {"QQ56.6"}):
        assert [t.mark for t in tags_on([("QQ56.6", at)], marks)] == [m for m in marks if m == "QQ56.6"]
    assert [t.mark for t in tags_on([("qq5-66", at)], {"QQ5.66", "QQ56.6"})] == ["QQ5.66"]                  # another sign in the same place
    assert [t.mark for t in tags_on([("QQ5", at), (".66", (18.2, 10, 21, 13))], {"QQ5.66", "QQ56.6"})] == ["QQ5.66"]


def test_two_marks_that_read_the_same_take_a_tag_only_when_printed_exactly():
    at = (10, 10, 18, 13)
    assert [t.mark for t in tags_on([("D-1", at)], {"D-1", "D1"})] == ["D-1"]
    assert tags_on([("D/1", at)], {"D-1", "D1"}) == []


def test_two_texts_apart_are_not_one_tag():
    marks = {"DOOR7"}
    assert tags_on([("DOO", (10, 10, 18, 13)), ("R7", (30, 10, 37, 13))], marks) == []
    assert tags_on([("DOO", (10, 10, 18, 13)), ("R7", (18.4, 20, 25, 23))], marks) == []


@pytest.mark.parametrize("printed, sides, says", [
    (("Blue room",), (Named(("Green room",)), Named(())), "cannot be read"),
    (("Passage", "Den 1"), (Named(("Den 1",)), Named(("Passage",))), "agree"),
    (("Passage", "Den 1"), (Named(("Den 2",)), Named(("Passage",))), "disagree"),
    (("Passage", "Red room"), (Named(("Amber room", "Red room")), Named(("Passage",))), "agree"),
    (("Passage", "Passage"), (Named(("Passage",)), Named(("Den 1",))), "disagree"),
    (("Passage", "Den 1"), (Named(()), Named(("Passage",))), "cannot be read"),
    (("Blue room",), (Named(("Green room",)), Named(("BLUE ROOM",))), "agree"),
    ((), (Named(("Green room",)), Named(("Blue room",))), "cannot be read"),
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


def blocks(n, x):
    """Notes beside the plan in n blocks, and the same notes on the other sheet, each block laid out elsewhere."""
    one = [(f"note {j} {i}", (x + 8 * j + i % 3, 2.0 * i)) for j in range(n) for i in range(12)]
    return one, [(t, (p[0] + 5 + 9 * (k // 12), p[1] + 2 + 3 * (k // 12))) for k, (t, p) in enumerate(one)]


@pytest.mark.parametrize("walls", [WALLS, [((4 + i % 17, 0.3), (4 + i % 17, 8)) for i in range(60)] + WALLS + [((-400, 4), (8, 4))]])
def test_notes_beside_the_plan_do_not_pull_the_sheets_apart(walls):                         # nor when one wall was read far off the plan
    one, two = blocks(8, 60 if walls is WALLS else -120)
    f = fit(GRID + one, walls, moved(GRID, 30, -7) + two, moved(WALLS, 30, -7) + moved(walls[:60], 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


def test_labels_that_agree_on_a_wrong_shift_are_judged_by_the_walls():
    notes = [(f"note {i}", (6.0 + i % 3, 1.0 + i % 6)) for i in range(12)]
    f = fit(GRID + notes, WALLS, moved(GRID, 30, -7) + moved(notes, 5, 2), moved(WALLS, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


def test_numbers_printed_all_over_say_nothing():
    dims = [(str(50 + n), (4 + 0.4 * ((i * 7 + n) % 40), 0.2 * ((i * 3 + n) % 40))) for n in range(12) for i in range(40)]
    f = fit(GRID + dims, WALLS, moved(GRID, 30, -7) + moved(dims, 12, 3), moved(WALLS, 30, -7))
    assert f.ok and f.shift == pytest.approx((30, -7), abs=0.011)


@pytest.mark.parametrize("grid, walls, why", [
    (moved(GRID, 30, -7), moved([((4, 1), (20, 1)), ((9.1, 0.3), (9.1, 8)), ((4, 5), (20, 5))], 30, -7), "the walls are not there"),
    (moved([GRID[4], GRID[5]], 30, -7), moved(WALLS, 30, -7), "too few grid lines in common"),
    ([(t, (1.5 * p[0], 1.5 * p[1])) for t, p in GRID], [tuple((1.5 * p[0], 1.5 * p[1]) for p in s) for s in WALLS], "drawn at another scale"),
    ([], moved(WALLS, 30, -7), "no grid"),
    (moved(GRID, 30, -7), moved([WALLS[2], WALLS[3], WALLS[5]], 30, -7), "only the walls one way are there"),
    (moved(GRID, 30, -7) + moved(GRID, 38, -13), moved(WALLS, 30, -7) + moved(WALLS, 38, -13), "two places fit as well"),
])
def test_sheets_that_do_not_fit_carry_nothing(grid, walls, why):
    f = fit(GRID, WALLS, grid, walls)
    assert not f.ok and f.why, why


# ---- the page ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("turn", [0, 90])
def test_a_true_curve_on_a_page_is_a_swing_as_joined_lines_are(tmp_path, turn):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    pt = 72 / 25.4
    k = 0.05                                                                               # 1:50, so 1 mm of paper is 50 mm

    def at(x, y):
        return pymupdf.Point((20 + x / k) * pt, (100 - y / k) * pt)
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
    from bim.reader.job.door_sheet import read_door_sheet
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


# ---- what is sure -------------------------------------------------------------------------------------------------

FITS = Size(0.800, 2.050, 0.890, 2.100, ())


def test_a_door_with_a_swing_a_break_a_tag_and_a_size_is_sure():
    assert doubts("single door", 1, True, "D1", rooms="agree", second_sheet=True, size=FITS) == ()
    assert doubts("single door", 1, True, "D1", rooms="cannot be read", size=FITS) == ()       # on its own sheet, a schedule with no rooms
    assert doubts("sliding door", 0, True, "D1", rooms="agree", size=FITS) == () and doubts("opening with no door", 0, True, None) == ()


@pytest.mark.parametrize("args, more, word", [
    (("cannot tell", 1, True, "D1"), {"rooms": "agree"}, "clearly"),
    (("single door", 1, False, "D1"), {"rooms": "agree"}, "drawn right through"),
    (("opening with no door", 0, False, None), {}, "drawn right through"),
    (("single door", 2, True, "D1"), {"rooms": "agree"}, "the curves show 2"),
    (("pair of doors", 1, True, "D1"), {"rooms": "agree"}, "the curves show 1"),
    (("single door", 0, True, None), {}, "no swing"),
    (("single door", 1, True, None), {}, "no size is printed"),
    (("single door", 1, True, None), {"no_tag": "tag D1 stands as near to another door"}, "another door"),
    (("single door", 1, True, "D1"), {"rooms": "disagree"}, "disagree"),
    (("single door", 1, True, "D1"), {"rooms": "cannot be read", "second_sheet": True}, "cannot be read"),
    (("single door", 1, True, "D1"), {"rooms": "agree", "size": Size(0.8, 2.0, None, None, ("two rows",))}, "two rows"),
])
def test_every_reason_a_door_is_not_sure(args, more, word):
    [d] = [d for d in doubts(*args, **more) if word in d]
    assert d


def test_a_doubted_size_is_assumed_and_a_sure_one_is_the_schedules():
    width, height, leaf = sizes(FITS, None, 0.9, "Q1", "Q2")
    assert (width.number, width.basis, height.number, leaf.width.number, leaf.width.basis) == (0.890, Basis.SCHEDULE, 2.100, 0.800, Basis.SCHEDULE)
    width, height, leaf = sizes(FITS, "Q9", 0.9, "Q1", "Q2")
    assert {(v.basis, v.question) for v in (width, height, leaf.width, leaf.height)} == {(Basis.ASSUMED, "Q9")}


def test_with_no_printed_size_the_width_is_the_drawn_one_and_no_leaf_is_made_up():
    width, height, leaf = sizes(None, "Q9", 0.9, "Q1", "Q2")
    assert (width.number, width.basis, height.number, height.question, leaf) == (0.9, Basis.SCALED, None, "Q1", None)


def test_a_leaf_alone_gives_the_holes_height_and_a_hole_alone_no_leaf():
    width, height, leaf = sizes(Size(0.800, 2.050, None, None, ()), None, 0.9, "Q1", "Q2")
    assert (width.basis, height.question, leaf.height.number) == (Basis.SCALED, "Q2", 2.050) and height.number == pytest.approx(2.100)
    width, height, leaf = sizes(Size(None, None, 0.890, None, ()), None, 0.9, "Q1", "Q2")
    assert (width.number, height.question, leaf) == (0.890, "Q1", None)


def test_a_door_beside_the_walls_end_is_moved_in_a_little_never_far():
    assert offset(6.0, 0.4, 0.9) == 0.0 and offset(6.0, 5.6, 0.9) == pytest.approx(5.1) and offset(6.0, 3.0, 0.9) == pytest.approx(2.55)
    assert offset(6.0, 0.1, 0.9) == pytest.approx(-0.35)


def test_the_leaves_a_size_covers():
    assert [kind_and_leaf(*x) for x in (("single door", 1), ("pair of doors", 2), ("cannot tell", 2), ("sliding door", 0), ("opening with no door", 0))] == [
        ("door", "single", 1), ("door", "pair", 2), ("door", "not said", 2), ("door", "sliding", 1), ("opening", "not said", 0)]


def test_a_table_ruled_with_thin_bars_has_one_rule_for_each(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    page = (doc := pymupdf.open()).new_page(width=600, height=600)
    page.draw_rect(pymupdf.Rect(100, 100, 101, 300), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(100, 100, 300, 101), color=None, fill=(0, 0, 0))
    doc.save(tmp_path / "a.pdf")
    rules = read_door_sheet(tmp_path / "a.pdf").rules
    assert sorted((round(a[0] - b[0]), round(abs(a[1] - b[1]))) for a, b in rules) == [(-71, 0), (0, 71)]
