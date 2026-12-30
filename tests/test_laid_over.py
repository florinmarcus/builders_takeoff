"""A storey laid over the one below (W1.421; architecture/design/bim-reader-job.md, "A storey laid over the one below"). Every size is invented."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import joblist_house as d
import pytest

from bim.bimmodel import Basis
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.reader.job.laid_over import LINES, WORDS, Plan, laid_over

HOUSE = [(0, 0), (9, 0), (9, 7), (0, 7)]


def ring(pts):
    return [(a, b) for a, b in zip(pts, (*pts[1:], pts[0]), strict=True)]


def box(x, y, w, h):
    return ring([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


RUNS_UP = [*box(0.3, 0.3, 8.4, 6.4), ((3.1, 0.3), (3.1, 4.2)), ((0.3, 4.2), (5.6, 4.2)), *box(6.1, 5.2, 0.9, 0.45)]      # chimney, walls, the lining, on both floors
TREADS = [((3.4, 0.5 + 0.25 * n), (4.3, 0.5 + 0.25 * n)) for n in range(13)]
BELOW = [*ring(HOUSE), *RUNS_UP, *TREADS, *box(1, 5, 1.7, 0.7)]
ATTIC = [*RUNS_UP, *TREADS, ((0.9, 1.1), (8.1, 1.1)), ((0.9, 5.9), (8.1, 5.9)), *box(5, 2, 0.6, 1.3)]                     # its own dwarf walls share no corner with the walls below
SHEET = [*box(-6, -5, 30, 21), *box(18, -5, 6, 4), *box(-3, -3, 17, 14), ((-4, 2.2), (14, 2.2)), ((4.7, -4), (4.7, 13)), *box(14, 1.8, 0.8, 0.8)]     # frame, title block, site, grid and its bubbles


def moved(lines, by):
    return [tuple((p[0] + by[0], p[1] + by[1]) for p in s) for s in lines]


def plan(lines, words=(), corners=HOUSE, scale=50):
    return Plan(lines, words, corners, scale)


def dashed(lines, on=0.06, off=0.03):
    """As CAD draws them: a dash at both ends, the gaps fitted between."""
    out = []
    for a, b in lines:
        n = math.dist(a, b)
        many = max(1, round((n - on) / (on + off)))
        for t in ((n - on) * i / many for i in range(many + 1)):
            out.append(tuple((a[0] + (b[0] - a[0]) * x / n, a[1] + (b[1] - a[1]) * x / n) for x in (t, t + on)))
    return out


def test_an_attic_is_laid_by_the_lines_both_plans_draw():
    got = laid_over(plan(moved(ATTIC, (2.0, -0.4))), plan(BELOW))
    assert got.shift == pytest.approx((-2.0, 0.4), abs=1e-6) and got.signs == (LINES,)


def test_what_stands_at_the_same_place_of_every_sheet_does_not_lay_a_storey():
    """The frame, the title block, the site, the grid and its bubbles stand still; the house has moved 0.36 m."""
    got = laid_over(plan([*moved(ATTIC, (0.36, 0)), *SHEET]), plan([*BELOW, *SHEET]))
    assert got.shift == pytest.approx((-0.36, 0.0), abs=1e-6)
    bare = laid_over(plan([*box(0.9, 1.1, 7.2, 4.8), *SHEET]), plan([*BELOW, *SHEET]))       # nothing of the house is on both
    assert bare.shift is None and bare.why == "too few lines are drawn alike on both"


@pytest.mark.parametrize("alike", [TREADS, [s for n in range(5) for s in box(5.0 + n / 20, 1.0 + n / 20, 1.7 - n / 10, 0.9 - n / 11)]], ids=["a stair", "a bath"])
def test_one_thing_drawn_alike_lays_no_storey(alike):
    assert laid_over(plan([*moved(alike, (0, 1.5)), *box(0.9, 1.1, 7.2, 4.8)]), plan([*BELOW, *alike])).shift is None


def test_a_row_of_houses_all_alike_is_not_laid_a_house_too_far():
    row = [s for n in range(3) for s in moved([*RUNS_UP, *box(1 + n / 10, 5, 0.9, 0.7)], (9.0 * n, 0))]
    low = plan(row, corners=[(0, 0), (27, 0), (27, 7), (0, 7)])
    got = laid_over(plan(moved(row, (0.5, 0))), low)
    assert got.shift is None or got.shift == pytest.approx((-0.5, 0), abs=1e-6)
    assert laid_over(plan(moved(RUNS_UP, (0.5, 0))), low).shift is None                      # one house of it: which one?


def test_dashes_are_one_line():
    """What stands overhead is dashed below and whole above."""
    got = laid_over(plan(moved(RUNS_UP, (0.2, 0.3))), plan([*ring(HOUSE), *dashed(RUNS_UP)]))
    assert got.shift is not None and math.dist(got.shift, (-0.2, -0.3)) < 0.03


def turned(lines, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [tuple((p[0] * c - p[1] * s, p[0] * s + p[1] * c) for p in x) for x in lines]


def test_a_plan_at_another_scale_or_turned_is_not_laid():
    assert laid_over(plan(ATTIC, scale=100), plan(BELOW)).why == "they are drawn at two scales"
    assert laid_over(plan([tuple((2 * p[0], 2 * p[1]) for p in s) for s in ATTIC]), plan(BELOW)).shift is None      # another scale that nobody read
    for deg in (3, 90, 180):
        assert laid_over(plan(turned(ATTIC, deg)), plan(BELOW)).shift is None


def test_words_back_a_move_and_never_make_one():
    low = [("QX7K", (8.0, 6.0)), ("NOTE", (2.0, 2.0)), ("RWP", (1.0, 1.0)), ("RWP", (8.0, 1.0))]
    assert laid_over(plan(moved(ATTIC, (1, 0)), [("QX7K", (9.02, 6.0))]), plan(BELOW, low)).signs == (LINES, WORDS)
    for words in ([("NOTE", (3.3, 2.0))], [("RWP", (2.0, 1.0))]):                            # a note moved on its sheet; a word printed twice
        assert laid_over(plan(moved(ATTIC, (1, 0)), words), plan(BELOW, low)).signs == (LINES,)
    assert laid_over(plan(box(0.9, 1.1, 7.2, 4.8), [("QX7K", (8.0, 6.0)), ("NOTE", (2.0, 2.0))]), plan(BELOW, low)).shift is None


def test_corners_and_lines_must_say_the_same():
    over = {"shift": [0.36, 0.0], "signs": [LINES], "why": ""}
    assert pl.settled(over, (0.35, 0.01)) == ((0.35, 0.01), False, "")
    assert pl.settled(over, (0.0, 0.0))[0] is None and pl.settled(over, (0.0, 0.0))[2]
    assert pl.settled(over, None) == ((0.36, 0.0), True, "") and pl.settled(over | {"signs": [LINES, WORDS]}, None) == ((0.36, 0.0), False, "")
    assert pl.settled(None, (1.0, 0.0)) == ((1.0, 0.0), False, "") and pl.settled(None, None) == (None, False, "")
    assert pl.settled({"shift": None, "signs": [], "why": "too few"}, None) == (None, False, "too few")


# ---- in the list: an attic whose outside walls share no corner with the floor below ------------------------------

G, F = "Ground floor", "First floor"
OPEN = text("open_above")


def two(monkeypatch, over, by=20.0, corners=None, compared=None, **asked):
    """The house of `joblist_house.py`, its first floor drawn `by` m to one side with a stairwell over the garage (17.40 m2). Its corners say nothing.
    `compared`: the storey the move was worked out over; none: the ground floor of this very reading."""
    monkeypatch.setattr(pl, "shift_down", lambda *_: corners)
    over = over and {"below_walls": pl.walls_mark(compared or d.ground()), **over}
    u = d.upper()
    u["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    u["unsure_texts"] = [{"text": "STAIR", "box": [*d.at(6.45 + by, 3.1), *d.at(6.55 + by, 3.0)]}]
    held = h.hold([h.Reading(st, a, d.doors(), 50, s) for st, a, s in ((G, d.ground(), "P-1"), (F, d.moved(u, by) | ({"over": over} if over else {}), "P-2"))], **asked)
    return held, li.lines(held, nrm.HOLES)


def garage(got):
    return [x for x in got if (x.storey, x.item, x.what) == (G, li.CEILING, "Garage")]


def total(got):
    return next(x for x in got if (x.storey, x.item, x.what) == (G, li.CEILING, li.TOTAL))


def test_an_attic_laid_by_two_signs_opens_the_ceiling_and_asks_nothing(monkeypatch):
    held, got = two(monkeypatch, {"shift": [-20.0, 0.0], "signs": [LINES, WORDS], "why": ""})
    assert [x.under.basis for x in held.model.holes.values()] == [Basis.CALCULATED] and not garage(got)
    assert not any(x.kind == "laid" for x in held.doubts)


def test_an_attic_laid_by_one_sign_is_assumed_and_asked_once_naming_both_plans(monkeypatch):
    held, got = two(monkeypatch, {"shift": [-20.0, 0.0], "signs": [LINES], "why": ""})
    (hole,), (asked,) = held.model.holes.values(), [x for x in held.doubts if x.kind == "laid"]
    assert hole.under.basis is Basis.ASSUMED and held.model.questions[hole.under.question].cause == asked.text and not garage(got)
    assert all(x in asked.text for x in (F, "P-2", G, "P-1")) and asked.storey == G
    assert asked.text in total(got).questions and not total(got).clear


def test_an_attic_not_laid_takes_nothing_off_and_the_question_names_both_plans(monkeypatch):
    held, got = two(monkeypatch, {"shift": None, "signs": [], "why": "they are drawn at two scales"})
    (x,) = garage(got)
    assert not held.model.holes and x.quantity == pytest.approx(17.4) and not total(got).clear
    (said,) = {q for q in total(got).questions if q.startswith(OPEN)}
    assert all(w in said for w in (F, "P-2", G, "P-1", "they are drawn at two scales"))


def test_a_reading_that_compared_nothing_is_as_before(monkeypatch):
    held, got = two(monkeypatch, None)
    assert not held.model.holes and OPEN in total(got).questions


TWO_SIGNS = {"shift": [-20.0, 0.0], "signs": [LINES, WORDS], "why": ""}


@pytest.mark.parametrize("wrong", ["a storey left out", "another reading", "no mark"])
def test_a_move_worked_out_over_another_plan_lays_nothing_and_is_asked(monkeypatch, wrong):
    """The attic was compared with the floor between, and the job was set up without that floor."""
    older = d.ground()
    older["walls"]["P"]["face_a"][0][0] += 0.01
    over, compared = (TWO_SIGNS | {"below_walls": None}, None) if wrong == "no mark" else (TWO_SIGNS, d.upper() if wrong == "a storey left out" else older)
    held, got = two(monkeypatch, over, compared=compared)
    (x,) = garage(got)
    assert not held.model.holes and x.quantity == pytest.approx(17.4) and not total(got).clear
    (said,) = {q for q in total(got).questions if q.startswith(OPEN)}
    assert all(w in said for w in (F, "P-2", G, "P-1", "another plan"))


def test_a_move_worked_out_over_another_plan_does_not_stand_against_the_corners(monkeypatch):
    held, got = two(monkeypatch, TWO_SIGNS | {"shift": [3.0, 0.0]}, corners=(-20.0, 0.0), compared=d.upper())
    assert [x.under.basis for x in held.model.holes.values()] == [Basis.CALCULATED] and not garage(got)


def test_a_wall_an_answer_took_out_below_does_not_undo_the_move(monkeypatch):
    held, got = two(monkeypatch, TWO_SIGNS, without=[(G, "U")])
    assert len(held.model.holes) == 1 and not garage(got)


def test_the_mark_is_of_the_walls_as_drawn_and_lives_through_a_file():
    a = d.ground()
    b = json.loads(json.dumps(a)) | {"rooms": {}, "walls": dict(reversed(a["walls"].items()))}
    assert pl.walls_mark(a) == pl.walls_mark(b) != pl.walls_mark(d.upper())


def test_the_step_saves_the_mark_of_the_plan_it_compared(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("over_step", Path(__file__).resolve().parents[1] / "proto/w1232/over.py")
    step = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(step)
    for name, a in (("up", d.upper()), ("low", d.ground())):
        (tmp_path / name).mkdir()
        (tmp_path / name / "answers.json").write_text(json.dumps(a))
        (tmp_path / f"{name}.json").write_text(json.dumps({"plan_number": name}))
    monkeypatch.setattr(step, "plan", lambda config, _: {"up": plan(moved(ATTIC, (2.0, -0.4))), "low": plan(BELOW)}[config.stem])
    step.main(tmp_path / "up.json", tmp_path / "up", tmp_path / "low.json", tmp_path / "low")
    got = json.loads((tmp_path / "up" / "answers.json").read_text())["over"]
    assert got["shift"] == [-2.0, 0.4] and got["below"] == "low" and got["below_walls"] == pl.walls_mark(d.ground())
