"""A height for each piece of a cut ceiling (W1.424 step 2; architecture/design/bim-model-ceiling.md#heights).

Every size is invented. The plan shapes are the 28 of `test_bim_ceiling_cut.py`, with the heights the fresh check gave them: the low
wall 1.2 m, 45 degrees, the flat 2.4 m, a dormer 2.1 m unless said. What each side of each edge should be is a formula written by hand here.
"""
from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.ceiling_cut import CeilingCut, CeilingLine, cut_ceiling
from bim.bimmodel.ceiling_heights import CeilingHeights, HeightIn, LineSaid, PieceSaid, heights_of
from bim.bimmodel.elements import Basis, Refused, Value
from tests.test_bim_ceiling_cut import CUT, EDGE, FLAT, LOW, NO, ROOM, SEED, _random_lines, _random_room, box, lines, path, ring

D, A, M = Basis.DIMENSIONED, Basis.ASSUMED, Basis.MISSING


def dim(x):
    return Value(x, D)


def cut_of(room, drawn) -> CeilingCut:
    got = cut_ceiling([room], drawn)
    assert isinstance(got, CeilingCut), got
    return got


def over(cut, x, y):
    """The piece over a place."""
    return next(p.id for p in cut.pieces if g.point_in((x, y), cut.points(p.id)))


def side(cut, piece, p, q):
    """The edge of a piece that holds the middle of p to q."""
    m = g.midpoint(p, q)
    return min((e for e in cut.edges if piece in (e.left, e.right)), key=lambda e: g.distance_to_segment(m, (e.start, e.end))).id


class Said:
    """The words and numbers of one ceiling, built up case by case, with what each piece should be, by hand."""

    def __init__(self, cut):
        self.cut, self.pieces, self.lines, self.heights, self.hand = cut, [], [], [], {}

    def flat(self, at, h, kind="level"):
        p = over(self.cut, *at)
        self.pieces.append(PieceSaid(p, kind))
        i = f"h{len(self.heights)}"
        self.heights.append(HeightIn(i, p, h if isinstance(h, Value) else dim(h), (i,)))
        self.hand[p] = lambda q, n=self.heights[-1].height.number: n
        return p

    def slope(self, at, foot, low, z, pitch=45.0):
        p = over(self.cut, *at)
        e = side(self.cut, p, *foot)
        i = f"h{len(self.heights)}"
        self.pieces.append(PieceSaid(p, "sloping", dim(pitch), (f"at {pitch}",), foot=e))       # one print for all slopes of one pitch
        self.heights.append(HeightIn(i, p, dim(low), (i,), edge=e))
        self.hand[p] = z
        return p

    def joints(self, fold):
        """Fold where the hand formulas meet at both ends of an edge, else upright; or all as told."""
        for e in self.cut.edges:
            if e.right is not None:
                meet = all(abs(self.hand[e.left](p) - self.hand[e.right](p)) < 1e-9 for p in (e.start, e.end)) if fold is None else fold
                self.lines.append(LineSaid("fold" if meet else "upright", edge=e.id))
        return self

    def run(self):
        got = heights_of(self.cut, self.pieces, self.lines, self.heights)
        assert isinstance(got, CeilingHeights), got
        return got


def each(cut, got):
    """(edge, piece, place, value) for every side of every edge, at both ends."""
    edge = {e.id: e for e in cut.edges}
    assert [h.edge for h in got.edges] == list(edge)
    for h in got.edges:
        e = edge[h.edge]
        assert (h.right is None) == (e.right is None)
        for p, vs in ((e.left, h.left), *([(e.right, h.right)] if h.right else [])):
            for at, v in zip((e.start, e.end), vs, strict=True):
                yield e, p, at, v


def right(said, got, waits=()):
    """Every height is that of the sum by hand, or missing with its question."""
    asked = {a.id for a in got.asked} | {h.height.question for h in said.heights} | {p.pitch.question for p in said.pieces if p.pitch}
    n = 0
    for _, p, at, v in each(said.cut, got):
        if v.basis is M:
            assert p in waits and v.number is None and v.question in asked - {None}
        else:
            assert p not in waits and v.number == pytest.approx(said.hand[p](at), abs=1e-3)
            assert (v.basis is A) == (v.question is not None) and (v.question is None or v.question in asked)
            n += 1
    return n


def low(p):
    return 1.2 + p[1]


def case_of(name) -> Said:
    room, shapes, _ = CUT[name]
    s = Said(cut_of(room, lines(*shapes)))
    y = max(p[1] for p in (e.start for e in room))
    if name == "3: two slopes at a ridge":
        s.slope((1.5, 0.5), ((0, 0), (3, 0)), 1.2, low)
        s.slope((1.5, 2), ((3, 2.5), (0, 2.5)), 1.2, lambda p: 1.2 + 2.5 - p[1])
        return s.joints(None)
    if "down to the floor" in name:
        s.slope((2, 1), ((0, 0), (4, 0)), 0.0, lambda p: p[1])
        s.flat((2, 4), 2.4)
        return s.joints(None)
    step = name.startswith("4:") or "a step over" in name
    s.slope((0.05, 1.1) if "end wall" not in name else (2, 1), ((3.9, 0), (4, 0)) if room is ROOM else ((0, 0), (2, 0)), 1.2, low)
    s.flat((1, y - 0.2), 2.8 if step else 2.4)
    for b in shapes[2:]:
        s.flat(((b[0][0] + b[1][0]) / 2, 0.5), 2.1)
    if "one height not known" in name:
        s.heights[-1] = replace(s.heights[-1], height=Value(None, M, "Q7"))
        s.hand[s.heights[-1].piece] = lambda p: 2.1
    if "a flat not read" in name:
        s.heights.pop()
        s.pieces.pop()
    return s.joints(None)


# ---- mark 1: the 28 cases, with their heights -------------------------------------------------------------------

WAITS = {"right: a flat not read": (2, 4)}


@pytest.mark.parametrize("name", CUT)
def test_a_case_of_the_fresh_check_has_the_heights_of_the_sum_by_hand(name):
    s = case_of(name)
    waits = {over(s.cut, *WAITS[name])} if name in WAITS else set()
    assert right(s, s.run(), waits) >= 8


def test_a_dormer_of_no_known_height_gets_it_from_its_back_or_waits():
    """Its flat meets the slope 0.9 m in, at 1.2 + 0.9 = 2.1: a fold. Said to be a step there, it waits, and so do both its sides."""
    s = case_of("5: the same, one height not known")
    p = s.heights[-1].piece
    got = s.run()
    right(s, got)
    assert s.heights[-1].height.number is None and got.rests[p] == (s.heights[-2].id,)      # from the dormer it touches
    s.lines = [replace(w, word="upright") if p in (e.left, e.right) else w for w in s.lines for e in s.cut.edges if e.id == w.edge]
    got = s.run()
    right(s, got, {p})
    assert {v.question for _, q, _, v in each(s.cut, got) if q == p} == {"Q7"}


def test_the_28th_a_dormer_level_with_the_flat():
    for back in (1.2, 1.7):
        s = Said(cut_of(ROOM, lines(LOW, FLAT, box(1, 0, 2.5, back))))
        s.slope((0.5, 0.5), ((0, 0), (1, 0)), 1.2, low)
        s.slope((3, 0.5), ((2.5, 0), (4, 0)), 1.2, low)
        for at in ((2, 0.5), (2, 4), *([(2, 1.5)] if back > 1.2 else [])):
            s.flat(at, 2.4)
        assert right(s.joints(None), s.run()) > 20
    assert len(CUT) + len(NO) + 1 == 28


def test_the_low_wall_and_an_end_wall_of_the_fresh_check():
    """1.5 x 2.1 + 2.5 x 1.2 = 6.15 and 1.2 x 1.8 + 3.8 x 2.4 = 11.28, added up here only."""
    s = case_of("2: 31 mm short")
    area: dict = {}
    for e, _, _, v in each(s.cut, s.run()):
        if e.wall:
            area[e.wall.id] = area.get(e.wall.id, 0) + v.number * math.dist(e.start, e.end) / 2
    assert area == pytest.approx({"W1": 6.15, "W2": 11.28, "W3": 9.6, "W4": 11.28})


@pytest.mark.parametrize("name", [n for n in CUT if "4:" in n or "a step over" in n])
def test_a_step_said_to_be_a_fold_is_asked(name):
    s = case_of(name)
    s.lines.clear()
    got = s.joints(True).run()
    assert right(s, got, set(s.hand)) == 0 and [a.cause for a in got.asked] == ["heights disagree"]


# ---- the rule that matters most -----------------------------------------------------------------------------------

def boxed(word):
    s = Said(cut_of(ROOM, EDGE))
    s.flat((2, 4), 2.4)
    s.pieces.append(PieceSaid(over(s.cut, 2, 0.5), "level"))
    s.hand[s.pieces[-1].piece] = lambda p: 2.4
    if word:
        s.lines.append(LineSaid(word, line="s1"))
    return s, s.pieces[-1].piece


def test_a_height_crosses_a_line_only_where_it_is_said_to_be_a_fold():
    s, part = boxed(None)
    got = s.run()
    right(s, got, {part})
    assert ("line not said", ("s1",)) in [(a.cause, a.about) for a in got.asked]
    s, part = boxed("upright")
    got = s.run()
    right(s, got, {part})
    assert [a.cause for a in got.asked] == ["no height"]
    s, part = boxed("fold")
    got = s.run()
    right(s, got)
    assert not got.asked and {v.basis for _, p, _, v in each(s.cut, got) if p == part} == {Basis.CALCULATED}


def test_a_word_for_an_edge_goes_before_the_word_for_its_line():
    s, part = boxed("upright")
    s.lines.append(LineSaid("fold", edge=next(e.id for e in s.cut.edges if e.line)))
    right(s, s.run())


# ---- mark 2: one slope given three ways ------------------------------------------------------------------------------

def three_ways(turn=0.0):
    c, s = math.cos(turn), math.sin(turn)

    def at(x, y):
        return x * c - y * s, x * s + y * c
    cut = cut_of(ring(*[at(*p) for p in box(0, 0, 4, 5)]), [CeilingLine("s1", at(0, 1.2), at(4, 1.2))])
    slope, flat = over(cut, *at(2, 0.5)), over(cut, *at(2, 4))
    foot, top = side(cut, slope, at(0, 0), at(4, 0)), side(cut, slope, at(0, 1.2), at(4, 1.2))
    pitch = dim(math.degrees(math.atan(1.0 / 1.2)))                      # 1.4 to 2.4 over 1.2 m
    ways = [
        ([PieceSaid(slope, "sloping")], [HeightIn("a", slope, dim(1.4), ("a",), edge=foot), HeightIn("b", slope, dim(2.4), ("b",), edge=top)], "upright"),
        ([PieceSaid(slope, "sloping", pitch, ("pitch",), foot=foot)], [HeightIn("a", slope, dim(1.4), ("a",), edge=foot)], "upright"),
        ([PieceSaid(slope, "sloping", pitch, ("pitch",), top=top)], [HeightIn("a", slope, dim(2.4), ("a",), edge=top)], "upright"),
        ([PieceSaid(slope, "sloping", pitch, ("pitch",), foot=foot), PieceSaid(flat, "level")], [HeightIn("a", flat, dim(2.4), ("a",))], "fold"),
    ]
    out = []
    for pieces, heights, word in ways:
        got = heights_of(cut, pieces, [LineSaid(word, line="s1")], heights)
        out.append([v.number for _, p, _, v in each(cut, got) if p == slope])
    return out


@pytest.mark.parametrize("turn", [0, 17, 90, 133, 271])
def test_one_slope_given_three_ways_is_the_same_plane(turn):
    first, *others = three_ways(math.radians(turn))
    assert sorted(set(round(z, 4) for z in first)) == [1.4, 2.4]
    for o in others:
        assert o == pytest.approx(first, abs=1e-5)


def test_a_slope_with_a_height_at_one_end_only():
    """Printed at the two ends of its foot, not level: 1.2 and 1.6; and 2.4 at one end of its top."""
    cut = cut_of(ROOM, EDGE)
    p = over(cut, 2, 0.5)
    foot, top = (next(e for e in cut.edges if e.id == side(cut, p, *q)) for q in (((0, 0), (4, 0)), ((0, 1.2), (4, 1.2))))

    def end(e, x):
        return "start" if e.start[0] == x else "end"
    hs = [HeightIn("a", p, dim(1.2), ("a",), foot.id, end(foot, 0)), HeightIn("b", p, dim(1.6), ("b",), foot.id, end(foot, 4)), HeightIn("c", p, dim(2.4), ("c",), top.id, end(top, 0))]
    got = heights_of(cut, [PieceSaid(p, "sloping")], [LineSaid("upright", line="s1")], hs)
    for _, q, (x, y), v in each(cut, got):
        assert q != p or v.number == pytest.approx(1.2 + 0.1 * x + y)


@pytest.mark.parametrize("x", [0, 4])                         # one of the two sides starts at the foot, the other at the top
def test_one_height_along_a_side_that_runs_up_the_slope_is_asked(x):
    """The pitch says that the side rises, the height says that it does not: nothing else is needed to see it."""
    cut = cut_of(ROOM, [])
    p = cut.pieces[0].id
    foot, up = side(cut, p, (0, 0), (4, 0)), side(cut, p, (x, 0), (x, 5))
    said = [PieceSaid(p, "sloping", dim(30.0), ("pitch",), foot=foot)]
    got = heights_of(cut, said, [], [HeightIn("h", p, dim(1.2), ("h",), edge=up)])
    assert all(v.basis is M for _, _, _, v in each(cut, got))
    assert ("heights disagree", ("h", f"pitch of {p}")) in [(a.cause, a.about) for a in got.asked]
    level = heights_of(cut, said, [], [HeightIn("h", p, dim(1.2), ("h",), edge=foot)])       # along the foot it fits
    assert level.asked == () and all(v.number is not None for _, _, _, v in each(cut, level))


def test_three_heights_in_one_line_give_no_plane():
    cut = cut_of(ROOM, EDGE)
    p = over(cut, 2, 0.5)
    got = heights_of(cut, [PieceSaid(p, "sloping")], [LineSaid("upright", line="s1")], [HeightIn("a", p, dim(1.2), ("a",), side(cut, p, (0, 0), (4, 0)))])
    assert all(v.basis is M for _, _, _, v in each(cut, got))


def test_heights_run_on_over_two_folds_and_are_never_surer_than_what_they_rest_on():
    cut = cut_of(ROOM, [*EDGE, *path("t", (0, 3.8), (4, 3.8))])
    a, b, c = (over(cut, 2, y) for y in (0.5, 2, 4.5))
    words = [PieceSaid(a, "sloping", dim(45.0), ("pitch",), foot=side(cut, a, (0, 0), (4, 0))), PieceSaid(b, "level"),
             PieceSaid(c, "sloping", dim(45.0), ("pitch",), foot=side(cut, c, (0, 5), (4, 5)))]
    folds = [LineSaid("fold", line="s1"), LineSaid("fold", line="t1")]
    for basis, q, want in ((D, None, Basis.CALCULATED), (Basis.BY_EYE, None, Basis.BY_EYE), (Basis.SAID, "Q1", Basis.SAID), (A, "Q2", A)):
        got = heights_of(cut, words, folds, [HeightIn("h", a, Value(1.2, basis, q), ("h",), side(cut, a, (0, 0), (4, 0)))])
        far = [v for e, p, _, v in each(cut, got) if e.wall and e.wall.id == "W3"]
        assert [(round(v.number, 6), v.basis) for v in far] == [(1.2, want)] * 2 and all(v.question == (q if want in (A, Basis.SAID) else None) for v in far)


# ---- marks 3 and 4: each number taken out, and made wrong, in turn ----------------------------------------------------

def table():
    s = Said(cut_of(ROOM, [*EDGE, *lines(box(1, 0, 2.5, 0.9))]))         # more printed than needed: every number of the slope and flat
    s.slope((3, 1), ((2.5, 0), (4, 0)), 1.2, low)
    s.flat((2, 4), 2.4)
    s.flat((1.7, 0.5), 2.0)                                              # 0.1 m under the slope at its back: a step
    return s.joints(None)


CASES = {**{n: (lambda n=n: case_of(n)) for n in CUT}, "more than needed": table}


def prints(s):
    """Every print of a case, the numbers that name it, and the case with that print taken out (None) or read wrong by a function."""
    for name in dict.fromkeys(x for n in [*[h for h in s.heights if h.height.number is not None], *s.pieces] for x in n.prints):
        def changed(f, name=name):
            pieces = [w if name not in w.prints else replace(w, pitch=None, prints=()) if f is None else replace(w, pitch=dim(f(w.pitch.number))) for w in s.pieces]
            return pieces, [h if name not in h.prints else replace(h, height=dim(f(h.height.number))) for h in s.heights if f is not None or name not in h.prints]
        ids = {h.id for h in s.heights if name in h.prints} | {f"pitch of {w.piece}" for w in s.pieces if name in w.prints}
        yield name, ids, changed


def test_each_number_taken_out_in_turn():
    gone = {n: taken_out(n) for n in CASES}
    print(sum(gone.values()), "heights wait")
    assert gone["more than needed"] and gone["4: a gap of 45 mm"]


def taken_out(name):
    s = CASES[name]()
    full = s.run()
    was = [v for *_, v in each(s.cut, full)]
    gone = 0
    for _, ids, change in prints(s):
        pieces, heights = change(None)
        got = heights_of(s.cut, pieces, s.lines, heights)
        assert isinstance(got, CeilingHeights)
        for (_, p, at, v), old in zip(each(s.cut, got), was, strict=True):
            if v.basis is M:
                assert v.number is None and v.question and (old.basis is M or ids & set(full.rests[p]))
                gone += 1
            elif not ids & set(full.rests[p]):
                assert v == old
            else:
                assert v.number == pytest.approx(s.hand[p](at), abs=1e-3)
    return gone


def unseen(s, full, by):
    """(asked, told "not checked") with each print of a ceiling read wrong, up and down; `by`: metres, or degrees for a pitch."""
    seen = told = 0
    for name, ids, change in prints(s):
        for d in (1, -1):
            pieces, heights = change(lambda x, d=d, pitch=any(i.startswith("pitch") for i in ids): x + d * by[pitch])
            got = heights_of(s.cut, pieces, s.lines, heights)
            bad = {p for _, p, at, v in each(s.cut, got) if v.number is not None and abs(v.number - s.hand[p](at)) > 0.025}
            assert bad <= set(got.unchecked) & set(full.unchecked), name
            seen, told = seen + (not bad), told + bool(bad)
    return seen, told


def test_each_print_read_wrong_in_turn():
    """A height by 30 mm, a pitch by 5 degrees, wherever that print is used."""
    count = {}
    for n in CASES:
        s = CASES[n]()
        count[n] = unseen(s, s.run(), (0.03, 5.0))
    print(sum(a for a, _ in count.values()), "asked;", sum(b for _, b in count.values()), "not checked")
    assert count["right: a height missing at one end"] == (6, 0)         # low wall, pitch and flat: each checks the others
    assert count["more than needed"] == (6, 2)                           # the stepped dormer: nothing else says its height
    assert count["4: a gap of 45 mm"] == (0, 6)                          # a step: neither side says the other's


# ---- one print, used in many places ------------------------------------------------------------------------------------

def hipped(pitch=45.0, same=True, second=2.4):
    """Two slopes that meet in a hip under one flat, which a line cuts in two: a height for each half."""
    cut = cut_of(ROOM, [*path("n", (1, 1), (4, 1)), *path("w", (1, 1), (1, 5)), *path("hip", (0, 0), (1, 1)), *path("m", (3, 1), (3, 5))])
    a, b, c, d = (over(cut, *at) for at in ((2, 0.5), (0.5, 3), (2, 3), (3.5, 3)))
    s = Said(cut)
    s.hand = {a: lambda p: 1.4 + p[1], b: lambda p: 1.4 + p[0], c: lambda p: 2.4, d: lambda p: 2.4}
    s.pieces = [PieceSaid(a, "sloping", dim(pitch), ("one",), top=side(cut, a, (1, 1), (3, 1))),
                PieceSaid(b, "sloping", dim(pitch if same else 45.0), ("one" if same else "two",), top=side(cut, b, (1, 1), (1, 5))), PieceSaid(c, "level"), PieceSaid(d, "level")]
    s.heights = [HeightIn("h1", c, dim(2.4), ("h1",)), HeightIn("h2", d, dim(second), ("h2",))]
    return s.joints(True), (a, b, c, d)


def test_one_print_never_confirms_itself():
    """The pitch is printed once and said of both slopes: 50 for 45 puts the low walls 0.19 m wrong, and nothing else says so."""
    for pitch in (45.0, 50.0):
        s, (a, b, c, d) = hipped(pitch)
        assert set(s.run().unchecked) == {a, b}
    s, _ = hipped()
    right(s, s.run())


def test_two_prints_of_one_number_in_two_places_do():
    s, (a, b, c, d) = hipped(same=False)
    assert s.run().unchecked == ()
    s, _ = hipped(50.0, same=False)
    assert [x.cause for x in s.run().asked] == ["heights disagree"]


def test_what_rests_on_a_print_that_is_spoken_against_waits_wherever_it_is_used():
    """A second height on the flat, 40 mm off: the flat waits, and so does a boxed part far from it that takes the same print."""
    s = Said(cut_of(ROOM, [*EDGE, *path("t", (0, 3.8), (4, 3.8))]))
    low, mid, far = (over(s.cut, 2, y) for y in (0.5, 2, 4.5))
    s.pieces = [PieceSaid(p, "level") for p in (low, mid, far)]
    s.lines = [LineSaid("fold", line="s1"), LineSaid("upright", line="t1")]
    s.hand = dict.fromkeys((low, mid, far), lambda p: 2.4)
    s.heights = [HeightIn("a", low, dim(2.4), ("x",)), HeightIn("b", mid, dim(2.44), ("y",)), HeightIn("c", far, dim(2.4), ("x",))]
    assert right(s, s.run(), {low, mid, far}) == 0


def test_a_number_worked_out_of_two_prints_rests_on_both():
    """The floor above at 3.1 + 0.6: it says nothing about the 3.1 it was made with."""
    s = Said(cut_of(ROOM, EDGE))
    p, q = over(s.cut, 2, 0.5), over(s.cut, 2, 4)
    s.pieces, s.lines = [PieceSaid(p, "level"), PieceSaid(q, "level")], [LineSaid("fold", line="s1")]
    s.heights = [HeightIn("a", p, dim(3.1), ("flat",)), HeightIn("b", q, dim(3.1), ("level", "flat"))]
    assert set(s.run().unchecked) == {p, q}
    s.heights[1] = replace(s.heights[1], prints=("level", "other"))
    assert s.run().unchecked == ()


def hipped_room(r):
    """A box with a slope of one pitch on two to four sides, its flat cut by up to two lines, some heights printed, some prints used twice."""
    w, d, inn, deg = r.uniform(3.5, 7), r.uniform(3.5, 7), r.uniform(0.3, 0.9), r.choice([35.0, 39.0, 45.0, 46.0])
    t, sides = math.tan(math.radians(deg)), r.sample("nesw", r.randint(2, 4))
    x0, y0, x1, y1 = inn * ("w" in sides), inn * ("s" in sides), w - inn * ("e" in sides), d - inn * ("n" in sides)
    drawn, tops = [], {}
    for k, p, q in (("s", (x0, y0), (x1, y0)), ("e", (x1, y0), (x1, y1)), ("n", (x1, y1), (x0, y1)), ("w", (x0, y1), (x0, y0))):
        if k in sides:
            drawn.append(CeilingLine(k, p, q))
    for a, b, p, q in (("s", "w", (0, 0), (x0, y0)), ("s", "e", (w, 0), (x1, y0)), ("n", "e", (w, d), (x1, y1)), ("n", "w", (0, d), (x0, y1))):
        if a in sides and b in sides:
            drawn.append(CeilingLine(a + b, p, q))
    for k in range(r.randint(0, 2)):
        x = x0 + (x1 - x0) * (0.3 + 0.35 * k)
        drawn.append(CeilingLine(f"m{k}", (x, y0), (x, y1)))
    s = Said(cut_of(ring(*box(0, 0, w, d)), drawn))
    deep = {"s": lambda p: y0 - p[1], "n": lambda p: p[1] - y1, "w": lambda p: x0 - p[0], "e": lambda p: p[0] - x1}
    for p in s.cut.pieces:
        mid = [sum(c) / len(c) for c in zip(*[q for loop in s.cut.points(p.id) for q in loop], strict=True)]
        k = max(sides, key=lambda k: deep[k](mid))
        if deep[k](mid) > 0:
            s.hand[p.id] = lambda q, k=k: 2.4 - t * deep[k](q)
            tops[p.id] = next(e.id for e in s.cut.edges if e.line == k and p.id in (e.left, e.right))
            s.pieces.append(PieceSaid(p.id, "sloping", dim(deg), (r.choice(["note", "note", "roof plan"]),), top=tops[p.id]))
        else:
            s.hand[p.id] = lambda q: 2.4
            s.pieces.append(PieceSaid(p.id, "level"))
            if r.random() < 0.7:
                s.heights.append(HeightIn(f"flat {p.id}", p.id, dim(2.4), (r.choice(["A", "A", "B"]),)))
    for e in s.cut.edges:
        if e.wall and e.left in tops and abs(s.hand[e.left](e.start) - s.hand[e.left](e.end)) < 1e-6 and r.random() < 0.3:
            s.heights.append(HeightIn(f"low {e.id}", e.left, dim(round(2.4 - t * inn, 4)), ("low",), e.id))
    return s.joints(True)


def test_random_hipped_rooms_with_prints_used_twice():
    r, asked, told, shared = random.Random(SEED), 0, 0, 0
    for _ in range(300):
        s = hipped_room(r)
        full = s.run()
        assert not full.asked or {a.cause for a in full.asked} == {"no height"}
        right(s, full, {p for p in s.hand if p not in full.rests})
        a, b = unseen(s, full, (0.03, 8.0))
        asked, told, shared = asked + a, told + b, shared + sum(len(ids) > 1 for _, ids, _ in prints(s))
    print(asked, "asked,", told, "told as not checked;", shared, "prints used more than once")
    assert asked > 100 and told > 100 and shared > 200


def test_a_height_30_mm_wrong_asks_every_piece_that_rests_on_what_disagrees():
    s = table()
    s.heights[1] = replace(s.heights[1], height=dim(2.43))
    got = s.run()
    slope, flat, dormer = (h.piece for h in s.heights)
    right(s, got, {slope, flat})
    assert [(a.cause, a.about) for a in got.asked] == [("heights disagree", ("h0", "h1", f"pitch of {slope}"))]
    assert got.unchecked == (dormer,)
    s.heights[1] = replace(s.heights[1], height=dim(2.42))               # 20 mm: within the tolerance
    assert not s.run().asked


def test_a_wrong_pitch_is_seen_where_something_checks_it():
    s = table()
    s.pieces[0] = replace(s.pieces[0], pitch=dim(48.0))                  # 1.2 m at 48 degrees: 0.13 m more
    assert [a.cause for a in s.run().asked] == ["heights disagree"]


def random_ceiling(r):
    """A random cut; one to three planes, each over some of its pieces; some of the numbers of each piece. None: refused."""
    outline = _random_room(r)
    cut = cut_ceiling(outline, _random_lines(r, outline))
    if isinstance(cut, Refused):
        return None
    s = Said(cut)
    planes = []
    for _ in range(r.randint(1, 3)):
        a, t = r.uniform(0, 2 * math.pi), math.tan(math.radians(r.uniform(8, 60))) if r.random() < 0.6 else 0.0
        planes.append((math.cos(a) * t, math.sin(a) * t, r.uniform(30, 32)))
    for p in cut.pieces:
        a, b, c = r.choice(planes)
        s.hand[p.id] = lambda q, a=a, b=b, c=c: a * q[0] + b * q[1] + c
        s.pieces.append(PieceSaid(p.id, "sloping" if a or b else "level"))
        mine = [e for e in cut.edges if p.id in (e.left, e.right)]
        for k, e in enumerate(r.sample(mine, min(len(mine), r.randint(0, 4)))):
            at = r.choice(["start", "end"])
            s.heights.append(HeightIn(f"{p.id} {k}", p.id, dim(s.hand[p.id](getattr(e, at))), (f"{p.id} {k}",), e.id, at))
    return s.joints(None)


def test_random_ceilings():
    """Never a height that is wrong and not told; what does not rest on a number does not change with it."""
    r = random.Random(SEED)
    known = waits = wrongs = told = 0
    for n in range(600):
        if (s := random_ceiling(r)) is None:
            continue
        full = s.run()
        was = [v for *_, v in each(s.cut, full)]
        for _, p, at, v in each(s.cut, full):
            assert v.basis is M or v.number == pytest.approx(s.hand[p](at), abs=1e-3), n
            known, waits = known + (v.basis is not M), waits + (v.basis is M)
        assert not [a for a in full.asked if a.cause != "no height" and a.cause != "line moved"], n
        for number, _, change in prints(s):
            for (_, p, _, v), old in zip(each(s.cut, heights_of(s.cut, s.pieces, s.lines, change(None)[1])), was, strict=True):
                if v.basis is M:
                    assert old.basis is M or number in full.rests[p]
                elif number not in full.rests[p]:
                    assert (v.number, v.basis) == (old.number, old.basis)
                else:
                    assert v.number == pytest.approx(old.number, abs=1e-3)
            got = heights_of(s.cut, s.pieces, s.lines, change(lambda x: x + r.choice([0.03, -0.03]))[1])
            bad = {p for _, p, at, v in each(s.cut, got) if v.number is not None and abs(v.number - s.hand[p](at)) > 0.025}
            assert bad <= set(full.unchecked) & set(got.unchecked), n
            wrongs, told = wrongs + 1, told + bool(bad)
    print(known, "heights known,", waits, "wait;", wrongs, "made wrong,", told, "of them told as not checked")
    assert known > 1000 and waits > 500 and wrongs - told > 100


# ---- assumed, moved, open above, and what is refused --------------------------------------------------------------------

def test_an_assumed_height_does_not_speak_against_a_sure_one():
    s = table()
    s.heights.append(HeightIn("guess", s.heights[1].piece, Value(2.7, A, "Q9")))
    got = s.run()
    right(s, got)
    assert not got.asked and not any("guess" in r for r in got.rests.values())
    s.heights = s.heights[3:]                                              # alone it is used, and stays assumed
    s.pieces = [PieceSaid(s.heights[0].piece, "level")]
    assert {(v.number, v.basis, v.question) for _, p, _, v in each(s.cut, s.run()) if p == s.heights[0].piece} == {(2.7, A, "Q9")}


@pytest.mark.parametrize(("by", "basis"), [(0.009, Basis.CALCULATED), (0.011, A)])
def test_an_end_moved_over_10_mm_makes_what_is_worked_out_over_that_line_assumed(by, basis):
    cut = cut_of(ROOM, [CeilingLine("s1", (by, 1.2), (4, 1.2))])
    a, b = over(cut, 2, 0.5), over(cut, 2, 4)
    foot = side(cut, a, (0, 0), (4, 0))
    got = heights_of(cut, [PieceSaid(a, "sloping", dim(45.0), ("pitch",), foot=foot), PieceSaid(b, "level")], [LineSaid("fold", line="s1")], [HeightIn("h", a, dim(1.2), ("h",), foot)])
    assert {v.basis for _, p, _, v in each(cut, got) if p == b} == {basis}
    assert {v.basis for e, p, _, v in each(cut, got) if e.line and p == a} == {basis}
    assert {v.basis for e, p, _, v in each(cut, got) if e.wall and e.wall.id == "W1"} == {Basis.CALCULATED if basis is A else basis}
    assert [x.about for x in got.asked] == ([("s1",)] if basis is A else [])


def test_a_hall_open_above_goes_to_the_floor_above_and_nothing_crosses_it():
    """Floor to floor 2.7, the ceiling at 2.4."""
    s = Said(cut_of(ROOM, EDGE))
    s.flat((2, 4), 2.4)
    s.flat((2, 0.5), 2.7, "open above")
    right(s.joints(False), s.run())
    s.lines = [LineSaid("fold", line="s1")]
    refused(heights_of(s.cut, s.pieces, s.lines, s.heights), "ceiling-word")
    s.lines, s.heights = [LineSaid("upright", line="s1")], s.heights[:1]    # the floor above not known: that length waits
    right(s, s.run(), {s.pieces[1].piece})


def test_a_landing_in_the_corner_of_an_opening_is_a_part_of_its_own():
    """Seen on a real hall, sizes of our own: a stair up the west wall, a landing in the corner, the last steps along the north wall. Said to
    be open above with the rest of the opening, the corner takes the floor above, 3.1, and nothing asks. Said for what it is, it waits."""
    well, corner = path("w", (2.6, 4), (2.6, 1.5), (0, 1.5)), path("c", (1.6, 5), (1.6, 4))
    lined = [*well, *path("n", (0, 4), (2.6, 4)), *corner]
    s = Said(cut_of(ROOM, lined))
    s.flat((3.5, 2), 2.5)
    s.flat((1, 3), 3.1, "open above")
    under = over(s.cut, 1, 4.5)
    s.pieces.append(PieceSaid(under, "open above"))
    s.heights.append(HeightIn("too", under, dim(3.1), (s.heights[1].prints[0],)))
    s.lines = [LineSaid("upright", line=x.id) for x in lined]
    s.hand[under] = lambda p: 3.1
    got = s.run()
    assert not got.asked and under in got.unchecked                      # what went wrong: sure, but told as not checked
    s.pieces[-1], s.heights[-1] = PieceSaid(under, "level"), HeightIn("too", under, Value(None, M, "Q-landing"))
    got = s.run()
    right(s, got, {under})
    waits = sorted((e.wall.id, round(math.dist(e.start, e.end), 3)) for e, _, at, v in each(s.cut, got) if e.wall and v.basis is M and at == e.start)
    assert waits == [("W3", 1.6), ("W4", 1.0)]


def refused(got, rule):
    assert isinstance(got, Refused) and got.rule == rule and got.hint, got


def test_what_is_worked_out_and_cannot_be_is_asked():
    cut = cut_of(ROOM, EDGE)
    p = over(cut, 2, 0.5)
    foot, top = side(cut, p, (0, 0), (4, 0)), side(cut, p, (0, 1.2), (4, 1.2))

    def causes(lo, hi, **how):
        got = heights_of(cut, [PieceSaid(p, "sloping", **how)], [LineSaid("upright", line="s1")], [HeightIn("a", p, dim(lo), ("a",), foot), HeightIn("b", p, dim(hi), ("b",), top)])
        return [a.cause for a in got.asked if over(cut, 2, 4) not in a.about]
    assert causes(1.2, 2.4) == []
    assert causes(2.4, 2.41) == ["pitch out of range"] and causes(0.0, 5.0) == ["pitch out of range"]
    assert causes(-0.03, 1.2) == ["below the floor"] and causes(-0.02, 1.2) == []
    assert causes(2.4, 1.2, foot=foot) == ["heights disagree"] and causes(1.2, 2.4, foot=foot, top=top) == []


def test_what_does_not_fit_is_refused():
    cut = cut_of(ROOM, [*EDGE, *path("d", (0, 1.2), (4, 1.2))])
    p, q = over(cut, 2, 0.5), over(cut, 2, 4)
    foot, far, end = side(cut, p, (0, 0), (4, 0)), side(cut, q, (0, 5), (4, 5)), side(cut, p, (0, 0), (0, 1.2))
    slope = PieceSaid(p, "sloping", dim(45.0), ("pitch",), foot=foot)
    h = HeightIn("a", p, dim(1.2), ("a",), foot)

    def no(rule, pieces=(slope,), said=(), heights=(h,)):
        refused(heights_of(cut, pieces, said, heights), rule)
    idle = cut.idle[0]
    for pieces in ((replace(slope, piece="P99"),), (slope, slope), (replace(slope, kind="round"),), (replace(slope, foot=None),), (replace(slope, foot=far),),
                   (PieceSaid(p, "level", dim(45.0), ("pitch",)),), (PieceSaid(p, "level", foot=foot),)):
        no("ceiling-word", pieces)
    for said in ((LineSaid("fold", line="zz"),), (LineSaid("fold", line=idle),), (LineSaid("fold"),), (LineSaid("bend", line="s1"),), (LineSaid("fold", edge=end),),
                 (LineSaid("fold", line="s1"),) * 2, (LineSaid("fold", line="s1", edge=foot),)):
        no("ceiling-word", said=said)
    for bad in (replace(h, piece="P99"), replace(h, edge=far), replace(h, edge=None), replace(h, at="middle"), replace(h, id="b", piece=q, edge=None, at="start")):
        no("ceiling-word", heights=(bad,))
    no("ceiling-word", heights=(h, h))
    for v in (Value(1.2, Basis.SCALED), Value(None, M), Value(1.2, A), Value(None, D), Value(math.nan, D), Value(1.2, M, "Q1")):
        no("height-basis", heights=(replace(h, height=v),))
        no("height-basis", (replace(slope, pitch=v if v.number != 1.2 else replace(v, number=45.0)),))
    no("ceiling-word", heights=(replace(h, prints=()),))                   # a number that names no print
    no("ceiling-word", (replace(slope, prints=()),))
    no("ceiling-word", heights=(h, HeightIn("b", q, dim(1.3), ("a",))))    # one print, two numbers
    for deg, ok in ((4.9, False), (5.0, True), (75.0, True), (75.1, False)):
        got = heights_of(cut, [replace(slope, pitch=dim(deg))], [], [h])
        assert isinstance(got, CeilingHeights) if ok else got.rule == "slope-pitch"


def test_a_slope_on_both_sides_of_its_foot_is_refused():
    room = ring((0, 0), (4, 0), (4, 5), (2, 5), (2, 2), (0, 2))
    cut = cut_of(room, [])
    p = cut.pieces[0].id
    inner = side(cut, p, (2, 2), (0, 2))
    refused(heights_of(cut, [PieceSaid(p, "sloping", dim(45.0), ("pitch",), foot=inner)], [], []), "ceiling-word")


def test_the_order_of_words_and_numbers_does_not_matter():
    s = table()
    want = s.run()
    s.pieces.reverse()
    s.lines.reverse()
    s.heights.reverse()
    assert s.run() == want
