"""Ceiling heights and storey levels off a job's sheets (design: architecture/design/heights.md). Small made-up sheets; every value is invented."""
import importlib.util
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from bim.faults import Refused
from bim.bimmodel import Basis
from bim.joblist import by_eye as eye
from bim.reader.job.heights.hand_on import hand_on
from bim.reader.job.heights.labels import fault
from bim.reader.job.heights.printed import (
    PrintedNumber,
    heights_in,
    marks,
    may_hold,
    printed_numbers,
)
from bim.reader.job.heights.settle import CAUSES, Room, settle
from bim.reader.job.heights.sheets import (
    CEILING_PLAN,
    SAYS,
    SECTION,
    choose,
    copy_of,
    near_copies,
    sheet_kind,
    storeys_named,
)
from bim.reader.job.heights.sums import floor_to_floor, work_out
from bim.reader.job.level_sheet import (
    LevelSheet,
    TextItem,
    page_texts,
    read_level_sheet,
)
from bim.reader.sheet_vectors import Segment


def text(n, words, x, y, turned=False, h=2.5):
    w = 0.55 * h * len(words)
    half = (h / 2, w / 2) if turned else (w / 2, h / 2)
    return TextItem(n, words, (x - half[0], y - half[1], x + half[0], y + half[1]), h, turned)


def page(*texts, segments=()):
    return LevelSheet("made up", 1, (0.0, 0.0, 800.0, 590.0), 50, tuple(texts), tuple(segments), ())


def lines(*words):
    return page(*(text(n, w, 400, 20 * n) for n, w in enumerate(words, 1)))


def upright(n, words, x, y0, y1, first=100):
    """A dimension up the sheet from y1 to y0 with ticks and its number beside it."""
    ends = [Segment((x - 1, y + 1), (x + 1, y - 1), 0.1, first) for y in (y0, y1)]
    return text(n, words, x - 2.5, (y0 + y1) / 2, turned=True), [Segment((x, y0), (x, y1), 0.1, first), *ends]


# ---- 1. which sheets ----

@pytest.mark.parametrize("title", ["Section A-A", "SECTION BB", "Sections AA, BB", "Sections Sheet 3 of 7", "GA SECTIONS", "PROPOSED ELEVATIONS & SECTION", "& SECTION", "Section C"])
def test_a_sheet_with_a_section_title_is_a_section(title):
    assert sheet_kind(lines(title, "Kitchen"))[0] == SECTION


@pytest.mark.parametrize("title", ["REFLECTED CEILING PLAN", "REFLECTD CEILING PLAN", "Ground Floor RCP", "Ceiling Plan"])
def test_a_sheet_with_a_ceiling_plan_title_is_a_ceiling_plan(title):
    assert sheet_kind(lines(title, "Kitchen"))[0] == CEILING_PLAN


@pytest.mark.parametrize("words", ["ALL HOLLOW SECTIONS (RHS)", "see the RCP for heights", "weld T section plate to one side of it", "Section", "SECTION 12 AGREEMENT", "laid in 150mm sections", "Kitchen"])
def test_a_note_or_a_cut_mark_that_says_section_is_no_title(words):
    assert sheet_kind(lines(words))[0] is None


def test_a_sheet_that_prints_a_ceiling_height_counts_whatever_its_title():
    assert sheet_kind(lines("SIDE ELEVATIONS", "2450 floor to ceiling"))[0] == SAYS
    assert sheet_kind(lines("SIDE ELEVATIONS", "2450"))[0] is None


def test_a_section_of_the_house_that_stands_there_now_is_left_out_and_says_so():
    kind, why = sheet_kind(lines("Existing Section A-A"))
    assert kind is None and "existing" in why


def test_the_line_above_a_ceiling_plans_title_names_its_storey():
    two = page(TextItem(1, "FIRST FLOOR LAYOUT", (700, 500, 760, 505), 5, False), TextItem(2, "REFLECTED CEILING PLAN", (700, 507, 770, 512), 5, False))
    assert storeys_named(two) == {1}
    assert storeys_named(lines("Proposed GF Ceiling Plan")) == {0} and storeys_named(lines("Ceiling Plan")) == set()


@pytest.mark.parametrize("more, same", [(3, True), (4, False), (6, False)])
def test_a_copy_shares_nine_of_ten_of_the_larger_pages_lines(more, same):
    """30 lines, 27 shared, is a copy; under that both stay, whichever page comes first, and neither is named an issue of the other."""
    shared = ("Ground Floor Ceiling Plan", "CH 2400", *(f"room {n}" for n in range(25)))
    a, b = lines(*shared), lines(*shared, *(f"note {n}" for n in range(more)))
    other = lines(*(w.replace("CH 2400", "CH 2550") for w in shared), *(f"note {n}" for n in range(more - 2)))
    assert copy_of(a, b) == copy_of(b, a) == same and len(choose([a, b])[0]) == len(choose([b, a])[0]) == (1 if same else 2)
    assert bool(near_copies([("S1", a), ("S2", other)])) == same


def test_a_page_printed_twice_is_one_sheet_and_one_with_other_heights_is_not():
    a = lines(*(f"room {n}" for n in range(30)), "CH 2400")
    assert copy_of(a, lines(*(f"room {n}" for n in range(30)), "CH 2400", "Rev B"))
    assert not copy_of(a, lines(*(f"room {n}" for n in range(30)), "CH 2550"))
    assert not copy_of(a, lines("CH 2400", *(f"other {n}" for n in range(30))))


@pytest.mark.parametrize("one, other", [("Sections Sheet 1", "Sections Sheet 2"), ("Ground Floor Ceiling Plan", "First Floor Ceiling Plan")])
def test_two_sheets_that_share_their_notes_and_height_but_not_their_title_both_stay(one, other):
    a, b = (lines(w, *(f"note {n}" for n in range(30)), "CH 2400") for w in (one, other))
    assert not copy_of(a, b) and len(choose([a, b])[0]) == 2 and len(choose([a, a])[0]) == 1


def test_each_page_is_used_or_left_out_with_why():
    a, again = (replace(lines("Section A-A", *(f"room {n}" for n in range(30)), "CH 2400"), drawing=d) for d in ("a", "b"))
    used, left = choose([a, again, lines("Kitchen"), page()])
    assert [(s.drawing, kind, title) for s, kind, title in used] == [("a", SECTION, "Section A-A")]
    assert [x.why for x in left] == ["a copy of a, page 1", "no section, ceiling plan or ceiling height printed", "code cannot read it: no text on the page"]


@pytest.mark.parametrize("turned", [0, 90, 270])
def test_the_words_of_a_page_alone_are_the_same_as_with_its_lines(tmp_path, turned):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    pg = doc.new_page(width=600, height=400)
    pg.insert_text((50, 80), "CH 2400")
    pg.insert_text((300, 200), "FFL to FCL", rotate=90)
    pg.set_rotation(turned)
    doc.save(tmp_path / "a.pdf")
    whole = read_level_sheet(tmp_path / "a.pdf", 0, None, None, "a").texts
    assert len(whole) == 2 and page_texts(pymupdf.open(tmp_path / "a.pdf")[0]) == whole


def test_two_issues_of_a_sheet_with_other_heights_are_named_and_two_storeys_are_not():
    def sheet(*more):
        return lines(*(f"room {n}" for n in range(30)), *more)
    old, new, first = sheet("Ground Floor Ceiling Plan", "CH 2400"), sheet("Ground Floor Ceiling Plan", "CH 2550"), sheet("First Floor Ceiling Plan", "CH 2300")
    assert near_copies([("S1", old), ("S2", new), ("S4", first), ("S5", lines("Section A-A", "CH 2400"))]) == [("S1", "S2")]
    assert near_copies([("S1", sheet("Sections Sheet 1", "CH 2400")), ("S2", sheet("Sections Sheet 2", "CH 2550"))]) == []      # two sheets that share their notes


# ---- 2. the printed numbers ----

@pytest.mark.parametrize("words, metres", [
    ("CL@2.475M", 2.475), ("FCH_2650", 2.65), ("+2400", 2.4), ("+2.400", 2.4), ("C/H 2.4m", 2.4), ("ceiling height: 2,450mm", 2.45), ("2450 FFL - CEILING", 2.45), ("3050 CLEAR", 3.05),
    ("2550", 2.55), ("Clg ht 2.55", 2.55), ("Ceiling height - 2400", 2.4), ("CL - 2.4m", 2.4), ("CH-2400", 2.4), ("plasterboard ceiling, 2400", 2.4)])
def test_a_height_is_read_whatever_words_stand_with_it(words, metres):
    assert heights_in(words) == [metres]


@pytest.mark.parametrize("words", ["1200 x 2400", "3107-220", "24.02.26", "1:2500", "W2400", "2.4 W/m2K", "2400mm2", "Area: 24.5m2", "2.5%", "12400", "1750", "6.250", "01234 567890", "DWG 2400-10", "2x2400", "DWG-2400", "CL -2.400", "ceiling type 1-2400"])
def test_other_numbers_are_no_height(words):
    assert heights_in(words) == []


def test_every_number_has_its_sheets_id_and_the_words_beside_it():
    dim, segs = upright(1, "2450", 100, 150, 199)
    s = page(dim, text(2, "FFL to FCL", 101.5, 174, turned=True), text(3, "Section A-A", 100, 300), text(4, "22mm board and 15mm lining", 300, 100), segments=segs)
    got = {x.id: x for x in printed_numbers(s, "S2", SECTION)}
    assert got["S2.V1"].metres == 2.45 and got["S2.V1"].beside == ("FFL to FCL",)
    assert [(x.metres, x.text) for x in got.values() if x.kind == "N"] == [(0.022, "22mm board and 15mm lining"), (0.015, "22mm board and 15mm lining")]
    assert not [x for x in got.values() if x.kind == "T"]                    # the dimension's number is not listed twice


def test_on_a_sheet_that_is_no_section_and_no_ceiling_plan_a_number_needs_a_ceiling_word():
    s = page(text(1, "2550", 100, 100), text(2, "CH 2450", 200, 100))
    assert [x.text for x in printed_numbers(s, "S1", SAYS)] == ["CH 2450"]
    assert [x.text for x in printed_numbers(s, "S1", CEILING_PLAN)] == ["2550", "CH 2450"]


def test_a_width_on_a_ceiling_plan_is_no_height():
    ticks = [Segment((x - 1, 101), (x + 1, 99), 0.1, 1) for x in (50, 101)]
    s = page(text(1, "2550", 75, 98.5), segments=[Segment((50, 100), (101, 100), 0.1, 1), *ticks])
    assert printed_numbers(s, "S1", CEILING_PLAN) == []


def test_two_thicknesses_of_one_note_are_told_apart_where_the_ai_reads_them():
    note = {"beside": (), "sheet": "made up", "page": 1, "box": (0.0, 0.0, 1.0, 1.0), "text": "200mm joist with 18mm board"}
    assert [PrintedNumber(f"S1.N{n}", "N", m, **note).listed() for n, m in ((1, 0.2), (2, 0.018))] == [
        '- S1.N1: the 200 mm of "200mm joist with 18mm board"', '- S1.N2: the 18 mm of "200mm joist with 18mm board"']
    assert replace(PrintedNumber("S1.V1", "V", 2.4, **note), text="2400", beside=("FFL to FCL",)).listed() == '- S1.V1: "2400", beside it: FFL to FCL'


def test_two_heights_of_one_text_are_told_apart_in_the_list_and_share_one_label():
    got = printed_numbers(page(text(1, "2400 floor to ceiling, 2700 floor to floor", 200, 100), text(2, "CH 2450", 500, 100)), "S1", SAYS)
    assert [x.listed().split(" of ")[0] for x in got[:2]] == ["- S1.T1: the 2.4 m", "- S1.T2: the 2.7 m"] and got[2].listed() == '- S1.T3: "CH 2450"'
    assert [ids for _, ids in marks(got)] == ["S1.T1 S1.T2", "S1.T3"]


def test_code_says_in_which_room_a_number_stands_by_the_name_in_its_own_height():
    """Two rooms side by side and one above: the name between the ends of the dimension, the nearest across; none near: none."""
    low, a = upright(1, "2400", 200, 300, 350)
    far, b = upright(2, "2300", 500, 300, 350, first=200)
    names = [text(3, "LOUNGE", 222, 325), text(4, "Garage", 170, 325), text(5, "Bedroom 1", 200, 270), text(6, "stair", 510, 325)]
    got = printed_numbers(page(low, far, *names, segments=a + b), "S1", SECTION, ["Lounge", "Garage", "Bedroom 1"])
    assert [(x.metres, x.room) for x in got if x.kind == "V"] == [(2.4, "LOUNGE"), (2.3, "")]


def test_a_tag_on_a_ceiling_plan_stands_in_the_room_whose_name_is_beside_it():
    got = printed_numbers(page(text(1, "CH 2400", 100, 100), text(2, "Kitchen", 100, 94), text(3, "CH 2500", 400, 100)), "S1", CEILING_PLAN, ["Kitchen"])
    assert [x.room for x in got] == ["Kitchen", ""]


# ---- 3. what an answer may say ----

def num(i, metres, words="", beside=(), y=0.0):
    sheet, kind = i.split(".")
    return PrintedNumber(i, kind[0], metres, words or f"{metres * 1000:.0f}", beside, f"sheet {sheet}", 1, (0.0, y, 1.0, y + 1))


NUMBERS = {x.id: x for x in (
    num("S1.V1", 2.45, beside=("FFL to FCL",)), num("S1.V2", 2.7, beside=("FLOOR TO FLOOR",)), num("S1.V3", 2.62, beside=("SSL to U/S of joists",)), num("S1.L1", 0.0, "FFL 0.000"),
    num("S1.L2", 2.7, "FFL 2.700"), num("S1.L3", 2.44, "FCL 2.440"), num("S1.L4", 2.65, "SSL 2.650"), num("S1.L5", 2.4, "EAVES 2.400"), num("S1.N1", 0.2, "200mm joist, 18mm board"), num("S1.N2", 0.018, "200mm joist, 18mm board"), num("S1.N3", 0.015, "15mm lining"),
    num("S2.L1", 0.0, "FFL 0.000"), num("S2.T1", 2.45, "CH 2450"), num("S2.T2", 2.55, "CH 2550"), num("S2.T3", 2.455, "CH 2455"))}


def pick(i, *less, says="floor to ceiling"):
    return {"is": says, "id": i, "less": list(less)}


def look(heights, rooms, rest="", floor="", up=None):
    return {"heights": heights, "rooms": {k: {"ceiling": c, "height": h, "against": list(against), "why": ""} for k, (c, h, *against) in rooms.items()}, "rest_of_storey": rest,
            "storey": {"floor": floor, "floor_to_floor": up or {"id": "", "less": []}}, "doubts": []}


GOOD = look({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1"), "RM2": ("cannot tell", "")})


@pytest.mark.parametrize("change, says", [
    ({}, None), ({"rooms": {"RM1": {"ceiling": "flat", "height": "K1"}}}, "RM2"), ({"rooms": {**GOOD["rooms"], "RM9": GOOD["rooms"]["RM1"]}}, "RM9"),
    ({"heights": {"K1": pick("S9.V9")}}, "S9.V9"), ({"heights": {"K1": pick("2450")}}, "2450"), ({"heights": {"K1": pick("S1.V1", says="about right")}}, "about right"),
    ({"rooms": {**GOOD["rooms"], "RM1": {"ceiling": "flat", "height": "K1", "against": ["K7"]}}}, "K7"), ({"rooms": {**GOOD["rooms"], "RM1": {"ceiling": "flat", "height": "K1", "against": "K1"}}}, "against"), ({"rest_of_storey": "K4"}, "K4"), ({"rooms": {**GOOD["rooms"], "RM2": {"ceiling": "high", "height": ""}}}, "high"),
    ({"rooms": {**GOOD["rooms"], "RM2": {"ceiling": "sloping or stepped", "height": "K1"}}}, "RM2"), ({"storey": {"floor": "S7.L1", "floor_to_floor": {"id": "", "less": []}}}, "S7.L1"),
    ({"heights": []}, "heights"), ({"storey": None}, "storey"), ({"storey": {"floor": "S1.L1", "floor_to_floor": ""}}, None),
    ({"storey": {"floor": "", "floor_to_floor": "S1.V2"}}, "floor to floor"),
    ({"rooms": {**GOOD["rooms"], "RM1": {"ceiling": "flat"}}}, "RM1"), ({"rooms": {**GOOD["rooms"], "RM1": {"ceiling": "flat", "height": ["K1"]}}}, "RM1"),
    ({"storey": {"floor": ["S1.L1"], "floor_to_floor": ""}}, "S1.L1"), ({"heights": {"K1": pick({"id": "S1.V1"})}}, "S1.V1")])
def test_an_answer_with_an_unknown_id_a_number_or_a_strange_word_is_refused(change, says):
    why = fault({**GOOD, **change}, NUMBERS, ["RM1", "RM2"])
    assert why is None if says is None else says in why


# ---- 4. the sums ----

@pytest.mark.parametrize("k, metres, basis", [
    (pick("S1.V1"), 2.45, Basis.DIMENSIONED), (pick("S2.T1"), 2.45, Basis.DIMENSIONED), (pick("S1.L3", "S1.L1", says="ceiling level less floor level"), 2.44, Basis.CALCULATED),
    (pick("S1.V2", "S1.N1", "S1.N2", "S1.N3", says="height less thicknesses"), 2.467, Basis.CALCULATED),
    (pick("S1.L2", "S1.L1", "S1.N1", "S1.N2", "S1.N3", says="height less thicknesses"), 2.467, Basis.CALCULATED)])
def test_code_does_the_sum_and_says_how(k, metres, basis):
    got = work_out(k, NUMBERS)
    assert (got.metres, got.basis, got.refused) == (metres, basis, "")
    assert all(NUMBERS[i].text in got.how for i in (k["id"], *k["less"]))


@pytest.mark.parametrize("k, says", [
    (pick("S1.V3"), "SSL"), (pick("S1.V2"), "FLOOR TO FLOOR"), (pick("S1.L3", "S2.L1", says="ceiling level less floor level"), "two sheets"), (pick("S1.L3"), "a level"),
    (pick("S1.V1", "S1.N1"), "less"), (pick("S1.V2", says="height less thicknesses"), "less"), (pick("S1.L3", "S1.N1", says="ceiling level less floor level"), "a level"),
    (pick("S1.L2", "S1.N1", says="height less thicknesses"), "a level"), (pick("S1.L3", "S1.L2", says="ceiling level less floor level"), "1.8 to 6.0"),
    (pick("S1.V2", "S1.N1", "S1.N1", says="height less thicknesses"), "twice"), (pick("S1.N1"), "thickness"),
    (pick("S1.L4", "S1.L1", says="ceiling level less floor level"), "SSL"), (pick("S1.L5", "S1.L1", says="ceiling level less floor level"), "EAVES"),
    (pick("S1.L2", "S1.L1", says="ceiling level less floor level"), "FFL")])
def test_a_pick_that_cannot_be_what_it_says_is_refused(k, says):
    got = work_out(k, NUMBERS)
    assert got.metres is None and says in got.refused


def says(words, metres, beside=(), kind="T"):
    """What code answers when this number is picked as a room's height."""
    return work_out(pick("S1.X1"), {"S1.X1": replace(num("S1.X1", metres, words, beside), kind=kind)}).refused


@pytest.mark.parametrize("words, metres", [
    ("MIN CEILING HEIGHT 2300", 2.3), ("ceiling height 2300 min.", 2.3), ("Minimum floor to ceiling 2300", 2.3), ("Ceiling height 2300 (minimum)", 2.3), ("ceiling 2300, min", 2.3),
    ("CEILING MAX 2700", 2.7), ("ceiling to be at least 2300", 2.3), ("ceiling not less than 2300", 2.3), ("ceiling height no lower than 2.30m", 2.3), ("ceiling 2300 or more", 2.3), ("ceiling 2300 or greater", 2.3),
    ("ceiling up to 2700", 2.7), ("ceiling height not to exceed 2700", 2.7), ("ceiling height >2300", 2.3), ("ceiling ≥ 2300", 2.3), ("ceiling 2300+", 2.3), ("ceiling height over 2300", 2.3),
    ("ceiling height varies 2400", 2.4), ("ceiling 2400 - 2700", 2.4), ("ceiling 2400 to 2700", 2.4), ("ceiling 2400 to 2700", 2.7), ("ceiling between 2400 and 2700", 2.7),
    ("Minimum heights: kitchen ceiling 2300, hall ceiling 2400", 2.4), ("minimum ceiling heights 2300 ground, 2400 first", 2.4)])
def test_a_limit_or_a_range_is_never_a_measured_height_whatever_ceiling_word_stands_with_it(words, metres):
    assert "limit" in says(words, metres)


FLOOR_TO_FLOOR = ("F.F.L. to F.F.L.", "F.F.L. - F.F.L.", "F.F.L to F.F.L", "FFL-FFL", "FFL/FFL", "FFL \u2013 FFL", "FFL to FFL above", "FFL to next FFL", "finished floor level to finished floor level", "floor level to floor level",
                  "finished floor level - finished floor level", "floor lvl to floor lvl", "floor to floor", "floor-to-floor", "floor - floor", "flr. to flr.", "fl. to fl.", "floor finish to floor finish", "floors to floors",
                  "ground floor to first floor", "ground floor level to first floor level", "ground to first", "GF to FF", "storey to storey", "storey height", "level to level", "level 1 to level 2", "F2F", "f/f", "FFL to u/s of floor over")


@pytest.mark.parametrize("words", FLOOR_TO_FLOOR)
def test_floor_to_floor_is_refused_however_it_is_written_in_the_text_and_beside_it(words):
    for text in (f"{words} 2700", f"2700 {words}", f"{words}: 2.70m", f"ceiling zone, {words} 2700", f"2400 ceiling, 2700 {words}"):
        assert "say it is" in says(text, 2.7), text                    # "above 2700" is a limit too: refused all the same
    assert "not floor to ceiling" in says("2700", 2.7, (words,), "V")


@pytest.mark.parametrize("words", [
    "floor to ceiling", "floor-to-ceiling", "FFL to FCL", "FFL - FCL", "finished floor level to finished ceiling level", "floor level to ceiling level", "ceiling level to floor level", "ceiling to floor",
    "ground floor - floor to ceiling", "ground floor - floor level to ceiling", "ground floor / FFL to FCL", "GROUND FLOOR FFL-FCL", "first floor: FFL to clg", "level 1 floor to ceiling", "level 1 - ceiling height", "F.F.L. to ceiling"])
def test_floor_to_ceiling_is_taken_however_it_is_written(words):
    assert says(f"{words} 2400", 2.4) == says(f"2400 {words}", 2.4) == says("2400", 2.4, (words,), "V") == ""


@pytest.mark.parametrize("words", ["2300MIN", "MIN2300", "2300MAX", "max.2300", "2300 min/max"])
def test_a_dimension_with_its_limit_run_into_it_is_a_limit(words):
    assert "limit" in says(words, 2.3, ("FFL to FCL",), "V")


LIMITS_BEFORE = ("min", "min.", "MINIMUM", "max", "Maximum", "at least", "at most", "not less than", "no more than", "greater than", "not exceeding", "up to", "upto", "over", "<", ">", "\u2265", "\u2264")
LIMITS_AFTER = ("min", "min.", "minimum", "max.", "or more", "or greater", "and over", "and above", "at least", "varies", "+")


@pytest.mark.parametrize("number", ["2300", "2300mm", "2300 mm", "2,300", "2.30", "2.30m", "2.300", "2.3m", "2.3 m"])
def test_every_limit_word_counts_with_every_way_to_write_the_number(number):
    """Among them "2.30 min": thirty minutes of fire would leave no limit there."""
    texts = [t for w in LIMITS_BEFORE for t in (f"ceiling height {w} {number}", f"{w} {number} floor to ceiling", f"floor to ceiling, {w} {number}")]
    texts += [t for w in LIMITS_AFTER for t in (f"ceiling height {number} {w}", f"{number} {w} floor to ceiling", f"ceiling {number} ({w})") if t[-3:] != "(+)"]
    assert [t for t in texts if "limit" not in says(t, 2.3)] == []


CEILINGS_WORDS = ("floor to ceiling", "F.F.L. to F.C.L.", "FFL / clg. ht.")
BETWEEN = (" ", ", ", " / ", " and ", " - ", ". ")


@pytest.mark.parametrize("wrong", [*FLOOR_TO_FLOOR, "headroom", "u/s of joists", "SSL to slab", "door head", "to wall plate", "MIN", "at least", "max."])
def test_of_two_numbers_in_one_text_the_wrong_one_is_never_taken(wrong):
    """The wrong words before, after or on both sides of their number, and a ceiling's height before or after it, however the two are parted."""
    taken = []
    for good in CEILINGS_WORDS:
        for sep in BETWEEN:
            for w in (f"{wrong} 2700", f"2700 {wrong}", f"ceiling zone 2700 {wrong}", f"{wrong} 2700 ceiling"):
                for g in (f"{good} 2400", f"2400 {good}", "2400"):
                    taken += [t for t in (f"{w}{sep}{g}", f"{g}{sep}{w}") if says(t, 2.7) == ""]
    assert taken[:9] == []


@pytest.mark.parametrize("low, high", [("2.4", "2.7m"), ("2.4", "2.7 m"), ("2.4m", "2.7m"), ("2.40", "2.70"), ("2.4", "2700"), ("2400", "2700"), ("2400", "2700mm"), ("2,400", "2,700"), ("2400mm", "2700mm"), ("2", "2.7m"), ("2.4", "2.700")])
@pytest.mark.parametrize("range_", ["{} to {}", "{} - {}", "{} \u2013 {}", "{} or {}", "{} / {}", "between {} and {}", "from {} up to {}", "{}...{}", "{} ~ {}"])
def test_every_range_counts_with_every_way_to_write_its_numbers(range_, low, high):
    if low == "2" and not any(w in range_ for w in (" to ", " or ", "and")):
        return                                                        # "type 2 - 2700" is no range
    said = range_.format(low, high)
    for text in (f"ceiling {said}", f"{said} ceiling", f"ceiling height ({said})", f"floor to ceiling {said} high"):
        for metres in heights_in(text):
            assert "limit" in says(text, metres), (text, metres)


@pytest.mark.parametrize("low, high", [("2400", "2700"), ("2.40", "2.70"), ("2.4", "2.7m"), ("2400mm", "2700mm"), ("2,400", "2,700")])
@pytest.mark.parametrize("between", [
    "to max", "- max", "min to", "min. to max.", "to approx", "to approx.", "to a maximum of", "up to a max of", "rising to", "rising up to", "sloping to", "at eaves to", "at eaves rising to", "(at eaves) to", ", rising to",
    "to about", "to say", "to circa", "to c.", "to ~", "- approx", "or approx", "at the wall up to", "approx to approx", "down to", "min - max", "up to approx"])
def test_a_range_stays_a_range_whatever_words_stand_inside_it(between, low, high):
    for words in (f"ceiling {low} {between} {high}", f"{low} {between} {high} floor to ceiling"):
        for metres in (2.4, 2.7):
            assert says(words, metres), (words, metres)


def test_a_limit_or_a_range_of_another_part_of_the_text_leaves_the_measured_height_alone():
    for words in ("ceiling 2400, min 2000 headroom", "ceiling 2400, headroom up to 2000", "ceiling 2400 (max 2700)"):
        assert says(words, 2.4) == "", words


@pytest.mark.parametrize("words", ["ceiling type 1 - 2400", "ceiling type 2 / 2400", "room 1 and 2 ceiling 2400", "ceiling 2.4m = 2400", "ceiling 2400 x 1 layer", "RC1: ceiling 2400"])
def test_a_small_number_that_counts_or_names_is_no_end_of_a_range(words):
    assert says(words, 2.4) == ""


@pytest.mark.parametrize("thing", ["joists", "rafters", "roof truss", "beams", "purlins", "T.O.S.", "total rise", "slabs", "door heads", "wall plates", "ridges", "parapets", "sills", "cills", "lintels", "SSL", "slab", "floor to floor", "FFL-FFL", "floor to first floor", "storey height", "headroom", "window head", "wall plate", "ridge", "eaves", "parapet", "cill", "lintel"])
def test_every_other_thing_counts_on_either_side_of_the_number(thing):
    texts = (f"ceiling {thing} 2300", f"2.30m ceiling {thing}", f"{thing} 2300 ceiling", f"ceiling 2300 ({thing})", f"ceiling 2300, {thing}", f"{thing}: 2,300 to ceiling", f"15mm board, ceiling 2300 {thing}")
    assert [t for t in texts if "not floor to ceiling" not in says(t, 2.3)] == []


@pytest.mark.parametrize("words, metres", [
    ("2650 U/S of ceiling joists", 2.65), ("CEILING JOISTS 2650", 2.65), ("SSL to ceiling 2600", 2.6), ("2100 headroom to ceiling", 2.1), ("ceiling 2600 (u/s of rafters)", 2.6), ("ceiling 2600, to u/s of slab", 2.6),
    ("ceiling zone, ground floor to first floor 2700", 2.7), ("2700 floor-to-floor (ceiling by others)", 2.7), ("ceiling zone, floor 2700 to floor", 2.7), ("finished floor to finished floor 2700 incl. ceiling", 2.7), ("ceiling to storey height 2700", 2.7),
    ("2400 floor to ceiling, 2700 floor to floor", 2.7), ("2700 floor to floor, 2400 floor to ceiling", 2.7), ("floor to ceiling 2400 and floor to floor 2700", 2.7), ("2400 floor to ceiling 2700 floor to floor", 2.7),
    ("floor to ceiling: 2400 floor to floor: 2700", 2.7), ("floor to floor: 2700 ground, 2600 first", 2.6), ("2400 floor to ceiling, 2400 floor to floor", 2.4)])
def test_a_ceiling_word_does_not_clear_what_a_numbers_own_words_deny(words, metres):
    assert "not floor to ceiling" in says(words, metres)


@pytest.mark.parametrize("words, metres", [
    ("door 2100, ceiling 2400", 2.1), ("ceiling 2400 (window 2100)", 2.1), ("ceiling 2400 generally, 2300 to bathrooms", 2.3), ("hall: 2400 ceiling 2700 opening", 2.7)])
def test_a_ceiling_word_that_is_or_may_be_another_numbers_leaves_this_one_a_question(words, metres):
    assert "another number's" in says(words, metres)


@pytest.mark.parametrize("words, metres", [
    ("2400 floor to ceiling, 2700 floor to floor", 2.4), ("2700 floor to floor, 2400 floor to ceiling", 2.4), ("floor to ceiling 2400 and floor to floor 2700", 2.4), ("2400 floor to ceiling 2700 floor to floor", 2.4),
    ("2400 FFL-FCL / 2700 FFL-FFL", 2.4), ("2400 floor to ceiling, min 2000 headroom", 2.4), ("min. 2000 headroom; ceiling 2400", 2.4), ("minimum headroom 2000, ceiling 2400", 2.4), ("30 min fire rated ceiling 2400", 2.4),
    ("GROUND FLOOR - FFL TO FCL 2400", 2.4), ("ground floor - floor to ceiling 2400", 2.4), ("floor to ceiling ground floor 2400", 2.4), ("ceiling 2.4m / 2400", 2.4), ("CH2400", 2.4), ("2450 FFL - CEILING", 2.45), ("200 joists, ceiling 2400", 2.4), ("2400", 2.4)])
def test_a_number_keeps_its_own_ceiling_words_beside_another_numbers(words, metres):
    assert says(words, metres) == ""


@pytest.mark.parametrize("beside, wrong", [
    (("FFL to FCL",), ""), (("MIN CEILING HEIGHT",), "limit"), (("FFL to FCL", "MIN"), "limit"), (("U/S of ceiling joists",), "not floor to ceiling"), (("CH 2400", "FLOOR TO FLOOR"), "not floor to ceiling"),
    (("FFL to FCL", "min headroom"), ""), (("FFL to FCL", "MIN 2000 HEADROOM"), ""), (("ceiling height 2700", "FLOOR TO FLOOR"), "not floor to ceiling"),
    (("FFL to FFL", "FFL to FCL"), "not floor to ceiling"), (("FFL to FCL", "FFL to FFL"), "not floor to ceiling"), (("FFL to FCL", "ground to first floor"), "not floor to ceiling"),
    (("FFL to FCL", "3000 FFL to FFL"), ""), (("FFL to FCL", "u/s of joists"), ""), (("total rise",), "not floor to ceiling")])
def test_the_words_beside_a_number_are_read_by_the_same_rule(beside, wrong):
    """A ceiling word beside clears only where it stands in words that are not denied themselves, and not another number's."""
    got = says("2700", 2.7, beside, "V")
    assert wrong in got if wrong else got == ""


def test_a_limit_goes_into_no_sum_and_no_storey_height():
    numbers = {**NUMBERS, "S1.V8": num("S1.V8", 2.7, "2700 MIN"), "S1.N8": num("S1.N8", 0.015, "min 15mm lining"), "S1.N9": num("S1.N9", 0.2, "200mm joist at max 400 centres"),
               "S1.L8": num("S1.L8", 2.7, "FFL 2.700 MIN")}
    assert "limit" in work_out(pick("S1.V8", "S1.N1", says="height less thicknesses"), numbers).refused
    assert "limit" in work_out(pick("S1.V2", "S1.N1", "S1.N8", says="height less thicknesses"), numbers).refused
    assert work_out(pick("S1.V2", "S1.N9", says="height less thicknesses"), numbers).metres == 2.5
    assert "limit" in floor_to_floor(pick("S1.V8"), numbers).refused and "limit" in floor_to_floor(pick("S1.L8", "S1.L1"), numbers).refused


@pytest.mark.parametrize("words", ["First Floor Level 2.700", "SFL +2.700", "FL 2.700", "F.L. 2.700", "F.F.L. 2.700", "S.F.L. +2.700", "Floor lvl +2.700", "First floor 2.700", "Level 2: 2.700", "LEVEL 01 +2.700", "finished floors 2.700", "SSL 2.700", "T.O.S. 2.700"])
def test_a_floors_level_is_no_ceilings_however_it_is_written(words):
    numbers = {**NUMBERS, "S1.L8": num("S1.L8", 2.7, words)}
    assert "not floor to ceiling" in work_out(pick("S1.L8", "S1.L1", says="ceiling level less floor level"), numbers).refused


@pytest.mark.parametrize("words, beside", [("Ceiling level 2.440", ()), ("Ground floor ceiling level +2.440", ()), ("FCL 2.440 above floor level", ()), ("LEVEL 2.440", ()), ("+2.440", ("Ground floor",)), ("+2.440", ("FCL", "floor level"))])
def test_a_ceilings_level_is_taken_however_it_is_written(words, beside):
    numbers = {**NUMBERS, "S1.L8": num("S1.L8", 2.44, words, beside)}
    assert work_out(pick("S1.L8", "S1.L1", says="ceiling level less floor level"), numbers).metres == 2.44


def test_a_ceilings_level_said_above_a_floor_is_still_a_ceilings():
    numbers = {**NUMBERS, "S1.L7": num("S1.L7", 2.44, "FCL 2.440 above FFL"), "S1.L8": num("S1.L8", 2.7, "FCL 2.440, FFL 2.700")}
    assert work_out(pick("S1.L7", "S1.L1", says="ceiling level less floor level"), numbers).metres == 2.44
    assert "FFL" in work_out(pick("S1.L8", "S1.L1", says="ceiling level less floor level"), numbers).refused


@pytest.mark.parametrize("words", ["FFL 2.700", "SSL 2.650", "EAVES 2.400"])
def test_a_ceiling_label_beside_a_floors_level_does_not_make_it_a_ceiling(words):
    numbers = {**NUMBERS, "S1.L8": num("S1.L8", float(words[-5:]), words, beside=("FCL", "Kitchen ceiling"))}
    assert words[:3] in work_out(pick("S1.L8", "S1.L1", says="ceiling level less floor level"), numbers).refused


def test_a_bare_level_and_a_slab_less_its_printed_layers_are_still_taken():
    numbers = {**NUMBERS, "S1.L9": num("S1.L9", 2.43, "+2.430")}
    assert work_out(pick("S1.L9", "S1.L1", says="ceiling level less floor level"), numbers).metres == 2.43
    assert work_out(pick("S1.L4", "S1.L1", "S1.N1", "S1.N3", says="height less thicknesses"), numbers).metres == 2.435


def test_a_height_beside_a_joists_keeps_its_own_ceiling_word():
    numbers = {**NUMBERS, "S1.V9": num("S1.V9", 2.45, beside=("joist up to truss", "FFL to FCL"))}
    assert work_out(pick("S1.V9"), numbers).metres == 2.45


# ---- 5. two looks ----

ROOMS = [Room("RM1", "Kitchen", (100.0, 80.0)), Room("RM2", "Hall", (200.0, 80.0))]


def settled(a, b, rooms=ROOMS):
    return settle("Ground floor", rooms, (a, b), NUMBERS)


def both(k, rooms, **more):
    return look(k, rooms, **more), look(k, rooms, **more)


def test_two_looks_that_agree_give_the_height_with_its_sheet_and_words():
    a = look({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1"), "RM2": ("flat", "K1")})
    b = look({"K1": pick("S2.T3")}, {"RM1": ("flat", "K1"), "RM2": ("flat", "K1")})
    got = settled(a, b)
    assert [(h.rooms, h.metres, h.basis, h.sheet, h.page) for h in got.heights] == [(("RM1", "RM2"), 2.45, Basis.DIMENSIONED, "sheet S1", 1)]
    assert "FFL to FCL" in got.heights[0].how and got.asked == []


@pytest.mark.parametrize("first, second, cause", [
    (("flat", "K1"), ("flat", "K2"), "not sure"), (("flat", "K1"), ("cannot tell", ""), "not sure"), (("flat", "K1"), ("sloping or stepped", ""), "not sure"),
    (("sloping or stepped", ""), ("flat", ""), "not sure"), (("flat", ""), ("cannot tell", ""), "not printed"), (("flat", "K3"), ("flat", "K3"), "not sure"),
    (("flat", "K1"), ("none", ""), "not sure")])
def test_looks_that_differ_or_find_nothing_give_no_number_and_a_question(first, second, cause):
    ks = {"K1": pick("S1.V1"), "K2": pick("S2.T2"), "K3": pick("S1.V3")}
    got = settled(look(ks, {"RM1": first}), look(ks, {"RM1": second}), ROOMS[:1])
    assert got.heights == [] and got.sloping == [] and [(q.cause, q.rooms) for q in got.asked] == [(cause, ("RM1",))]


def test_a_ceiling_both_call_sloping_is_said_and_gets_no_number_and_a_stair_nothing():
    got = settled(*both({}, {"RM1": ("sloping or stepped", ""), "RM2": ("none", "")}))
    assert (got.heights, got.sloping, got.asked) == ([], ["RM1"], [])


def test_two_sheets_that_disagree_are_a_question_with_both_numbers():
    ks = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}
    got = settled(look(ks, {"RM1": ("flat", "K1", "K2")}), look({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1")}), ROOMS[:1])
    assert got.heights == [] and got.asked[0].cause == "sheets disagree"
    assert all(x in got.asked[0].says for x in ("2.450", "2.550", "sheet S1", "sheet S2"))
    near = {"K1": pick("S1.V1"), "K2": pick("S2.T3")}
    assert settled(*both(near, {"RM1": ("flat", "K1", "K2")}), ROOMS[:1]).asked == []


@pytest.mark.parametrize("words, metres, asked", [
    ("CH 2550 MIN", 2.55, True), ("hall: 2400 ceiling 2700 opening", 2.7, True), ("2650 u/s of ceiling joists", 2.65, True), ("CH 2460 MIN", 2.46, False), ("2700 FLOOR TO FLOOR", 2.7, False)])
def test_a_ceiling_height_against_a_rooms_is_asked_about_also_when_its_words_refuse_it(words, metres, asked):
    """A stricter refusal must not make a room sure: the other sheet still says something else. A height with no ceiling word at all is no rival."""
    numbers = {**NUMBERS, "S2.T9": num("S2.T9", metres, words)}
    got = settle("Ground floor", ROOMS[:1], both({"K1": pick("S1.V1"), "K2": pick("S2.T9")}, {"RM1": ("flat", "K1", "K2")}), numbers)
    assert [q.cause for q in got.asked] == (["sheets disagree"] if asked else []) and len(got.heights) == (0 if asked else 1)
    assert not asked or words in got.asked[0].says


def test_two_sheets_that_disagree_about_one_room_leave_the_others_their_height():
    """A garage's own section against the ceiling plan's note for the whole floor: only the garage is asked about."""
    ks = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}
    got = settled(*both(ks, {"RM1": ("flat", "K1"), "RM2": ("flat", "K2", "K1")}))
    assert [(h.rooms, h.metres) for h in got.heights] == [(("RM1",), 2.45)] and [(q.cause, q.rooms) for q in got.asked] == [("sheets disagree", ("RM2",))]


def test_a_height_for_the_rest_of_the_storey_needs_both_looks():
    k, r = {"K1": pick("S1.V1")}, {"RM1": ("flat", "K1"), "RM2": ("flat", "K1")}
    assert settled(*both(k, r, rest="K1")).rest.metres == 2.45
    assert settled(look(k, r, rest="K1"), look(k, r)).rest is None


def test_the_storeys_levels_come_from_both_looks_and_a_floor_to_floor_that_is_no_sum_of_levels_is_kept_too():
    up = {"id": "S1.L2", "less": ["S1.L1"]}
    got = settled(*both({}, {"RM1": ("none", "")}, floor="S1.L1", up=up), ROOMS[:1])
    assert (got.floor.metres, got.floor.sheet, got.floor_to_floor.metres, got.floor_to_floor.basis) == (0.0, "sheet S1", 2.7, Basis.CALCULATED)
    other = settled(look({}, {"RM1": ("none", "")}, floor="S1.L1", up=up), look({}, {"RM1": ("none", "")}, floor="S1.L2", up={"id": "S1.V1", "less": []}), ROOMS[:1])
    assert other.floor is None and other.floor_to_floor is None and [q.cause for q in other.asked] == ["not sure"]


def test_a_storeys_floor_level_printed_as_a_limit_is_asked_about():
    numbers = {**NUMBERS, "S1.L8": num("S1.L8", 2.7, "FFL 2.700 MIN")}
    got = settle("Ground floor", ROOMS[:1], both({}, {"RM1": ("none", "")}, floor="S1.L8"), numbers)
    assert got.floor is None and [(q.cause, q.rooms) for q in got.asked] == [("not sure", ())]


LESS_BOARD = "height less thicknesses"


def of_a_sum(first, rooms=ROOMS, others=(), rest=""):
    """Both looks work the hall's height out from `first` less a board."""
    numbers = {**NUMBERS, "S1.V9": first}
    said = both({"K1": pick("S1.V9", "S1.N3", says=LESS_BOARD)}, {r.id: ("none", "") if r.name != "Hall" else ("flat", "K1") for r in rooms}, rest=rest)
    return settle("Ground floor", rooms, said, numbers, others)


def test_a_sum_from_a_number_that_stands_in_another_room_is_assumed_and_asked_with_both_rooms():
    """The F-007 garage: both looks take a height printed in another room, less this room's board. Its floor may be lower."""
    got = of_a_sum(replace(num("S1.V9", 2.41), room="Kitchen"))
    assert got.heights == [] and [(h.rooms, h.metres, h.basis) for h in got.assumed] == [(("RM2",), 2.395, Basis.ASSUMED)]
    out = hand_on([(got, ROOMS, 50)])
    assert out["storeys"][0]["by_eye"] == [] and out["storeys"][0]["assumed"][0]["rooms"] == ["Hall"] and out["storeys"][0]["assumed"][0]["how"].startswith("assumed")
    assert len(out["questions"]) == 1 and all(w in out["questions"][0]["text"] for w in ("Hall", "Kitchen", "2.395", "assumed"))


@pytest.mark.parametrize("first, others, sure", [
    (replace(num("S1.V9", 2.41), room="HALL"), (), True), (num("S1.V9", 2.41), (), False),
    (replace(num("S1.V9", 2.41), room="Hall"), (Room("RM1", "hall", (1.0, 1.0)),), False),                # a hall upstairs too: which one is not known
    (num("S1.V9", 2.41, "GROUND FLOOR 2410"), (), True), (num("S1.V9", 2.41, beside=("Ground floor",)), (), True),
    (num("S1.V9", 2.41, "FIRST FLOOR 2410"), (), False), (num("S1.V9", 2.41, "ground to first floor 2410"), (), False)])
def test_a_sum_is_sure_only_from_a_number_of_that_room_or_that_storey(first, others, sure):
    got = of_a_sum(first, others=others)
    assert (len(got.heights), len(got.assumed), len(got.asked)) == ((1, 0, 0) if sure else (0, 1, 1))


def test_one_look_from_another_room_is_enough_to_ask():
    numbers = {**NUMBERS, "S1.V8": replace(num("S1.V8", 2.41), room="Hall"), "S1.V9": replace(num("S1.V9", 2.41), room="Kitchen")}
    looks = [look({"K1": pick(i, "S1.N3", says=LESS_BOARD)}, {"RM1": ("none", ""), "RM2": ("flat", "K1")}) for i in ("S1.V8", "S1.V9")]
    for pair in (looks, looks[::-1]):
        got = settle("Ground floor", ROOMS, pair, numbers)
        assert not got.heights and len(got.assumed) == 1 and "Kitchen" in got.asked[0].says


def test_a_sum_from_one_room_is_not_the_height_of_the_rest_of_the_storey():
    assert of_a_sum(replace(num("S1.V9", 2.41), room="Hall"), rest="K1").rest is None
    assert of_a_sum(num("S1.V9", 2.41, "GROUND FLOOR 2410"), rest="K1").rest.metres == 2.395


def test_a_word_outside_the_closed_sets_stops_the_run():
    with pytest.raises(ValueError, match="about right"):
        work_out(pick("S1.V3", says="about right"), NUMBERS)
    with pytest.raises(ValueError, match="high"):
        settled(*both({}, {"RM1": ("high", ""), "RM2": ("none", "")}))


@pytest.mark.parametrize("k, says", [
    (pick("S1.L2"), "a level less a level"), (pick("S1.V2", "S1.N1"), "a level less a level"), (pick("S1.N1"), "a level less a level"),
    (pick("S1.L3", "S1.L2"), "2.0 to 6.0"), (pick("S1.V6"), "2.0 to 6.0"), (pick("S1.L2", "S2.L1"), "two sheets")])
def test_a_floor_to_floor_that_cannot_be_one_is_refused(k, says):
    got = floor_to_floor(k, {**NUMBERS, "S1.V6": num("S1.V6", 1.9)})
    assert got.metres is None and says in got.refused


@pytest.mark.parametrize("numbers, may", [
    ([num("S1.N1", 2.0)], False), ([num("S1.L1", 0.0), num("S1.L2", 1.7)], False), ([num("S1.L1", 0.0), num("S1.L2", 1.8)], True),
    ([num("S1.V1", 1.7)], False), ([num("S1.V1", 6.1)], False), ([num("S1.V1", 2.4)], True), ([num("S1.T1", 2.4)], True), ([], False)])
def test_a_sheet_counts_when_a_number_on_it_may_be_a_rooms_height(numbers, may):
    assert may_hold(numbers) == may


def test_the_run_settles_no_answer_that_was_refused(tmp_path):
    """A look refused twice stays on disk: settling it alone stops, and writes nothing."""
    import json
    pytest.importorskip("pymupdf")
    run = _script("heights")
    bad = look({"K1": pick("S1.V3", says="about right")}, {"RM1": ("flat", "K1")})
    listed = {"numbers": [asdict(NUMBERS["S1.V3"])], "sheets": [{"id": "S1", "kind": SECTION, "title": "Section A-A", "storeys": []}], "near_copies": [], "rooms": {"Ground": [asdict(ROOMS[0])]}}
    (tmp_path / "listed.json").write_text(json.dumps(listed))
    for n in (1, 2):
        (tmp_path / f"ground_look{n}").mkdir()
        (tmp_path / f"ground_look{n}" / "heights.json").write_text(json.dumps(bad))
    with pytest.raises(Refused, match="about right"):
        run.settle_all({"storeys": [{"name": "Ground", "scale": 50}]}, tmp_path)
    assert not (tmp_path / "heights.json").exists()


LEVEL_LESS_LEVEL = "ceiling level less floor level"


def from_levels(words, beside=(), rest="", less="S1.L1"):
    """Both looks work the kitchen's height out from this level, 2.4 m up, less the floor's. It stands in the kitchen, so only its words can make it doubtful."""
    numbers = {**NUMBERS, "S1.L9": replace(num("S1.L9", 2.4, words, beside), room="Kitchen")}
    said = both({"K1": pick("S1.L9", less, says=LEVEL_LESS_LEVEL)}, {"RM1": ("flat", "K1"), "RM2": ("none", "")}, rest=rest)
    return settle("Ground floor", ROOMS, said, numbers)


@pytest.mark.parametrize("words", [
    "Ceiling level 2.400", "FCL 2.400", "Ground floor ceiling 2.400", "Soffit 2.400", "SOFFIT LEVEL +2.400", "U/S of first floor 2.400", "u/s first floor +2.400", "2.400 underside of the floor above", "UNDERSIDE OF ROOF 2.400",
    "U.S. of roof 2.400", "under side of flat roof 2.400", "2.400 u/s floor over", "u/s ceiling 2.400", "first floor soffit 2.400", "soffit of first floor 2.400", "U/S of roof at 2.400m AOD", "u/s next floor level 2.400"])
def test_a_level_its_words_call_a_ceiling_a_soffit_or_an_underside_is_the_top_of_a_room(words):
    got = from_levels(words)
    assert [h.metres for h in got.heights] == [2.4] and got.assumed == got.asked == []


def test_a_storeys_height_from_a_level_needs_the_ceilings_word_too():
    """The rest of the storey: the level names this storey, so only the ceiling's word is wanting."""
    for words, metres in (("Ground +2.400", None), ("Ground ceiling +2.400", 2.4)):
        got = from_levels(words, rest="K1").rest
        assert (got and got.metres) == metres


@pytest.mark.parametrize("words, beside", [
    ("+2.400", ()), ("Level 2.400", ()), ("2.400 AOD", ()), ("top of upstand 2.400", ()), ("toe 2.400", ()), ("Copings 2.400", ()), ("Zorb 2.400", ()), ("u/s of rooflight 2.400", ()), ("U/S roof light 2.400", ()),
    ("u/s of duct 2.400", ()), ("U/S of roof upstand 2.400", ()), ("u/s of floor duct 2.400", ()), ("underside of roof fascia 2.400", ()), ("duct soffit 2.400", ()), ("ceiling void 2.400", ()), ("Soffit FFL 2.400", ()), ("soffit of upstand 2.400", ()), ("soffit vent 2.400", ()), ("u/s roof-fascia 2.400", ()),
    ("+2.400", ("u/s of roof upstand",)), ("+2.400", ("top of upstand", "Ceiling")), ("+2.400", ("Ceiling", "top of upstand")), ("Level 2.400", ("Soffit", "toe")), ("top of upstand 2.400", ("Ceiling",)), ("T.O.W. +2.400", ("Ceiling",)), ("T/W 2.400", ("Ceiling",)), ("T 2.400", ("Ceiling",)), ("+2.400", ("FCL 2.450",)), ("+2.400", ("upstand",)), ("+2.400", ("ceiling 2.450, floor 0.000",))])
def test_a_level_no_word_calls_a_ceiling_is_assumed_and_asked_with_both_levels_as_printed(words, beside):
    got = from_levels(words, beside, rest="K1")
    assert got.heights == [] and got.rest is None and [(h.rooms, h.metres, h.basis) for h in got.assumed] == [(("RM1",), 2.4, Basis.ASSUMED)]
    asked = hand_on([(got, ROOMS, 50)])["questions"]
    assert len(asked) == 1 and all(w in asked[0]["text"] for w in (repr(words), "'FFL 0.000'", "Kitchen", "2.400 m", "assumed", "ceiling"))


@pytest.mark.parametrize("words", ["+2.400", "Level +2.400", "2.400m AOD", "2.400m A.O.D.", "LVL. +2.400", "at 2.400 m"])
def test_a_ceiling_word_beside_a_level_that_names_nothing_is_its_own(words):
    assert [h.metres for h in from_levels(words, ("FCL",)).heights] == [2.4]


@pytest.mark.parametrize("words", ["FFL 2.400", "First floor 2.400", "u/s of floor joists 2.400", "soffit of slab 2.400", "eaves soffit 2.400", "u/s first floor beams 2.400", "toe of floor 2.400"])
def test_a_floors_level_or_another_things_is_refused_whatever_underside_it_names(words):
    got = from_levels(words)
    assert not got.heights and not got.assumed and "cannot be it" in got.asked[0].says


def less_a_lining(words, beside=()):
    """The same sum with a printed layer taken off: the upper level is what the lining hangs from."""
    numbers = {**NUMBERS, "S1.L9": replace(num("S1.L9", 2.4, words, beside), room="Kitchen")}
    said = both({"K1": pick("S1.L9", "S1.L1", "S1.N3", says=LESS_BOARD)}, {"RM1": ("flat", "K1"), "RM2": ("none", "")})
    return settle("Ground floor", ROOMS, said, numbers)


@pytest.mark.parametrize("words, beside", [
    ("SSL 2.400", ()), ("FFL 2.400", ()), ("First floor 2.400", ()), ("Finished first floor level 2.400", ()), ("top of concrete slab 2.400", ()), ("T.O.S. +2.400", ()), ("u/s of joists 2.400", ()), ("underside of roof 2.400", ()), ("U/S rafters 2.400", ()),
    ("Soffit of slab 2.400", ()), ("FCL 2.400", ()), ("+2.400", ("SSL",)), ("+2.400", ("toe 2.650", "level", "SSL")), ("Level 2.400", ("First floor",))])
def test_a_level_less_its_layers_is_sure_where_words_say_what_the_layers_come_off(words, beside):
    got = less_a_lining(words, beside)
    assert [h.metres for h in got.heights] == [2.385] and got.asked == []


@pytest.mark.parametrize("words, beside", [
    ("+2.400", ()), ("toe 2.400", ()), ("top of upstand 2.400", ()), ("T.O.W. 2.400", ()), ("toe of floor 2.400", ()), ("slab upstand 2.400", ()), ("top of upstand 2.400", ("SSL",)), ("+2.400", ("SSL 2.650",)), ("+2.400", ("toe",)), ("+2.400", ("toe", "SSL")), ("+2.400", ("SSL", "toe")), ("eaves 2.400", ()), ("top 2.400", ())])
def test_a_level_less_its_layers_is_asked_about_where_no_word_says_what_they_come_off(words, beside):
    got = less_a_lining(words, beside)
    assert got.heights == [] and [(h.metres, h.basis) for h in got.assumed] == [(2.385, Basis.ASSUMED)]
    assert all(w in got.asked[0].says for w in (repr(words), "'FFL 0.000'", "assumed", "layers"))


def test_one_look_from_a_level_with_no_ceiling_word_is_enough_to_ask():
    numbers = {**NUMBERS, "S1.L9": num("S1.L9", 2.45, "+2.450", ("Ground",))}
    looks = [look({"K1": k}, {"RM1": ("flat", "K1"), "RM2": ("none", "")}) for k in (pick("S1.V1"), pick("S1.L9", "S1.L1", says=LEVEL_LESS_LEVEL))]
    for pair in (looks, looks[::-1]):
        got = settle("Ground floor", ROOMS, pair, numbers)
        assert not got.heights and len(got.assumed) == 1 and "'+2.450'" in got.asked[0].says


# ---- one storey's floor level on two sheets ----

def two_storeys(upper, lower="S1.L2", names=("Ground floor", "First floor"), less="S1.L1", level=None):
    """Ground: its floor S1.L1, floor to floor up to `lower`. First: its floor `upper`."""
    numbers = {**NUMBERS, "S1.L10": num("S1.L10", 0.02, "FFL 0.020"), **{x.id: x for x in (num("S2.L2", 2.725, "FFL 2.725"), num("S2.L3", 2.726, "FFL 2.726"), num("S2.L4", 2.89, "FFL 2.890"), num("S2.L5", 5.6, "FFL 5.600"), num("S1.L6", 2.89, "FFL 2.890"))}}
    none = {r.id: ("none", "") for r in ROOMS}
    done = [(settle(name, ROOMS, both({}, none, floor=floor, up=up), numbers), ROOMS, 50)
            for name, floor, up in zip(names, ("S1.L1", upper), ({"id": lower, "less": [less]}, None), strict=True)]
    return hand_on(done)


def test_two_sheets_that_print_two_levels_for_one_storey_are_one_question_and_no_level():
    got = two_storeys("S2.L4")
    assert len(got["questions"]) == 1 and got["questions"][0]["cause"] == "sheets disagree"
    text_ = got["questions"][0]["text"]
    assert all(w in text_ for w in ("floor level", "First floor", "2.700 m", "2.890 m", "'FFL 2.700'", "'FFL 2.890'", "sheet S1", "sheet S2")) and "Ground floor" not in text_
    ground, first = (s["levels"] for s in got["storeys"])
    assert ground["floor_level"]["number"] == 0.0 and ground["floor_to_floor"] is None and first["floor_level"] is None


@pytest.mark.parametrize("upper, asks", [("S2.L2", 0), ("S2.L3", 1), ("S1.L2", 0), ("S1.L6", 0)])
def test_levels_within_25_mm_or_on_one_sheet_are_no_question(upper, asks):
    got = two_storeys(upper)
    assert len(got["questions"]) == asks and (got["storeys"][1]["levels"]["floor_level"] is None) == bool(asks)


@pytest.mark.parametrize("names, asks", [(("Ground floor", "Second floor"), 0), (("First floor", "Second floor"), 1), (("Block A", "Block B"), 0), (("Lower ground floor", "Ground floor"), 1), (("GF", "FF"), 1)])
def test_the_storey_below_is_known_by_its_name(names, asks):
    assert len(two_storeys("S2.L4", names=names)["questions"]) == asks


def test_the_storeys_own_two_places_are_compared_too():
    """Its floor is on one sheet, and the lower end of its floor to floor on another."""
    numbers = {**NUMBERS, "S2.L8": num("S2.L8", 0.19, "FFL 0.190"), "S2.L9": num("S2.L9", 2.9, "FFL 2.900")}
    got = settle("Block A", ROOMS, both({}, {r.id: ("none", "") for r in ROOMS}, floor="S1.L1", up={"id": "S2.L9", "less": ["S2.L8"]}), numbers)
    out = hand_on([(got, ROOMS, 50)])
    assert [q["cause"] for q in out["questions"]] == ["sheets disagree"] and out["storeys"][0]["levels"] == {"floor_level": None, "floor_to_floor": None}


@pytest.mark.parametrize("ends_on", [2.75, 2.7, 2.89])
def test_where_a_storeys_level_clashes_no_floor_to_floor_ends_on_any_of_its_levels(ends_on):
    """Three sheets: the storey below ends on a third one's level, the same as one of the two or between them."""
    none = {r.id: ("none", "") for r in ROOMS}
    numbers = {x.id: x for x in (num("S1.L1", 0.0, "FFL 0.000"), num("S1.L2", ends_on, "FFL up"), num("S2.L1", 2.7, "FFL 2.700"), num("S3.L1", 2.89, "FFL 2.890"), num("S3.L2", 5.6, "FFL 5.600"))}
    low = settle("Ground floor", ROOMS, both({}, none, floor="S1.L1", up=pick("S1.L2", "S1.L1")), numbers)
    high = settle("First floor", ROOMS, both({}, none, floor="S2.L1", up=pick("S3.L2", "S3.L1")), numbers)
    out = hand_on([(low, ROOMS, 50), (high, ROOMS, 50)])
    assert len(out["questions"]) == 1 and [s["levels"]["floor_to_floor"] for s in out["storeys"]] == [None, None]
    assert out["storeys"][0]["levels"]["floor_level"]["number"] == 0.0 and out["storeys"][1]["levels"]["floor_level"] is None


def two_looks_at_a_floor(second_up):
    """The first floor's two looks take its floor from two sheets, 0.19 m apart. Its floor to floor: the first look says 2.7 m, the second as given."""
    none = {r.id: ("none", "") for r in ROOMS}
    numbers = {**NUMBERS, "S2.L4": num("S2.L4", 2.89, "FFL 2.890")}
    looks = look({}, none, floor="S1.L2", up=pick("S1.V2")), look({}, none, floor="S2.L4", up=second_up)
    return hand_on([(settle("First floor", ROOMS, looks, numbers), ROOMS, 50)])


def test_a_level_two_sheets_print_is_asked_once_not_also_as_not_sure():
    assert [q["cause"] for q in two_looks_at_a_floor(pick("S1.V2"))["questions"]] == ["sheets disagree"]
    assert [q["cause"] for q in two_looks_at_a_floor(None)["questions"]] == ["not sure", "sheets disagree"]      # its floor to floor is in doubt too: another thing


def test_what_was_settled_is_written_as_it_is_handed_on():
    got = two_storeys("S2.L4")
    assert [s["floor_to_floor"] for s in got["settled"]] == [None, None] and got["settled"][1]["floor"] is None
    assert [q["cause"] for q in got["settled"][1]["asked"]] == ["sheets disagree"]


def test_a_floor_to_floor_of_one_printed_number_needs_no_empty_list():
    got = settle("Ground floor", ROOMS, both({}, {r.id: ("none", "") for r in ROOMS}, floor="S1.L1", up={"id": "S1.V2"}), NUMBERS)
    assert got.floor_to_floor.metres == 2.7 and got.above_picks == () and [x.id for x in got.floor_picks] == ["S1.L1"]


def test_a_clash_of_levels_and_one_of_heights_share_one_question():
    ks, none = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}, {"RM2": ("none", "")}
    numbers = {**NUMBERS, "S2.L4": num("S2.L4", 2.89, "FFL 2.890")}
    low = settle("Ground floor", ROOMS, both(ks, {"RM1": ("flat", "K1", "K2"), **none}, floor="S1.L1", up={"id": "S1.L2", "less": ["S1.L1"]}), numbers)
    high = settle("First floor", ROOMS, both({}, {"RM1": ("none", ""), **none}, floor="S2.L4"), numbers)
    [q] = hand_on([(low, ROOMS, 50), (high, ROOMS, 50)])["questions"]
    assert all(w in q["text"] for w in ("Kitchen", "2.550", "First floor", "2.890")) and q["rooms"] == [["Ground floor", "Kitchen"], ["First floor"]]


# ---- 6. handed on ----

def handed(a, b, rooms=ROOMS, scale=50):
    return hand_on([(settled(a, b, rooms), rooms, scale)])


def test_the_items_are_the_shape_the_list_takes():
    pytest.importorskip("pymupdf")
    from proto.w1272.house import _eye
    k = {"K1": pick("S1.V1")}
    got = handed(*both(k, {"RM1": ("flat", "K1"), "RM2": ("sloping or stepped", "")}, rest="K1", floor="S1.L1"))
    items = got["storeys"][0]["by_eye"]
    assert [_eye(x).rooms for x in items] == [("Kitchen",)]                  # not the whole storey: the hall slopes
    h = _eye(items[0])
    assert isinstance(h, eye.Height) and h.number == 2.45 and h.source.drawing == "sheet S1" and h.source.page == 1 and not h.of_walls and h.printed == ("Kitchen",)
    assert got["storeys"][0]["ceilings"][0]["rooms"] == ["Hall"] and got["storeys"][0]["levels"]["floor_level"]["number"] == 0.0


def test_a_whole_storey_is_one_item_with_a_rooms_own_beside_it():
    k = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}
    items = handed(*both(k, {"RM1": ("flat", "K1"), "RM2": ("flat", "K2")}, rest="K1"))["storeys"][0]["by_eye"]
    assert [(x["number"], x.get("rooms")) for x in items] == [(2.45, None), (2.55, ["Hall"])]
    assert [x["printed"] for x in items] == [["Kitchen"], ["Hall"]]          # the storey's too: said of this very room, not only of the storey


def test_a_sum_is_not_handed_on_as_a_printed_height():
    got = handed(*both({"K1": pick("S1.V1", "S1.N3", says=LESS_BOARD)}, {"RM1": ("flat", "K1"), "RM2": ("none", "")}))["storeys"][0]
    items = [*got["by_eye"], *got["assumed"]]
    assert items and not any("printed" in x for x in items)


def test_a_height_printed_to_one_look_and_a_sum_to_the_other_is_not_handed_on_as_printed():
    numbers = {**NUMBERS, "S1.L9": num("S1.L9", 2.45, "Ground floor FCL 2.450")}
    one = look({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1")})
    two = look({"K1": pick("S1.L9", "S1.L1", says="ceiling level less floor level")}, {"RM1": ("flat", "K1")})
    for looks, printed in (((one, one), ["RM1"]), ((one, two), []), ((two, one), []), ((two, two), [])):
        got = settle("Ground floor", ROOMS[:1], looks, numbers)
        assert [h.metres for h in got.heights] == [2.45] and got.printed == printed


def test_two_rooms_of_one_name_go_by_a_place_in_each():
    rooms = [ROOMS[0], replace(ROOMS[1], name="Kitchen")]
    items = handed(*both({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1"), "RM2": ("flat", "K1")}), rooms=rooms)["storeys"][0]["by_eye"]
    assert items[0]["rooms"] == [[5.0, -4.0], [10.0, -4.0]]


def test_a_house_has_one_question_a_cause_however_many_rooms_and_storeys():
    ks = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}
    rooms = [Room(f"RM{n}", f"Room {n}", (n * 10.0, 80.0)) for n in range(1, 7)]
    a = look(ks, {**{f"RM{n}": ("flat", "K1", "K2") for n in (1, 2)}, "RM3": ("flat", "K2"), "RM4": ("flat", "K2"), "RM5": ("flat", ""), "RM6": ("flat", "")})
    b = look(ks, {**{f"RM{n}": ("flat", "K1", "K2") for n in (1, 2)}, "RM3": ("flat", ""), "RM4": ("flat", ""), "RM5": ("flat", ""), "RM6": ("flat", "")})
    one = settle("Ground floor", rooms, (a, b), NUMBERS), rooms, 50
    two = settle("First floor", rooms, (a, b), NUMBERS), rooms, 50
    asked = hand_on([one, two])["questions"]
    assert [q["cause"] for q in asked] == list(CAUSES) and all("Ground floor" in q["text"] and "First floor" in q["text"] for q in asked)
    assert "Room 5" in asked[-1]["text"]


def test_a_height_for_the_storey_is_not_handed_on_over_a_space_with_no_ceiling():
    """A lift both looks say has no ceiling: the list would give the storey's height to it too, so the rooms are named."""
    got = handed(*both({"K1": pick("S1.V1")}, {"RM1": ("flat", "K1"), "RM2": ("none", "")}, rest="K1"))
    assert [(x["number"], x.get("rooms")) for x in got["storeys"][0]["by_eye"]] == [(2.45, ["Kitchen"])] and got["questions"] == []


def test_a_doubt_about_the_levels_asks_for_the_levels():
    rooms = {"RM1": ("flat", "K1"), "RM2": ("flat", "K1")}
    ks = {"K1": pick("S1.V1"), "K2": pick("S2.T2")}
    only = handed(look(ks, rooms, floor="S1.L1"), look(ks, rooms, floor="S1.L2"))["questions"]
    assert len(only) == 1 and "floor level" in only[0]["text"] and "floor to ceiling" not in only[0]["text"] and "Ground floor" in only[0]["text"]
    two = handed(look(ks, rooms, floor="S1.L1"), look(ks, {**rooms, "RM2": ("flat", "K2")}, floor="S1.L2"))["questions"]
    assert len(two) == 1 and "floor to ceiling" in two[0]["text"] and "Hall" in two[0]["text"] and "floor level" in two[0]["text"]


# ---- 7. the scorer ----

def _scorer():
    return _script("score")


def _script(name):
    spec = importlib.util.spec_from_file_location(f"{name}_w1332", Path(__file__).parents[1] / "proto" / "w1332" / f"{name}.py")
    out = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(out)
    return out


@pytest.mark.parametrize("how, ceiling, mm, said, metres, verdict", [
    ("printed", "flat", 2400, "height", 2.425, "a: given"), ("worked out", "flat", 2400, "height", 2.43, "b: WRONG"), ("printed", "flat", 2400, "asked", None, "a: not given, asked"),
    ("printed", "sloping", None, "height", 2.4, "b: WRONG, one number for a slope or a step"), ("printed", "stepped", None, "sloping", None, "slope or step: sloping"),
    ("not shown", "not known", None, "height", 2.4, "c: NUMBER for not shown"), ("not shown", "not known", None, "assumed", 2.4, "c: assumed and asked, for not shown"),
    ("worked out", "flat", 2400, "assumed", 2.41, "a: not given, assumed and asked, right"), ("worked out", "flat", 2400, "assumed", 2.2, "a: not given, assumed and asked, wrong"), ("drawn only", "flat", None, "asked", None, "c: no number, drawn only")])
def test_the_scorer_gives_each_room_one_verdict(how, ceiling, mm, said, metres, verdict):
    assert _scorer().verdict({"how": how, "ceiling": ceiling, "mm": mm}, said, metres) == verdict


def test_the_scorer_pairs_two_rooms_of_one_name_by_their_place():
    rooms = [{"id": "RM1", "name": "Store", "at": (90, 90)}, {"id": "RM2", "name": "STORE", "at": (10, 10)}, {"id": "RM3", "name": "Hall", "at": (50, 50)}]
    truth = [{"room": "Store", "at_percent": [10, 10]}, {"room": "Store", "at_percent": [85, 85]}, {"room": "Attic", "at_percent": [50, 50]}]
    assert _scorer().pair(truth, rooms, (100, 100)) == {0: "RM2", 1: "RM1"}


def test_the_scorer_sees_a_storeys_height_laid_over_a_space_with_no_ceiling():
    truth = {"storeys": [{"rooms": [{"room": "Hall", "at_percent": [50, 50], "ceiling": "flat", "how": "printed", "mm": 2400}]}]}
    listed = {"rooms": {"Ground": [{"id": "RM1", "name": "Hall", "at": (50, 50)}, {"id": "RM2", "name": "Lift", "at": (10, 10)}]}}
    settled = {"storey": "Ground", "heights": [{"rooms": ["RM1"], "metres": 2.4}], "assumed": [], "asked": [], "sloping": [], "no_ceiling": ["RM2"]}

    def bad(*items):
        got, _ = _scorer().score(truth, listed, {"settled": [settled], "storeys": [{"by_eye": list(items)}]}, {"Ground": (100, 100)})
        return sum(n for k, n in got.items() if "NUMBER" in k)
    assert (bad({"number": 2.4}), bad({"number": 2.4, "rooms": ["Hall"]})) == (1, 0)
