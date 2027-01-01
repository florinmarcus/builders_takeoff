"""The roof reader (W1.330; architecture/design/reader-heights.md, "Roofs"): lines drawn by code, invented sizes, as real roof plans draw them.
The house is 10 x 8 m at 1:100, so 100 x 80 paper mm, hipped at 45 degrees on plan; at 30 degrees its true area is 80 / cos 30 = 92.376 m2."""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import Basis, BimModel, Source
from bim.bimmodel import roof_quantities as qty
from bim.reader.job.level_sheet import LevelSheet, TextItem
from bim.reader.job.pitches import PitchRead, printed_pitches, read_pitch, slope_lines
from bim.reader.job.roof_lines import roof_lines
from bim.reader.job.roof_offer import BARE, IS_THIS, SHAPE, offer_roof
from bim.reader.job.roof_sides import read_picks
from bim.reader.sheet_vectors import Segment

SRC = Source("A-104", 1, "sides picked on the roof plan")


def seg(a, b):
    return Segment(tuple(map(float, a)), tuple(map(float, b)), 0.1, 0)


def broken(a, b, n, gap=0.4):
    """A line drawn as n pieces, each stopping `gap` mm short of the next."""
    whole = math.dist(a, b)

    def at(t):
        return a[0] + (b[0] - a[0]) * t / whole, a[1] + (b[1] - a[1]) * t / whole
    return [seg(at(whole * i / n), at(whole * (i + 1) / n - (gap if i < n - 1 else 0))) for i in range(n)]


def find(lines, a, b):
    """The id of the line drawn from a to b."""
    got = [ln.id for ln in lines if min(max(math.dist(ln.a, p), math.dist(ln.b, q)) for p, q in ((a, b), (b, a))) <= 0.5]
    assert len(got) == 1, (a, b, got, lines)
    return got[0]


A, B, C, D, E, F = (20, 20), (120, 20), (120, 100), (20, 100), (60, 60), (80, 60)          # eaves corners, then the ridge
SIDES = {"north": (A, B), "east": (B, C), "south": (C, D), "west": (D, A), "ridge": (E, F), "nw": (A, E), "ne": (B, F), "se": (C, F), "sw": (D, E)}


def hipped(draw=lambda name, a, b: [seg(a, b)]):
    lines = roof_lines(s for name, (a, b) in SIDES.items() for s in draw(name, a, b))
    ids = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    return lines, ids


def answer(i, **changed):
    parts = {"S1": {"kind": "slope", "sides": [[i["north"], "eaves"], [i["ne"], "hip"], [i["ridge"], "ridge"], [i["nw"], "hip"]], "pitch": ["P1"]},
             "S2": {"kind": "slope", "sides": [[i["east"], "eaves"], [i["se"], "hip"], [i["ne"], "hip"]], "pitch": ["P1"]},
             "S3": {"kind": "slope", "sides": [[i["south"], "eaves"], [i["sw"], "hip"], [i["ridge"], "ridge"], [i["se"], "hip"]], "pitch": ["P1"]},
             "S4": {"kind": "slope", "sides": [[i["west"], "eaves"], [i["nw"], "hip"], [i["sw"], "hip"]], "pitch": ["P1"]}}
    return {"outline": [[i["north"], i["east"], i["south"], i["west"]]], "parts": parts | changed}


THIRTY = PitchRead(30.0, Basis.DIMENSIONED, "30 printed on A-104")
ALL_THIRTY = {f"S{n}": THIRTY for n in range(1, 5)}


def held(picks, pitches=ALL_THIRTY, person=True):
    """As a person's own picks, so that what each test looks at is the only doubt."""
    m = BimModel()
    return m, offer_roof(m, "house", picks, pitches, SRC, person=person)


# ---- lines ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pieces", [1, 3, 12])
def test_a_side_drawn_as_short_pieces_is_one_line(pieces):
    lines, _ = hipped(lambda name, a, b: broken(a, b, pieces))
    assert len(lines) == 9
    assert {ln.pieces for ln in lines} == {pieces}


def test_pieces_further_apart_than_a_dash_are_two_lines():
    assert len(roof_lines([seg((0, 0), (20, 0)), seg((24.9, 0), (40, 0))])) == 1
    assert len(roof_lines([seg((0, 0), (20, 0)), seg((25.2, 0), (40, 0))])) == 2


def test_a_wavy_tile_edge_is_one_line():
    wave = [(x, 0.3 * math.sin(x / 10)) for x in range(0, 61, 2)]
    lines = roof_lines(seg(a, b) for a, b in zip(wave, wave[1:], strict=False))
    assert len(lines) == 1
    assert lines[0].length == pytest.approx(60, abs=0.2)


def test_two_lines_that_meet_at_a_corner_stay_two():
    assert len(roof_lines([seg((0, 0), (20, 0)), seg((20, 0), (40, 3))])) == 2


def test_close_side_by_side_lines_stay_two():
    assert len(roof_lines([seg((0, 0), (20, 0)), seg((0, 0.4), (20, 0.4))])) == 2


def test_tile_courses_are_set_apart_and_the_eaves_is_not():
    rows = [seg((0, 3 * k), (50, 3 * k)) for k in range(12)]
    lines = roof_lines([*rows, seg((0, 33), (0, 60)), seg((0, 27), (30, 57))])
    sides = {round(ln.a[1]) for ln in lines if not ln.course and ln.a[1] == ln.b[1]}
    assert {0, 33} <= sides                                 # the first, and the last with the verge's end on it
    assert sum(ln.course for ln in lines) >= 6


def test_every_line_has_its_own_id():
    lines, _ = hipped()
    assert sorted(ln.id for ln in lines) == sorted(f"L{i}" for i in range(1, 10))


# ---- sides ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pieces", [1, 17])
def test_a_hipped_roof_by_ids_only(pieces):
    lines, i = hipped(lambda name, a, b: broken(a, b, pieces))
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    t = qty.roof_totals(m, "house")
    assert t.slope_area.number == pytest.approx(80 / math.cos(math.radians(30)), rel=0.002)
    assert t.slope_area.basis is Basis.CALCULATED
    assert t.sides["ridge"].number == pytest.approx(2, abs=0.02)
    assert t.sides["eaves"].number == pytest.approx(36, abs=0.05)
    assert t.sides["hip"].number == pytest.approx(4 * math.sqrt(32 + (4 * math.tan(math.radians(30))) ** 2), rel=0.003)
    assert not m.questions


def test_lines_that_stop_short_of_the_corner_still_close():
    short = [seg((a[0] + (b[0] - a[0]) * 0.03, a[1] + (b[1] - a[1]) * 0.03), (b[0] - (b[0] - a[0]) * 0.03, b[1] - (b[1] - a[1]) * 0.03)) for a, b in SIDES.values()]
    lines = roof_lines(short)
    i = {name: find(lines, s.a, s.b) for name, s in zip(SIDES, short, strict=True)}
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(80, rel=0.002)


def test_a_band_is_its_middle_line():
    def draw(name, a, b):
        return [seg((60, 59), (80, 59)), seg((60, 61), (80, 61))] if name == "ridge" else [seg(a, b)]
    lines = roof_lines(s for name, (a, b) in SIDES.items() for s in draw(name, a, b))
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items() if name != "ridge"}
    i["ridge"] = "+".join((find(lines, (60, 59), (80, 59)), find(lines, (60, 61), (80, 61))))
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    assert qty.roof_totals(m, "house").sides["ridge"].number == pytest.approx(2, abs=0.02)


def test_two_far_pieces_of_one_side_joined_by_the_ai():
    lines = roof_lines(s for name, (a, b) in SIDES.items() for s in ([seg((20, 20), (50, 20)), seg((90, 20), (120, 20))] if name == "north" else [seg(a, b)]))
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items() if name != "north"}
    i["north"] = "+".join((find(lines, (20, 20), (50, 20)), find(lines, (90, 20), (120, 20))))
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    assert qty.roof_totals(m, "house").sides["eaves"].number == pytest.approx(36, abs=0.01)


@pytest.mark.parametrize("sides, says", [
    (["north", "ridge", "nw"], "the side between them is missing"),
    (["north", "north", "nw"], "3 sides"),
    (["north", "se", "ridge", "nw"], "past the end"),
    (["north", "ghost", "nw"], "no line L99"),
    (["north+east", "ne", "nw"], "do not run the same way"),
])
def test_a_wrong_pick_is_said_back(sides, says):
    lines, i = hipped()
    i["ghost"] = "L99"
    kinds = {"north": "eaves", "ridge": "ridge"}
    picks = read_picks(answer(i, S1={"kind": "slope", "sides": [["+".join(i[x] for x in s.split("+")), kinds.get(s, "hip")] for s in sides], "pitch": ["P1"]}), lines, 100)
    assert len(picks.problems) == 1 and picks.problems[0].startswith("S1: ") and says in picks.problems[0]
    m, report = held(picks)
    assert len(m.questions) == 1                             # the roof stays, in doubt, with its question
    assert qty.roof_totals(m, "house").slope_area.basis is Basis.ASSUMED


def test_sides_picked_so_that_they_cross_are_said_back():
    """A bow tie: down the two crossing lines, and across."""
    ends = [((0, 0), (40, 40)), ((40, 40), (40, 0)), ((40, 0), (0, 40)), ((0, 40), (0, 0))]
    lines = roof_lines(seg(a, b) for a, b in ends)
    ids = [find(lines, a, b) for a, b in ends]
    picks = read_picks({"outline": [], "parts": {"S1": {"kind": "flat", "sides": ids}}}, lines, 100)
    assert picks.parts == () and "crosses side" in picks.problems[0]


def test_hips_that_miss_each_other_by_a_little_are_one_corner():
    off = {"nw": (A, (60.8, 60)), "sw": (D, (60, 60.6))}
    lines = roof_lines(seg(*off.get(name, ab)) for name, ab in SIDES.items())
    i = {name: find(lines, *off.get(name, ab)) for name, ab in SIDES.items()}
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(80, rel=0.005)


def test_a_missing_slope_is_said_with_its_place_and_asked():
    lines, i = hipped()
    a = answer(i)
    del a["parts"]["S2"]
    m, report = held(read_picks(a, lines, 100))
    assert len(report.problems) == 1 and "16.00 m2 of the outline is in no slope" in report.problems[0]
    (q,) = m.questions.values()                              # the person sees the gap too, not only the AI (W1.347)
    assert q.cause.startswith(f"{SHAPE} In metres on the plan: 16.00 m2 of the outline is in no slope or flat, near (")
    assert qty.roof_totals(m, "house").slope_area.basis is Basis.ASSUMED


def test_a_dormer_with_no_slopes_of_its_own_is_one_question():
    box = [((40, 25), (50, 25)), ((50, 25), (50, 35)), ((50, 35), (40, 35)), ((40, 35), (40, 25))]
    lines = roof_lines([seg(a, b) for a, b in SIDES.values()] + [seg(a, b) for a, b in box])
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    m, report = held(read_picks(answer(i, D1={"kind": "dormer", "sides": [find(lines, a, b) for a, b in box]}), lines, 100))
    assert report.problems == () and len(m.questions) == 1
    assert "dormers" in next(iter(m.questions.values())).cause
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(79)
    for v in (t.plan_area, t.slope_area):                    # short by the dormer's own roof, and it says so
        assert v.basis is Basis.ASSUMED and v.question in m.questions


def test_no_outline_holds_no_roof_and_asks():
    lines, i = hipped()
    m, report = held(read_picks(answer(i) | {"outline": []}, lines, 100))
    assert report.problems and not m.roofs and len(m.questions) == 1


# ---- pitches ----------------------------------------------------------------------------------------------------

def sheet(name, words=(), segments=()):
    texts = tuple(TextItem(n, w, (0, 0, 5, 2), 2.0, False) for n, w in enumerate(words, 1))
    return LevelSheet(name, 1, (0, 0, 400, 300), 100, texts, tuple(segments))


@pytest.mark.parametrize("words, found", [
    ("30° pitch", [30]), ("50°Pitch", [50]), ("ROOF AT 45 DEGREES", [45]), ("22.5 deg. slate", [22.5]), ("35º and 40º", [35, 40]), ("36,3°", [36.3]),
    ("1.5° fall to outlet", []), ("90° bend", []), ("DEGRADED 40", []), ("A-130 °", []),
])
def test_printed_pitch_words(words, found):
    assert [p.pitch for p in printed_pitches([sheet("A-104", [words])])] == found


def test_a_number_over_the_word_degrees_is_one_pitch():
    texts = (TextItem(1, "45", (15, 10, 19, 13), 3.0, False), TextItem(2, "DEGREES", (10, 14, 26, 17), 3.0, False), TextItem(3, "DEGREES", (60, 14, 76, 17), 3.0, False))
    assert [(p.pitch, p.item.id) for p in printed_pitches([LevelSheet("A-104", 1, (0, 0, 400, 300), 100, texts, ())])] == [(45, 2)]


def slope(deg, long=40, at=(50, 50)):
    r = math.radians(deg)
    return seg(at, (at[0] + long * math.cos(r), at[1] - long * math.sin(r)))


def test_a_slope_line_is_measured_and_named_with_its_sheet():
    got = slope_lines([sheet("A-301", segments=[slope(38), seg((0, 0), (90, 0)), seg((0, 0), (0, 90)), slope(80), slope(30, long=5)])])
    assert [(v.id, round(v.pitch, 3), v.sheet) for v in got] == [("V1", 38.0, "A-301")]


def test_pitch_printed_first_then_measured_then_none():
    words, lines = printed_pitches([sheet("A-104", ["30°"])]), slope_lines([sheet("A-301", segments=[slope(30.6)]), sheet("A-302", segments=[slope(34)])])
    assert read_pitch(["P1", "V1"], words, lines) == PitchRead(30.0, Basis.DIMENSIONED, "30 printed on A-104")
    only = read_pitch(["V1"], words, lines)
    assert only.basis is Basis.SCALED and only.number == pytest.approx(30.6)
    clash = read_pitch(["P1", "V1", "V2"], words, lines)
    assert clash.basis is Basis.ASSUMED and clash.number == 30 and clash.doubt == "30 printed on A-104, but 34.0 measured on A-302"
    assert read_pitch([], words, lines).basis is Basis.MISSING


def test_a_pitch_on_no_sheet_comes_from_the_slope_across_the_hip():
    lines, i = hipped()
    m, report = held(read_picks(answer(i), lines, 100), {"S1": THIRTY, "S3": THIRTY})
    assert report.problems == () and not m.questions
    end = m.roof_parts[report.held["S2"]].pitch
    assert end.number == pytest.approx(30, abs=0.05) and end.basis is Basis.CALCULATED


def test_no_pitch_at_all_is_one_question_and_no_area():
    lines, i = hipped()
    m, report = held(read_picks(answer(i), lines, 100), {})
    assert len(m.questions) == 1 and len(next(iter(m.questions.values())).elements) == 4
    assert qty.roof_totals(m, "house").slope_area.basis is Basis.MISSING


def test_two_sure_pitches_that_do_not_meet_are_both_guesses_with_a_question():
    lines, i = hipped()
    m, report = held(read_picks(answer(i), lines, 100), ALL_THIRTY | {"S2": PitchRead(45.0, Basis.SCALED, "")})
    assert report.problems == ()
    pitches = {n: m.roof_parts[pid].pitch for n, pid in report.held.items()}
    assert pitches["S2"].basis is Basis.ASSUMED and pitches["S4"].basis is Basis.DIMENSIONED
    assert len(m.questions) == 1


def test_a_doubted_pitch_goes_on_as_a_doubt():
    lines, i = hipped()
    m, report = held(read_picks(answer(i), lines, 100), {"S1": PitchRead(30.0, Basis.ASSUMED, "", "30 printed on one, but 34 on two")})
    assert {m.roof_parts[pid].pitch.basis for pid in report.held.values()} == {Basis.ASSUMED}
    assert len(m.questions) == 1


def test_the_same_picks_give_the_same_numbers():
    lines, i = hipped(lambda name, a, b: broken(a, b, 9))
    one, two = (held(read_picks(answer(i), lines, 100))[0].snapshot() for _ in range(2))
    assert one == two


# ---- the mend after the first readings (W1.330) -------------------------------------------------------------------

def test_a_hip_hidden_by_a_chimney_runs_on_under_it():
    """The hip stops 2.1 m short of the eaves corner, at a chimney."""
    short = F, (105, 35)
    box = [((102, 22), (118, 22)), ((118, 22), (118, 38)), ((118, 38), (102, 38)), ((102, 38), (102, 22))]
    lines = roof_lines([seg(*(short if n == "ne" else ab)) for n, ab in SIDES.items()] + [seg(a, b) for a, b in box])
    i = {n: find(lines, *(short if n == "ne" else ab)) for n, ab in SIDES.items()}
    bare = read_picks(answer(i), lines, 100)
    assert len(bare.problems) == 2 and all("past the end" in p for p in bare.problems)
    m, report = held(read_picks(answer(i, C1={"kind": "chimney", "sides": [find(lines, a, b) for a, b in box]}), lines, 100))
    assert report.problems == () and not m.questions
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(80 - 2.56)


def test_two_corners_that_are_drawn_apart_are_not_knitted():
    """A gable's north slope goes 0.12 m past the ridge on half its length: a thin strip that is drawn, not a slip."""
    drawn = {"north": (A, B), "east": (B, C), "south": (C, D), "west": (D, A), "ridge": ((20, 60), (120, 60)), "low": ((20, 61.2), (70, 61.2)), "step": ((70, 60), (70, 100))}
    lines = roof_lines(seg(a, b) for a, b in drawn.values())
    i = {n: find(lines, a, b) for n, (a, b) in drawn.items()}
    picks = read_picks({"outline": [[i["north"], i["east"], i["south"], i["west"]]], "parts": {
        "S1": {"kind": "slope", "sides": [[i["north"], "eaves"], [i["east"], "verge"], [i["ridge"], "ridge"], [i["west"], "verge"]]},
        "S2": {"kind": "slope", "sides": [[i["south"], "eaves"], [i["east"], "verge"], [i["ridge"], "ridge"], [i["step"], "other"], [i["low"], "other"], [i["west"], "verge"]]},
        "F1": {"kind": "flat", "sides": [i["ridge"], i["step"], i["low"], i["west"]]}}}, lines, 100)
    assert picks.problems == ()
    m, report = held(picks, {"S1": THIRTY, "S2": THIRTY})
    assert report.problems == ()
    assert m.roof_parts[report.held["F1"]].points[0] != m.roof_parts[report.held["F1"]].points[1]
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(80 - 0.6, abs=0.001)
    assert t.sides["ridge"].number == pytest.approx(5) and t.sides["top"].number == pytest.approx(5)


def test_a_line_that_is_a_ridge_and_then_a_flats_edge_has_both_kinds():
    """The gable's ridge line runs on as the top edge against a flat in the south slope."""
    drawn = {"north": (A, B), "east": (B, C), "south": (C, D), "west": (D, A), "ridge": ((20, 60), (120, 60)), "in": ((80, 60), (80, 80)), "low": ((80, 80), (120, 80))}
    lines = roof_lines(seg(a, b) for a, b in drawn.values())
    i = {n: find(lines, a, b) for n, (a, b) in drawn.items()}
    m, report = held(read_picks({"outline": [[i["north"], i["east"], i["south"], i["west"]]], "parts": {
        "S1": {"kind": "slope", "sides": [[i["north"], "eaves"], [i["east"], "verge"], [i["ridge"], "ridge"], [i["west"], "verge"]]},
        "S2": {"kind": "slope", "sides": [[i["south"], "eaves"], [i["east"], "verge"], [i["low"], "top"], [i["in"], "other"], [i["ridge"], "ridge"], [i["west"], "verge"]]},
        "F1": {"kind": "flat", "sides": [i["ridge"], i["east"], i["low"], i["in"]]}}}, lines, 100), {"S1": THIRTY, "S2": THIRTY})
    assert report.problems == () and not m.questions
    t = qty.roof_totals(m, "house")
    assert t.sides["ridge"].number == pytest.approx(6) and t.sides["top"].number == pytest.approx(4 + 4)


def test_a_side_the_ai_says_is_missing_is_closed_as_a_guess_with_a_question():
    lines, i = hipped()
    i["ne"] = "missing"
    m, report = held(read_picks(answer(i), lines, 100))
    assert report.problems == ()
    assert [q.cause for q in m.questions.values()] == ["Part of the roof's shape is not sure. Do these slopes, and their sides, look right?"]
    assert m.roof_parts[report.held["S1"]].basis is Basis.ASSUMED and m.roof_parts[report.held["S3"]].basis is Basis.SCALED
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(80, abs=0.01) and t.plan_area.basis is Basis.ASSUMED


@pytest.mark.parametrize("person", [False, True])
@pytest.mark.parametrize("left_out, area", [("S1", 24), ("S2", 16), ("S3", 24), ("S4", 16)])
def test_a_side_that_is_missing_does_not_hide_a_slope_that_is_left_out(left_out, area, person):
    """W1.341: a side said to be missing closed the roof with a question before any check of the whole roof ran."""
    lines, i = hipped()
    i["ne"] = "missing"
    a = answer(i)
    del a["parts"][left_out]
    m, report = held(read_picks(a, lines, 100), person=person)
    said = f"{area}.00 m2 of the outline is in no slope or flat, near ("
    assert sum(said in p for p in report.problems) == 1
    assert any("sides-shared" in p for p in report.problems)          # the first refusal does not hide the second
    (q,) = m.questions.values()                                       # still one question, and the person sees the gap in it
    assert said in q.cause and q.cause.startswith("Part of the roof's shape" if person else "Is this the roof?")
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(80 - area, abs=0.01)   # the number held is the one held before
    assert (t.plan_area.basis, t.plan_area.question) == (Basis.ASSUMED, q.id)


@pytest.mark.parametrize("person", [False, True])
@pytest.mark.parametrize("side", ["ne", "ridge", "outline"])
def test_a_missing_side_with_nothing_left_out_says_nothing_new(side, person):
    lines, i = hipped()
    a = answer(i | {side: "missing"}) if side != "outline" else answer(i) | {"outline": [[i["north"], "missing", i["south"], i["west"]]]}
    m, report = held(read_picks(a, lines, 100), person=person)
    assert report.problems == ()
    assert len(m.questions) == 1 and all("m2" not in q.cause for q in m.questions.values())
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(80, abs=0.01)


def test_a_missing_side_of_the_outline_makes_the_whole_roof_a_guess():
    lines, i = hipped()
    a = answer(i)
    a["outline"] = [[i["north"], "missing", i["south"], i["west"]]]
    m, report = held(read_picks(a, lines, 100))
    assert report.problems == ()
    assert m.roofs["house"].basis is Basis.ASSUMED and len(m.questions) == 1
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(80, abs=0.01)
    assert {v.basis for v in (t.slope_area, t.plan_area, t.flat_area)} == {Basis.ASSUMED}


def dormer_with_slopes(on, own=THIRTY):
    """A 1 x 1 m dormer on the north slope, its own ridge down its middle; `on`: what its slopes say they are on."""
    box = [((40, 25), (50, 25)), ((50, 25), (50, 35)), ((50, 35), (40, 35)), ((40, 35), (40, 25))]
    ridge = ((45, 25), (45, 35))
    lines = roof_lines([seg(a, b) for a, b in [*SIDES.values(), *box, ridge]])
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    front, right, back, left = (find(lines, a, b) for a, b in box)
    top = [find(lines, *ridge), "ridge"]
    more = {"D1": {"kind": "dormer", "sides": [front, right, back, left]},
            "S5": {"kind": "slope", "on": on, "pitch": ["P1"], "sides": [[front, "verge"], top, [back, "other"], [left, "eaves"]]},
            "S6": {"kind": "slope", "on": on, "pitch": ["P1"], "sides": [[front, "verge"], [right, "eaves"], [back, "other"], top]}}
    return held(read_picks(answer(i, **more), lines, 100), ALL_THIRTY | {"S5": own, "S6": own})


def test_a_dormers_own_slopes_are_held_on_it_and_nothing_is_asked():
    m, report = dormer_with_slopes("D1")
    assert report.problems == () and not m.questions
    assert {m.roof_parts[report.held[n]].on for n in ("S5", "S6")} == {report.held["D1"]}
    assert qty.roof_totals(m, "house").plan_area.number == pytest.approx(80)


def test_a_dormer_whose_own_slopes_are_all_refused_is_as_unread_as_a_bare_one():
    m, report = dormer_with_slopes("D1", PitchRead(80.0, Basis.DIMENSIONED, "80 printed"))
    assert "D1" in report.held and not {"S5", "S6"} & set(report.held)
    asked = [q for q in m.questions.values() if q.cause == BARE]
    assert [q.elements for q in asked] == [("house:D1",)]
    under = qty.slope_area(m, report.held["S1"])
    assert m.roof_parts[report.held["D1"]].basis is Basis.ASSUMED
    assert (under.basis, under.question) == (Basis.ASSUMED, asked[0].id)
    t = qty.roof_totals(m, "house")
    assert {t.slope_area.basis, t.plan_area.basis} == {Basis.ASSUMED}


def test_slopes_on_a_dormer_nobody_gave_are_said_back_and_not_held():
    m, report = dormer_with_slopes("D9")
    assert [p for p in report.problems if p.startswith("S5")] == ["S5: it is on D9, which is not a dormer that is held"]
    assert not {"S5", "S6"} & set(report.held)


@pytest.mark.parametrize("parts", [{}, {"S1": {"kind": "slope", "sides": [["L99", "eaves"]]}}])
def test_a_roof_with_no_part_held_has_no_area_not_nought(parts):
    lines, i = hipped()
    m, report = held(read_picks(answer(i) | {"parts": parts}, lines, 100))
    t = qty.roof_totals(m, "house")
    for v in (t.slope_area, t.plan_area, t.flat_area, *t.sides.values()):
        assert v.number is None and v.basis is Basis.MISSING and v.question in m.questions


@pytest.mark.parametrize("bad", [
    "slope", ["L1", "L2", "L3"], None, {"kind": ["slope"]},
    {"kind": "slope", "sides": [["L1"]]}, {"kind": "slope", "sides": [[1, "eaves"]]}, {"kind": "slope", "sides": [7]}, {"kind": "slope", "sides": "L1"},
    {"kind": "slope", "sides": [["L1", ["eaves"]]]}, {"kind": "flat", "sides": [], "pitch": "P1"}, {"kind": "flat", "sides": [], "on": 3},
])
def test_a_badly_shaped_part_is_said_back_and_the_rest_is_read(bad):
    lines, i = hipped()
    picks = read_picks(answer(i, X=bad), lines, 100)
    assert len(picks.problems) == 1 and picks.problems[0].startswith("X: ")
    assert [p.name for p in picks.parts] == ["S1", "S2", "S3", "S4"]


@pytest.mark.parametrize("bad", ["L1", ["L1", "L2"], [[1, 2, 3]], {"a": 1}])
def test_a_badly_shaped_outline_is_said_back(bad):
    lines, i = hipped()
    picks = read_picks(answer(i) | {"outline": bad}, lines, 100)
    assert picks.outline == () and any(p.startswith("outline") for p in picks.problems)


def test_parts_with_no_names_are_said_back():
    lines, i = hipped()
    assert any(p.startswith("parts:") for p in read_picks(answer(i) | {"parts": [1]}, lines, 100).problems)


def test_what_the_ai_picked_is_never_sure_by_itself_and_is_asked_once():
    lines, i = hipped()
    picks = read_picks(answer(i), lines, 100)
    m, report = held(picks, person=False)
    assert report.problems == () and [q.cause for q in m.questions.values()] == [IS_THIS]
    t, q = qty.roof_totals(m, "house"), next(iter(m.questions))
    for v in (t.slope_area, t.plan_area, *t.sides.values(), *(qty.slope_area(m, p) for p in report.held.values())):
        assert (v.basis, v.question) == (Basis.ASSUMED, q)
    sure = qty.roof_totals(held(picks)[0], "house")
    assert sure.slope_area.basis is Basis.CALCULATED
    assert (sure.slope_area.number, sure.sides["hip"].number) == (t.slope_area.number, t.sides["hip"].number)     # only how sure it is differs


def test_the_ais_picks_are_checked_as_a_persons_are_and_still_one_question():
    lines, i = hipped()
    a = answer(i)
    del a["parts"]["S4"]
    m, report = held(read_picks(a, lines, 100), person=False)
    assert len(report.problems) == 1 and "in no slope" in report.problems[0]
    (q,) = m.questions.values()
    assert q.cause.startswith(f"{IS_THIS} In metres on the plan: 16.00 m2 of the outline is in no slope or flat, near (")
    i["ne"] = "missing"
    m, _ = held(read_picks(answer(i), lines, 100), person=False)
    assert [(q.cause, q.elements) for q in m.questions.values()] == [(IS_THIS, ("house", "house:S1", "house:S2"))]        # where to look first


def test_the_ais_own_missing_pitch_stays_missing():
    lines, i = hipped()
    m, _ = held(read_picks(answer(i), lines, 100), {}, person=False)
    t = qty.roof_totals(m, "house")
    assert t.slope_area.basis is Basis.MISSING and t.plan_area.basis is Basis.ASSUMED and len(m.questions) == 2


@pytest.mark.parametrize("wrong", ["S1", "S2"])
def test_a_pitch_worked_out_from_a_slope_that_is_then_doubted_is_a_doubt(wrong):
    """No sheet gives S4's pitch: it comes from S1. S1 or S2 is then 45 beside slopes of 30, so S1 is a guess, and S4 with it."""
    lines, i = hipped()
    pitches = {n: THIRTY for n in ("S1", "S2", "S3")} | {wrong: PitchRead(45.0, Basis.DIMENSIONED, "45 printed")}
    m, report = held(read_picks(answer(i), lines, 100), pitches)
    first, last = (m.roof_parts[report.held[n]] for n in ("S1", "S4"))
    assert first.pitch.basis is Basis.ASSUMED
    assert "worked out over the hip shared with S1" in last.source.how
    assert last.pitch.basis is Basis.ASSUMED and last.pitch.question in m.questions


def test_two_missing_sides_of_one_kind_in_a_row_are_not_made_one():
    lines, i = hipped()
    picks = read_picks(answer(i, S1={"kind": "slope", "sides": [[i["north"], "eaves"], [i["ne"], "hip"], ["missing", "hip"], ["missing", "hip"]]}), lines, 100)
    assert len(picks.problems) == 1 and "two missing sides" in picks.problems[0]
    a = answer(i)
    a["outline"] = [[i["north"], i["east"], "missing", "missing"]]
    picks = read_picks(a, lines, 100)
    assert picks.outline == () and any("two missing sides" in p for p in picks.problems)
    m, _ = held(picks, person=False)
    assert not m.roofs and "outline could not be read" in next(iter(m.questions.values())).cause


def test_two_missing_sides_in_a_row_are_said_back():
    lines, i = hipped()
    picks = read_picks(answer(i, S1={"kind": "slope", "sides": [[i["north"], "eaves"], ["missing", "hip"], ["missing", "ridge"], [i["nw"], "hip"]]}), lines, 100)
    assert len(picks.problems) == 1 and "two missing sides" in picks.problems[0]


def test_a_pitch_worked_out_from_a_hip_that_starts_at_no_shared_eaves_corner_is_a_guess():
    """The east eaves stands 1 m out, so the hip as drawn does not start where the two eaves meet."""
    out = {"east": ((130, 20), (130, 100)), "north": ((20, 20), (130, 20)), "south": ((130, 100), (20, 100))}
    drawn = SIDES | out | {"ne": ((130, 30), F), "se": ((130, 90), F)}
    lines = roof_lines(seg(a, b) for a, b in drawn.values())
    i = {n: find(lines, a, b) for n, (a, b) in drawn.items()}
    a = answer(i)
    a["parts"]["S1"]["sides"].insert(1, [i["east"], "verge"])
    a["parts"]["S3"]["sides"].append([i["east"], "verge"])
    m, report = held(read_picks(a, lines, 100), {"S1": THIRTY, "S3": THIRTY, "S4": THIRTY})
    assert report.problems == ()
    end = m.roof_parts[report.held["S2"]].pitch
    assert end.basis is Basis.ASSUMED and "worked out" in m.questions[end.question].cause


def test_each_part_says_what_its_pitch_is_from():
    lines, i = hipped()
    m, report = held(read_picks(answer(i), lines, 100), {"S1": THIRTY, "S3": THIRTY})
    said = {n: m.roof_parts[pid].source.how for n, pid in report.held.items()}
    assert said["S1"].endswith("pitch: 30 printed on A-104")
    assert "worked out over the hip shared with S1" in said["S2"] or "worked out over the hip shared with S3" in said["S2"]


def test_lines_inside_a_slope_that_no_part_uses_are_listed():
    from bim.reader.job.roof_sides import loose_lines
    lines = roof_lines([seg(a, b) for a, b in SIDES.values()] + [seg((60, 30), (75, 30))])
    i = {n: find(lines, a, b) for n, (a, b) in SIDES.items()}
    assert loose_lines(read_picks(answer(i), lines, 100), lines, 100) == {"S1": [find(lines, (60, 30), (75, 30))]}


def test_a_short_line_counts_where_it_meets_a_long_one():
    long, touching, alone = seg((0, 0), (50, 0)), seg((50, 0), (52.5, 2.5)), seg((20, 20), (23, 23))
    assert len(roof_lines([long, touching, alone])) == 2


# ---- a part that is not held hides nothing (W1.347) ----------------------------------------------------------------

AREA = {"S1": 24, "S2": 16, "S3": 24, "S4": 16}
IN_NONE = "m2 of the outline is in no slope or flat, near ("


def refuse(a, name, how):
    """The part keeps its place on plan, and the BIM model refuses it."""
    part = a["parts"][name]
    if how == "no level side":
        part["sides"] = [[x, "other" if kind in ("eaves", "ridge") else kind] for x, kind in part["sides"]]
    elif how == "hips called valleys":
        part["sides"] = [[x, "valley" if kind == "hip" else kind] for x, kind in part["sides"]]
    return ALL_THIRTY | ({name: PitchRead(80.0, Basis.DIMENSIONED, "80 printed")} if how == "too steep" else {})


@pytest.mark.parametrize("person", [False, True])
@pytest.mark.parametrize("how", ["no level side", "hips called valleys", "too steep"])
@pytest.mark.parametrize("bad, left_out", [(b, o) for b in AREA for o in AREA if b != o])
def test_a_refused_part_does_not_hide_a_slope_that_is_left_out(bad, left_out, how, person):
    lines, i = hipped()
    a = answer(i)
    pitches = refuse(a, bad, how)
    del a["parts"][left_out]
    m, report = held(read_picks(a, lines, 100), pitches, person=person)
    assert sum(p.startswith(f"{bad}: ") for p in report.problems) == 1
    said = f"{AREA[left_out]}.00 {IN_NONE}"                            # the slope left out, and not the refused part's own area with it
    assert sum(said in p for p in report.problems) == 1
    (q,) = [q for q in m.questions.values() if "pitches" not in q.cause]        # 80 degrees also clashes with its neighbours' 30
    assert q.cause.startswith(f"{SHAPE if person else IS_THIS} In metres on the plan: {said}")
    assert q.cause.endswith(f" {bad} is not held in the roof: {AREA[bad]}.00 m2 on plan, not counted in the gap above.")
    assert any(f"{bad} is counted here as if it lay there, but it was refused and is not held." in p for p in report.problems)
    t = qty.roof_totals(m, "house")
    assert t.plan_area.number == pytest.approx(80 - AREA[left_out] - AREA[bad], abs=0.01)       # what is held is only what the BIM model took
    assert (t.plan_area.basis, t.plan_area.question) == (Basis.ASSUMED, q.id)


@pytest.mark.parametrize("person", [False, True])
@pytest.mark.parametrize("how", ["no level side", "hips called valleys", "too steep"])
@pytest.mark.parametrize("bad", AREA)
def test_a_refused_part_with_nothing_left_out_says_no_more(bad, how, person):
    """To the AI, a guard: so it was before. Its own gap, and its neighbours' sides along it, are its one fault, said once. The person is told where the roof is short."""
    lines, i = hipped()
    a = answer(i)
    pitches = refuse(a, bad, how)
    m, report = held(read_picks(a, lines, 100), pitches, person=person)
    assert len(report.problems) == 1 and report.problems[0].startswith(f"{bad}: ")
    assert [q.cause for q in m.questions.values() if "pitches" not in q.cause] == [f"{SHAPE if person else IS_THIS} {bad} is not held in the roof: {AREA[bad]}.00 m2 on plan."]


@pytest.mark.parametrize("person", [False, True])
@pytest.mark.parametrize("bad", AREA)
def test_a_part_with_no_outline_is_one_gap_said_once(bad, person):
    lines, i = hipped()
    a = answer(i)
    a["parts"][bad]["sides"][1][0] = "L99"
    m, report = held(read_picks(a, lines, 100), person=person)
    assert len(report.problems) == 2 and report.problems[0].startswith(f"{bad}: there is no line")
    said = f"{AREA[bad]}.00 {IN_NONE}"
    may = f"All or part of this may be {bad}, which could not be placed."
    assert said in report.problems[1] and may in report.problems[1]
    (q,) = m.questions.values()
    assert said in q.cause and may in q.cause and "is not held in the roof" not in q.cause        # named once


def test_every_refused_part_is_told_to_the_person_once():
    lines, i = hipped()
    a = answer(i)
    refuse(a, "S2", "no level side")
    refuse(a, "S4", "no level side")
    m, _ = held(read_picks(a, lines, 100))
    (q,) = m.questions.values()
    assert q.cause == f"{SHAPE} S2 is not held in the roof: 16.00 m2 on plan. S4 is not held in the roof: 16.00 m2 on plan."


def test_a_refused_part_that_lies_outside_the_outline_is_said_to_be_counted_there():
    """The outline is picked along the west hips, so S4 lies outside it; S4 is refused too."""
    lines, i = hipped()
    a = answer(i)
    a["outline"] = [[i["north"], i["east"], i["south"], i["sw"], i["nw"]]]
    refuse(a, "S4", "no level side")
    m, report = held(read_picks(a, lines, 100))
    (q,) = m.questions.values()
    assert "16.00 m2 of its slopes and flats is outside the outline" in q.cause
    assert q.cause.endswith(" S4 is not held in the roof: 16.00 m2 on plan, counted above as if it lay there.") and len(report.problems) == 2


def test_a_part_with_no_outline_and_no_gap_is_told_to_the_person_with_no_size():
    lines, i = hipped()
    m, _ = held(read_picks(answer(i, C1={"kind": "chimney", "sides": ["L99"]}), lines, 100))
    (q,) = m.questions.values()
    assert q.cause == f"{SHAPE} C1 is not held in the roof: no outline of it could be made."


def test_a_part_with_no_outline_beside_a_slope_left_out_is_not_taken_for_the_whole_gap():
    lines, i = hipped()
    a = answer(i)
    a["parts"]["S1"]["sides"][1][0] = "L99"
    del a["parts"]["S4"]
    _, report = held(read_picks(a, lines, 100))
    assert f"40.00 {IN_NONE}" in report.problems[1] and "All or part of this may be S1," in report.problems[1]


def test_two_parts_with_no_outline_are_both_named():
    lines, i = hipped()
    a = answer(i)
    a["parts"]["S1"]["sides"][1][0] = a["parts"]["S4"]["sides"][1][0] = "L99"
    _, report = held(read_picks(a, lines, 100))
    assert len(report.problems) == 3 and "may be S1 or S4, which could not be placed." in report.problems[2]


@pytest.mark.parametrize("lost", ["refused", "no outline"])
def test_a_side_two_held_slopes_do_not_agree_on_is_still_said(lost):
    """S1 calls its hip to S4 `other`; S2, on the far side, is the part that is not held."""
    lines, i = hipped()
    a = answer(i)
    a["parts"]["S1"]["sides"][3][1] = "other"
    if lost == "refused":
        refuse(a, "S2", "no level side")
    else:
        a["parts"]["S2"]["sides"][1][0] = "L99"
    _, report = held(read_picks(a, lines, 100))
    (said,) = [p for p in report.problems if "sides-shared" in p]
    assert "(S3 is your S4.)" in said or "(S2 is your S4.)" in said


def test_a_part_said_to_be_on_a_dormer_nobody_gave_may_be_the_gap():
    lines, i = hipped()
    a = answer(i)
    a["parts"]["S2"]["on"] = "D9"
    _, report = held(read_picks(a, lines, 100))
    assert len(report.problems) == 2 and f"16.00 {IN_NONE}" in report.problems[1] and "may be S2, which could not be placed." in report.problems[1]


def test_a_main_slope_said_to_be_on_a_dormer_it_is_not_on_may_be_the_gap():
    box = [((40, 25), (50, 25)), ((50, 25), (50, 35)), ((50, 35), (40, 35)), ((40, 35), (40, 25))]
    lines = roof_lines([seg(a, b) for a, b in [*SIDES.values(), *box]])
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    a = answer(i, D1={"kind": "dormer", "sides": [find(lines, x, y) for x, y in box]})
    a["parts"]["S2"]["on"] = "D1"
    _, report = held(read_picks(a, lines, 100))
    assert len(report.problems) == 2 and report.problems[0].startswith("S2: roof-part-on")
    assert f"16.00 {IN_NONE}" in report.problems[1] and "may be S2, which could not be placed." in report.problems[1]


def test_a_dormer_with_no_outline_is_not_taken_for_a_gap_in_the_roof():
    """A dormer stands over the slopes: neither it nor its own slope can be what the cover lacks."""
    lines, i = hipped()
    ghost = {"D1": {"kind": "dormer", "sides": ["L99"]}, "S5": {"kind": "slope", "on": "D1", "sides": [["L99", "eaves"]]}}
    _, whole = held(read_picks(answer(i, **ghost), lines, 100))
    assert len(whole.problems) == 2 and not any("whole roof" in p for p in whole.problems)
    a = answer(i, **ghost)
    del a["parts"]["S4"]
    _, short = held(read_picks(a, lines, 100))
    (gap,) = [p for p in short.problems if IN_NONE in p]
    assert "may be" not in gap and any("sides-shared" in p for p in short.problems)


@pytest.mark.parametrize("off", ["D1", None])
def test_a_dormers_own_slope_with_no_outline_excuses_only_the_sides_on_that_dormer(off):
    """S5 has no outline, so S6's ridge has nothing across it: S5's own fault. The hip S1 and S4 do not agree on is another."""
    box = [((40, 25), (50, 25)), ((50, 25), (50, 35)), ((50, 35), (40, 35)), ((40, 35), (40, 25))]
    ridge = ((45, 25), (45, 35))
    lines = roof_lines([seg(a, b) for a, b in [*SIDES.values(), *box, ridge]])
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    front, right, back, left = (find(lines, a, b) for a, b in box)
    a = answer(i, D1={"kind": "dormer", "sides": [front, right, back, left]},
               S5={"kind": "slope", "on": "D1", "sides": [["L99", "verge"], [left, "eaves"]]},
               S6={"kind": "slope", "on": "D1", "sides": [[front, "verge"], [right, "eaves"], [back, "other"], [find(lines, *ridge), "ridge"]]})
    if off is None:
        del a["parts"]["S4"]
    _, report = held(read_picks(a, lines, 100), ALL_THIRTY | {"S6": THIRTY})
    alone = [p for p in report.problems if "sides-shared" in p]
    assert len(alone) == (off is None) and all("a hip of" in p for p in alone)


def test_a_loop_of_the_outline_that_cannot_be_made_is_named_where_slopes_lie_outside_it():
    """Two roofs in one answer, 30 m apart; the second loop has a line that is not there."""
    far = [(x + 300, y) for x, y in (A, B, C, D)]
    more = list(zip(far, [*far[1:], far[0]], strict=True))
    lines = roof_lines(seg(a, b) for a, b in [*SIDES.values(), *more])
    i = {name: find(lines, a, b) for name, (a, b) in SIDES.items()}
    loop = [find(lines, a, b) for a, b in more]
    a = answer(i, F1={"kind": "flat", "sides": loop})
    a["outline"].append([*loop[:3], "L99"])
    _, report = held(read_picks(a, lines, 100))
    assert len(report.problems) == 2 and "80.00 m2 of its slopes and flats is outside the outline" in report.problems[1]
    assert "This may be a loop of the outline that could not be made." in report.problems[1]


def test_what_is_said_of_a_whole_roof_moves_no_number():
    """The question's words differ, and nothing else: the parts held, their sides, pitches and bases are the ones the BIM model took one by one."""
    lines, i = hipped()
    a = answer(i)
    refuse(a, "S2", "no level side")
    del a["parts"]["S4"]
    m, report = held(read_picks(a, lines, 100))
    assert sorted(report.held) == ["S1", "S3"] and len(m.roof_parts) == 2
    assert {p.basis for p in m.roof_parts.values()} == {Basis.SCALED} and {p.pitch.number for p in m.roof_parts.values()} == {30.0}
