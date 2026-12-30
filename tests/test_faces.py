"""A wall's faces measured on drawn lines (W1.239). Each case is a small drawing in paper mm at 1:100, so 1 mm is 100 mm of building.
The BIM model judges the result, so a case says what is held, not only what was measured."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value, WallIn
from bim.bimmodel import geometry as g
from bim.reader.job import faces as f


def faces(a, b, drawn):
    return f.faces(a, b, drawn, 100)


def moved_out(face, other, drawn):
    return f.moved_out(face, other, drawn, 100)


def across(y, x0, x1):
    return ((x0, y), (x1, y))


def upright(x, y0, y1):
    return ((x, y0), (x, y1))


def turned(line, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return tuple((x * c - y * s, x * s + y * c) for x, y in line)


def answers(walls):
    """The rule that refused each wall offered to an empty BIM model, or its thickness in mm."""
    model = BimModel()
    q = model.ask("not printed", "00", ("00",)).id
    source, missing = Source("made up", 1, "drawn by code"), Value(None, Basis.MISSING, q)
    model.add_storey(StoreyIn("00", missing, missing, source))
    out = []
    for a, b in walls:
        up = [tuple((x / 10, y / 10) for x, y in f) for f in (a, b)]
        r = model.add_wall(WallIn(storey="00", face_a=up[0], face_b=up[1], external=False, status="existing", height=missing,
                                  basis=Basis.SCALED, source=source))
        out.append(round(model.walls[r.id].thickness * 1000) if r.accepted else r.rule)
    return out


TRACE = (across(0.0, 0, 50), across(1.0, 0, 50))
STUBS = [across(0.05, 10, 10.4), across(0.05, 19, 19.4), across(0.07, 47, 47.4), across(0.07, 49, 49.4)]


def test_a_door_frame_stub_beside_a_long_face_does_not_pull_it():
    walls = faces(*TRACE, [across(0.0, 0, 10), across(0.0, 19, 50), across(1.0, 0, 10), across(1.0, 19, 50), *STUBS])
    assert walls == [(across(0.0, 0, 50), across(1.0, 0, 50))]
    assert answers(walls) == [100]


@pytest.mark.parametrize("thin_first", [True, False])
@pytest.mark.parametrize("traced_on", [0.0, 0.2])
def test_a_wall_that_steps_is_two_walls_each_with_its_own_thickness(thin_first, traced_on):
    """80 mm and 100 mm in one line, flush on one side, drawn with their boards: cut where the line steps."""
    def thin(x0, x1):
        return [across(y, x0, x1) for y in (0.2, 0.33, 0.46, 0.74, 0.87)]

    def thick(x0, x1):
        return [across(y, x0, x1) for y in (0.0, 0.13, 0.26, 0.74, 0.87)]
    drawn = [*thin(0, 20), *thick(20.3, 50)] if thin_first else [*thick(0, 20), *thin(20.3, 50)]
    drawn += [across(1.0, 0, 50), across(0.6, 0, 50)]
    walls = faces(across(traced_on, 0, 50), across(1.0, 0, 50), drawn)
    assert answers(walls) == ([80, 100] if thin_first else [100, 80])
    assert walls[0][0][1][0] == walls[1][0][0][0] and 20 <= walls[0][0][1][0] <= 20.3      # end to end, at the step


def test_a_wall_that_steps_twice_is_three_walls():
    walls = faces(*TRACE, [across(0.2, 0, 15), across(0.0, 15, 35), across(0.2, 35, 50), across(1.0, 0, 50)])
    assert answers(walls) == [80, 100, 80]


def test_both_faces_step_at_one_place_and_the_wall_is_cut_once():
    walls = faces(*TRACE, [across(0.0, 0, 20), across(0.1, 20, 50), across(1.0, 0, 20), across(0.9, 20.2, 50)])
    assert answers(walls) == [100, 80]


SLOPE = [across(0.0, 0, 13), across(0.0, 26, 40), across(0.0, 53, 80), across(4.5, 0, 13), across(4.5, 26, 40), across(4.5, 53, 80)]


@pytest.mark.parametrize("deg", [1.2, 84.5, -1.5])
def test_a_sloped_wall_with_parallel_faces_is_held(deg):
    """Traced a little off, as an AI traces: each rough face to the nearest 0.1 mm."""
    a, b = [tuple((round(x, 1), round(y, 1)) for x, y in turned(across(y, 0, 80), deg)) for y in (0.0, 4.5)]
    walls = faces(a, b, [turned(s, deg) for s in SLOPE])
    assert answers(walls) == [450]


def test_a_square_line_that_crosses_a_sloped_face_does_not_pull_it():
    drawn = [turned(s, 1.2) for s in SLOPE]
    cross = [across(0.84, 0, 80), across(0.1, 0, 12), across(1.6, 70, 80)]            # the grid and a floor line run square
    a, b = [turned(across(y, 0, 80), 1.2) for y in (0.0, 4.5)]
    walls = faces(a, b, [*drawn, *cross])
    assert answers(walls) == [450]
    assert g.angle_between_deg(walls[0][0], a) < 0.001


def test_the_dashes_of_a_square_line_do_not_make_a_line_along_a_sloped_face():
    dashes = [across(1.0, x, x + 3) for x in range(0, 80, 8)]                          # each one alone is too short to tell
    a, b = [turned(across(y, 0, 80), 1.4) for y in (0.0, 4.5)]
    walls = faces(a, b, [*[turned(s, 1.4) for s in SLOPE], *dashes])
    assert answers(walls) == [450]
    assert g.angle_between_deg(walls[0][0], a) < 0.001


def test_a_face_drawn_on_a_short_part_of_a_long_wall_runs_the_way_the_wall_runs():
    """The outer line is drawn on two short pieces only, each to the drawing's grain; the boards behind run the whole way."""
    outer = [((60, 0.0), (95, 0.0)), ((95.5, -0.012), (133, -0.03))]
    drawn = [*outer, across(0.13, 0, 140), across(6.0, 0, 140)]
    walls = faces(across(0.0, 0, 140), across(6.0, 0, 140), drawn)
    assert len(answers(walls)) == 1 and abs(answers(walls)[0] - 600) <= 3


def test_a_short_face_drawn_from_end_to_end_keeps_its_own_direction():
    """W1.373: a bay's side, 0.64 m. Its two faces are parallel to 0.2 degrees; a longer line of the window's sill, 2 mm off on paper, is turned a hair the other way."""
    own, other, sill = ((0, 0), (6.3, 0.0088)), ((0, 4), (6.4, 4.0302)), ((-0.4, -1.98), (6.8, -2.0114))
    for drawn in ([own, other], [own, other, sill]):
        walls = faces(across(0.0, 0, 6.4), across(4.0, 0, 6.4), drawn)
        assert g.angle_between_deg(walls[0][0], own) < 0.01 and answers(walls) in ([400], [401])


@pytest.mark.parametrize("what", [turned(across(0.0, -1, 1), 45), ((0, 0.0), (6.4, 0.24)), ((0, -0.1), (6.4, 0.1))], ids=["a dimension's tick", "a door's leaf nearly shut", "a kitchen unit's side"])
def test_a_short_line_that_leans_off_a_short_face_is_not_that_face(what):
    assert faces(across(0.0, 0, 6.4), across(4.0, 0, 6.4), [what, across(4.0, 0, 6.4)]) == []


def test_two_stretches_with_a_window_between_are_one_wall():
    """The sill line stands a little further out, only under the window."""
    drawn = [across(0.0, 0, 18), across(0.0, 32, 50), across(3.0, 0, 18), across(3.0, 32, 50), across(-0.3, 18, 32), across(2.6, 18, 32)]
    walls = faces(across(0.0, 0, 50), across(3.0, 0, 50), drawn)
    assert walls == [(across(0.0, 0, 50), across(3.0, 0, 50))]


def test_hatch_and_furniture_near_a_face_are_not_the_face():
    hatch = [((x, 0.0), (x + 1.0, 1.0)) for x in range(0, 50, 2)]
    units = [across(-0.3, 5, 45), across(-0.06, 30, 36)]                                # a worktop, and a skirting's end
    walls = faces(*TRACE, [across(0.0, 0, 50), across(1.0, 0, 50), *hatch, *units])
    assert walls == [(across(0.0, 0, 50), across(1.0, 0, 50))]


def test_a_pier_at_the_end_of_a_wall_is_no_step():
    """A column 100 mm out from the face: another element, not the wall's next type."""
    walls = faces(*TRACE, [across(0.0, 0, 40), across(-1.0, 40, 50), across(1.0, 0, 40), across(2.0, 40, 50)])
    assert walls == [(across(0.0, 0, 50), across(1.0, 0, 50))]


def test_a_trace_drawn_nearer_to_a_short_line_still_finds_the_long_face():
    """A shaft's lining runs beside a party wall for a quarter of it, right where the AI traced."""
    walls = faces(*TRACE, [across(0.0, 0, 50), across(1.0, 3, 15), across(0.82, 0, 50)])
    assert answers(walls) == [82]


def test_a_stub_gives_way_to_the_nearest_long_line_not_to_the_longest():
    """The board behind the face runs a hair further than the face itself."""
    walls = faces(*TRACE, [across(-0.04, 2, 5), across(0.08, 10, 49), across(0.21, 9, 50), across(1.0, 0, 50)])
    assert answers(walls) == [92]


def test_a_line_that_runs_past_the_step_is_not_the_next_face():
    """A ceiling line runs along the whole wall, further out than the step."""
    walls = faces(*TRACE, [across(0.0, 0, 20), across(0.2, 20, 50), across(-0.5, 0, 50), across(1.0, 0, 50)])
    assert answers(walls) == [100, 80]


@pytest.mark.parametrize("rise", [0.12, 0.45])
def test_a_wall_that_really_tapers_is_still_refused(rise):
    walls = faces(across(0.0, 0, 50), ((0, 1.0), (50, 1.0 + rise)), [across(0.0, 0, 50), ((0, 1.0), (50, 1.0 + rise))])
    assert answers(walls) == ["faces-parallel"]


def test_a_face_with_no_drawn_line_is_not_measured():
    assert faces(*TRACE, [across(0.0, 0, 50)]) == []


def test_a_wall_that_is_nearly_all_door_is_measured_on_its_stubs():
    walls = faces(across(10.0, 0, 20), across(12.0, 0, 20), [across(10, 0, 2.5), across(12, 0, 1.6)])
    assert walls == [(across(10.0, 0, 20), across(12.0, 0, 20))]


def test_a_found_face_moves_out_to_its_plaster_line_and_stays_parallel():
    """Two boards and a frame stub outside the core: the outer board that runs along is the face."""
    core, other = across(0.0, 0, 60), across(2.5, 0, 60)
    drawn = [core, other, across(-0.3, 0, 60), across(-0.6, 0, 25), across(-0.6, 35, 60), across(-0.56, 25, 25.4)]
    assert moved_out(core, other, drawn) == across(-0.6, 0, 60)
    assert moved_out(other, core, drawn) == other


def test_a_plaster_line_drawn_in_pieces_a_hair_apart_is_still_the_plaster():
    """A surveyed wall at 1:50: its plaster line steps by 2 mm from piece to piece, so no one line covers 40% of the wall."""
    core, other = across(0.0, 0, 100), across(9.0, 0, 100)
    plaster = [across(-0.59, 0, 16), across(-0.55, 18, 48), across(-0.508, 50, 76), across(-0.466, 88, 98)]
    assert f.moved_out(core, other, [core, other, *plaster], 50) == across(-0.55, 0, 100)
    assert f.moved_out(core, other, [core, other, *plaster[:1], *plaster[3:]], 50) == core        # a quarter of it: not its plaster


WALL = [across(0.0, -3, 20), across(0.0, 45, 60), across(3.0, 0, 45)]                              # its outer line, with an opening in it, and its inner one


@pytest.mark.parametrize("line", [
    [across(-0.24, -20, 90)],
    [((-70, -1.13), (1, -0.75)), ((1, -0.75), (24, -0.63)), ((24, -0.63), (80, -0.2))],
], ids=["straight", "in three pieces, each turned a little"])
def test_a_line_that_runs_on_past_both_ends_of_the_wall_is_not_its_plaster(line):
    """W1.379: a site's boundary drawn just outside a wall. The strip is one piece of that wall."""
    face, other = across(0.0, 0, 45), across(3.0, 0, 45)
    assert moved_out(face, other, [*WALL, *line]) == face
    assert moved_out(face, other, [*WALL, *line, across(-0.15, -3.15, 60.15)])[0][1] == pytest.approx(-0.15)      # its plaster is still found, beside the boundary


@pytest.mark.parametrize("line", [across(-0.24, -3.24, 60.24), across(-0.24, 0, 45), across(-0.24, -3.24, 90), across(-0.24, -40, 45), across(-0.24, -6.0, 90)],
                         ids=["round both corners", "on the strip only", "on past one end", "on past the other",
                              "on past one end, and at the other through the wall that crosses there"])
def test_a_line_that_stops_with_the_wall_at_either_end_is_its_plaster(line):
    face, other = across(0.0, 0, 45), across(3.0, 0, 45)
    assert moved_out(face, other, [*WALL, line])[0][1] == pytest.approx(-0.24)


def test_a_step_past_the_end_of_the_shorter_face_cuts_nothing():
    """One face runs on round a corner, and steps there: the wall itself ends before the step."""
    a, b = across(0.0, 0, 50), across(5.0, -12, 50)
    walls = faces(a, b, [a, across(5.0, -5, 50), across(5.2, -12, -5)])
    assert answers(walls) == [500]
    assert all(la[1][0] > la[0][0] and lb[1][0] > lb[0][0] for la, lb in walls)


def test_a_dot_beside_a_face_is_no_line():
    a, b = across(0.0, 0, 50), across(5.0, 0, 50)
    assert answers(faces(a, b, [a, b, ((20.0, 0.5), (20.00001, 0.5))])) == [500]


def test_plaster_pieces_more_than_5_mm_apart_are_not_added_up():
    """At 1:50: 6 mm between the outer two, 3 mm from each to the short one between them. No 5 mm holds 40% of the wall."""
    core, other = across(0.0, 0, 100), across(9.0, 0, 100)
    plaster = [across(-0.44, 0, 20), across(-0.5, 20, 25), across(-0.56, 25, 45)]
    assert f.moved_out(core, other, [core, other, *plaster], 50) == core
