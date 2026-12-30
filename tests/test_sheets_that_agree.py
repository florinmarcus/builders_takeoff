"""Every way the sheets of a job can agree or not on one tag's size (W1.434; architecture/design/bim-reader-job.md, "Which sheets print the sizes").
Drawn tables, invented sizes."""
from __future__ import annotations

from itertools import permutations, product

from dataclasses import replace

import pytest

from bim.reader.job.door_schedule import Row as Door
from bim.reader.job.opening_schedule import read_rows, settle
from bim.reader.job.schedule_sheets import Sheet, other_sizes, pick, pick_door
from tests.test_outside_openings import table

HOLE = "Structural opening"
ONE, OTHER, NEAR = "1110 x 2130", "1500 x 2130", "1200 x 2130"        # as drawn, 1.11 m: ONE and NEAR are within 15%, OTHER is not
DRAWN, FAR = (1.10, 1.12), (3.0, 3.1)


def sheet(name, *cells, heads=None):
    """A page with one row for the tag Q-01: a cell for each size."""
    heads = heads or [HOLE] * len(cells)
    return Sheet(name, 1, read_rows([table([["Ref", *heads], ["Q-01", *cells]])]))


def twice(name):
    return Sheet(name, 1, read_rows([table([["Ref", HOLE], ["Q-01", ONE], ["Q-01", OTHER]])]))


def result(sheets, drawn=DRAWN):
    """(held, held asked or asked; the width; all the words said of it)"""
    got = pick("Q01", sheets, drawn)
    size = settle(got.row, drawn)
    how = "asked" if size.width is None else "held" if size.sure and not got.why else "held, asked"
    return how, size.width, " ".join((got.how, got.why, *size.doubts))


A, B = "a.pdf, page 1", "b.pdf, page 1"
WAYS = {                                                              # the table of the design page, row by row
    "one sheet, one size": ([sheet("a.pdf", ONE)], DRAWN, "held", 1.11, []),
    "one sheet, one size in doubt": ([sheet("a.pdf", f"{ONE} TBC")], DRAWN, "held, asked", 1.11, ["TBC"]),
    "one sheet, two sizes, the drawing fits one": ([sheet("a.pdf", ONE, OTHER)], DRAWN, "held", 1.11, [A, "1.500"]),
    "one sheet, two sizes, the drawing fits both": ([sheet("a.pdf", ONE, NEAR)], DRAWN, "asked", None, [A, "1.110", "1.200"]),
    "one sheet, two sizes, the drawing fits none": ([sheet("a.pdf", ONE, OTHER)], FAR, "asked", None, [A, "1.110", "1.500"]),
    "one sheet, two sizes, nothing drawn": ([sheet("a.pdf", ONE, OTHER)], None, "asked", None, [A, "1.110", "1.500"]),
    "one sheet, no size": ([sheet("a.pdf", "")], DRAWN, "asked", None, []),
    "one sheet, the tag twice": ([twice("a.pdf")], DRAWN, "asked", None, ["twice"]),
    "the same size": ([sheet("a.pdf", ONE), sheet("b.pdf", ONE)], DRAWN, "held", 1.11, []),
    "the same size, one in doubt": ([sheet("a.pdf", ONE), sheet("b.pdf", f"{ONE} TBC")], DRAWN, "held, asked", 1.11, [B, "TBC"]),
    "the same size, and the drawing does not fit it": ([sheet("a.pdf", ONE), sheet("b.pdf", ONE)], FAR, "held, asked", 1.11, ["not the width drawn"]),
    "the same size, nothing drawn": ([sheet("a.pdf", ONE), sheet("b.pdf", ONE)], None, "held", 1.11, []),
    "one size, and a sheet with none": ([sheet("a.pdf", ONE), sheet("b.pdf", "")], DRAWN, "held", 1.11, []),
    "one size, and a sheet that cannot be read": ([sheet("a.pdf", ONE), sheet("b.pdf", "1110 by site")], DRAWN, "held, asked", 1.11, [B, "prints what is not read"]),
    "two sizes apart, the drawing fits one": ([sheet("a.pdf", ONE), sheet("b.pdf", OTHER)], DRAWN, "held", 1.11, [A, B, "1.500"]),
    "two sizes apart, it fits one, the other in doubt": ([sheet("a.pdf", ONE), sheet("b.pdf", f"{OTHER} TBC")], DRAWN, "held, asked", 1.11, [B, "TBC"]),
    "two sizes apart, it fits both": ([sheet("a.pdf", ONE), sheet("b.pdf", NEAR)], DRAWN, "asked", None, [A, B, "1.110", "1.200"]),
    "two sizes apart, it fits none": ([sheet("a.pdf", ONE), sheet("b.pdf", OTHER)], FAR, "asked", None, [A, B, "1.110", "1.500"]),
    "two sizes apart, nothing drawn": ([sheet("a.pdf", ONE), sheet("b.pdf", OTHER)], None, "asked", None, [A, B, "1.110", "1.500"]),
    "two on one sheet, another apart, it fits one": ([sheet("a.pdf", ONE, "1300 x 2130"), sheet("b.pdf", OTHER)], DRAWN, "held", 1.11, [A, B, "1.300", "1.500"]),
    "two on one sheet, one of them on the other, it fits that": ([sheet("a.pdf", ONE, OTHER), sheet("b.pdf", ONE)], DRAWN, "held", 1.11, [A, "1.500"]),
    "the tag twice on one sheet, one size on the other": ([twice("a.pdf"), sheet("b.pdf", ONE)], DRAWN, "asked", None, [A, "twice"]),
    "one prints the width, the other the height": ([sheet("a.pdf", "1110", heads=["S.O. width"]), sheet("b.pdf", "2130", heads=["S.O. height"])], DRAWN, "held", 1.11, []),
    "a frame that goes into the hole": ([sheet("a.pdf", ONE), sheet("b.pdf", "1090 x 2110", heads=["Frame size"])], DRAWN, "held", 1.11, []),
    "a frame in doubt that goes into the hole": ([sheet("a.pdf", ONE), sheet("b.pdf", "1090 x 2110 TBC", heads=["Frame size"])], DRAWN, "held, asked", 1.11, ["TBC"]),
    "a frame that does not, it fits both": ([sheet("a.pdf", ONE), sheet("b.pdf", "1100 x 2450", heads=["Frame size"])], DRAWN, "asked", None, [A, B, "2.450"]),
}


@pytest.mark.parametrize("way", WAYS)
def test_each_row_of_the_table(way):
    sheets, drawn, how, width, says = WAYS[way]
    for order in permutations(sheets):
        got = result(order, drawn)
        assert got[:2] == (how, width) and all(x in got[2] for x in says), got


KINDS = {"one": (ONE,), "one in doubt": (f"{ONE} TBC",), "near": (NEAR,), "other": (OTHER,), "other in doubt": (f"{OTHER} TBC",), "two": (ONE, OTHER), "two that fit": (ONE, NEAR),
         "none": ("",), "not read": ("1110 by site",)}
WIDTHS = {"one": {1.11}, "one in doubt": {1.11}, "near": {1.2}, "other": {1.5}, "other in doubt": {1.5}, "two": {1.11, 1.5}, "two that fit": {1.11, 1.2}, "none": set(), "not read": set()}


@pytest.mark.parametrize("drawn", [None, DRAWN, FAR])
def test_no_doubt_and_no_other_size_is_ever_lost_whatever_the_sheets_print(drawn):
    """All of them, three sheets at a time: what is held with no question is in doubt nowhere, and every size not used is named."""
    page = {(k, n): sheet(n, *KINDS[k]) for k in KINDS for n in ("a.pdf", "b.pdf", "c.pdf")}
    for kinds in product(KINDS, repeat=3):
        how, width, says = result([page[k, n] for k, n in zip(kinds, ("a.pdf", "b.pdf", "c.pdf"), strict=True)], drawn)
        printed = set().union(*(WIDTHS[k] for k in kinds))
        if how == "held":
            assert not any("doubt" in k or k == "not read" for k in kinds), kinds
        if any("doubt" in k for k in kinds):
            assert "TBC" in says or how == "asked", kinds
        assert width in printed or width is None, kinds
        assert len(printed) < 2 or all(f"{w:.3f}" in says for w in printed - {width}), (kinds, says)
        fits = {w for w in printed if drawn and drawn[0] * 0.85 <= w <= drawn[1] * 1.15}
        assert (width is not None) == (len(printed) == 1 or len(fits) == 1), (kinds, says)


def door(leaf=0.826, high=2.04, unread="", notes=()):
    return Door("ID01", (), None, None, ((leaf, high),) if leaf else (), "one leaf", "none", unread, notes=notes)


@pytest.mark.parametrize(("other", "asked"), [(door(), ""), (door(unread="its size is to be confirmed"), "to be confirmed"), (door(leaf=None, unread="its row could not be read"), "could not be read"),
                                              (door(leaf=1.5, unread="its size is to be confirmed"), "to be confirmed"), (door(leaf=1.5), "")])
def test_an_inside_door_s_doubt_on_any_sheet_goes_with_its_size(other, asked):
    for files in ({"a.pdf": {"ID01": door()}, "b.pdf": {"ID01": other}}, {"b.pdf": {"ID01": other}, "a.pdf": {"ID01": door()}}):
        row, _ = pick_door("ID01", files, 1, 0.83, None)
        assert row.leaves[0][0] == 0.826 and not row.unread and (asked in " ".join(row.notes) if asked else not row.notes)


@pytest.mark.parametrize(("a", "b", "drawn", "hole", "leaves"), [
    ({"hole_w": 0.926, "hole_h": 2.1}, {"hole_w": 1.01, "hole_h": 2.1}, 0.83, (None, 2.1), ((0.826, 2.04),)),
    ({"hole_w": 0.926, "hole_h": 2.1}, {}, 0.83, (0.926, 2.1), ((0.826, 2.04),)),
    ({"hole_w": 0.926}, {"hole_h": 2.1}, 0.83, (0.926, 2.1), ((0.826, 2.04),)),
    ({"hole_w": 0.926, "hole_h": 2.1}, {"hole_w": 0.926, "hole_h": 2.1, "leaves": ((0.726, 2.04),)}, None, (0.926, 2.1), ()),
    ({"hole_w": 0.926, "hole_h": 2.1, "leaves": ()}, {"hole_w": 0.926, "hole_h": 2.1}, None, (0.926, 2.1), ((0.826, 2.04),))])
def test_what_two_door_schedules_differ_in_is_never_held_by_the_order_of_the_files(a, b, drawn, hole, leaves):
    a, b = {"ID01": replace(door(), **a)}, {"ID01": replace(door(), **b)}
    for files in ({"a.pdf": a, "b.pdf": b}, {"b.pdf": b, "a.pdf": a}):
        row, _ = pick_door("ID01", files, 1, drawn, None if drawn else 0.93)
        assert (row.hole_w, row.hole_h) == hole and row.leaves == leaves and "two different rows" in row.unread
        assert None not in hole or ("0.926" in row.unread and "1.010" in row.unread and "a.pdf" in row.unread and "b.pdf" in row.unread)


@pytest.mark.parametrize(("of", "one", "other"), [("fire", "FD30", "FD60"), ("rooms", ("Study",), ("Hall",))])
def test_a_door_schedule_with_no_sizes_still_says_its_fire_mark_and_rooms(of, one, other):
    bare = replace(door(leaf=None), **{of: other})
    for size, says in ((replace(door(), **{of: one}), "not said" if of == "fire" else ()), (replace(door(), fire="not said", rooms=()), other)):
        for files in ({"a.pdf": {"ID01": size}, "b.pdf": {"ID01": bare}}, {"b.pdf": {"ID01": bare}, "a.pdf": {"ID01": size}}):
            row, _ = pick_door("ID01", files, 1, 0.83, None)
            assert getattr(row, of) == says and row.leaves == ((0.826, 2.04),)
            assert (says == other and not row.unread) or all(x in row.unread for x in ("a.pdf", "b.pdf", *((one, other) if of == "fire" else (*one, *other))))


@pytest.mark.parametrize("sizes", [{"leaves": ()}, {"leaves": ((0.8, 2.04),)}], ids=["no size on either", "both sizes fit"])
def test_two_fire_marks_are_asked_also_where_no_size_is_held(sizes):
    a, b = replace(door(), fire="FD30", **({"leaves": ()} if not sizes["leaves"] else {})), replace(door(), fire="FD60", **sizes)
    row, _ = pick_door("ID01", {"a.pdf": {"ID01": a}, "b.pdf": {"ID01": b}}, 1, 0.83, None)
    assert not row.leaves and row.fire == "not said" and all(x in row.unread for x in ("FD30", "FD60", "a.pdf", "b.pdf"))


def test_an_inside_door_s_notes_on_any_sheet_go_with_its_size():
    row, _ = pick_door("ID01", {"a.pdf": {"ID01": door()}, "b.pdf": {"ID01": door(notes=("the fire mark was not read",))}}, 1, 0.83, None)
    assert row.notes == ("b.pdf: the fire mark was not read",)


@pytest.mark.parametrize(("cell", "says"), [("826 x 2040", ""), ("826 x 2040 TBC", "TBC"), ("1500 x 2040 TBC", ""), ("1010 by site", "prints what is not read")])
def test_a_card_s_doubt_goes_with_the_inside_door_it_is_of(cell, says):
    """On a card that fits the door as drawn, or whose size is not read; a size that does not fit is another opening's."""
    card = sheet("cards.pdf", cell, heads=["Leaf size"])
    card = Sheet(card.file, 1, {"ID01": next(iter(card.rows.values()))})
    got = other_sizes("ID01", door(), [card], 0.83, None)
    assert (says in got and "cards.pdf, page 1" in got) if says else not got
