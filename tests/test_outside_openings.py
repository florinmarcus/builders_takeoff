"""Windows and outside doors found on held outside walls (W1.318): places, tags, sizes. Every case is a small plan or table drawn here in metres
or paper mm, with invented values; no firm's sheet. Design: architecture/design/bim-reader-job.md, "Windows and outside doors"."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim.bimmodel.elements import Basis
from bim.reader.job.doors import Host
from bim.reader.job.opening_schedule import (
    HIGH,
    WIDE,
    Row,
    Said,
    Size,
    read_rows,
    settle,
    values,
)
from bim.reader.job.opening_tags import (
    WORDS,
    Printed,
    Tag,
    apart,
    give,
    key,
    on_no_plan,
    on_two_storeys,
    status_of,
    status_words,
    tags_on,
)
from bim.reader.job.openings import Place, joined, places, strip, widths

W = Host("W1", ((0, 0), (8, 0)), ((0, 0.3), (8, 0.3)))                     # a level outside wall 8 m long, 300 mm thick


def across(*xs, y0=0.0, y1=0.3):
    return [((x, y0), (x, y1)) for x in xs]


def spans(walls, drawn):
    return [(p.wall, round(p.start, 2), round(p.end, 2)) for p in places(walls, drawn)]


# ---- places ---------------------------------------------------------------------------------------------------

def test_every_stretch_from_jamb_to_jamb_is_a_place_the_solid_ones_too():
    assert spans([W], across(2, 3.2)) == [("W1", 0, 2), ("W1", 2, 3.2), ("W1", 3.2, 8)]


def test_a_frame_line_across_a_third_of_the_wall_is_no_jamb():
    assert spans([W], across(2, 3.2) + across(2.6, y0=0.1, y1=0.2)) == spans([W], across(2, 3.2))


def test_a_stepped_jamb_drawn_in_two_parts_is_one_jamb():
    stepped = across(2, y0=0, y1=0.1) + across(2.05, y0=0.1, y1=0.3)
    assert len(spans([W], stepped + across(3.2))) == 3


def test_a_splayed_jamb_counts_and_a_hatch_line_does_not():
    assert len(spans([W], [((2, 0), (2.15, 0.3)), ((3.2, 0), (3.05, 0.3))])) == 3
    assert len(spans([W], [((2, 0), (2.3, 0.3))])) == 1


def test_a_grid_line_through_the_wall_is_no_jamb():
    assert spans([W], across(2, 3.2) + across(2.6, y0=-2, y1=2)) == spans([W], across(2, 3.2))


def test_two_walls_over_each_other_give_one_place():
    twin = Host("W2", ((1.9, 0.02), (3.3, 0.02)), ((1.9, 0.28), (3.3, 0.28)))
    assert [p for p in spans([W, twin], across(2, 3.2)) if 1.9 < p[1] < 3] == [("W1", 2, 3.2)]


def test_a_mullion_does_not_make_two_windows_and_a_pier_does():
    at = {"K1": Place("W1", 1, 2), "K2": Place("W1", 2.1, 3), "K3": Place("W1", 3.4, 4)}
    assert [(k, ids) for k, ids, _ in joined(dict.fromkeys(at, "window"), at)] == [("window", ("K1", "K2")), ("window", ("K3",))]


def test_two_leaves_parted_by_a_sliver_nobody_labels_are_one_door():
    drawn = across(2, 3.2, 3.4, 4.6)
    at = {f"K{n}": p for n, p in enumerate(places([W], drawn))}
    assert [(p.start, p.end) for _, _, p in joined({i: "outside door" for i in ("K1", "K2")}, at)] == [(2, 4.6)]


def test_the_slivers_beside_an_opening_may_be_part_of_it():
    least, most = widths(Place("W1", 2, 3), W, across(1.8, 2, 3, 3.1, 5))
    assert (round(least, 2), round(most, 2)) == (1.0, 1.3)


def test_a_splayed_opening_is_wider_on_one_face():
    splay = [((2, 0), (2.15, 0.3)), ((2.7, 0), (2.55, 0.3))]
    p = next(p for p in places([W], splay) if p.start > 1)
    assert [round(x, 2) for x in widths(p, W, splay)] == [0.4, 0.7]


def test_a_window_against_a_door_stays_two():
    at = {"K1": Place("W1", 1, 2), "K2": Place("W1", 2, 3)}
    assert len(joined({"K1": "window", "K2": "outside door"}, at)) == 2


PIERS = {"K1": Place("W1", 1, 1.6), "K2": Place("W1", 1.75, 2.9), "K3": Place("W1", 3.05, 3.7)}          # three stretches, 150 mm between


def parted(*tags, at=PIERS, what="window", walls=(W,)):
    """The openings made of these stretches, by the ids each is made of."""
    return [ids for _, ids, _ in apart(joined(dict.fromkeys(at, what), at), at, {f"T{n}": Tag(m, p) for n, (m, p) in enumerate(tags, 1)}, {w.id: w for w in walls})]


def test_windows_with_a_thin_pier_between_them_and_a_tag_each_stay_apart():
    tags = [("Q01", (1.3, -0.5)), ("Q02", (2.3, -0.5)), ("Q03", (3.4, -0.5))]
    assert parted(*tags) == [("K1",), ("K2",), ("K3",)]
    stand = {i: p for i, (_, _, p) in enumerate(apart(joined(dict.fromkeys(PIERS, "window"), PIERS), PIERS, {str(n): Tag(*t) for n, t in enumerate(tags)}, {"W1": W}))}
    r = give({str(n): Tag(*t) for n, t in enumerate(tags)}, stand, {"W1": W})
    assert len(r.given) == 3 and not r.doubts and not r.no_place


def test_a_thin_pier_parts_two_windows_of_one_type_too():
    assert len(parted(("Q01", (1.3, -0.5)), ("Q01", (2.3, -0.5)), ("Q01", (3.4, -0.5)))) == 3


def test_a_door_s_leaves_with_one_tag_stay_one_door():
    assert parted(("Q01", (2.3, -0.5)), what="outside door") == [("K1", "K2", "K3")]


def test_a_tag_printed_inside_and_outside_one_leaf_does_not_part_the_door():
    assert len(parted(("Q01", (1.3, -0.5)), ("Q01", (1.3, 0.8)), what="outside door")) == 1


def test_fewer_tags_than_stretches_or_a_tag_at_the_pier_part_nothing():
    assert len(parted(("Q01", (1.3, -0.5)), ("Q02", (3.4, -0.5)))) == 1
    two = {i: PIERS[i] for i in ("K1", "K2")}
    assert len(parted(("Q01", (1.3, -0.5)), ("Q02", (1.68, -0.5)), at=two)) == 1


def test_a_mullion_with_no_strip_beside_it_parts_nothing():
    at = {"K1": Place("W1", 1, 2), "K2": Place("W1", 2, 3)}
    assert len(parted(("Q01", (1.5, -0.5)), ("Q02", (2.5, -0.5)), at=at)) == 1


def test_the_strip_an_opening_is_made_across_is_told():
    assert round(strip(("K1", "K2", "K3"), PIERS), 3) == 0.15 and strip(("K1",), PIERS) == 0
    assert strip(("a", "b"), {"a": Place("W1", 1, 2), "b": Place("W1", 2, 3)}) == 0


BAY = [Host("W1", ((1, 0), (3, 0)), ((1, 0.3), (3, 0.3))), Host("W2", ((0, 1), (1, 0)), ((0.2, 1.2), (1.2, 0.2))), Host("W3", ((3, 0), (4, 1)), ((2.8, 0.2), (3.8, 1.2)))]


def test_a_bay_s_faces_are_one_window_a_face():
    at = {"K1": Place("W1", 0.2, 1.8), "K2": Place("W2", 0.2, 1.2), "K3": Place("W3", 0.2, 1.2)}
    assert sorted(parted(("Q09", (2, -0.5)), at=at, walls=BAY)) == [("K1",), ("K2",), ("K3",)]
    r = give({"T1": Tag("Q09", (2, -0.5))}, at, {w.id: w for w in BAY})
    assert r.given == {"K1": "T1"} and not r.no_place


def test_a_bay_s_tag_that_stands_at_none_of_its_faces_is_kept_as_a_question():
    at = {"K1": Place("W1", 1, 1.6), "K2": Place("W1", 2.9, 3.7)}                       # its two slanted faces, where they cross the wall's line
    r = give({"T1": Tag("Q09", (2.2, 0.6))}, at, {"W1": W})
    assert not r.given and set(r.no_place) == {"T1"}


# ---- tags -----------------------------------------------------------------------------------------------------

def word(text, x, y, high=2.0, way=0):
    return Printed(text, (x, y, x + 1.4 * len(text), y + high), (x + 0.7 * len(text), y + high / 2), way)


def marks(*words):
    return [t.mark for t in tags_on(words)]


def test_a_figure_before_the_letters_belongs_to_the_tag():
    assert marks(word("1", 0, 0), word("Q-07", 2.4, 0)) == ["1 Q-07"]
    assert key("1 Q-07") != key("Q-07") and key("Q07") == key("Q-07")


def test_letters_over_a_number_are_one_tag():
    assert marks(word("QX", 0, 0), word("07", 0, 2.4)) == ["QX 07"]


def test_a_tag_beside_another_code_stays_itself():
    assert marks(word("Q07", 0, 0), word("SG", 5, 0)) == ["Q07"]
    assert marks(word("Q07", 0, 0), word("Q08", 5, 0)) == ["Q07", "Q08"]


def test_sizes_and_words_are_no_tags():
    assert marks(word("1200", 0, 0), word("x1950h", 7, 0), word("KITCHEN", 0, 9)) == []


def test_a_word_turned_another_way_is_no_part_of_the_line():
    assert marks(word("QX", 0, 0), word("07", 3.4, 0, way=1)) == []


STAND = {"O1": Place("W1", 1, 2), "O2": Place("W1", 4, 5)}


def given(*tags, stand=STAND):
    return give({f"T{n}": Tag(m, at) for n, (m, at) in enumerate(tags, 1)}, stand, {"W1": W})


def test_each_place_takes_the_tag_beside_it():
    r = given(("Q01", (1.5, -0.5)), ("Q02", (4.5, 1.0)))
    assert (r.given, r.doubts, r.no_place) == ({"O1": "T1", "O2": "T2"}, {}, {})


def test_a_tag_out_on_the_dimension_line_is_the_place_s_when_it_has_none():
    r = given(("Q01", (1.5, -6)), ("Q02", (4.5, -0.5)))
    assert (r.given, r.again, r.no_place) == ({"O1": "T1", "O2": "T2"}, {}, {})


def test_a_tag_nearly_as_near_to_two_openings_is_given_to_neither():
    r = given(("Q01", (1.98, -0.5)), stand={"O1": Place("W1", 1, 2), "O2": Place("W1", 2.05, 3)})
    assert not r.given and set(r.doubts) == {"O1", "O2"} and set(r.no_place) == {"T1"}


def test_a_tag_taken_from_further_out_may_be_another_opening_s_and_says_so():
    r = given(("Q01", (1.5, 6)), ("Q02", (4.5, -0.5)))
    assert r.given == {"O1": "T1", "O2": "T2"} and set(r.far) == {"O1"} and "Q01" in r.far["O1"]


def test_a_second_print_in_line_with_its_place_is_the_same_opening():
    r = given(("Q01", (1.5, -0.5)), ("Q01", (1.5, -6)), ("Q02", (4.5, -0.5)))
    assert len(r.given) == 2 and not r.no_place


def test_a_second_print_does_not_go_to_a_place_with_no_tag():
    r = given(("Q01", (1.5, -0.5)), ("Q01", (4.5, -6)))
    assert r.given == {"O1": "T1"} and "T2" in r.no_place


def test_one_tag_at_two_places_is_two_openings():
    assert given(("Q01", (1.5, -0.5)), ("Q01", (4.5, -0.5))).given == {"O1": "T1", "O2": "T2"}


def test_two_tags_at_one_place_are_a_question_and_neither_is_taken():
    r = given(("Q01", (1.3, -0.5)), ("Q02", (1.7, -0.5)))
    assert not r.given and "Q01 and Q02" in r.doubts["O1"] and set(r.no_place) == {"T1", "T2"}


def test_a_tag_by_no_place_is_said():
    assert set(given(("Q09", (7, -0.5))).no_place) == {"T1"}


def test_a_tag_on_two_storeys_and_a_word_of_removal_are_seen():
    assert on_two_storeys({"ground": ["Q-01", "Q02"], "first": ["Q01"]}) == {"Q01": ["ground", "first"]}
    assert status_of((1, 1), [("removed", (1.2, 1.1)), ("existing", (5, 5)), ("kitchen", (1, 1))]) == "removed"


def test_the_same_tag_far_across_the_building_is_a_question():
    r = given(("Q01", (1.5, -0.5)), ("Q01", (1.5, 14.0)), ("Q02", (4.5, -0.5)))
    assert set(r.no_place) == {"T2"}


def test_the_same_tag_on_the_other_side_of_the_wall_is_a_question_however_near():
    assert set(given(("Q01", (1.5, -0.5)), ("Q01", (1.5, 6.0)), ("Q02", (4.5, -0.5))).no_place) == {"T2"}


def test_a_second_print_taken_for_the_same_opening_is_told():
    r = given(("Q01", (1.5, -0.5)), ("Q01", (1.5, -6)), ("Q02", (4.5, -0.5)))
    assert r.again == {"T2": "O1"} and not r.no_place


def status(*words):
    return [t for t, _ in status_words(words)]


def test_words_that_stand_together_are_read_together():
    assert set(status(word("WINDOW", 0, 0), word("BLOCKED", 9.2, 0), word("UP", 19.8, 0))) == {"BLOCKED UP"}
    assert set(status(word("to", 0, 0), word("be", 3.5, 0), word("bricked", 7, 0), word("up", 0, 3))) == {"bricked up"}
    assert set(status(word("blocked-up", 0, 0))) == {"blocked-up"} and set(status(word("Existing", 0, 0))) == {"Existing"}


def test_words_that_do_not_stand_together_are_not():
    assert status(word("blocked", 0, 0), word("up", 40, 0)) == [] and status(word("blocked", 0, 0), word("up", 0, 30)) == []
    assert status(word("blocked", 0, 0), word("up", 10.4, 0, way=1)) == []


def test_two_words_of_removal_by_a_tag_are_said_of_it():
    said = status_words([word("bricked", 0, 0), word("up", 10.4, 0)])
    assert status_of((5, 1), [(t, (x / 10, y)) for t, (x, y) in said]) == "" and status_of((0.6, 1), [(t, (x / 10, y)) for t, (x, y) in said]) == "bricked up"


def test_a_row_on_no_plan_is_named_once():
    assert on_no_plan([["Q-01", "Q-07"], ["Q07", "Q-02"]], [["Q02"], ["Q01"]]) == ["Q-07"]
    assert on_no_plan([["Q-01"]], [[]]) == ["Q-01"] and on_no_plan([], []) == []


def test_a_row_only_one_storey_was_given_the_schedule_of_is_named_too():
    assert on_no_plan([["Q-07"], []], [[], ["Q01"]]) == ["Q-07"]


# ---- sizes ----------------------------------------------------------------------------------------------------

def table(rows, x0=0.0, wide=30.0, high=6.0, left=True):
    """A ruled table, its words printed one by one in their cells; `left`: its first upright is drawn."""
    n = len(rows[0])
    rules = [((x0, r * high), (x0 + n * wide, r * high)) for r in range(len(rows) + 1)] + [
        ((x0 + c * wide, 0), (x0 + c * wide, len(rows) * high)) for c in range(0 if left else 1, n + 1)]
    words = []
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            x = x0 + c * wide + 1
            for w in cell.split():
                words.append((w, (x, r * high + 2, x + len(w), r * high + 4)))
                x += len(w) + 0.8
    return words, rules


def one(rows, mark="Q01", **kw):
    return settle(read_rows([table(rows, **kw)])[mark])


def test_the_structural_opening_wins_over_the_frame_and_the_leaf():
    s = one([["Ref", "Structural opening", "Frame size", "Leaf size"], ["Q-01", "1110 x 2130", "1090 x 2110", "930 x 2050"]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, True)


def test_a_width_and_a_height_in_two_columns_are_one_size():
    s = one([["Ref", "Structural opening width", "Height", "Room"], ["Q-01", "6120", "2130", "HALL"]])
    assert (s.width, s.height, s.sure) == (6.12, 2.13, True)


def test_a_table_whose_first_upright_and_heading_are_cut_off_still_gives_its_tags():
    s = one([["", "Structural opening width", "Height"], ["Q-01", "1110", "2130"], ["Q-02", "1120", "2130"]], left=False)
    assert (s.width, s.height, s.sure) == (1.11, 2.13, True)


def test_a_size_said_to_be_of_the_frame_only_is_assumed_with_its_words():
    s = one([["Ref", "Frame size"], ["Q-01", "1110 x 2130"]])
    assert (s.width, s.sure) == (1.11, False) and "frame" in s.doubts[0].lower()


def test_two_sizes_and_no_words_are_a_question_and_no_size():
    s = settle(Row("Q1", (Said("", 1.1, 2.1), Said("", 1.0, 2.0))))
    assert (s.width, s.height, s.sure) == (None, None, False) and s.doubts


def test_a_tag_with_two_rows_that_differ_has_no_size():
    s = one([["Ref", "Structural opening"], ["Q-01", "1110 x 2130"], ["Q-01", "1210 x 2130"]])
    assert s.width is None and "twice" in s.doubts[0]


def test_a_tag_with_two_sizes_stays_a_question_whatever_is_printed_next():
    a, b = ["Q-01", "1110 x 2130"], ["Q-01", "1210 x 2130"]
    s = one([["Ref", "Structural opening"], a, b, a])
    assert s.width is None and not s.sure


def test_an_earlier_row_with_no_size_keeps_its_status():
    r = read_rows([table([["Ref", "Structural opening", "Notes"], ["Q-01", "", "Existing"], ["Q-01", "1110 x 2130", ""]])])["Q01"]
    assert r.status == ("Existing",) and settle(r).width == 1.11


def test_two_columns_that_both_say_the_hole_s_width_and_differ_are_a_question():
    s = one([["Ref", "Structural opening width", "Structural opening height", "SO width"], ["Q-01", "1110", "2130", "1210"]])
    assert (s.width, s.height, s.sure) == (None, 2.13, False)


@pytest.mark.parametrize("what", ["Sill height", "Head height", "Cill height", "Height above floor", "Structural opening sill height", "Reveal height"])
def test_a_height_of_another_thing_is_never_the_opening_s(what):
    for heads in (["Ref", "SO width", what], ["Ref", what, "SO width"]):
        s = one([heads, ["Q-01", *("1110" if h == "SO width" else "900" for h in heads[1:])]])
        assert (s.width, s.height, s.sure) == (1.11, None, False) and what in s.doubts[0]


def test_a_sill_beside_a_width_that_says_nothing_is_not_its_height():
    s = one([["Ref", "Width", "Sill height"], ["Q-01", "1110", "900"]])
    assert (s.width, s.height, s.sure) == (1.11, None, False)


def test_a_sill_beside_a_whole_size_takes_nothing_from_it():
    s = one([["Ref", "Structural opening width", "Height", "Sill height"], ["Q-01", "1110", "2130", "150"]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, True)


def test_one_tag_at_two_sills_keeps_its_size():
    s = one([["Ref", "SO width", "SO height", "Sill height"], ["Q-01", "1110", "1200", "900"], ["Q-01", "1110", "1200", "1000"]])
    assert (s.width, s.height, s.sure) == (1.11, 1.2, True)


def test_a_width_by_height_with_words_we_do_not_know_is_a_question():
    s = one([["Ref", "Structural opening"], ["Q-01", "1110 x 2130 lintel bearing included"]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, False)
    assert not settle(read_rows([card("Reference: Q.01", "Structural opening trimmer: 1110 x 300")])["Q01"]).sure
    assert not settle(read_rows([card("Reference: Q.01", "Structural opening ≈ 1110 x 1870")])["Q01"]).sure


def test_a_word_of_doubt_or_status_is_asked_about_once():
    for said in ("TBC", "existing"):
        r = read_rows([card("Reference: Q.01", f"Structural opening: 1110 x 1870 {said}")])["Q01"]
        assert len(settle(r).doubts) + len(r.status) == 1
    s = one([["Ref", "Structural opening width ≈", "Height"], ["Q-01", "1110", "2130"]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, False)


def test_a_word_of_another_size_does_not_touch_the_opening_s():
    s = one([["Ref", "Structural opening", "Leaf size incl. lipping"], ["Q-01", "1110 x 2130", "930 x 2050"]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, True)


@pytest.mark.parametrize(("note", "sure"), [("Size TBC", False), ("Opening omitted", False), ("Shutter colour TBC", True), ("TBC", True)])
def test_a_doubt_in_the_notes_counts_when_it_speaks_of_the_size(note, sure):
    s = one([["Ref", "Structural opening", "Notes"], ["Q-01", "1110 x 2130", note]])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, sure)


@pytest.mark.parametrize("words", ["By others", "Size TBC", "to suit structural opening"])
def test_a_row_of_words_only_is_a_row_and_no_heading(words):
    r = read_rows([table([["Ref", "Structural opening", "Notes"], ["Q-01", "1110 x 2130", ""], ["Q-02", "", words], ["Q-03", "1210 x 2130", ""]])])
    assert set(r) == {"Q01", "Q02", "Q03"} and not settle(r["Q02"]).sure and (settle(r["Q03"]).width, settle(r["Q03"]).sure) == (1.21, True)


SPLIT, PAIRED = ["Ref", "SO width", "SO height", "Notes"], ["Ref", "Structural opening", "Notes"]


@pytest.mark.parametrize(("heads", "row", "under"), [
    (PAIRED, ["1110 x 2130", ""], ["", "1210 x 2130", ""]),                       # a pair
    (SPLIT, ["1110", "2130", ""], ["", "1210", "2130", ""]),                      # its sides in two columns
    (SPLIT, ["1110", "2130", ""], ["", "1210", "", ""]),                          # one side only
    (PAIRED, ["1110 x 2130", ""], ["", "", "see detail"]),                        # a note
    (PAIRED, ["1110 x 2130", ""], ["", "", "to suit structural opening"]),        # a note with a heading's words in it
    (PAIRED, ["1110 x 2130", ""], ["pair", "", ""]),                              # words where the tag would stand
])
def test_any_line_under_a_row_with_no_tag_of_its_own_is_asked_about(heads, row, under):
    r = read_rows([table([heads, ["Q-00", *row], ["Q-01", *row], under, ["Q-02", *row]])])
    s = settle(r["Q01"])
    assert (s.width, s.height, s.sure) == (1.11, 2.13, False) and " ".join(" ".join(under).split()) in s.doubts[0]
    assert [settle(r[k]) for k in ("Q00", "Q02")] == [Size(1.11, 2.13, True)] * 2           # the rows above and below it are whole


def test_a_second_line_with_no_tag_is_the_same_row_s_too():
    s = one([PAIRED, ["Q-01", "1110 x 2130", ""], ["", "", "one"], ["", "", "two"]])
    assert not s.sure and len(s.doubts) == 2


def test_an_empty_line_and_a_heading_printed_again_are_no_question():
    for between in (["", "", ""], PAIRED):
        r = read_rows([table([PAIRED, ["Q-01", "1110 x 2130", ""], between, ["Q-02", "1210 x 2130", ""]])])
        assert all(settle(x).sure for x in r.values()) and len(r) == 2


@pytest.mark.parametrize(("cell", "tags"), [("Q-01 & Q-02", {"Q01", "Q02"}), ("Q-01 to Q-03", {"Q01", "Q02", "Q03"}), ("Q-01 (existing)", {"Q01"})])
def test_a_row_for_more_than_one_tag_or_with_a_word_after_it_is_every_tag_s(cell, tags):
    r = read_rows([table([["Ref", "Structural opening"], [cell, "1110 x 2130"]])])
    assert set(r) == tags and all(settle(x).sure for x in r.values()) and bool(r["Q01"].status) == ("existing" in cell)


def test_a_row_that_says_existing_says_so():
    assert read_rows([table([["Ref", "Structural opening", "Notes"], ["Q-01", "1110 x 2130", "Existing retained"]])])["Q01"].status == ("Existing retained",)


def test_a_note_s_own_size_is_not_the_opening_s():
    assert one([["Ref", "Structural opening", "Notes"], ["Q-01", "1110 x 2130", "Panel 300 x 400"]]).sure


def card(*lines, x=10.0):
    words, y = [], 10.0
    for ln in lines:
        at = x
        for w in ln.split():
            words.append((w, (at, y, at + len(w), y + 2)))
            at += len(w) + 0.8
        y += 5
    return words, []


def test_a_card_gives_its_size_to_every_tag_and_range_it_names():
    r = read_rows([card("Reference: Q.01, Q.03-Q.05 & Q.09", "Location: hall", "Structural opening: 1110mm wide x 1870mm high")])
    assert set(r) == {"Q01", "Q03", "Q04", "Q05", "Q09"} and settle(r["Q04"]) == settle(r["Q01"])
    assert (settle(r["Q04"]).width, settle(r["Q04"]).height, settle(r["Q04"]).sure) == (1.11, 1.87, True)


@pytest.mark.parametrize("lines", [("Reference: Q.01", "Existing window retained"), ("Reference: Q.01 - existing",), ("Reference: Q.01 (Existing)", "Location: hall"),
                                   ("Reference: Q.01", "Opening to be bricked", "up")])
def test_a_card_that_says_existing_and_prints_no_size_keeps_the_word(lines):
    r = read_rows([card(*lines)])["Q01"]
    assert len(r.status) == 1 and not r.sizes and settle(r).width is None


def test_a_card_whose_size_is_not_read_still_names_its_tags():
    r = read_rows([card("Reference: Q.07", "Structural opening width: 1110", "Height: 1870")])
    assert set(r) == {"Q07"} and not settle(r["Q07"]).sure
    assert read_rows([card("Number: A100", "Checked by JB")]) == {}


def test_a_line_under_the_card_s_box_is_not_the_card_s():
    words, _ = card("Reference: Q.01", "Location: hall", "Structural opening: 1110 x 1870", "Structural opening: 900 x 900")
    assert settle(read_rows([(words, [((8, 9), (8, 23))])])["Q01"]).sure
    assert settle(read_rows([(words, [((8, 9), (8, 29))])])["Q01"]).width is None


def test_a_card_with_no_box_ends_at_a_gap():
    first, _ = card("Reference: Q.01", "Structural opening: 1110 x 1870")
    far = [(t, (b[0], b[1] + 40, b[2], b[3] + 40)) for t, b in card("Structural opening: 900 x 900")[0]]
    assert settle(read_rows([([*first, *far], [])])["Q01"]).sure


def test_the_words_that_say_which_side_are_the_words_file_s():
    assert set(WORDS["high"]) == HIGH and set(WORDS["wide"]) == WIDE
    for w in WORDS["high"]:
        assert settle(read_rows([card("Ref: Q.01", f"Opening 1870 {w} x 1110")])["Q01"]).width == 1.11


def test_a_size_to_be_confirmed_is_assumed_and_a_colour_to_be_confirmed_is_not():
    first = "Reference: Q.01"
    assert not settle(read_rows([card(first, "Structural opening: 1110 x 1870 TBC")])["Q01"]).sure
    assert not settle(read_rows([card(first, "Structural opening: 1110 x 1870", "Size TBC")])["Q01"]).sure
    assert settle(read_rows([card(first, "Structural opening: 1110 x 1870", "Shutter colour TBC")])["Q01"]).sure


def test_a_height_said_first_is_turned():
    assert settle(read_rows([card("Ref: Q.01", "Opening 1870 high x 1110 wide")])["Q01"]).width == 1.11


@pytest.mark.parametrize(("drawn", "sure"), [((1.2, 1.2), True), ((0.8, 1.05), True), ((1.5, 1.6), False), ((0.6, 0.8), False)])
def test_a_printed_width_far_off_the_drawn_one_is_a_question(drawn, sure):
    assert settle(Row("Q1", (Said("hole", 1.11, 2.1),)), drawn).sure is sure


def test_what_is_offered_never_makes_a_height_up():
    wide, high = values(None, 1.2, "Q5", "Q1", "Q1")
    assert (wide.number, wide.basis, high.number, high.basis, high.question) == (1.2, Basis.SCALED, None, Basis.MISSING, "Q5")
    wide, high = values(settle(Row("Q1", (Said("frame", 1.11, 2.1),))), 1.2, "Q5", "Q1", "Q1")
    assert (wide.basis, high.basis, wide.question) == (Basis.ASSUMED, Basis.ASSUMED, "Q5")
    wide, _ = values(settle(Row("Q1", (Said("hole", 1.11, 2.1),))), 1.2, None, "Q1", "Q1")
    assert (wide.number, wide.basis) == (1.11, Basis.SCHEDULE)


# ---- a page's words (needs PyMuPDF) ------------------------------------------------------------------------------

@pytest.mark.bim
@pytest.mark.parametrize("turned", [0, 90])
def test_words_are_read_along_their_own_line_and_placed_as_displayed(tmp_path, turned):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.job.opening_sheet import MM, read_printed
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=300)
    page.insert_text((50, 100), "1 Q-07", fontsize=10)
    page.insert_text((200, 150), "Q-08", fontsize=10, rotate=90)
    page.set_rotation(turned)
    doc.save(tmp_path / "drawn.pdf")
    got = {w.text: w for w in read_printed(tmp_path / "drawn.pdf")}
    assert set(got) == {"1", "Q-07", "Q-08"} and [got[t].way for t in ("Q-07", "Q-08")] == [0, 3]
    assert got["Q-07"].high == pytest.approx(got["Q-08"].high, abs=0.01) and 2 < got["Q-07"].high < 6
    assert {t.mark for t in tags_on(list(got.values()))} == {"1 Q-07", "Q-08"}
    x, y = (v / MM for v in got["Q-08"].at)
    if turned:                                        # as displayed, the page turned a quarter to the right: x is its height less y
        x, y = y, 300 - x
    assert 190 < x < 202 and 125 < y < 151


# ---- the run's last step -----------------------------------------------------------------------------------------

def floor(folder, storey, held, unseen):
    folder.mkdir()
    line = [{"mark": m, "why": []} for m in held]
    (folder / "openings.json").write_text(json.dumps({"storey": storey, "openings": line, "not_held": [], "loose_tags": [], "rows_seen_on_no_plan_here": unseen, "marks_seen": held}))
    return folder


def test_a_schedule_row_on_no_plan_read_is_asked_by_name(tmp_path):
    pytest.importorskip("pymupdf")                                                      # the script imports it
    here = str(Path(__file__).parents[1])
    folders = [floor(tmp_path / "g", "ground", ["Q-01"], ["Q-02", "Q-07"]), floor(tmp_path / "f", "first", ["Q-02"], ["Q-01", "Q-07"])]
    for _ in range(2):                                                                  # run again, it says the same once
        subprocess.run([sys.executable, f"{here}/proto/w1232/openings.py", "--storeys", *map(str, folders)], check=True, capture_output=True, cwd=here)
    for f in folders:
        r = json.loads((f / "openings.json").read_text())
        assert r["rows_on_no_plan"] == ["Q-07"] and len(r["job_questions"]) == 1
        assert "Q-07" in r["job_questions"][0] and "ground, first" in r["job_questions"][0] and "Q-01" not in r["job_questions"][0]


# ---- the whole step on a drawn plan ----------------------------------------------------------------------------------

K = 0.05                                                                               # a sheet at 1:50: metres to a paper mm


def drawn_pdf(path, lines=(), words=(), size=(900, 700)):
    """Lines and words given in paper mm, y down, on one page."""
    pymupdf = pytest.importorskip("pymupdf")
    page, pt = (pdf := pymupdf.open()).new_page(width=size[0], height=size[1]), 72 / 25.4
    for a, b in lines:
        page.draw_line([v * pt for v in a], [v * pt for v in b], width=0.3)
    for text, (x, y) in words:
        page.insert_text((x * pt, y * pt), text, fontsize=7)
    pdf.save(path)
    return str(path)


def test_the_whole_step_on_a_drawn_plan(tmp_path):
    """A level outside wall, 10 m: two windows with a 150 mm pier between them, a door marked "blocked up"; a tag again on the far side of the house; a schedule
    with a sill column and a row for an opening no plan shows; two codes the AI cannot tell, one at a window and one at no opening."""
    faces = [((2, y), (12, y)) for y in (-5, -5.3)]
    jambs_at = (3, 3.6, 3.75, 4.9, 7, 8.2, 9.5, 10.5, 11, 11.6)
    lines = [*faces, *(((x, -5), (x, -5.3)) for x in jambs_at)]
    words = [("Q-01", (3.1, -4.6)), ("Q-02", (4.1, -4.6)), ("Q-03", (7.4, -4.6)), ("blocked up", (7.3, -4.3)), ("Q-01", (3.1, -12)), ("Q-04", (9.8, -2.4)), ("Q-05", (11.1, -4.6)), ("Q-08", (6, -9))]

    def paper(p):
        return p[0] / K, -p[1] / K
    plan = drawn_pdf(tmp_path / "plan.pdf", [tuple(map(paper, ln)) for ln in lines], [(t, paper(p)) for t, p in words])
    rows = [["Ref", "SO width", "SO height", "Sill height"], ["Q-01", "600", "1200", "900"], ["Q-02", "1150", "1200", "150"], ["Q-03", "1200", "2130", "0"], ["Q-09", "900", "2130", "0"], ["Q-04", "1000", "1200", "900"], ["Q-05", "600", "1200", "900"]]
    cells = [(cell, (22 + 30 * c, 25 + 6 * r)) for r, row in enumerate(rows) for c, cell in enumerate(row)]
    grid = [((20, 21 + 6 * r), (140, 21 + 6 * r)) for r in range(8)] + [((20 + 30 * c, 21), (20 + 30 * c, 63)) for c in range(5)]
    sheet = drawn_pdf(tmp_path / "schedule.pdf", grid, cells)

    def put(name, what):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(json.dumps(what))
        return str(tmp_path / name)
    config = put("config.json", {"plan": plan, "plan_number": "made up", "storey": "ground", "plan_box_mm": [20, 60, 280, 250]})
    put("run/found.json", {"scale": 50})
    put("run/answers.json", {"walls": {"W1": {"face_a": faces[0], "face_b": faces[1], "external": True, "status": None}}})
    kinds = ["wall", "window", "window", "wall", "outside door", "wall", "window", "wall", "window", "wall"]       # the pier is no place
    put("out/openings_said.json", {"K": {f"K{n}": {"what": w} for n, w in enumerate(kinds, 1)}, "T": {f"T{n}": {"what": "window or outside door" if n < 6 else "cannot tell"} for n in range(1, 8)}})
    run = [sys.executable, str(Path(__file__).parents[1] / "proto/w1232/openings.py")]
    for more in ([config, str(tmp_path / "run"), put("sheets.json", {"schedules": [sheet]}), str(tmp_path / "out"), "--saved"], ["--storeys", str(tmp_path / "out")]):
        done = subprocess.run([*run, *more], capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
    r = json.loads((tmp_path / "out/openings.json").read_text())
    held = {x["mark"]: x for x in r["openings"]}
    assert {m: (x["width"], x["height"]) for m, x in held.items() if m in ("Q-01", "Q-02")} == {"Q-01": ([0.6, "schedule"], [1.2, "schedule"]), "Q-02": ([1.15, "schedule"], [1.2, "schedule"])}
    assert held["Q-01"]["why"] == held["Q-02"]["why"] == [] and ["blocked up" in w for w in held["Q-03"]["why"]] == [True]
    assert held["Q-04"]["width"] == [1.0, "assumed"] and len(held["Q-04"]["why"]) == 1                    # its tag stands 2.6 m out
    assert [(x["mark"], x["again"]) for x in r["loose_tags"]] == [("Q-01", True)] and not r["not_held"]
    assert held["Q-05"]["width"] == [0.6, "assumed"] and len(held["Q-05"]["why"]) == 1 and "Q-05" in held["Q-05"]["why"][0]
    assert ["Q-08" in q for q in r["storey_questions"]] == [True]                                        # asked about, counted as nothing
    assert r["rows_on_no_plan"] == ["Q-09"] and "Q-09" in r["job_questions"][0]
