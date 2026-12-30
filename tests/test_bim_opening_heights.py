"""Heights off an elevation by numbered lines (W1.437; design: heights-off-elevations.md). Every drawing here is made by code, its sizes our own."""
from __future__ import annotations

import random

import pytest

np = pytest.importorskip("numpy")

from bim.reader.job.opening_heights import (
    Height,
    Opening,
    Seen,
    Side,
    beside,
    carried,
    covered,
    settle,
    strips,
)
from bim.reader.job.opening_lines import level_lines, ring

PX = 0.005                                                   # metres a pixel
FLOORS = {0: 0.15, 1: 3.05}                                  # over the ground, which is 0
SOUTH = Side((0, -1), 0.0)


class Sheet:
    """An elevation 12 m wide and 6 m high, the ground at 0."""

    def __init__(self, wide=12.0, high=6.0):
        self.high, self.grey = high, np.full((round(high / PX), round(wide / PX)), 235.0)
        self.box(0, -0.0, wide, 0.02, 0)

    def box(self, x0, y0, x1, y1, tone):
        r0, r1 = round((self.high - y1) / PX), round((self.high - y0) / PX)
        self.grey[max(0, r0):max(0, r1), round(x0 / PX):round(x1 / PX)] = tone
        return self

    def frame(self, x0, y0, x1, y1, thick=0.06):
        """A dark frame with grey glass."""
        return self.box(x0, y0, x1, y1, 20).box(x0 + thick, y0 + thick, x1 - thick, y1 - thick, 150)

    def outline(self, x0, y0, x1, y1):
        """A frame drawn in thin lines."""
        t = 0.015
        return self.box(x0, y0, x1, y0 + t, 0).box(x0, y1 - t, x1, y1, 0).box(x0, y0, x0 + t, y1, 0).box(x1 - t, y0, x1, y1, 0)

    def row(self, y):
        return (self.high - y) / PX


def window(id, x0, x1, storey=0, door=False):
    return Opening(id, storey, door, ((x0, 0.0), (x1, 0.0)))


def read(sheet, openings, named, floors=FLOORS, second=None, side=SOUTH):
    """What comes out when both looks name the line nearest to each height in `named`: by opening's strip, (head, foot) from the bottom up."""
    cut = strips(openings, side)
    levels, looks, sides = {}, [{}, {}], {}
    for s in cut:
        rows = level_lines(sheet.grey, s.left / PX, s.right / PX)
        levels[s.id] = [sheet.high - r * PX for r in rows]
        for k, said in enumerate((named, second or named)):
            out = []
            for pair in said[s.openings[0].id]:
                if isinstance(pair, Seen):
                    out.append(pair)
                    continue
                h, f = (min(range(len(rows)), key=lambda i, y=y: abs(levels[s.id][i] - y)) + 1 for y in pair)
                assert all(abs(levels[s.id][n - 1] - y) < 0.012 for n, y in zip((h, f), pair, strict=True)), "no such line is drawn"
                out.append(Seen(h, f))
                got = ring(sheet.grey, rows[h - 1], rows[f - 1], s.left / PX, s.right / PX, PX)
                sides[(s.id, h, f)] = got and tuple(c * PX for c in got)
            looks[k][s.id] = out
    return settle(cut, levels, tuple(looks), sides, floors, 0.0)


def one(got):
    assert not got.asked, got.asked
    (h,) = got.heights
    return h


def rules(got):
    return {(a.rule, a.openings) for a in got.asked}


def test_a_window_is_read_from_the_lines_named():
    got = one(read(Sheet().frame(2, 1.0, 3.2, 2.4), [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]}))
    assert abs(got.height - 1.4) < 0.01 and abs(got.sill - 0.85) < 0.01 and got.why


def test_a_frame_drawn_in_thin_lines_is_read_the_same():
    assert abs(one(read(Sheet().outline(2, 1.0, 3.2, 2.4), [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]})).height - 1.4) < 0.02


def test_two_storeys_in_one_column_each_get_their_own():
    s = Sheet().frame(2, 1.0, 3.2, 2.4).frame(2.05, 3.9, 3.15, 5.0)
    openings = [window("up", 2.05, 3.15, 1), window("low", 2, 3.2)]
    got = read(s, openings, {"low": [(2.4, 1.0), (5.0, 3.9)]})
    assert {h.opening: round(h.height, 1) for h in got.heights} == {"low": 1.4, "up": 1.1} and not got.asked
    assert rules(read(s, openings, {"low": [(2.4, 1.0)]})) == {("number", ("low", "up"))}
    assert rules(read(s, openings, {"low": [(5.0, 3.9), (2.4, 1.0)]})) == {("order", ("low", "up"))}
    assert rules(read(s, openings[1:], {"low": [(5.0, 3.9)]})) == {("storey", ("low",))}


def test_the_wrong_side_or_a_shift_of_one_window_asks_the_whole_side():
    s = Sheet().frame(2, 1.0, 3.2, 2.4).frame(4, 1.0, 5.2, 2.4)
    plan = [window("A", 2, 3.2), window("B", 4, 5.2)]
    moved = Side((0, -1), 2.0)
    got = read(s, plan, {"A": [(2.4, 1.0)], "B": []}, side=moved)
    assert not got.heights and rules(got) == {("side", ("A", "B"))}


def test_one_opening_not_found_asks_that_one_when_the_rest_fits_only_there():
    s = Sheet().frame(1, 1.0, 2.2, 2.4).frame(3, 1.0, 3.8, 2.4).frame(6, 1.0, 7.2, 2.4)
    plan = [window("A", 1, 2.2), window("B", 3, 3.8), window("C", 6, 7.2), window("D", 9, 10)]
    said = {i: [(2.4, 1.0)] for i in "ABC"} | {"D": []}
    got = read(s, plan, said)
    assert {h.opening for h in got.heights} == {"A", "B", "C"} and rules(got) == {("not-found", ("D",))}


def test_arches_with_no_frame_seen_do_not_say_where_the_side_lies():
    """An arch with no ring has the plan's own place: that proves nothing about the plan."""
    cut = strips([window("A", 1, 2), window("B", 4, 5.5), window("C", 8, 9)], SOUTH)
    arch = [Seen(1, 2, arched=True)]
    look = {cut[0].id: arch, cut[1].id: arch, cut[2].id: []}
    levels = {s.id: [2.2, 1.0] for s in cut}
    got = settle(cut, levels, (look, look), {}, FLOORS, 0.0)
    assert got.heights == () and rules(got) == {("side", ("A", "B", "C"))}
    seen = {(s.id, 1, 2): (s.left, s.right) for s in cut[:2]}                      # the same two, their frames seen
    got = settle(cut, levels, (look, look), seen, FLOORS, 0.0)
    assert {h.opening for h in got.heights} == {"A", "B"} and rules(got) == {("not-found", ("C",))}


def test_a_row_of_like_windows_one_off_still_asks_the_whole_side():
    s = Sheet().frame(3, 1.0, 4.2, 2.4).frame(5, 1.0, 6.2, 2.4).frame(7, 1.0, 8.2, 2.4)
    plan = [window(i, x, x + 1.2) for i, x in zip("ABCD", (3, 5, 7, 9), strict=True)]
    got = read(s, plan, {i: [(2.4, 1.0)] for i in "ABC"} | {"D": []})
    assert not got.heights and rules(got) == {("side", tuple("ABCD"))}
    alone = read(s, [plan[0], window("Z", 9, 9.8)], {"A": [(2.4, 1.0)], "Z": []})       # one frame proves no place
    assert not alone.heights and rules(alone) == {("side", ("A", "Z"))}


def test_left_and_right_follow_from_the_way_a_wall_faces():
    a, b = (1.0, 5.0), (4.0, 5.0)
    assert Side((0, -1), 0).at(a) < Side((0, -1), 0).at(b) and Side((0, 1), 0).at(a) > Side((0, 1), 0).at(b)
    a, b = (5.0, 1.0), (5.0, 4.0)
    assert Side((1, 0), 0).at(a) < Side((1, 0), 0).at(b) and Side((-2, 0), 0).at(a) > Side((-2, 0), 0).at(b)


def test_a_wall_at_an_angle_is_as_narrow_as_it_is_drawn():
    bay = Opening("A", 0, False, ((2.0, 0.0), (2.6, 0.6)))
    (s,) = strips([bay], SOUTH)
    assert (s.left, s.right) == (2.0, 2.6)
    assert abs(one(read(Sheet().frame(2, 1.0, 2.6, 2.4), [bay], {"A": [(2.4, 1.0)]})).height - 1.4) < 0.01


def test_a_neighbour_in_the_strip_is_not_taken():
    s = Sheet().frame(2.32, 1.0, 3.52, 2.4)
    assert rules(read(s, [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]})) == {("place", ("A",))}


def test_one_frame_is_not_two_openings():
    s = Sheet().frame(2, 1.0, 3.2, 2.4)
    got = read(s, [window("A", 2, 3.2), window("B", 2.15, 3.35)], {"A": [(2.4, 1.0)], "B": [(2.4, 1.0)]})
    assert not got.heights and rules(got) == {("one-frame", ("A",)), ("one-frame", ("B",))}


def test_a_foot_behind_a_roof_is_not_known():
    s = Sheet().frame(2, 1.0, 3.2, 2.4).box(1, 0.02, 5, 1.6, 90)
    a = [window("A", 2, 3.2)]
    assert rules(read(s, a, {"A": [Seen(1, None, part=True)]})) == {("hidden", ("A",))}
    seen, missed = {"A": [Seen(1, None, part=True)]}, {"A": [(2.4, 1.6)]}
    assert rules(read(s, a, seen, second=missed)) == {("hidden", ("A",))}


def test_a_door_is_measured_from_the_floor_line_never_from_the_step():
    s = Sheet().frame(2, 0.1, 3.0, 2.3).box(1.8, 0.02, 3.2, 0.1, 200)
    door, said = [window("D", 2, 3, door=True)], {"D": [(2.3, 0.1)]}
    got = one(read(s, door, said))
    assert abs(got.height - 2.15) < 0.01 and got.sill == 0
    assert rules(read(s, door, said, floors={})) == {("floor-line", ("D",))}
    assert rules(read(s, door, said, floors={0: 0.6})) == {("foot", ("D",))} == rules(read(s, door, said, floors={0: -0.2}))


def test_glass_down_to_the_floor_needs_the_floor_line_too():
    s = Sheet().frame(2, 0.1, 3.0, 2.3)
    a, said = [window("A", 2, 3)], {"A": [(2.3, 0.1)]}
    assert rules(read(s, a, said, floors={})) == {("floor-line", ("A",))}
    assert abs(one(read(s, a, said)).height - 2.15) < 0.01


def test_a_door_upstairs_needs_its_own_floor_line():
    s = Sheet().frame(2, 3.0, 3.0, 5.2)
    door, said = [window("D", 2, 3, 1, door=True)], {"D": [(5.2, 3.0)]}
    assert rules(read(s, door, said, floors={0: 0.15})) == {("floor-line", ("D",))}
    assert abs(one(read(s, door, said)).height - 2.15) < 0.01


def test_a_garage_with_a_floor_of_its_own_is_measured_from_that():
    cut = strips([window("G", 2, 4.4, door=True), window("D", 6, 7, door=True)], SOUTH)
    looks = ({"S1": [Seen(1, 2)], "S2": [Seen(1, 2)]},) * 2
    levels, sides = {"S1": [2.2, 0.0], "S2": [2.2, 0.0]}, {("S1", 1, 2): (2, 4.4), ("S2", 1, 2): (6, 7)}
    got = settle(cut, levels, looks, sides, FLOORS, 0.0, own={"G": 0.0})
    assert {h.opening: round(h.height, 3) for h in got.heights} == {"G": 2.2, "D": 2.05}


def test_an_opening_behind_another_wing_is_known_before_any_look():
    back = Opening("A", 0, False, ((2.0, 5.0), (3.0, 5.0)))
    wing = [((0.0, 0.0), (2.5, 0.0)), ((2.5, 0.0), (2.5, 5.0)), ((2.5, 5.0), (9.0, 5.0))]
    assert covered(back, SOUTH, wing) and not covered(back, Side((0, 1), 0), wing)
    assert not covered(Opening("B", 0, False, ((4.0, 5.0), (5.0, 5.0))), SOUTH, wing)


def test_a_door_the_plan_calls_a_window_still_needs_the_floor_line():
    """A balcony door: its foot is behind the coping, and the coping's line is named. The plan's symbol said window, a look says door."""
    cut = strips([window("A", 2, 3.2, 1)], SOUTH)
    levels, sides = {"S1": [5.6, 3.8]}, {("S1", 1, 2): (2, 3.2)}
    door, plain = {"S1": [Seen(1, 2, door=True)]}, {"S1": [Seen(1, 2)]}
    assert rules(settle(cut, levels, (door, plain), sides, FLOORS, 0.0)) == {("foot", ("A",))}
    assert rules(settle(cut, levels, (door, plain), sides, {}, 0.0)) == {("floor-line", ("A",))}
    assert not settle(cut, levels, (plain, plain), sides, FLOORS, 0.0).asked


def test_a_window_well_above_the_ground_needs_no_floor_line():
    got = one(read(Sheet().frame(2, 1.0, 3.2, 2.4), [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]}, floors={}))
    assert abs(got.height - 1.4) < 0.01 and got.sill is None


def test_a_sill_or_a_lintel_that_runs_past_the_frame_is_not_the_hole():
    s = Sheet().frame(2, 1.0, 3.2, 2.4).box(1.9, 0.9, 3.3, 1.0, 190).box(1.8, 2.4, 3.4, 2.55, 190)
    a = [window("A", 2, 3.2)]
    assert abs(one(read(s, a, {"A": [(2.4, 1.0)]})).height - 1.4) < 0.01
    assert rules(read(s, a, {"A": [(2.4, 0.9)]})) == {("ring", ("A",))} == rules(read(s, a, {"A": [(2.55, 1.0)]}))


def test_a_thin_sill_under_a_tall_frame_is_not_the_hole():
    s = Sheet().frame(2, 0.8, 3.2, 3.0).box(1.9, 0.72, 3.3, 0.8, 190)
    assert rules(read(s, [window("A", 2, 3.2)], {"A": [(3.0, 0.72)]}, floors={0: 0.15})) == {("ring", ("A",))}


def test_the_head_of_one_window_and_the_foot_of_another_close_nothing():
    s = Sheet().frame(2, 0.8, 3.2, 1.6).frame(2, 2.0, 3.2, 2.8)
    assert rules(read(s, [window("A", 2, 3.2)], {"A": [(2.8, 0.8)]})) == {("ring", ("A",))}


def test_a_tag_printed_over_a_side_does_not_open_the_ring():
    s, a = Sheet().outline(2, 1.0, 3.2, 2.4), [window("A", 2, 3.2)]
    s.box(1.87, 1.5, 2.13, 1.78, 250).box(3.07, 1.9, 3.33, 2.18, 250)
    assert abs(one(read(s, a, {"A": [(2.4, 1.0)]})).height - 1.4) < 0.02
    s.box(1.87, 1.2, 2.13, 1.78, 250)                        # too long for a tag
    assert rules(read(s, a, {"A": [(2.4, 1.0)]})) == {("ring", ("A",))}


def upright(s, *at, foot=1.0, head=2.4):
    for x in at:
        s.box(x - 0.008, foot, x + 0.008, head, 0)
    return s


def sides_of(s, left, right, foot=1.0, head=2.4):
    got = ring(s.grey, s.row(head), s.row(foot), left / PX, right / PX, PX)
    return got and tuple(round(c * PX, 1) for c in got)


def test_the_frame_is_the_pair_as_wide_as_the_plan_says():
    moulding = upright(Sheet().outline(2.1, 1.0, 3.3, 2.4), 1.88, 3.52)                     # the frame stands 0.1 m off its ticks
    assert sides_of(moulding, 2, 3.2) == (2.1, 3.3)
    assert abs(one(read(moulding, [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]})).height - 1.4) < 0.02
    cheek = upright(Sheet().outline(2.0, 1.0, 2.8, 2.4), 1.78, 3.02)
    assert sides_of(cheek, 2, 2.8) == (2.0, 2.8)
    assert sides_of(Sheet().outline(2.1, 1.0, 3.1, 2.4), 2, 3.2) == (2.1, 3.1)               # drawn 0.1 m narrower a side


def test_a_frame_in_a_pale_band_is_one_opening():
    """The band is 0.1 m wider a side and its top higher, the frame 0.1 m narrower: a side of each together is just as wide as the plan."""
    s = Sheet().box(1.9, 0.9, 3.3, 2.5, 190).frame(2.1, 1.0, 3.1, 2.4)
    assert sides_of(s, 2, 3.2) is not None
    assert abs(one(read(s, [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]})).height - 1.4) < 0.01


def test_two_frames_that_overlap_are_asked_only_when_their_heights_differ():
    alike = upright(Sheet(), 1.9, 2.05, 3.1, 3.25)
    assert sides_of(alike, 2, 3.2) is not None
    higher = upright(upright(Sheet(), 1.9, 3.1), 2.05, 3.25, head=2.7)
    lower = upright(upright(Sheet(), 1.9, 3.1), 2.05, 3.25, foot=0.8)
    assert sides_of(higher, 2, 3.2) is None and sides_of(lower, 2, 3.2) is None


def test_no_pair_as_wide_as_the_plan_gives_no_frame():
    assert sides_of(upright(Sheet(), 1.8, 3.4), 2, 3.2) is None                              # 0.4 m too wide
    assert sides_of(upright(Sheet(), 2.0), 2, 3.2) is None


def test_known_limit_a_band_round_the_hole_closes_too():
    """Both looks take the band's outer edge for the hole: no check sees it. It comes out assumed, with its question, 0.2 m too high."""
    s = Sheet().box(1.9, 1.0, 3.3, 2.5, 190).frame(2, 1.0, 3.2, 2.4)
    got = one(read(s, [window("A", 2, 3.2)], {"A": [(2.5, 1.0)]}))
    assert abs(got.height - 1.5) < 0.01 and got.why


def test_an_arch_is_given_to_its_crown_and_asked_as_one():
    cut = strips([window("A", 2, 3.2)], SOUTH)
    looks = ({"S1": [Seen(1, 2, arched=True)]},) * 2
    got = one(settle(cut, {"S1": [2.4, 1.0]}, looks, {}, FLOORS, 0.0))
    assert got.arched and "arch" in got.why
    mixed = (looks[0], {"S1": [Seen(1, 2)]})
    assert rules(settle(cut, {"S1": [2.4, 1.0]}, mixed, {}, FLOORS, 0.0)) == {("arch", ("A",))}


def test_two_looks_apart_give_nothing():
    s = Sheet().frame(2, 1.0, 3.2, 2.4)
    got = read(s, [window("A", 2, 3.2)], {"A": [(2.4, 1.0)]}, second={"A": [(2.34, 1.0)]})
    assert rules(got) == {("looks-apart", ("A",))}


@pytest.mark.parametrize("said", [Seen(None, 2), Seen(1, None), Seen(0, 2), Seen(1, 9), Seen(2, 1)])
def test_a_line_that_is_not_there_gives_nothing(said):
    cut = strips([window("A", 2, 3.2)], SOUTH)
    got = settle(cut, {"S1": [2.4, 1.0]}, ({"S1": [said]}, {"S1": [Seen(1, 2)]}), {("S1", 1, 2): (2, 3.2)}, FLOORS, 0.0)
    assert rules(got) == {("no-line", ("A",))}


def test_a_look_that_skips_a_strip_is_not_a_look_that_saw_nothing():
    cut = strips([window("A", 2, 3.2)], SOUTH)
    assert rules(settle(cut, {"S1": [2.4, 1.0]}, ({"S1": []}, {}), {}, FLOORS, 0.0)) == {("not-looked", ("A",))}


def test_no_height_of_an_opening():
    cut = strips([window("A", 2, 3.2)], SOUTH)
    looks = ({"S1": [Seen(1, 2)]},) * 2
    assert rules(settle(cut, {"S1": [1.2, 1.0]}, looks, {("S1", 1, 2): (2, 3.2)}, FLOORS, 0.0)) == {("size", ("A",))}


def test_a_floor_line_is_carried_only_when_two_distances_agree():
    section, up = {"ground": 0.0, "eaves": 5.6, "ridge": 8.0}, {"ground": 10.0, "eaves": 15.61, "ridge": 18.0}
    assert carried(0.15, section, up) == pytest.approx(10.15)
    assert carried(0.15, section, {**up, "ridge": 18.03}) is None
    assert carried(0.15, section, {"ground": 10.0, "eaves": 15.6}) is None
    assert carried(0.15, {"eaves": 5.6, "ridge": 8.0}, up) is None


def test_a_printed_size_stays_and_a_difference_is_a_question():
    assert beside(1.2, 1.22) is None and "1.200" in beside(1.2, 1.23)


def test_every_opening_comes_out_once_given_or_asked():
    rng = random.Random(1437)
    for _ in range(300):
        s, plan, said = Sheet(), [], {}
        for k in range(rng.randint(1, 4)):
            x, foot, high = 0.5 + 2.8 * k, rng.uniform(0.7, 1.2), rng.uniform(0.6, 1.5)
            wide = rng.uniform(0.6, 2.0)
            s.frame(x, foot, x + wide, foot + high)
            shown = rng.random() < 0.8
            plan.append(window(f"W{k}", x, x + wide))
            said[f"W{k}"] = [(foot + high, foot)] if shown else [Seen(1, None, part=True)]
        got = read(s, plan, said)
        assert sorted([h.opening for h in got.heights] + [i for a in got.asked for i in a.openings]) == sorted(o.id for o in plan)
        for h in got.heights:
            assert isinstance(h, Height) and abs(h.height - (said[h.opening][0][0] - said[h.opening][0][1])) < 0.0125
