"""P121: measuring a CAD layer's lines to the printed scale."""
import pytest

from bim.reader import vectors as V


def test_scale_one_printed():
    assert V.scale_of(["GA First Floor Plan", "Scale 1:50 @ A1"]) == (50, "printed 1:50")


def test_scale_missing_is_a_question_not_a_guess():
    assert V.scale_of(["GA First Floor Plan"])[0] is None


def test_scale_several_uses_the_title_block_else_none():
    assert V.scale_of(["Detail 1:5", "Scale: 1:50"])[0] == 50
    assert V.scale_of(["Detail A 1:5", "Detail B 1:10"])[0] is None


def test_scale_ignores_ratios_that_are_not_scales():
    assert V.scale_of(["falls 1:80", "1:50"])[0] == 50        # 1:80 is a gradient, not a drawing scale


def board(x0, x1, y, gap):
    """One board seen in plan: its two faces, gap paper mm apart."""
    return [(x0, y, x1, y), (x0, y + gap, x1, y + gap)]


def test_board_faces_pair_and_count_once():
    segs = board(0, 100, 0, 0.25)                      # 100 mm on paper, 12.5 mm board at 1:50
    r = V.run_of(segs, 50)
    assert r["line_m"] == 10.0 and r["paired_m"] == 10.0 and r["run_m"] == 5.0


def test_single_lines_count_whole():
    segs = [(0, 0, 100, 0), (0, 2.2, 100, 2.2)]        # partition faces 110 mm apart at 1:50: not a pair
    assert V.run_of(segs, 50)["run_m"] == 10.0


def test_pairs_need_to_lie_alongside():
    segs = [(0, 0, 100, 0), (300, 0.25, 400, 0.25)]   # parallel, right gap, but far along: no pair
    assert V.run_of(segs, 50)["paired_m"] == 0


def test_pairs_work_at_any_angle():
    import math
    a = math.radians(30)
    ux, uy, nx, ny = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    segs = [(0, 0, 100 * ux, 100 * uy), (0.25 * nx, 0.25 * ny, 0.25 * nx + 100 * ux, 0.25 * ny + 100 * uy)]
    assert V.run_of(segs, 50)["run_m"] == pytest.approx(5.0, abs=0.01)


def test_measure_reads_a_pdf(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.test_extract_pages import make_pdf
    pdf = tmp_path / "plan.pdf"
    make_pdf(pdf, [(841, 594, [(700, 550, "Scale 1:50")], 3)])
    m = V.measure(pdf)
    assert m["scale"] == 50
    row = m["layers"][V.NO_LAYER]
    assert row["lines"] == 3 and row["run_m"] > 0


def test_two_boards_three_lines_are_one_face():
    segs = [(0, 0, 100, 0), (0, 0.25, 100, 0.25), (0, 0.5, 100, 0.5)]
    assert V.run_of(segs, 50)["run_m"] == 5.0


def test_repeated_line_counts_once():
    assert V.run_of([(0, 0, 100, 0), (100, 0, 0, 0)], 50)["run_m"] == 5.0


def test_collinear_walls_apart_count_each():
    assert V.run_of([(0, 0, 100, 0), (200, 0, 300, 0)], 50)["run_m"] == 10.0


def test_faces_joined_across_a_wide_step_are_doubt_not_hidden():
    segs = [(0, 0, 100, 0), (0, 0.9, 100, 0.9)]       # 45 mm apart at 1:50: wider than a board, inside the band
    r = V.run_of(segs, 50)
    assert r["run_m"] == 5.0 and r["doubt_m"] == 5.0


def test_board_steps_carry_no_doubt():
    assert V.run_of([(0, 0, 100, 0), (0, 0.25, 100, 0.25), (0, 0.5, 100, 0.5)], 50)["doubt_m"] == 0


def test_gap_flags_a_big_difference_either_way():
    assert V.gap(116, 185)["flag"] and V.gap(185, 116)["flag"]
    assert not V.gap(517, 534)["flag"]
    assert V.gap(10, None)["flag"]


def test_overlay_draws_a_picture(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.test_extract_pages import make_pdf
    pdf = tmp_path / "plan.pdf"
    make_pdf(pdf, [(841, 594, [], 5)])
    r = V.overlay(pdf, 1, [V.NO_LAYER], [], tmp_path / "o" / "overlay.png")
    assert r["board_lines"] == 5 and (tmp_path / "o" / "overlay.png").stat().st_size > 0


def test_cells_and_clipping():
    g = V.grid_of(0, 0, 120, 60, cells=12)                # 10 mm cells, 12 columns, 6 rows
    assert (g["cols"], g["rows"]) == (12, 6)
    assert V.cell_box(g, "b3") == (10, 20, 20, 30)
    assert V.cell_box(g, "Z1") is None and V.cell_box(g, "nonsense") is None
    assert V.clip((0, 25, 100, 25), (10, 20, 20, 30)) == (10, 25, 20, 25)
    assert V.clip((0, 0, 5, 5), (10, 20, 20, 30)) is None


def test_run_in_cells_counts_each_face_once():
    g = V.grid_of(0, 0, 120, 60, cells=12)
    wall = [(0, 25, 100, 25), (0, 25.25, 100, 25.25)]     # one board's two faces at 1:50
    assert V.run_in_cells(wall, g, ["B3", "C3", "c3"], 50) == 1.0   # 20 mm of paper at 1:50, C3 named twice
