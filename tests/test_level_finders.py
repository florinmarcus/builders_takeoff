"""The level finders (design: architecture/design/bim-reader-job.md, "Level finders as built"). Red first.

Mark A (marker `bim`): the public Duplex drawn as an elevation and a section in every marking style; every drawn level
and vertical dimension found, none invented, every number exact. The rest run on hand-made sheets, no PDF.
"""
from collections import Counter

import pytest

from bim.bimmodel import Basis
from bim.reader.job.level_sheet import Blob, LevelSheet, TextItem
from bim.reader.job.levels import differences, find_levels
from bim.reader.sheet_vectors import Segment
from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

STYLES = ("flag", "label", "stacked", "mm", "pair", "storey")


def text(n, words, x, y, turned=False, h=2.5):
    """A text item centred at (x, y), paper mm."""
    w = 0.55 * h * len(words)
    half = (h / 2, w / 2) if turned else (w / 2, h / 2)
    return TextItem(n, words, (x - half[0], y - half[1], x + half[0], y + half[1]), h, turned)


def line(x0, y0, x1, y1, n=1):
    return Segment((x0, y0), (x1, y1), 0.13, n)


def sheet(texts, segments, blobs=(), scale=50):
    return LevelSheet("made up", 1, (0.0, 0.0, 400.0, 300.0), scale, tuple(texts), tuple(segments), tuple(blobs))


def printed(found, kind):
    return [(c.printed, c.value.number) for c in found if c.kind == kind]


# ---- level marks: what is one, and what is not ----

@pytest.mark.parametrize("words, metres", [
    ("+2.700", 2.7), ("±0.000", 0.0), ("-0.150", -0.15), ("−0.150", -0.15), ("52.350", 52.35), ("FFL 2.700", 2.7),
    ("First Floor FFL +2.700", 2.7), ("FFL +2700", 2.7), ("+2.70m", 2.7), ("Eaves level 5.125", 5.125),
    ("SSL: 101.25", 101.25), ("Level 1: 47.35m", 47.35), ("Level -1: 44.15m", 44.15), ("Level 0 +0.000", 0.0)])
def test_a_level_text_on_its_line_is_a_level_mark_with_the_texts_own_number(words, metres):
    found = find_levels(sheet([text(7, words, 100, 98.5)], [line(20, 100, 150, 100)]))
    assert [(c.id, c.printed, c.value.number, c.value.basis) for c in found if c.kind == "L"] == [
        ("L1", words, metres, Basis.DIMENSIONED)]
    mark = next(c for c in found if c.kind == "L")
    assert mark.y == 100 and mark.text == 7 and mark.source.page == 1 and mark.source.drawing == "made up"


@pytest.mark.parametrize("words", ["0.18 W/m2K", "12.05.2026", "1:50", "2100", "LEVEL 2", "D.01", "35.0°", "rev 1.2",
                                   "DPC 150mm min above ground level", "2.700 x 1.200", "12.5%"])
def test_other_numbers_over_a_line_are_no_level(words):
    assert printed(find_levels(sheet([text(1, words, 100, 98.5)], [line(20, 100, 150, 100)])), "L") == []


def test_a_level_text_with_no_line_is_no_candidate():
    assert find_levels(sheet([text(1, "+2.700", 100, 98.5)], [line(20, 200, 250, 200)]))[0].kind == "H"
    assert find_levels(sheet([text(1, "+2.700", 100, 98.5)], [])) == []


def test_a_width_printed_in_metres_is_no_level():
    ticks = [line(49, 101, 51, 99), line(149, 101, 151, 99)]
    found = find_levels(sheet([text(1, "5.000", 100, 98.5)], [line(50, 100, 150, 100), *ticks]))
    assert printed(found, "L") == [] and printed(found, "V") == []


def test_a_bare_number_under_a_line_is_the_level_named_above_it_and_no_dimension_of_the_chain_beside_it():
    ticks = [line(94, 101, 96, 99), line(94, 161, 96, 159), line(95, 100, 95, 160)]
    texts = [text(1, "First Floor FFL", 86, 98, h=2.8), text(2, "2640", 77.5, 102, h=2.8)]
    left = 86 - 0.55 * 2.8 * 15 / 2
    texts[1] = TextItem(2, "2640", (left, 100.6, left + 6.2, 103.4), 2.8, False)
    found = find_levels(sheet(texts, [line(20, 100, 150, 100), *ticks]))
    assert printed(found, "L") == [("2640", 2.64)] and printed(found, "V") == []


def test_a_bare_number_under_a_line_with_no_level_name_above_it_is_no_level():
    for name in ("Render", "Landing"):
        texts = [TextItem(1, name, (60, 96.6, 80, 99.4), 2.8, False), TextItem(2, "2640", (60, 100.6, 66, 103.4), 2.8, False)]
        assert printed(find_levels(sheet(texts, [line(20, 100, 150, 100)])), "L") == []


def test_a_drawing_with_no_text_item_says_code_cannot_read_it_and_one_with_text_and_no_level_does_not():
    lines = [line(20, 100, 350, 100)]
    unread, plain = sheet([], lines), sheet([text(1, "Kitchen", 100, 150)], lines)
    assert not unread.text_readable and plain.text_readable
    assert [c.kind for c in find_levels(unread)] == [c.kind for c in find_levels(plain)] == ["H"]


# ---- vertical dimensions ----

def chain(ends="tick"):
    segs, blobs = [line(50, 200, 50, 140, 2), line(50, 140, 50, 80, 2)], []
    for y, up in ((200, -1), (140, 1), (140, -1), (80, 1)):
        if ends == "tick":
            segs.append(line(49, y + 1, 51, y - 1))
        elif ends == "half ticks":                  # one tick drawn as two strokes from the line outwards
            segs += [line(50, y, 49.2, y + 0.8), line(50, y, 50.8, y - 0.8)]
        elif ends == "open":
            segs += [line(50, y, 49.4, y + up * 2), line(50, y, 50.6, y + up * 2)]
        else:
            blobs.append(Blob((49.5, min(y, y + up * 2), 50.5, max(y, y + up * 2)), (50, y)))
    return segs, blobs


@pytest.mark.parametrize("ends", ["tick", "half ticks", "open", "filled"])
@pytest.mark.parametrize("turned", [True, False])
def test_a_chain_gives_one_vertical_dimension_a_part(ends, turned):
    segs, blobs = chain(ends)
    x = 48 if turned else 45
    found = find_levels(sheet([text(1, "3000", x, 170, turned), text(2, "3,000", x, 110, turned)], segs, blobs))
    v = [c for c in found if c.kind == "V"]
    assert [(c.printed, c.value.number, c.value.basis) for c in v] == [
        ("3,000", 3.0, Basis.DIMENSIONED), ("3000", 3.0, Basis.DIMENSIONED)]
    assert [(round(c.y), round(c.y_low)) for c in v] == [(80, 140), (140, 200)]


@pytest.mark.parametrize("words, metres", [("2412.5", 2.4125), ("900 Min/Max", 0.9), ("min 250", 0.25)])
def test_a_height_to_half_a_millimetre_or_with_min_or_max_is_read(words, metres):
    segs, _ = chain()
    assert printed(find_levels(sheet([text(1, words, 48, 170, True)], segs)), "V") == [(words, metres)]


def test_a_number_past_its_small_part_is_that_parts_only_when_the_paper_bears_it_out():
    segs = [line(50, 200, 50, 197), line(49, 201, 51, 199), line(49, 198, 51, 196)]       # 3 mm: 150 at 1:50
    texts = [text(1, "150", 48, 193.5, True)]
    assert printed(find_levels(sheet(texts, segs)), "V") == [("150", 0.15)]
    assert find_levels(sheet(texts, segs, scale=None)) == []
    assert find_levels(sheet([text(1, "250", 48, 193.5, True)], segs)) == []


def test_a_number_beside_a_plain_vertical_line_is_no_dimension():
    assert find_levels(sheet([text(1, "2100", 45, 140)], [line(50, 200, 50, 80)])) == []


# ---- long level lines ----

def test_dashes_on_one_line_are_one_level_line_and_brick_courses_are_none():
    dashes = [line(20 + 10 * k, 60, 26 + 10 * k, 60) for k in range(20)]
    bricks = [line(20, 200 + 1.5 * k, 220, 200 + 1.5 * k) for k in range(12)]
    found = find_levels(sheet([], dashes + bricks))
    assert [(c.id, c.kind, c.y, c.value) for c in found] == [("H1", "H", 60, None)]


# ---- differences ----

def test_a_difference_is_worked_out_from_two_levels_and_checked_against_the_paper():
    segs = [line(20, y, 150, y) for y in (200, 146, 20)]
    found = find_levels(sheet([text(1, "+0.000", 100, 198.5), text(2, "+2.700", 100, 144.5),
                               text(3, "+5.400", 100, 18.5)], segs))
    got = {(d.upper, d.lower): (d.value.number, d.value.basis, d.agrees) for d in differences(found, 50)}
    assert got == {("L2", "L3"): (2.7, Basis.CALCULATED, True), ("L1", "L2"): (2.7, Basis.CALCULATED, False),
                   ("L1", "L3"): (5.4, Basis.CALCULATED, False)}


def test_a_level_below_but_printed_higher_gives_no_difference_and_no_scale_gives_no_check():
    segs = [line(20, y, 150, y) for y in (200, 146)]
    texts = [text(1, "+2.700", 100, 198.5), text(2, "+0.000", 100, 144.5)]
    assert differences(find_levels(sheet(texts, segs)), 50) == []
    texts = [text(1, "+0.000", 100, 198.5), text(2, "+2.700", 100, 144.5)]
    assert [d.agrees for d in differences(find_levels(sheet(texts, segs, scale=None)), None)] == [None]


# ---- mark A ----

@pytest.fixture(scope="module")
def built(duplex):  # noqa: F811
    from bim.upright_sheet import building
    return building(duplex)


@pytest.mark.bim
@pytest.mark.parametrize("kind", ["elevation", "section"])
@pytest.mark.parametrize("style", STYLES)
def test_mark_a_every_drawn_level_and_height_is_found_and_none_invented(built, tmp_path, kind, style):
    from bim.printer import print_pdf
    from bim.reader.job.level_sheet import read_level_sheet
    from bim.upright_sheet import upright_sheet
    drawn = upright_sheet(built, kind, style)
    pdf = tmp_path / "sheet.pdf"
    pdf.write_bytes(print_pdf(drawn.svg))
    found = find_levels(read_level_sheet(pdf, 0, drawn.box, drawn.scale, "D1"))
    for letter, name in (("L", "level"), ("V", "dimension")):
        assert Counter(printed(found, letter)) == Counter(
            (m.printed, round(m.metres, 4)) for m in drawn.marks if m.kind == name)
    levels = sorted(z for _, z in built.levels)
    storeys = {round(b - a, 3) for a, b in zip(levels, levels[1:])}
    assert storeys <= {d.value.number for d in differences(found, drawn.scale) if d.agrees}
    assert all(d.agrees for d in differences(found, drawn.scale))


# ---- the page as it is shown, cut to its box ----

def small_page(path, turn=0):
    """A 200 x 150 mm page: a level on a line, a chain part of 2100, and a level outside the box (120 to 200 across).
    `turn`: the same picture kept on a page that is turned, as CAD prints a landscape sheet on portrait paper."""
    import pymupdf
    mm = 72 / 25.4
    doc = pymupdf.open()
    pg = doc.new_page(width=200 * mm, height=150 * mm)
    for a, b in (((5, 50), (180, 50)), ((30, 60), (30, 102)), ((29, 61), (31, 59)), ((29, 103), (31, 101)),
                 ((125, 80), (180, 80))):
        pg.draw_line(pymupdf.Point(*a) * mm, pymupdf.Point(*b) * mm, width=0.4)
    pg.insert_text(pymupdf.Point(60, 49) * mm, "FFL +2.700", fontsize=7)
    pg.insert_text(pymupdf.Point(140, 79) * mm, "FFL +5.400", fontsize=7)
    pg.insert_text(pymupdf.Point(29, 84) * mm, "2100", fontsize=7, rotate=90)
    if turn:
        flat, doc = doc, pymupdf.open()
        across = turn in (90, 270)
        pg = doc.new_page(width=(150 if across else 200) * mm, height=(200 if across else 150) * mm)
        pg.show_pdf_page(pg.rect, flat, 0, rotate=turn)
        pg.set_rotation(turn)
    doc.save(path)
    return path


@pytest.mark.bim
@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_a_turned_page_is_read_as_it_is_shown_and_only_inside_its_box(tmp_path, turn):
    from bim.reader.job.level_sheet import read_level_sheet
    pdf = small_page(tmp_path / "page.pdf", turn)
    whole = find_levels(read_level_sheet(pdf, 0, None, 50, "D1"))
    assert printed(whole, "L") == [("FFL +2.700", 2.7), ("FFL +5.400", 5.4)]
    boxed = read_level_sheet(pdf, 0, (10.0, 10.0, 120.0, 140.0), 50, "D1")
    found = find_levels(boxed)
    assert printed(found, "L") == [("FFL +2.700", 2.7)] and printed(found, "V") == [("2100", 2.1)]
    level, height = (next(c for c in found if c.kind == k) for k in "LV")
    assert level.y == pytest.approx(50, abs=0.1)
    assert (height.y, height.y_low) == (pytest.approx(60, abs=0.1), pytest.approx(102, abs=0.1))
    across = [s for s in boxed.segments if abs(s.a[1] - 50) < 0.1 and abs(s.b[1] - 50) < 0.1]
    assert [sorted((round(s.a[0], 1), round(s.b[0], 1))) for s in across] == [[10.0, 120.0]]
    assert all(9.9 <= p[0] <= 120.1 for s in boxed.segments for p in (s.a, s.b))
