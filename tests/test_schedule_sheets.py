"""W1.415: code lists the sheets that print sizes, and the drawn width picks between two (design: architecture/design/bim-reader-job.md,
"Which sheets print the sizes"). Every table here is made up."""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from bim.reader.job.door_schedule import Row as Door
from bim.reader.job.opening_schedule import Row, Said, read_rows, settle
from bim.reader.job.schedule_sheets import (
    Page,
    Sheet,
    by_file,
    find,
    one_of_each,
    other_sizes,
    pick,
    pick_door,
    read_sheet,
)
from tests.test_outside_openings import drawn_pdf, table

HEAD = ["Ref", "Structural opening"]
ONE = [HEAD, ["Q-01", "1110 x 2130"], ["Q-02", "900 x 1200"]]


def page(rows=None, file="a.pdf", number=1, says=""):
    words, rules = table(rows) if rows else ([], [])
    at = 200.0
    for line in filter(None, says.split("\n")):
        x = 0.0
        for w in line.split():
            words.append((w, (x, at, x + 2 * len(w), at + 3)))
            x += 2 * len(w) + 1
        at += 20
    return Page(file, number, tuple(words), tuple(rules))


def sheet(name, size, says=""):
    return find([page([HEAD, ["Q-01", size]], file=name, says=says)], {"Q01"}).sheets[0]


def names(found):
    return [s.name for s in found.sheets]


# ---- which pages ------------------------------------------------------------------------------------------------

def test_a_table_of_sizes_is_found_wherever_it_is_printed():
    got = find([page(says="Elevations"), page(ONE, number=2, says="Elevations"), page(says="Notes", number=3)], {"Q01"})
    assert names(got) == ["a.pdf, page 2"] and (got.looked, got.no_words) == (3, 0) and set(got.sheets[0].rows) == {"Q01", "Q02"}


def test_nothing_found_says_on_how_many_pages_and_how_many_were_not_read():
    got = find([page(says="Notes"), page(number=2)], {"Q01"})
    assert got.said() == ["no schedule found on 2 pages; 1 of them has no words and was not read (a.pdf, page 2)"]


def test_a_table_whose_tags_are_on_no_plan_is_named_and_not_taken():
    got = find([page(ONE), page(ONE, "set.pdf", 7)], {"Z09"})
    assert not got.sheets and got.not_ours == ((("a.pdf, page 1", "set.pdf, page 7"), ("Q-01", "Q-02")),)
    assert any("a.pdf, page 1" in s and "is a plan missing" in s for s in got.said())


def test_a_table_of_tags_with_no_size_is_no_schedule():
    got = find([page([["Ref", "Finish"], ["Q-01", "Paint"]])], {"Q01"})
    assert not got.sheets and not got.not_ours


ROOMS = [["Room ref", "Name", "Dimensions"], ["R1", "Kitchen", "3500 x 4200"], ["R2", "Hall", "1200 x 4100"]]
NO_SCHEDULE = {                                                         # name: the table, what is printed above it
    "rooms": (ROOMS, ""), "rooms, by their sides": ([["Room no", "Name", "Width", "Height"], ["R1", "Kitchen", "3500", "2400"]], ""), "rooms, told by the title": ([["Ref", "Size"], ["R1", "3500 x 4200"]], "Room schedule"),
    "finishes": ([["Ref", "Finish", "Tile size"], ["R1", "Porcelain", "600 x 600"]], ""), "finishes, told by the title": ([["Ref", "Finish", "Size"], ["R1", "Porcelain", "600 x 600"]], "Floor finishes schedule"),
    "finishes, no size": ([["Ref", "Finish"], ["R1", "Tiles 600 x 600"]], "Finishes"), "revisions": ([["Rev", "Date", "Description"], ["R1", "12.03", "Door Q-01 now 900 x 2100"]], "Revisions"),
    "revisions, by size": ([["Rev", "Size"], ["R1", "900 x 2100"]], "Revisions"), "radiators": ([["Ref", "Radiator size"], ["R1", "600 x 1200"]], "")}


def under(rows, title, number=1, x0=0.0):
    """A page with a table and a line of words above it."""
    words, rules = table(rows, x0=x0)
    line = [(w, (x0 + 1 + 20 * n, -5, x0 + 18 + 20 * n, -3)) for n, w in enumerate(title.split())]
    return Page("a.pdf", number, (*words, *line), tuple(rules))


@pytest.mark.parametrize("name", NO_SCHEDULE)
def test_a_table_of_something_else_is_not_taken_though_its_tags_stand_on_the_plan(name):
    rows, title = NO_SCHEDULE[name]
    got = find([under(rows, title)], {"R1", "R2", "Q01"})
    assert not got.sheets and not got.doors
    assert got.said()[0] == "no schedule found on 1 page"


def test_a_table_of_something_else_that_prints_sizes_is_named():
    assert any("a.pdf, page 1" in s and "R1" in s and "something else" in s for s in find([under(ROOMS, "")], {"R1"}).said())


@pytest.mark.parametrize(("rows", "title"), [
    ([["Room", "Ref", "Size"], ["Bed 1", "Q-01", "900 x 1200"], ["Bed 2", "Q-02", "600 x 1200"]], ""), ([["Room", "Tag", "Width", "Height"], ["Bed 1", "Q-01", "900", "1200"]], "Bed 1"),
    (ONE, ""), (ONE, "Windows"), (ONE, "Schedule, revision C"), (ONE, "Living room windows"), ([["Ref", "Room", "Finish", "Size"], ["Q-01", "Kitchen", "White", "900 x 1200"]], ""),
    ([["Window ref", "Size", "Lintel size"], ["Q-01", "900 x 1200", "1200 x 215"]], "Finishes"), ([["Ref", "Structural opening", "Tile size"], ["Q-01", "900 x 1200", "300 x 600"]], "Window finishes schedule")])
def test_a_schedule_with_a_word_of_rooms_or_finishes_in_it_is_still_taken(rows, title):
    assert names(find([under(rows, title)], {"Q01"})) == ["a.pdf, page 1"]


def test_a_schedule_beside_a_table_of_rooms_is_taken_and_the_rooms_are_not():
    (a, b), (c, d) = table(ONE), table(ROOMS, x0=100.0)
    got = find([Page("a.pdf", 1, (*a, *c), (*b, *d))], {"Q01", "R1"})
    assert set(got.sheets[0].rows) == {"Q01", "Q02"}
    assert set(read_sheet(Page("a.pdf", 1, (*a, *c), (*b, *d))).rows) == {"Q01", "Q02", "R1", "R2"}                 # a sheet given by hand is read as before


def test_the_same_sheet_in_a_joined_set_is_one_sheet_with_both_places():
    got = find([page(ONE), page(ONE, "set.pdf", 7)], {"Q01"})
    assert names(got) == ["a.pdf, page 1"] and got.sheets[0].copies == (("set.pdf", 7),)


@pytest.mark.parametrize(("rows", "says"), [([HEAD, ["Q-01", "TBC"]], "TBC"), ([HEAD, ["Q-01", "1110 by site"]], "not read"), ([[*HEAD, "Notes"], ["Q-01", "", "Existing"]], "")])
def test_a_page_with_a_doubt_or_a_status_and_no_size_is_no_schedule_sheet_and_is_not_lost(rows, says):
    got = find([page(ONE), page([*rows, ["Z-09", "TBC", *[""] * (len(rows[0]) - 2)]], "b.pdf")], {"Q01"})
    assert names(got) == ["a.pdf, page 1"] and [(s.name, set(s.rows)) for s in got.doubted] == [("b.pdf, page 1", {"Q01"})]
    assert any("b.pdf, page 1" in x and "Q-01" in x and "no size" in x for x in got.said())
    size = pick("Q01", [*got.sheets, *got.doubted], (1.1, 1.12)).row
    assert any("b.pdf" in d and says in d for d in size.doubts) if says else size.status == ("Existing",)


def test_a_page_that_prints_one_side_under_words_not_known_is_not_lost():
    got = find([page(ONE), page([["Ref", "S.O. width nib"], ["Q-01", "1500"], ["Z-09", "900"]], "b.pdf")], {"Q01"})
    assert names(got) == ["a.pdf, page 1"] and [set(s.rows) for s in got.doubted] == [{"Q01"}]
    assert any("b.pdf" in d for d in pick("Q01", [*got.sheets, *got.doubted], (1.1, 1.12)).row.doubts)


def test_a_file_nobody_may_open_is_not_read_from_a_list_by_hand_either(tmp_path, capsys):
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parents[1] / "proto/w1232"))
    from schedules import by_hand, sheets_of
    (tmp_path / "shut.pdf").write_text("no pdf at all: to open it would fail")
    (tmp_path / "never_open.txt").write_text("shut.pdf")
    (tmp_path / "found.json").write_text("{}")
    assert by_hand({"schedules": [str(tmp_path / "shut.pdf")]}) == {} and "shut.pdf" in capsys.readouterr().out
    assert sheets_of({"schedules": [str(tmp_path / "shut.pdf")], "found": str(tmp_path / "found.json")}) == [] and "shut.pdf" in capsys.readouterr().out


def test_one_other_size_and_it_is_another_sheet():
    assert len(find([page(ONE), page([HEAD, ["Q-01", "1110 x 2130"], ["Q-02", "900 x 1250"]], "b.pdf")], {"Q01"}).sheets) == 2


def test_the_same_sizes_with_another_word_of_status_are_two_sheets():
    assert len(find([page(ONE), page([[*HEAD, "Notes"], [*ONE[1], "Existing"], [*ONE[2], ""]], "b.pdf")], {"Q01"}).sheets) == 2


# ---- prices -------------------------------------------------------------------------------------------------------

def test_a_page_that_prints_a_price_is_named_and_left_out_and_the_amount_is_not_said():
    got = find([page(ONE, says="Total £ 123.45")], {"Q01"})
    assert not got.sheets and got.priced == ("a.pdf, page 1",) and "1 page left out" in " ".join(got.said()) and "123" not in " ".join(got.said())


def test_a_quotation_with_no_pound_beside_an_amount_gives_no_size():
    got = find([page(says="Quotation"), page([[*HEAD, "Price"], [*ONE[1], "450.00"]], number=2), page(ONE, "b.pdf")], {"Q01"})
    assert names(got) == ["b.pdf, page 1"] and got.priced == ("a.pdf, page 1", "a.pdf, page 2")


@pytest.mark.parametrize("head", ["Price (£)", "Total GBP"])
def test_a_pound_in_a_heading_is_a_price(head):
    assert not find([page([[*HEAD, head], [*ONE[1], "450.00"]])], {"Q01"}).sheets


def test_no_page_of_a_quotation_gives_a_size():
    got = find([page(says="Quotation\nTotal £123.45"), page(ONE, number=2), page(ONE, "b.pdf")], {"Q01"})
    assert names(got) == ["b.pdf, page 1"] and got.priced == ("a.pdf, page 1", "a.pdf, page 2")


def test_a_price_elsewhere_in_a_joined_set_does_not_lose_its_schedule():
    assert names(find([page(says="Insurance £5,000,000"), page(ONE, number=2)], {"Q01"})) == ["a.pdf, page 2"]


@pytest.mark.parametrize("says", ["Ironmongery: see the quote by the maker", "Refer to the supplier's quotation", "Hinges as quote from the maker", "To quote for all works on this sheet"])
def test_a_note_that_names_a_quote_does_not_make_the_file_one(says):
    got = find([page(says=says + "\nLever £12.50"), page(ONE, number=2)], {"Q01"})
    assert names(got) == ["a.pdf, page 2"] and got.priced == ("a.pdf, page 1",)


@pytest.mark.parametrize("says", ["Quotation", "Quote No. 1234", "Sales quotation 77", "Quotation for new windows and doors", "Our quote for windows", "QUOTATION REF: A1"])
def test_a_heading_makes_the_file_a_quotation(says):
    assert not find([page(says=says + "\nTotal £12.50"), page(ONE, number=2)], {"Q01"}).sheets


def test_a_quotation_may_print_its_heading_and_its_total_on_two_pages():
    got = find([page(says="Quotation"), page(ONE, number=2), page(number=3, says="Total £900.00")], {"Q01"})
    assert not got.sheets and len(got.priced) == 3


def lines(*of, file="a.pdf", number=1, rows=None):
    """A page of lines, each (text, x, y, height), and a table."""
    words, rules = table(rows) if rows else ([], [])
    for text, x, y, high in of:
        for w in text.split():
            words.append((w, (x, y, x + 0.6 * high * len(w), y + high)))
            x += 0.6 * high * (len(w) + 1)
    return Page(file, number, tuple(words), tuple(rules))


@pytest.mark.parametrize("number", [1, 2])
def test_a_schedule_that_refers_to_a_quote_in_a_narrow_cell_is_found(number):
    rows = [[*HEAD, "Glass U-value", "Notes"], [*ONE[1], "1.40", ""], [*ONE[2], "1.20", ""]]
    p = lines(("Refer to", 92, 6.5, 1.5), ("Acme Quote", 92, 9, 1.5), ("Drawing title", 0, 100, 3), rows=rows, number=number)
    got = find([*([page(ONE, says="Elevations")] if number == 2 else []), p], {"Q01"})
    assert ("a.pdf", number) in [x for s in got.sheets for x in s.places] and not got.left_out


@pytest.mark.parametrize("says", [("QUOTE", 50, 60, 3), ("QUOTE", 50, 21, 3), ("Acme quote 12", 10, 90, 3)])
def test_a_label_quote_on_a_drawing_shuts_nothing(says):
    many = [(f"+{n}.45 level", 10, 20 + 10 * n, 3) for n in range(8)]
    got = find([lines(("Elevations", 0, 15, 3), says, *many), page(ONE, number=2)], {"Q01"})
    assert names(got) == ["a.pdf, page 2"] and not got.left_out


@pytest.mark.parametrize("offer", [
    [("Quotation 77", 0, 10, 6), ("Total", 0, 80, 3), ("450.00", 60, 80, 3)], [("Our quote", 0, 30, 3), ("Unit price", 60, 40, 3), ("1,450.00", 60, 50, 3)],
    [("Our quote", 0, 30, 3), ("Total ex VAT", 0, 80, 3), ("1,250", 90, 80, 3)], [("Total \u00a3450", 0, 80, 3)],
    [("Our quote", 0, 30, 3), ("Total 450", 0, 80, 3)], [("Our quote", 0, 30, 3), ("Price", 60, 40, 3), ("450", 60, 50, 3)], [("Our quote", 0, 30, 3), ("Rate", 60, 40, 3), ("450.00", 60, 50, 3)]])
def test_a_quotation_inside_a_joined_set_is_left_out_alone(offer):
    got = find([page(says="Elevations"), lines(*offer, number=2, rows=None), page(ONE, number=3)], {"Q01"})
    assert names(got) == ["a.pdf, page 3"] and got.priced == ("a.pdf, page 2",)


@pytest.mark.parametrize(("head", "shut"), [("Total", True), ("Total (ex VAT)", True), ("Price", True), ("Total area", True), ("Sheet", False)])
def test_a_column_of_money_in_a_quotation_is_told_by_its_heading_whatever_side_its_amounts_stand_on(head, shut):
    words, rules = table([[*HEAD, head], *ONE[1:]])
    words += [("450.00", (82, 8, 89, 10)), ("1,450", (82, 14, 89, 16)), ("Our", (0, 40, 4, 43)), ("quote", (5, 40, 12, 43)), ("Elevations", (0, -20, 30, -17))]
    p = Page("a.pdf", 2, tuple(words), tuple(rules))
    assert bool(find([page(says="Elevations"), p], {"Q01"}).left_out) is shut


def an_offer(head, value, line, number=2):
    return replace(under([["Ref", "Size", head], ["Q-01", "1110 x 2130", value], ["", line, ""]], "Quotation 77"), number=number)


@pytest.mark.parametrize("head", ["Supply", "Value", "Sum"])
@pytest.mark.parametrize(("value", "line"), [("450.00", "Carriage 45.00"), ("450", "Carriage"), ("1,450", "Carriage"), ("", "Carriage 45.00"), ("450.00ea", "")])
def test_a_quotation_is_left_out_whatever_word_its_amounts_stand_by(head, value, line):
    """The fresh reader, 31 Dec 2026: the doubt quoted "Carriage 45.00" from a page nobody opened."""
    after = page([["Ref", "Size", head], ["Q-05", "900 x 900", "450"], ["", "Delivery 150.00", ""]], number=3)
    got = find([page(says="Elevations"), an_offer(head, value, line), after, page(ONE, number=4)], {"Q01", "Q05"})
    assert [x.page for x in got.left_out] == [2, 3] and [s.page for s in got.sheets] == [4]
    inside = find([page([["Quotation 77", "", ""], ["Ref", "Size", head], ["Q-01", "1110 x 2130", value], ["", line, ""]])], {"Q01"})
    assert [x.page for x in inside.left_out] == [1] and not inside.sheets


@pytest.mark.parametrize("head", ["Supply & glazing", "Per item", "Frame and glass", "Description", "Qty", "Notes"])
def test_an_amount_with_pence_under_any_heading_but_a_measure_s_shuts_a_quotation(head):
    got = find([page(says="Elevations"), an_offer(head, "450.00", ""), page(ONE, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2] and [s.page for s in got.sheets] == [3]


@pytest.mark.parametrize(("head", "value"), [("U-value", "1.40"), ("Qty", "2"), ("Fire rating", "30"), ("Thickness", "44"), ("Room", "Bed 1"), ("Notes", "Refer to X quote"), ("Sill height", "900"), ("Area m2", "12"), ("RAL colour", "7016"), ("Hinges and handles", "12"), ("Glass U-value", "1.20")])
def test_a_schedule_right_after_a_quotation_is_still_looked_at(head, value):
    clean = page([[*HEAD, head], [*ONE[1], value]], number=3)
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), clean], {"Q01"})
    assert [s.page for s in got.sheets] == [3] and [x.page for x in got.left_out] == [2]


@pytest.mark.parametrize("amount", ["450.00", "450.00ea", "450.50+VAT"])
def test_an_amount_alone_under_the_heading_of_the_sizes_shuts_a_quotation(amount):
    rows = [["Ref", "Size", "Qty"], ["Q-01", "1110 x 2130", "Oak"], ["", amount, ""]]
    got = find([page(says="Elevations"), replace(under(rows, "Quotation 77"), number=2), page(ONE, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2] and [s.page for s in got.sheets] == [3]


@pytest.mark.parametrize("head", ["Supply", "Area m2", "Glass", "Notes", "Qty"])
def test_pence_in_a_schedule_right_after_a_quotation_shut_it_whatever_it_says_of_its_sizes(head):
    for size in ("Structural opening", "Size", "Leaf"):
        got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page([["Ref", size, head], [*ONE[1], "45.00"]], number=3)], {"Q01"})
        assert [x.page for x in got.left_out] == [2, 3] and not got.sheets


@pytest.mark.parametrize("amount", ["4,500", "4,500.00", "4500.00"])
def test_an_amount_under_the_table_of_a_quotation_shuts_it_whatever_words_stand_before(amount):
    sheet = under([["Ref", "Size"], ["Q-01", "1110 x 2130"]], "Quotation 77")
    more = tuple((t, (10 * n, 300, 10 * n + 9, 303)) for n, t in enumerate(["Supply", "and", "fit", amount]))
    assert find([page(says="Elevations"), replace(sheet, words=sheet.words + more, number=2)], {"Q01"}).left_out


def test_a_title_inside_the_table_is_not_taken_for_its_headings():
    rows = [["Ref", "Size", "Supply"], ["Q-01", "1110 x 2130", "450"]]
    for title in (["", "", "Door frame"], ["", "Leaf", ""], ["Frame", "", "Oak"]):
        assert find([page(says="Elevations"), replace(under([title, *rows], "Quotation 77"), number=2)], {"Q01"}).left_out


@pytest.mark.parametrize("amount", ["45.00", "45", "45.00ea"])
@pytest.mark.parametrize("words", ["Door frame", "Frame size", "Width"])
def test_a_line_with_an_amount_is_never_taken_for_headings(words, amount):
    rows = [["Ref", "Size", "Supply"], ["Q-01", "1110 x 2130", "Oak"], ["", words, amount]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2, 3]


@pytest.mark.parametrize(("head", "is_out"), [("Leaf fixing kit", True), ("Frame supply", True), ("Leaf type", False), ("Frame finish", False), ("Door type", False)])
def test_a_whole_number_under_a_heading_with_leaf_or_frame_in_it_is_let_be_only_where_every_word_is_known(head, is_out):
    rows = [["Ref", "Size", head], ["Q-01", "1110 x 2130", "45"]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01"})
    assert (3 in [x.page for x in got.left_out]) == is_out


@pytest.mark.parametrize("amount", ["450", "450.00", "45"])
def test_a_heading_with_a_number_in_it_is_still_a_heading(amount):
    rows = [["Ref", "Size", "Fire FD 30", "Supply"], ["Q-01", "1110 x 2130", "", amount]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2, 3]
    assert find([page(says="Elevations"), replace(under(rows, "Quotation 77"), number=2)], {"Q01"}).left_out


@pytest.mark.parametrize("words", ["by others", "made to size", "2 x"])
def test_a_line_that_looks_like_headings_takes_none_away_from_the_rows_under_it(words):
    rows = [["Ref", "Size", "Supply"], ["Q-01", "1110 x 2130", "Oak"], ["", "Delivery", words], ["", "Fitting", "450"]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2, 3]
    assert find([page(says="Elevations"), replace(under(rows, "Quotation 77"), number=2)], {"Q01"}).left_out
    first = [rows[0], rows[2], rows[1], rows[3]]                       # right under the headings, too
    assert find([page(says="Elevations"), replace(under(first, "Quotation 77"), number=2)], {"Q01"}).left_out


def test_an_amount_between_two_rows_of_headings_after_a_quotation_shuts_the_page():
    rows = [["Ref", "Leaf", "Supply"], ["Q-01", "1110 x 2130", "450"], ["Ref", "Size", "Notes"], ["Q-02", "910 x 2130", "Oak"]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01", "Q02"})
    assert [x.page for x in got.left_out] == [2, 3]


def test_a_schedule_with_two_rows_of_headings_right_after_a_quotation_is_read():
    rows = [["Ref", "Structural opening", ""], ["", "Width", "Height"], ["Q-01", "1110", "2130"]]
    got = find([page(says="Elevations"), an_offer("Supply", "450.00", ""), page(rows, number=3)], {"Q01"})
    assert [x.page for x in got.left_out] == [2]


def test_levels_and_dates_after_a_quotation_shut_no_drawing():
    drawing = lines(("Elevations", 0, 0, 3), ("45.30", 0, 60, 3), ("Date 12.03", 40, 60, 3), number=3, rows=ONE)
    assert [s.page for s in find([page(says="Elevations"), an_offer("Supply", "450.00", ""), drawing], {"Q01"}).sheets] == [3]


def test_a_width_is_no_amount_whatever_else_its_heading_says():
    assert not find([page(says="Elevations"), page([["Ref", "Width of each leaf", "Net height"], ["D1", "826", "2040"]], number=2, says="Acme quote")], {"D1"}).left_out


def test_a_total_with_words_before_its_whole_amount_is_an_amount():
    p = page([*ONE, ["", "Total including delivery 450"]], number=2, says="Our quote")
    assert [x.page for x in find([page(says="Elevations"), p], {"Q01"}).left_out] == [2]


def test_a_title_in_the_table_overleaf_is_no_doubt_of_the_row_before():
    got = find([page(ONE), page([["Window schedule continued", ""], HEAD, ["Q-05", "1210 x 2130"]], number=2)], {"Q01", "Q05"})
    assert not got.sheets[0].rows["Q01"].doubts and not got.doubted
    assert got.sheets[1].rows["Q05"].sizes[0].width == 1.21 and all(not r.doubts for r in got.sheets[1].rows.values())


def test_a_quotation_over_several_pages_of_a_joined_set_is_left_out_whole_and_the_page_after_it_is_not():
    set_ = [page(says="Elevations"), under(ONE, "Our quote", 2), page([["Item", "Name"], ["Q-02", "Window"]], number=3), page(number=4, says="Total 2,900.00"), page([[*HEAD, "Amount"], [*ONE[1], "450"]], number=5), page(ONE, number=6)]
    got = find(set_, {"Q01"})
    assert [s.page for s in got.sheets] == [6] and [x.page for x in got.left_out] == [2, 3, 4, 5]
    first = lines(("Terms", 0, 0, 3), ("Our quote", 0, 90, 3), ("Total \u00a3450", 0, 120, 3), number=2)
    assert [x.page for x in find([set_[0], first, page([[*HEAD, "Amount"], [*ONE[1], "450"]], number=3)], {"Q01"}).left_out] == [2, 3]
    far = find([*set_[:2], page(number=3, says="Plan"), page(number=4, says="Plan"), page(number=5, says="Plan"), page(number=6, says="Total 2,900.00")], {"Q01"})
    assert [s.page for s in far.sheets] == [2] and not far.left_out


def test_a_real_quotation_with_amounts_and_no_pound_is_left_out_and_the_tags_it_sizes_are_named():
    offer = [[*HEAD, "Amount"], [*ONE[1], "450.00"], ["Z-09", "900 x 900", "99.00"]]
    got = find([page(says="Elevations"), replace(under(offer, "Quotation 77"), number=2), page(ONE, "b.pdf")], {"Q01"})
    assert names(got) == ["b.pdf, page 1"] and [(x.name, x.tags) for x in got.left_out] == [("a.pdf, page 2", ("Q-01",))]
    (said,) = [x for x in got.said() if "Q-01" in x]
    assert "a.pdf, page 2" in said and "quotation" in said and "we do not read it; its sizes stay a question" in said and "450" not in " ".join(got.said())


def test_a_price_under_its_heading_with_no_pound_is_a_price_and_a_unit_behind_a_number_changes_nothing():
    assert find([page([[*HEAD, "Price"], [*ONE[1], "450.00"]])], {"Q01"}).priced == ("a.pdf, page 1",)
    assert find([lines(("Elevations", 0, 0, 3), ("Acme quote", 0, 90, 3), ("Total", 0, 80, 3), ("12.50 m2", 60, 80, 3))], {"Q01"}).left_out


@pytest.mark.parametrize("says", [("Cost plan by others see drawing for the level of 45.30", 0, 80, 3), ("Cost", 6, 0, 3)])
def test_the_word_cost_in_a_note_makes_no_number_far_from_it_or_outside_its_table_a_price(says):
    assert not find([lines(says, ("Level 2,100", 0, 120, 3), rows=None)], {"Q01"}).left_out


def test_what_goes_on_from_a_page_left_out_is_left_out_too_and_named():
    got = find([page([[*HEAD, "Price"], [*ONE[1], "450"], [*ONE[2], "\u00a350"]]), page([["Q-05", "1210 x 2130", "300"]], number=2)], {"Q01", "Q05"})
    assert not got.sheets and [(x.page, x.tags) for x in got.left_out] == [(1, ("Q-01",)), (2, ("Q-05",))] and "goes on from a page left out" in got.left_out[1].why


@pytest.mark.parametrize("amount", ["1,457", "1,457.00", "457.00", "TBC 1,457.00", "457.00ea"])
@pytest.mark.parametrize(("head", "row", "more"), [(["Ref", "Structural opening"], ["Q-01", "1110 x 2130"], ["Q-05", "900 x 1200"]), (["Door no", "Leaf size"], ["101", "826 x 2040"], ["103", "726 x 2040"])])
def test_an_amount_overleaf_under_a_price_headed_on_the_page_before_shuts_the_page(head, row, more, amount):
    """Developer 1, 31 Dec 2026: each page was looked at alone, and the second was read as sure."""
    pages = [page([[*head, "Price"], [*row, "457"]]), page([[*more, amount]], number=2), page([[more[0].replace("5", "6").replace("3", "4"), more[1], ""]], number=3)]
    got = find(pages, {"Q01", "Q05", "Q06"}, ON_PLAN)
    assert [x.page for x in got.left_out] == [2, 3] and "a price is printed" in got.left_out[0].why and "457" not in repr((got.said(), got.sheets, got.doubted))
    pages[0] = page([[*head, "Notes"], [*row, "457"]])
    assert not find(pages[:1] + [page([[*more, "Oak"]], number=2)], {"Q01", "Q05"}, ON_PLAN).left_out


@pytest.mark.parametrize("head", ["Net area (m2)", "Total area", "Price inc. cill", "Price per m2", "Cost of width", "Total"])
def test_nothing_lets_a_page_back_in_that_prints_an_amount_under_a_word_of_money_overleaf(head):
    """"Net area" 1.08 is no price. The page is left out all the same, and told: every exception here let a price through."""
    for value in ("1,457.00", "1.08", "1.08 m2"):
        got = find([page([[*HEAD, head], [*ONE[1], "457"]]), page([["Q-05", "900 x 1200", value]], number=2)], {"Q01", "Q05"})
        assert [x.page for x in got.left_out] == [2] and got.left_out[0].tags == ("Q-05",)


@pytest.mark.parametrize("first", [["Window ref", "Frame size", "Glazing"], ["", "Width", "Height"], ["", "Size", "Width"]])
def test_a_page_on_the_same_grid_as_a_priced_door_schedule_before_it_is_left_out_and_told(first):
    """The first is a schedule of its own (P1279); the others name no column of tags, so 457 under "Width" may be the price of page 1. Code does not tell, so all are left out."""
    doors = page([["Door ref", "Leaf size", "Price"], ["D1", "826 x 2040", "\u00a3457"]])
    more = ["Q-05", "900 x 1200", "Clear"] if first[0] else ["D5", "726 x 2040", "457"]
    got = find([doors, page([first, more], number=2)], {"D1", "D5", "Q05"})
    assert [x.page for x in got.left_out] == [1, 2] and got.left_out[1].tags and not (got.sheets or got.doubted)


def test_a_table_with_all_its_headings_on_the_page_after_a_priced_one_is_read():
    doors = page([["Door ref", "Leaf size", "Price"], ["D1", "826 x 2040", "\u00a3457"]])
    got = find([doors, page([["Door ref", "Leaf size", "Fire"], ["D5", "726 x 2040", "FD30"]], number=2)], {"D1", "D5"})
    assert [x.page for x in got.left_out] == [1] and [s.page for s in got.sheets] == [2]


def test_the_pages_left_out_are_named_together_by_file_and_reason():
    got = find([*(page(says="Total \u00a35", number=n) for n in (1, 2, 3, 5)), *(page(file="b.pdf", number=n) for n in (1, 2))], {"Q01"})
    assert got.said() == ["no schedule found on 6 pages; 2 of them have no words and were not read (b.pdf, pages 1, 2)", "4 pages left out, as a price is printed there: a.pdf, pages 1 to 3, 5"]


# ---- a table that goes on overleaf ----------------------------------------------------------------------------------

DOORS = [["Door ref", "Leaf width", "Leaf height"], ["D1", "826", "2040"]]


@pytest.mark.parametrize("rows", [ONE, DOORS])
def test_a_schedule_that_goes_on_overleaf_without_its_headings_is_read(rows):
    n = len(rows[0])
    more = [["D-05", "926", "2040"][:n] if n == 3 else ["Q-05", "1210 x 2130"], ["D-06", "726", "2040"][:n] if n == 3 else ["Q-06", "600 x 1200"]]
    ours = {"D05", "Q05"}
    got = find([page(rows), page(more, number=2), page(more[:1], number=3)], {*ours, "Q01", "D1"})
    assert [(s.page, s.after) for s in got.sheets] == [(1, ()), (2, (1,)), (3, (1, 2))]
    s = got.sheets[1]
    assert any(r.sizes for k, r in s.rows.items() if k in ours) and not got.headless


@pytest.mark.parametrize("why", ["other columns", "a title of its own", "headings we do not know"])
def test_rows_overleaf_that_nothing_names_are_said_and_not_read(why):
    more = [["Q-05", "1210 x 2130"], ["Z-07", "900 x 900"]]
    p = {"other columns": lambda: Page("a.pdf", 2, *map(tuple, table(more, wide=41.0))), "a title of its own": lambda: under(more, "Rooflights", 2),
         "headings we do not know": lambda: page([["Mark-up", "Extent"], *more], number=2)}[why]()
    got = find([page(ONE), p], {"Q01", "Q05"})
    assert [s.page for s in got.sheets] == [1] and got.headless == (("a.pdf, page 2", ("Q-05",)),)
    assert any("a.pdf, page 2" in x and "Q-05" in x and "not read" in x for x in got.said())


def test_a_table_of_something_else_goes_on_overleaf_as_that():
    got = find([under(ROOMS, ""), page([["R7", "Bath", "1500 x 2100"]], number=2)], {"R1", "R7"})
    assert not got.sheets and not got.headless and [t for _, t in got.something_else] == [("R1",), ("R7",)]


@pytest.mark.parametrize(("line", "more"), [(["", "TBC"], True), (["", "TBC"], False), (["by site", "to be confirmed"], True)])
def test_a_doubt_that_wraps_onto_the_next_page_goes_with_the_last_row(line, more):
    got = find([page(ONE), page([line, *([["Q-05", "1210 x 2130"]] if more else [])], number=2)], {"Q01", "Q02", "Q05"})
    size = pick("Q02", [*got.sheets, *got.doubted], (0.89, 0.91)).row
    assert size.sizes and any("overleaf" in d and line[1] in d for d in size.doubts)
    assert not pick("Q01", [*got.sheets, *got.doubted], (1.1, 1.12)).row.doubts


@pytest.mark.parametrize(("rows", "more", "ours"), [(ONE, ["Q-05", "1210 x 2130"], "Q05"), (DOORS, ["D5", "926", "2040"], "D5")])
def test_a_title_block_under_the_schedule_does_not_end_it(rows, more, ours):
    words, rules = table([["Job", "Drawn by", "Sheet"], ["A made up house", "Somebody", "1"]], x0=20.0, wide=25.0)
    low = [(w, (b[0], b[1] + 150, b[2], b[3] + 150)) for w, b in words], [((a[0], a[1] + 150), (b[0], b[1] + 150)) for a, b in rules]
    first = page(rows)
    pages = [replace(first, words=(*first.words, *low[0]), rules=(*first.rules, *low[1])), page([more], number=2)]
    got = find(pages, {"Q01", "D1", ours})
    assert [s.page for s in got.sheets] == [1, 2] and got.sheets[1].rows[ours].sizes and not got.headless
    if ours == "D5":
        from bim.reader.job.schedule_sheets import read_doors
        assert set(read_doors({"a": [(p.words, p.rules) for p in pages]}, {})[0]["a"]) == {"D1", "D5"}


@pytest.mark.parametrize("head", [["Nr of it", "Structural opening"], ["", "Structural opening"], HEAD])
def test_a_page_with_headings_of_its_own_overleaf_reads_as_it_does_alone(head):
    p = page([head, ["Q-05", "1210 x 2130"]], number=2)
    both, alone = find([page(ONE), p], {"Q01", "Q05"}), find([p], {"Q05"})
    assert both.sheets[1].rows == alone.sheets[0].rows and both.sheets[1].after == () and not both.doubted


@pytest.mark.parametrize("between", ["", "Total \u00a35"])
@pytest.mark.parametrize(("rows", "more", "tag"), [(ONE, ["Q-05", "1210 x 2130"], "Q-05"), (DOORS, ["D5", "926", "2040"], "D5")])
def test_a_page_with_no_words_or_left_out_between_ends_the_table_and_that_is_said(rows, more, tag, between):
    got = find([page(rows), page(number=2, says=between), page([more], number=3)], {"Q01", "D1", "Q05", "D5"})
    assert [s.page for s in got.sheets] == [1] and got.headless == (("a.pdf, page 3", (tag,)),)


# ---- door numbers with no letter (W1.446, the last gap) ---------------------------------------------------------------

PLAIN = [["Door no", "Leaf size", "Structural opening"], ["101", "826 x 2040", "930 x 2100"], ["102", "826 x 2040", "930 x 2100"]]
OVER = [["103", "726 x 2040", "830 x 2100"], ["104", "726 x 2040", "830 x 2100"]]
ON_PLAN = {"101", "102", "103", "104", "900", "2100", "1", "2"}                    # what a plan prints: door numbers, and sizes and levels too


@pytest.mark.parametrize("first", [PLAIN, [["Door no", "Leaf width", "Leaf height"], ["101", "826", "2040"]]])
def test_plain_door_numbers_that_go_on_from_a_priced_page_are_counted_and_the_page_named(first):
    """Counted, not named: on a page with prices a plain number may be an amount."""
    more = OVER if len(first) == 3 else [["103", "726", "2040"], ["104", "726", "2040"]]
    got = find([page(first, says="Total \u00a3450"), page(more, number=2), page([["2", *more[0][1:]]], number=3)], {"Q01"}, ON_PLAN)
    assert not got.doors and [(x.page, x.tags, x.numbers) for x in got.left_out] == [(1, (), len(first) - 1), (2, (), 2), (3, (), 1)]
    assert any("page 2" in x and "2 of the plain numbers on the plans" in x and "we do not read it; its sizes stay a question" in x for x in got.said()) and "450" not in " ".join(got.said())


def test_a_door_schedule_with_plain_numbers_is_found_and_read_overleaf():
    got = find([page(PLAIN), page(OVER, number=2)], set(), ON_PLAN)
    assert got.doors == ("a.pdf",) and got.numbered == (("a.pdf", 1, ("101", "102")), ("a.pdf", 2, ("103", "104")))
    assert not any("no schedule found" in x for x in got.said()) and any("page 2" in x and "103, 104" in x for x in got.said())


@pytest.mark.parametrize("rows", [[PLAIN[0], ["101", "TBC", "TBC"], ["102", "TBC", ""]], [["Door no", "Leaf size to site", "Notes"], ["101", "826 x 2040", ""], ["102", "826 x 2040", ""]]])
def test_plain_door_numbers_whose_sizes_are_not_read_yet_are_not_lost(rows):
    says = "Door schedule"
    got = find([under(rows, says)], {"Q01"}, ON_PLAN)
    assert got.doors == ("a.pdf",) and got.numbered == (("a.pdf", 1, ("101", "102")),)
    shut = under(rows, says)
    priced = replace(shut, words=(*shut.words, ("\u00a3450", (0.0, 200.0, 10.0, 203.0))))
    got = find([priced, page([["103", *rows[1][1:]]], number=2)], {"Q01"}, ON_PLAN)
    assert not got.doors and [(x.page, x.numbers) for x in got.left_out] == [(1, 2), (2, 1)]


@pytest.mark.parametrize("sign", [".", "/", "-"])
def test_a_door_number_after_its_room_s_is_one_too(sign):
    rows = [PLAIN[0], *([f"10{n}{sign}1", *PLAIN[1][1:]] for n in (1, 2))]
    assert find([page(rows)], set(), {"1011", "1021"}).numbered == (("a.pdf", 1, (f"101{sign}1", f"102{sign}1")),)


def test_two_files_of_one_name_in_two_folders_are_counted_apart():
    for one, two, count in ((ONE, [HEAD, ["Q-03", "700 x 900"]], 2), (PLAIN, [PLAIN[0], *OVER], 2), (ONE, PLAIN, 2)):
        got = find([page(one, "x/a.pdf"), page(two, "y/a.pdf")], {"Q01", "Q03"}, ON_PLAN)
        assert got.said()[0] == f"{count} schedule sheets found on 2 pages"


@pytest.mark.parametrize("head", ["Door no", "No"])
def test_plain_door_numbers_on_no_plan_are_named_and_not_taken(head):
    got = find([page([[head, *PLAIN[0][1:]], *PLAIN[1:]])], {"Q01"}, {"900"})
    assert not got.doors and got.not_ours == ((("a.pdf, page 1",), ("101", "102")),)


@pytest.mark.parametrize("why", ["other columns", "a page between"])
def test_plain_door_numbers_overleaf_that_nothing_names_are_said(why):
    p = [Page("a.pdf", 2, *map(tuple, table(OVER, wide=41.0)))] if why == "other columns" else [page(number=2, says="Elevations"), page(OVER, number=3)]
    for priced in ("", "Total \u00a3450"):
        got = find([page(PLAIN, says=priced), *p], {"Q01"}, ON_PLAN)
        assert got.headless == ((f"a.pdf, page {p[-1].number}", ("103", "104")),)


OF_NUMBERS = {"levels": [["Level", "Height"], ["1", "2100"], ["2", "2400"]], "levels, two sides": [["Floor", "Width", "Height"], ["1", "900", "2100"]],
              "areas": [["Room no", "Name", "Area"], ["101", "Kitchen", "12.5"], ["102", "Hall", "900"]], "rooms": [["Room no", "Size"], ["101", "3500 x 2100"]],
              "prices": [["Item no", "Description", "Rate"], ["1", "Door 900 x 2100", "450"], ["2", "Lining", "101"]], "no headings": [["1", "2100", "101"], ["2", "900", "102"]]}


@pytest.mark.parametrize("name", OF_NUMBERS)
def test_a_table_of_plain_numbers_that_is_no_schedule_is_not_taken(name):
    got = find([page(OF_NUMBERS[name])], {"Q01"}, ON_PLAN)
    assert not (got.sheets or got.doors or got.numbered) and got.said() == ["no schedule found on 1 page"]
    after = find([page(PLAIN), page(says="Elevations", number=2), page(OF_NUMBERS[name], number=3)], {"Q01"}, ON_PLAN)
    assert [(f, n) for f, n, _ in after.numbered] == [("a.pdf", 1)]


def test_plain_numbers_under_a_bare_no_are_named_and_not_taken():
    got = find([page([["No", *PLAIN[0][1:]], *PLAIN[1:]])], {"Q01"}, ON_PLAN)
    assert not got.doors and not got.numbered and not got.headless and got.bare_no == (("a.pdf, page 1", ("101", "102")),)
    assert any("101, 102" in x and "are these the doors' numbers?" in x for x in got.said())


def test_the_step_hears_of_the_plain_numbers_on_a_plan(tmp_path):
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parents[1] / "proto/w1232"))
    from bim.reader.job.schedule_sheets import read_doors
    from schedules import door_files, main
    head, price = [*PLAIN[0], "Price"], ("Total \u00a3450", (22, 150))
    book = joined(tmp_path / "set.pdf", ([head, [*PLAIN[1], "451"]], [("Door schedule", (22, 15)), price]), ([[*OVER[0], "452"]], []))
    cfg, out = tmp_path / "floor.json", tmp_path / "found.json"
    cfg.write_text(json.dumps({"plan": drawn_pdf(tmp_path / "plan.pdf", [((50, 50), (90, 50))], [("101", (60, 60)), ("103", (60, 90)), ("01.02.03", (60, 120)), ("101.1", (60, 150)), ("204/2", (60, 180)), ("999", (300, 260))]), "storey": "ground", "plan_box_mm": [20, 30, 200, 200]}))
    main(out, [cfg], [book])
    got = json.loads(out.read_text())
    assert [(x["page"], x["tags"], x["numbers"]) for x in got["left_out"]] == [(1, [], 1), (2, [], 1)] and got["doors"] == got["numbered"] == []
    long = joined(tmp_path / "long.pdf", ([PLAIN[0], *([n, *PLAIN[1][1:]] for n in ("01.02.03", "101.1", "204/2"))], []))
    main(out, [cfg], [long])
    assert json.loads(out.read_text())["numbered"] == [[long, 1, ["01.02.03", "101.1", "204/2"]]]
    clean = joined(tmp_path / "clean.pdf", (PLAIN, []), (OVER, []))
    main(out, [cfg], [clean])
    assert set(read_doors(door_files({"found": str(out)})[0], {})[0]["clean.pdf"]) == {"101", "102", "103", "104"}


@pytest.mark.parametrize("title", ["Windows: clear opening", "Rooflights", "Type 2 house", "Frame sizes"])
def test_rows_overleaf_under_a_line_of_their_own_are_never_held_without_a_doubt(title):
    """The fresh reader, 31 Dec 2026: they were held under the old headings, sure."""
    for more in ([[title, ""], ["Q-05", "900 x 900"]], [["Q-06", "600 x 600"], [title, ""], ["Q-05", "900 x 900"]]):
        got = find([page(ONE), page(more, number=2)], {"Q01", "Q02", "Q05"})
        rows = {k: r for s in got.sheets for k, r in s.rows.items()}
        assert rows["Q05"].sizes and any(title in d for d in rows["Q05"].doubts) and not rows["Q01"].doubts
    tbc = find([page(ONE), page([["TBC", ""], ["Q-05", "900 x 900"]], number=2)], {"Q01", "Q02", "Q05"})
    assert not tbc.sheets[1].rows["Q05"].doubts and tbc.sheets[1].rows["Q02"].doubts


def test_the_doubt_of_a_line_of_its_own_goes_on_to_the_pages_after_it_till_a_heading():
    odd, five, six = ["Windows: clear opening", ""], ["Q-05", "900 x 900"], ["Q-06", "600 x 600"]
    for pages in ([ONE, [odd, five], [six]], [ONE, [five, odd], [six]], [[*ONE, odd], [six]]):
        got = find([page(rows, number=n) for n, rows in enumerate(pages, 1)], {"Q01", "Q02", "Q05", "Q06"})
        rows = {k: r for s in got.sheets for k, r in s.rows.items()}
        assert rows["Q06"].sizes and any("clear opening" in d for d in rows["Q06"].doubts) and not rows["Q01"].doubts, pages
    clear = find([page(ONE), page([odd, five, HEAD, six], number=2)], {"Q01", "Q05", "Q06"})
    assert not clear.sheets[1].rows["Q06"].doubts
    tbc = find([page([*ONE, odd]), page([["TBC", ""], six], number=2)], {"Q01", "Q02", "Q06"})
    assert any("TBC" in d for d in tbc.sheets[1].rows["Q02"].doubts)


def test_every_line_first_thing_overleaf_is_a_doubt_of_the_last_row_whatever_stood_before_it():
    odd, note = ["Windows: clear opening", ""], ["Make 1000 wide", ""]
    for pages in ([[*ONE, odd], [note, ["Q-05", "900 x 900"]]], [ONE, [odd, note, ["Q-05", "900 x 900"]]]):
        got = find([page(rows, number=n) for n, rows in enumerate(pages, 1)], {"Q01", "Q02", "Q05"})
        assert any("Make 1000 wide" in d for d in got.sheets[1].rows["Q02"].doubts)


@pytest.mark.parametrize("lines_", [["First floor", "Make 1000 wide"], ["Rooflights", "TBC"], ["Make 1000 wide", "by site", "First floor"]])
def test_every_line_under_a_row_overleaf_is_a_doubt_of_that_row(lines_):
    got = find([page(ONE), page([["Q-05", "900 x 900"], *([x, ""] for x in lines_)], number=2)], {"Q01", "Q05"}).sheets[1].rows["Q05"]
    assert all(any(x in d for d in got.doubts) for x in lines_)


@pytest.mark.parametrize("band", ["Glass sizes", "Sizes", "Glass"])
@pytest.mark.parametrize("cell", [0, 1, 2])
def test_a_band_across_the_table_overleaf_never_leaves_a_row_sure_or_lost(band, cell):
    first, over = [["Ref", "Width", "Height"], ["Q-01", "1110", "2130"]], ["", "", ""]
    over[cell] = band
    got = find([page(first), page([over, ["Q-05", "1200", "900"]], number=2)], {"Q01", "Q05"})
    row, = (s.rows["Q05"] for s in (*got.sheets, *got.doubted) if "Q05" in s.rows)
    assert any(band in d for d in row.doubts)


@pytest.mark.parametrize("sign", ["\u00a3457", "\u20ac457", "GBP 457", "457 GBP", "EUR457"])
def test_an_amount_in_the_column_of_the_numbers_shuts_the_page_and_is_not_named(sign):
    got = find([page([*PLAIN[:2], [sign, *PLAIN[2][1:]]])], {"Q01"}, {*ON_PLAN, "457"})
    assert [(x.tags, x.numbers) for x in got.left_out] == [((), 1)] and "457" not in repr((got.said(), got))


def test_another_schedule_s_title_between_the_rows_overleaf_puts_those_under_it_in_doubt_and_a_floor_s_name_does_not():
    rows = [["Q-06", "600 x 600"], ["Rooflight schedule", ""], ["Q-05", "900 x 900"]]
    got = find([page(ONE), page(rows, number=2)], {"Q01", "Q05", "Q06"}).sheets[1].rows
    assert any("Rooflight schedule" in d for d in got["Q05"].doubts)
    rows[1][0] = "First floor"
    assert not find([page(ONE), page(rows, number=2)], {"Q01", "Q05", "Q06"}).sheets[1].rows["Q05"].doubts


@pytest.mark.parametrize("rows", [[["Item", "Size", "Price"], ["", "900 x 2100", "450"]], [["", "900 x 2100", "450"]], [["450", "900 x 2100", "101"]], [["Price", "Size", "Item"], ["450", "900 x 2100", "Door"]],
    [["Quotation 77", "", ""], ["Price", "Size", "Item"], ["450", "900 x 2100", "Door"]], [["Door no", "Leaf size", "Notes"], ["450", "826 x 2040", ""]], [["Ref", "Size"], ["Fit 450", "900 x 2100"]]])
def test_an_amount_on_a_page_left_out_is_never_named(rows):
    """450 is on the plan too, as a dimension."""
    words, rules = table(rows, wide=41.0)
    p = Page("a.pdf", 2, (*words, ("\u00a3450", (0.0, 200.0, 10.0, 203.0))), tuple(rules))
    got = find([page(PLAIN), p], {"Q01"}, {*ON_PLAN, "450"})
    assert [x.tags for x in got.left_out] == [()] and "450" not in " ".join(got.said())


@pytest.mark.parametrize("number", ["10101", "00102", "101A", "101 A", "101-A", "101/A", "101.A", "101.1A", "101-1-A", "1_01", "2-101-03", "1", "12AB"])
def test_whatever_starts_with_a_figure_is_a_door_number_under_a_heading_that_says_so(number):
    from bim.reader.job.opening_tags import key
    rows = [PLAIN[0], [number, *PLAIN[1][1:]]]
    assert find([page(rows)], set(), {key(number)}).numbered == (("a.pdf", 1, (number,)),)


def test_a_plain_door_number_written_another_way_overleaf_is_named_too():
    p = Page("a.pdf", 2, *map(tuple, table([["103", "726 x 2040"], ["104A", "726 x 2040"], ["105/1", "726 x 2040"], ["9", "726 x 2040"]], wide=41.0)))
    assert find([page(PLAIN), p], {"Q01"}, {*ON_PLAN, "104A", "1051", "9"}).headless == (("a.pdf, page 2", ("103", "104A", "105/1", "9")),)


@pytest.mark.parametrize("rows", [[["103", "726"], ["104", "726"]], [["Kitchen", "103", "726 x 2040"], ["Hall", "104", "726 x 2040"]], [["103", "TBC"], ["104", "TBC"]]])
def test_plain_door_numbers_overleaf_in_other_columns_are_named_whatever_stands_beside_them(rows):
    p = Page("a.pdf", 2, *map(tuple, table(rows, wide=41.0)))
    assert find([page(PLAIN), p], {"Q01"}, ON_PLAN).headless == (("a.pdf, page 2", ("103", "104")),)


@pytest.mark.parametrize(("first", "rows", "tags", "numbers"), [(PLAIN, OVER, (), 2), (ONE, [["Q-05", "900 x 900"]], ("Q-05",), 0)])
def test_a_page_left_out_for_its_own_price_tells_of_its_tags_in_other_columns_too(first, rows, tags, numbers):
    words, rules = table(rows, wide=41.0)
    p = Page("a.pdf", 2, (*words, ("\u00a3450", (0.0, 200.0, 10.0, 203.0))), tuple(rules))
    for says in ("", "Total \u00a35"):
        gone = find([page(first, says=says), p], {"Q01", "Q05"}, ON_PLAN).left_out[-1]
        assert (gone.tags, gone.numbers) == (tags, numbers)


def test_a_tag_written_another_way_overleaf_is_in_doubt():
    got = find([page(ONE), page([["AB-9", "900 x 1200"]], number=2)], {"Q01", "AB9"})
    assert any("overleaf" in d for d in got.sheets[1].rows["AB9"].doubts)


def two_on_one(second="1300 x 2130"):
    return Sheet("a.pdf", 1, read_rows([table([["Ref", "Structural opening", "Structural opening"], ["Q-01", "1110 x 2130", second]])]))


def test_a_sheet_with_two_sizes_for_one_tag_is_not_passed_over():
    b = sheet("b.pdf", "1500 x 2130")
    asked = pick("Q01", [two_on_one(), b], None)
    assert not asked.row.sizes and all(x in asked.why for x in ("a.pdf", "1.110", "1.300", "b.pdf", "1.500"))
    got = pick("Q01", [two_on_one(), sheet("b.pdf", "1110 x 2130")], (1.1, 1.12))
    assert settle(got.row).width == 1.11 and "1.300 m wide" in got.how                  # the drawing picks, and the other size is named
    same = pick("Q01", [two_on_one("1120 x 2130"), sheet("b.pdf", "1110 x 2130")], (1.1, 1.12))
    assert same.why and not same.row.sizes                                             # both fit


def test_a_card_with_two_sizes_asks_about_the_one_the_door_schedule_does_not_print():
    row = Door("Q-01", (), None, None, ((1.09, 2.1),), "one leaf", "none", "")
    assert "1.350 m wide" in other_sizes("Q-01", row, [two_on_one("1350 x 2130")], 1.09, None)


def test_a_size_with_a_thickness_beside_it_says_nothing_of_what_it_is():
    row = Row("Q-01", (Said("thick", 1.2, 1.0, "70 thick", True),))
    assert pick("Q01", [Sheet("a.pdf", 1, {"Q01": row})], None).used == ""


def test_the_word_quotation_alone_is_no_price():
    assert names(find([page(ONE, says="Refer to quotation from the maker")], {"Q01"})) == ["a.pdf, page 1"]


# ---- one of two sizes ----------------------------------------------------------------------------------------------

def test_the_width_drawn_picks_the_row_and_the_source_says_so():
    a, b = sheet("in.pdf", "1060 x 2260"), sheet("out.pdf", "3060 x 2650")
    got = pick("Q01", [a, b], (3.1, 3.2))
    assert (got.row.sizes[0].width, got.why) == (3.06, "") and "out.pdf, page 1" in got.how and "in.pdf, page 1" in got.how


@pytest.mark.parametrize("other", ["1110 x 2230", "1190 x 2130"])
def test_two_that_fit_and_differ_are_a_question_naming_both(other):
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), sheet("b.pdf", other)], (1.1, 1.15))
    assert not got.row.sizes and "a.pdf, page 1" in got.why and "b.pdf, page 1" in got.why


@pytest.mark.parametrize("says", ["Superseded", "Revision C"])
def test_no_issue_wins_by_a_word_or_a_letter(says):
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), sheet("b.pdf", "1110 x 2230", says)], (1.1, 1.15))
    assert got.why and not got.row.sizes


def test_none_that_fits_is_a_question_and_never_the_nearest():
    got = pick("Q01", [sheet("a.pdf", "1060 x 2260"), sheet("b.pdf", "3060 x 2650")], (1.9, 2.0))
    assert not got.row.sizes and "none" in got.why and "a.pdf" in got.why and "b.pdf" in got.why


def test_with_nothing_drawn_to_compare_two_sizes_are_a_question():
    assert pick("Q01", [sheet("a.pdf", "1060 x 2260"), sheet("b.pdf", "3060 x 2650")], None).why


def test_a_title_breaks_a_tie_and_the_source_says_so():
    a, b = sheet("a.pdf", "1110 x 2130", "Internal door schedule"), sheet("b.pdf", "1110 x 2230", "External door schedule")
    got = pick("Q01", [a, b], (1.1, 1.15), "outside")
    assert got.row.sizes[0].height == 2.23 and not got.why and "title" in got.how
    assert pick("Q01", [a, b], (1.1, 1.15), "inside").row.sizes[0].height == 2.13


def test_one_title_alone_or_a_note_that_names_a_schedule_breaks_no_tie():
    a = sheet("a.pdf", "1110 x 2130")
    assert pick("Q01", [a, sheet("b.pdf", "1110 x 2230", "External door schedule")], (1.1, 1.15), "outside").why
    c = sheet("c.pdf", "1110 x 2230", "See internal door schedule")
    assert c.title == "" and sheet("d.pdf", "1110 x 2230", "Interior finishes schedule").title == ""


def test_two_sheets_with_the_same_sizes_and_other_titles_are_both_heard():
    """The outside sheets differ, so no title picks between them, though one prints what the inside doors' sheet prints."""
    a, b, c = sheet("a.pdf", "1110 x 2130", "Internal door schedule"), sheet("b.pdf", "1110 x 2130", "External door schedule"), sheet("c.pdf", "1110 x 2230", "External door schedule")
    got = pick("Q01", one_of_each([a, b, c]), (1.1, 1.15), "outside")
    assert not got.row.sizes and "Which is right?" in got.why


@pytest.mark.parametrize("twice", [False, True])
def test_the_question_on_two_sizes_says_which_one_is_in_doubt(twice):
    b = sheet("b.pdf", "1500 x 2130")
    if twice:
        b = find([page([HEAD, ["Q-01", "1500 x 2130"], ["Q-01", "1600 x 2130"]], "b.pdf")], {"Q01"}).sheets[0]
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130 TBC"), b], None)
    assert not got.row.sizes and "a.pdf" in got.why and "TBC" in got.why


def test_a_title_never_wins_over_the_width_drawn():
    a, b = sheet("a.pdf", "1110 x 2130", "Internal door schedule"), sheet("b.pdf", "3060 x 2650", "External door schedule")
    assert pick("Q01", [a, b], (1.1, 1.15), "outside").row.sizes[0].width == 1.11


def test_one_size_on_every_sheet_is_used_as_before_though_it_does_not_fit():
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), sheet("b.pdf", "1110 x 2130")], (2.0, 2.1))
    assert got.row.sizes[0].width == 1.11 and not got.why and not got.how


def test_a_sheet_with_no_size_for_the_tag_is_no_witness_but_its_status_counts():
    b = Sheet("b.pdf", 1, read_rows([table([[*HEAD, "Notes"], ["Q-01", "", "Existing"], ["Q-02", "900 x 1200", ""]])]))
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), b], (1.1, 1.15))
    assert got.row.sizes[0].width == 1.11 and got.row.status == ("Existing",) and not got.why


def test_the_structural_opening_on_one_sheet_wins_over_a_leaf_on_another():
    b = Sheet("b.pdf", 1, read_rows([table([["Ref", "Leaf size"], ["Q-01", "1010 x 2050"]])]))
    got = pick("Q01", [b, sheet("a.pdf", "1110 x 2130")], (1.1, 1.15))
    assert (got.row.sizes[0].width, got.why) == (1.11, "")


def test_which_of_two_sizes_is_used_is_said_and_the_frame_is_kept():
    b = Sheet("b.pdf", 1, read_rows([table([["Ref", "Frame size"], ["Q-01", "1090 x 2110"]])]))
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), b], (1.1, 1.15))
    assert got.frame == (1.09, 2.11) and got.used == "the size is the structural opening's; its frame is 1.090 x 2.110 m"
    alone = pick("Q01", [b], (1.1, 1.15))
    assert alone.frame is None and alone.used == "the size is the frame's"
    assert pick("Q01", [Sheet("c.pdf", 1, read_rows([table([["Ref", "Structural opening", "Frame size"], ["Q-01", "1110 x 2130", "1090 x 2110"]])]))], None).frame == (1.09, 2.11)


def test_a_frame_that_cannot_stand_in_the_other_sheet_s_hole_is_another_size():
    b = Sheet("b.pdf", 1, read_rows([table([["Ref", "Frame size"], ["Q-01", "1060 x 2260"]])]))
    a = sheet("a.pdf", "3060 x 2650")
    assert pick("Q01", [a, b], (3.1, 3.2)).row.sizes[0].width == 3.06 and "b.pdf" in pick("Q01", [a, b], (3.1, 3.2)).how
    assert pick("Q01", [a, b], (1.0, 1.05)).row.sizes[0].width == 1.06
    assert pick("Q01", [sheet("a.pdf", "1100 x 2130"), b], (1.05, 1.1)).why                  # both fit the drawing, and the frame is taller than the hole


def test_a_tag_printed_twice_on_one_sheet_stays_a_question_beside_another_sheet():
    b = Sheet("b.pdf", 1, read_rows([table([HEAD, ["Q-01", "1110 x 2130"], ["Q-01", "1210 x 2130"]])]))
    got = pick("Q01", [sheet("a.pdf", "1110 x 2130"), b], (1.1, 1.15))
    assert not got.row.sizes and "b.pdf, page 1" in got.why


def test_a_tag_on_no_sheet_has_no_row():
    assert pick("Z09", [sheet("a.pdf", "1110 x 2130")], (1.1, 1.15)).row is None


# ---- inside doors ---------------------------------------------------------------------------------------------------

def door(mark="ID01", leaf=0.826, hole=0.93, high=2.04, **kw):
    return Door(mark, (), hole, high + 0.06, ((leaf, high),), "one leaf", "none", "", **kw)


def test_the_leaf_drawn_picks_the_row_of_an_inside_door():
    files, every = by_file({"a.pdf": {"ID01": door()}, "b.pdf": {"ID01": door(leaf=1.5, hole=1.6)}})
    row, how = pick_door("ID01", files, 1, 0.83, None)
    assert row.leaves[0][0] == 0.826 and not row.unread and "b.pdf" in how
    assert every["ID01"].hole_w is None and every["ID01"].unread                       # with no door to hold it against, no sheet wins


def test_two_door_rows_that_fit_and_differ_in_height_are_a_question_naming_both():
    files, _ = by_file({"a.pdf": {"ID01": door()}, "b.pdf": {"ID01": door(high=2.14)}})
    row, _ = pick_door("ID01", files, 1, 0.83, None)
    assert "a.pdf" in row.unread and "b.pdf" in row.unread


def test_with_no_leaf_drawn_the_break_in_the_wall_picks_by_the_hole():
    files, _ = by_file({"a.pdf": {"ID01": door()}, "b.pdf": {"ID01": door(leaf=1.5, hole=1.6)}})
    assert pick_door("ID01", files, 1, None, 1.6)[0].hole_w == 1.6


def test_one_size_and_rooms_that_differ_stay_in_doubt():
    a = door()
    files, _ = by_file({"a.pdf": {"ID01": a}, "b.pdf": {"ID01": replace(a, rooms=("HALL",))}})
    assert "two different rows" in pick_door("ID01", files, 1, 0.83, None)[0].unread


def test_a_mark_spelled_with_a_dot_on_another_sheet_is_the_same_mark():
    files, every = by_file({"a.pdf": {"ID01": door()}, "b.pdf": {"ID.01": door("ID.01")}})
    assert list(every) == ["ID01"] and not every["ID01"].unread and files["b.pdf"]["ID01"].mark == "ID01"


def test_one_file_is_read_as_before():
    r = door()
    files, every = by_file({"a.pdf": {"ID01": r}})
    assert every == {"ID01": r} and pick_door("ID01", files, 1, 2.0, None) == (r, "")


def card(size, name="Frame size"):
    return Sheet("cards.pdf", 4, read_rows([table([["Ref", name], ["ID.01", size]])]))


def test_a_card_that_prints_another_size_for_an_inside_door_is_a_question_naming_both():
    asked = other_sizes("ID01", door(leaf=1.18, hole=1.3, high=2.25), [card("1010 x 2550")], 1.0, None)
    assert "cards.pdf, page 4" in asked and "the door schedule prints 1.300 m wide" in asked


@pytest.mark.parametrize(("size", "name"), [("920 x 2090", "Frame size"), ("930 x 2100", "Structural opening"), ("826 x 2040", "Leaf size"), ("3060 x 2650", "Structural opening")])
def test_a_card_that_says_the_same_door_or_an_outside_one_asks_nothing(size, name):
    assert other_sizes("ID01", door(), [card(size, name)], 0.83, None) == ""


def test_a_size_only_a_card_prints_for_an_inside_door_is_told():
    assert "cards.pdf, page 4 prints 0.920 m wide" in other_sizes("ID01", Door("ID01", (), None, None, (), "not told", "not said", ""), [card("920 x 2090")], 0.83, None)


# ---- the step ---------------------------------------------------------------------------------------------------------

def test_the_step_finds_the_schedule_on_the_other_sheet_and_openings_takes_it(tmp_path):
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parents[1] / "proto/w1232"))
    grid = [((20, 21 + 6 * r), (80, 21 + 6 * r)) for r in range(4)] + [((20 + 30 * c, 21), (20 + 30 * c, 39)) for c in range(3)]
    cells = [(t, (22 + 30 * c, 25 + 6 * r)) for r, row in enumerate(ONE) for c, t in enumerate(row)]
    other = drawn_pdf(tmp_path / "elevations.pdf", grid, cells)
    priced = drawn_pdf(tmp_path / "offer.pdf", grid, [*cells, ("Quotation £12", (150, 150))])
    plan = drawn_pdf(tmp_path / "plan.pdf", [((50, 50), (90, 50))], [("Q-01", (60, 60))])
    blank = drawn_pdf(tmp_path / "scan.pdf", [((50, 50), (90, 50))], [])
    shut = str(tmp_path / "shut.pdf")
    Path(shut).write_text("no pdf at all: to open it would fail")
    again = tmp_path / "copy" / "shut.pdf"                                     # the same file in another folder is named once
    again.parent.mkdir()
    again.write_text("no pdf either")
    for folder in (tmp_path, again.parent):
        (folder / "never_open.txt").write_text("\ufeffShut.PDF\nmoved.pdf\n", encoding="utf-8")
    broken = tmp_path / "broken.pdf"
    broken.write_text("no pdf either, and nobody said so")
    cfg = tmp_path / "floor.json"
    cfg.write_text(json.dumps({"plan": plan, "storey": "ground", "plan_box_mm": [20, 30, 200, 200]}))
    run = subprocess.run([sys.executable, str(Path(__file__).parents[1] / "proto/w1232/schedules.py"), str(tmp_path / "found.json"), "--floors", str(cfg), "--files", str(broken), plan, other, priced, blank, shut, str(again)],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    got = json.loads((tmp_path / "found.json").read_text())
    assert [(Path(s["file"]).name, s["page"]) for s in got["sheets"]] == [("elevations.pdf", 1)] and (got["looked"], got["no_words"]) == (4, 1)
    assert got["priced"] == ["offer.pdf, page 1"] and "12" not in " ".join(got["said"])
    assert got["not_read"] == ["broken.pdf"] and any("broken.pdf" in s and "could not be read" in s for s in got["said"])
    assert got["never_opened"] == ["shut.pdf"] and any("not opened" in s and "shut.pdf" in s for s in got["said"])
    assert got["never_open_not_there"] == ["moved.pdf"] and any("moved.pdf" in s and "not there" in s for s in got["said"])
    from schedules import sheets_of
    more = {"schedules": [other, priced, shut], "found": str(tmp_path / "found.json")}
    assert [s.name for s in sheets_of(more)] == ["elevations.pdf, page 1"]                # by hand and found: once; the offer gives nothing by hand either


def joined(path, *pages):
    """One PDF of several drawn pages: each its table's rows and more words, (text, (x, y))."""
    import pymupdf
    out = pymupdf.open()
    for n, (rows, more) in enumerate(pages):
        wide = 30
        grid = [((20, 21 + 6 * r), (20 + wide * len(rows[0]), 21 + 6 * r)) for r in range(len(rows) + 1)] + [((20 + wide * c, 21), (20 + wide * c, 21 + 6 * len(rows))) for c in range(len(rows[0]) + 1)] if rows else []
        with pymupdf.open(drawn_pdf(path.with_name(f"one {n}.pdf"), grid, [*((t, (22 + wide * c, 25 + 6 * r)) for r, row in enumerate(rows) for c, t in enumerate(row)), *more])) as one:
            out.insert_pdf(one)
    out.save(path)
    return str(path)


def test_the_steps_after_it_read_the_page_overleaf_too_and_never_a_page_left_out(tmp_path):
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parents[1] / "proto/w1232"))
    from schedules import besides, door_files, main, sheets_of
    book = joined(tmp_path / "set.pdf", (DOORS, [("Door schedule", (22, 15))]), ([["D5", "926", "2040"]], []), ([], [("Elevations", (22, 15))]), ([HEAD, ["Q-01", "1110 x 2130"]], [("Total £450", (22, 150))]))
    cfg, out = tmp_path / "floor.json", tmp_path / "found.json"
    cfg.write_text(json.dumps({"plan": drawn_pdf(tmp_path / "plan.pdf", [((50, 50), (90, 50))], [("D5", (60, 60)), ("Q-01", (60, 90)), ("D1", (60, 120))]), "storey": "ground", "plan_box_mm": [20, 30, 200, 200]}))
    main(out, [cfg], [book])
    got = json.loads(out.read_text())
    assert [(s["page"], s["after"]) for s in got["sheets"]] == [(1, []), (2, [1])] and [(x["page"], x["tags"]) for x in got["left_out"]] == [(4, ["Q-01"])]
    more = {"found": str(out)}
    assert [(s.page, set(s.rows)) for s in sheets_of(more)] == [(1, {"D1"}), (2, {"D5"})]
    files, where, _ = door_files(more)
    from bim.reader.job.schedule_sheets import read_doors
    rows, bands = read_doors(files, {})
    assert set(rows["set.pdf"]) == {"D1", "D5"} and besides(more, {(where[f], n): b for (f, n), b in bands.items()}) == []          # the doors' reader has them all
    assert sheets_of({**more, "schedules": [book]}) == sheets_of(more)                     # listed by hand beside the search, the priced page gives nothing either
    assert not any("1110" in w[0] for words, _ in door_files({**more, "schedules": [book]})[0]["set.pdf"] for w in words)


def test_the_step_finds_a_schedule_beside_the_plan_and_says_so_when_there_is_none(tmp_path):
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(Path(__file__).parents[1] / "proto/w1232"))
    from schedules import main, sheets_of
    grid = [((240, 21 + 6 * r), (300, 21 + 6 * r)) for r in range(4)] + [((240 + 30 * c, 21), (240 + 30 * c, 39)) for c in range(3)]
    cells = [(t, (242 + 30 * c, 25 + 6 * r)) for r, row in enumerate(ONE) for c, t in enumerate(row)]
    wall, tag, cfg, out = [((50, 50), (90, 50))], [("Q-01", (60, 60))], tmp_path / "floor.json", tmp_path / "found.json"
    for name, rules, words, sheets in (("beside.pdf", grid, cells, ["beside.pdf, page 1"]), ("alone.pdf", [], [], [])):
        plan = drawn_pdf(tmp_path / name, [*wall, *rules], [*tag, *words])
        cfg.write_text(json.dumps({"plan": plan, "storey": "ground", "plan_box_mm": [20, 30, 200, 200]}))
        main(out, [cfg], [plan])
        assert [s.name for s in sheets_of({"found": str(out)})] == sheets
    assert json.loads(out.read_text())["said"] == ["no schedule found on 1 page"]
