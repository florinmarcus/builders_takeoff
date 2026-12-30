"""A stair that starts on a floor, up to its break line (W1.416). Every case is drawn here in metres with made-up sizes; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "Up to the break line"."""
from __future__ import annotations

import math

import pytest

pytest.importorskip("numpy")  # needs the bim dependency group: uv sync --group bim
from bim.bimmodel import geometry as g  # noqa: E402
from bim.reader.job.stair_cut import up_to_cut  # noqa: E402
from bim.reader.job.stairs import Word, find  # noqa: E402
from tests.test_stairs import arrow, curved, dashes, flight, side_flight, turned, winders  # noqa: E402

LEVEL = [((-0.05, 1.125), (0.95, 1.125))]                                             # between the fifth tread and the sixth, square across
SLANT = [((-0.05, 0.95), (0.95, 1.3))]


def side(p, line):
    return g.cross(g.sub(line[1], line[0]), g.sub(p, line[0])) > 0


def drawn(treads, line, past="dashed", keep=False):
    """The treads as a plan cut at that line shows them: whole on the side `keep`, dashed, absent or whole on the other."""
    out = []
    for t in treads:
        at = g.crossing_point(t, line)
        for s in ((t[0], at), (at, t[1])) if at else (t,):
            if math.dist(*s) > 0.01:
                out += [s] if side(g.midpoint(*s), line) == keep or past == "whole" else dashes(s) if past == "dashed" else []
    return out


def whole(treads, more=()):
    s, = find([*treads, *more])
    return s


T = flight(rails=False)                                                               # 10 treads, 2.25 m long, 0.9 m wide


@pytest.mark.parametrize("past", ["dashed", "absent"])
@pytest.mark.parametrize("line", [LEVEL, SLANT, [SLANT[0], ((-0.05, 1.02), (0.95, 1.37))], [((-0.05, 0.95), (0.4, 1.1)), ((0.4, 1.1), (0.45, 1.0)), ((0.45, 1.0), (0.5, 1.25)), ((0.5, 1.25), (0.95, 1.3))]])
@pytest.mark.parametrize("by", [0, 37, 180])
def test_a_straight_flight_comes_off_up_to_its_line(line, past, by):
    got = up_to_cut(whole(turned(T, by)), turned(line, by), turned(drawn(T, line[0], past), by))
    assert g.shoelace_area(list(got.outline)) == pytest.approx(0.9 * 1.125, abs=0.04)
    assert g.point_in(turned([((0.45, 0.2), (0.45, 0.2))], by)[0][0], [list(got.outline)])


@pytest.mark.parametrize("x", [0.15, 0.75])
@pytest.mark.parametrize("by", [0, 37])
def test_a_line_along_a_flight_is_no_break_line(x, by):
    """W1.452: a rail near one side, called a cut line; every step is drawn solid."""
    assert up_to_cut(whole(turned(T, by)), turned([((x, 0.0), (x, 2.25))], by), turned(T, by)).outline == ()


@pytest.mark.parametrize("sign", ["\u00b2", "\u2460", "\u00bd", "\u0663"])
def test_a_lone_sign_that_is_nearly_a_digit_stops_nothing(sign):
    """W1.463: a raised 2 of an area, a number in a ring, a half, or a digit of another script, printed in the stair."""
    plain, got = (up_to_cut(whole(T), LEVEL, drawn(T, LEVEL[0]), words) for words in ([], [Word(sign, (0.45, 0.5))]))
    assert plain.outline and got == plain


def test_the_side_drawn_solid_stays_and_never_the_smaller_or_the_larger():
    low, high = [((-0.05, 0.6), (0.95, 0.6))], [((-0.05, 1.65), (0.95, 1.65))]
    for line, m in ((low, 0.6), (high, 1.65)):
        assert g.shoelace_area(list(up_to_cut(whole(T), line, drawn(T, line[0])).outline)) == pytest.approx(0.9 * m)
        assert g.shoelace_area(list(up_to_cut(whole(T), line, drawn(T, line[0], keep=True)).outline)) == pytest.approx(0.9 * (2.25 - m))


def test_a_stair_that_turns_is_cut_in_its_own_flight_only():
    turn = flight(5, 0.25, 0.95, rails=False) + winders(2, (0, 1.0)) + side_flight(5, 0.25, 0.95, (0, 1.0))
    s, line = whole(turn), ((-0.625, 0.95), (-0.625, 2.0))                            # in the second flight, 0.375 m before its end
    got = up_to_cut(s, [line], drawn(turn, line, keep=False))
    assert s.area - g.shoelace_area(list(got.outline)) == pytest.approx(0.375 * 0.95, abs=0.02)


def test_a_u_is_cut_in_the_flight_the_line_is_in_and_the_other_flight_and_the_well_stay_floor():
    up, down = flight(8, 0.25, 0.9, rails=False), flight(8, 0.25, 0.9, at=(1.1, 0.0), rails=False)
    landing = [((0.0, 2.65), (2.0, 2.65)), ((-0.0, 1.75), (0.0, 2.65)), ((2.0, 1.75), (2.0, 2.65))]
    s, line = whole(up + down, landing), ((-0.05, 0.8), (0.95, 1.2))
    assert len(s.flights) == 2 and s.well
    got = up_to_cut(s, [line], drawn(up, line) + [d for t in down for d in dashes(t)])
    assert g.shoelace_area(list(got.outline)) == pytest.approx(0.9 * 1.0, abs=0.02) and max(p[0] for p in got.outline) <= 0.96


def test_a_curved_flight_is_cut_across():
    treads = curved()                                                                 # 9 treads, 8 degrees apart, from 10 degrees
    a = math.radians(46)
    line = ((1.15 * math.cos(a), 1.15 * math.sin(a)), (2.35 * math.cos(a), 2.35 * math.sin(a)))
    got = up_to_cut(whole(treads), [line], drawn(treads, line, keep=False))
    assert g.shoelace_area(list(got.outline)) == pytest.approx(math.radians(36) / 2 * (2.3 ** 2 - 1.2 ** 2), rel=0.03)


@pytest.mark.parametrize("line", [[], [((-0.05, 0.3), (0.95, 0.3)), ((-0.05, 1.6), (0.95, 1.6))], [((0.45, 0.1), (0.45, 2.1))], [((3.0, 1.0), (4.0, 1.0))]])
def test_no_line_two_lines_and_a_line_that_does_not_cross_the_flight_do_not_tell(line):
    assert up_to_cut(whole(T), line, drawn(T, LEVEL[0])).outline == ()


def test_solid_on_both_sides_or_on_neither_does_not_tell():
    assert up_to_cut(whole(T), LEVEL, T).outline == ()
    assert up_to_cut(whole(T), LEVEL, [d for t in T for d in dashes(t)]).outline == ()


def numbers(first, way=1):
    """A number on each going, up the page (1) or down it (-1)."""
    return [Word(str(first + (n if way > 0 else 8 - n)), (0.45, 0.125 + 0.25 * n)) for n in range(9)]


def test_it_starts_here_when_its_numbers_or_its_arrow_run_to_the_line():
    s, lines = whole(T), drawn(T, LEVEL[0])
    assert not up_to_cut(s, LEVEL, lines).climbs
    assert up_to_cut(s, LEVEL, lines, numbers(1)).climbs and not up_to_cut(s, LEVEL, lines, numbers(10, -1)).climbs       # 18 at the far end of the solid side: it comes up here
    up = arrow(5)
    down = [((0.45, 1.05), (0.45, 0.1)), ((0.45, 0.1), (0.3, 0.3)), ((0.45, 0.1), (0.6, 0.3))]
    assert up_to_cut(s, LEVEL, lines + up).climbs and not up_to_cut(s, LEVEL, lines + down).climbs
    for tail in (0.0, -0.2):                                                          # it begins on the first riser, or before it
        assert up_to_cut(s, LEVEL, [*lines, ((0.45, tail), up[0][1]), *up[1:]]).climbs
    assert not up_to_cut(s, LEVEL, lines + up, [Word("DN", (0.45, 0.4))]).climbs
    assert not up_to_cut(s, LEVEL, lines + up, numbers(10, -1)).climbs                # the numbers win


def test_a_line_the_file_itself_draws_in_dashes_is_not_solid(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.door_sheet import read_door_sheet
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=300)
    for y, how in ((100, None), (150, "[4 3] 0"), (200, "[] 0")):
        page.draw_line((50, y), (250, y), dashes=how)
    doc.save(tmp_path / "drawn.pdf")
    sheet = read_door_sheet(tmp_path / "drawn.pdf")
    at = {round(-s[0][1] / 25.4 * 72 * 10) for s in sheet.solid(100)}
    assert len(sheet.lines(100, areas=False)) == 3 and at == {100, 200}
