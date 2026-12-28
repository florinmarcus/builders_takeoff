"""One page of an upload: its title block, its titles and its drawings, each with a box (W1.291). Sheets drawn here, every name and number invented.
Design: bim-reader-job.md, "The drawing list as built", rules 2, 3 and 4."""
from __future__ import annotations

import random

import pytest

pymupdf = pytest.importorskip("pymupdf")

from bim.reader.job.drawing_list import settled
from bim.reader.job.level_sheet import TextItem
from bim.reader.job.page_view import patches_of, thick, view
from bim.reader.job.storeys import WORDS, ground_level, storeys_in
from bim.reader.job.title_block import later, read_block
from bim.reader.job.titles import (
    is_title,
    joined_title,
    kinds_in,
    odd_scale,
    said,
    scales_in,
)
from tests.front_door_sheets import (
    A1,
    MM,
    Sheet,
    ground,
    house_in_single_lines,
    one,
    read,
    two_plans,
)


def test_words_of_a_title():
    assert said("Proposed Lower Ground Floor GA").storeys == ("lower ground",)
    assert said("GROUND FLOOR").kind == "floor plan"
    assert said("First Floor Joist Layout").kind == "structure plan"
    assert (said("Level 02 Small Power Plan").storeys, said("Level 02 Small Power Plan").purpose) == (("level 2",), "services")
    assert said("Ground & First Floor Plans").storeys == ("ground", "first")
    assert said("Plot 7 Ground Floor Plan").building == "plot 7"
    assert not is_title("First Floor FFL")
    assert not is_title("Refer to ground floor plan for the drain")
    assert not is_title("Structural Width")
    assert scales_in("1:50 @ A1, 1:100 @ A3") == [(50, "A1"), (100, "A3")]
    assert scales_in("fall 1:40 to drain") == []


def test_two_plans_and_a_table_on_one_sheet(tmp_path):
    s, f = two_plans(tmp_path)
    s.text(140, 440, "Door Schedule", 3)
    for k in range(30):                                      # rows this close are thick ink
        s.line((60, 445 + 1.5 * k), (300, 445 + 1.5 * k), 0.3)
    page, = read(s.save(f))
    plans = {d.storey: d for d in page.drawings if d.said.kind == "floor plan"}
    assert set(plans) == {"ground", "first"}
    assert plans["ground"].box == pytest.approx((52, 92, 308, 368), abs=5)
    assert plans["first"].box == pytest.approx((392, 92, 648, 368), abs=5)
    assert [d.said.kind for d in page.drawings if d.box is None] == ["schedule"]
    assert (page.block.number, page.block.revision, page.block.size, page.block.scales, page.block.title) == ("QX/300", "A", "A1", ((50, ""),), "Floor Plans")
    assert plans["ground"].rooms == 3


def test_titles_over_their_drawings(tmp_path):
    s = Sheet()
    for y, t in ((60, "Ground Floor Plan"), (320, "First Floor Plan")):
        s.titled(80, y - 9, t)
        s.plan(80, y + 10, 200, 150, dims=False)
    s.block("Floor Plans")
    page, = read(s.save(tmp_path / "a.pdf"))
    tops = {d.storey: round(d.box[1]) for d in page.drawings}
    assert tops == {"ground": pytest.approx(62, abs=3), "first": pytest.approx(322, abs=3)}


def test_the_boxes_of_the_title_block_are_no_drawing(tmp_path):
    s = Sheet()
    s.plan(80, 100, 655, 380)
    for y in range(20, 500, 40):                              # a column of framed boxes, hard against the plan
        s.wall(738, y, 835, y + 4)
    s.text(745, 470, "The Studio 7 Made Up Road Nowhere", 4)
    s.block("Ground Floor Plan")
    d, = read(s.save(tmp_path / "a.pdf"))[0].drawings
    assert d.box[2] == pytest.approx(739, abs=8)


def pale_plan(to, high=260):
    s = Sheet(grey=0.93)
    s.plan(80, 100, 240, high, dims=False)
    s.block("Ground Floor Plan")
    return s.save(to)


def test_a_pale_plan_is_found(tmp_path):
    v = view(pale_plan(tmp_path / "a.pdf"), 0)
    assert not patches_of(thick(v.share))                     # nothing at the first look
    assert v.patches()[0][2] - v.patches()[0][0] >= 200
    d, = read(tmp_path / "a.pdf")[0].drawings
    assert d.box and d.storey == "ground"


def test_a_row_of_a_table_is_no_title(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.titled(80, 400, "Ground Floor Plan", None)
    s.wall(490, 60, 600, 170)
    s.text(500, 193, "First Floor Plan", 6.5)
    s.text(570, 193, "123.4", 6.5)
    s.block("Ground Floor Plan")
    assert {d.storey for d in read(s.save(tmp_path / "a.pdf"))[0].drawings} <= {"ground", ""}


@pytest.mark.parametrize("text,floors", [
    ("Ground Floor Plan - Level 0", ("ground",)), ("Level 0 Ground Floor Plan", ("ground",)), ("L0 Plan", ("level 0",)), ("L00 Plan", ("level 0",)), ("Lvl 1 Plan", ("level 1",)), ("GF Plan", ("ground",)),
    ("Level -1 Plan", ("level -1",)), ("Level G Plan", ("ground",)), ("Lower Ground Floor Level Plan", ("lower ground",)), ("Upper Ground Floor Plan", ("upper ground",)), ("Raised Ground Floor Plan", ("upper ground",)),
    ("Lower Ground and Ground Floor Plans", ("lower ground", "ground")), ("Basement 2 Plan", ("basement 2",)), ("9th Floor Plan", ("floor 9",)), ("Ninth Floor Plan", ("floor 9",)), ("Level 1 to 3 Plan", ("level 1", "level 2", "level 3")),
    ("Levels 1 & 2 Plan", ("level 1", "level 2")), ("Second Fix Electrical - Ground Floor Plan", ("ground",)), ("Loft Conversion - First Floor Plan", ("first",)), ("Loft Conversion Plan", ("attic",)),
    ("Ground and Level 1 Plans", ("ground", "level 1")), ("Ground Floor Plan 1 : 50", ("ground",)), ("Plot 2 Level 1 Plan", ("level 1",)), ("Level 1 - 1:100", ("level 1",)),
    ("Level B4 Plan", ("basement 4",)), ("Level B0 Plan", ()), ("Level B1 to B3 Plan", ("basement", "basement 2", "basement 3")), ("Levels B1 & B2 Plan", ("basement", "basement 2")), ("Levels B1, G and 2 Plan", ("basement", "ground", "level 2")),
    ("Level B0 to B2 Plan", ()), ("Level 2 to B1 Plan", ("ground", "basement", "level 2", "level 1")), ("Level G to 2 Plan", ("ground", "level 1", "level 2")), ("Level B1 to 3 Plan", ("basement", "ground", "level 1", "level 2", "level 3")), ("Levels B1, G to 2 Plan", ("basement", "ground", "level 1", "level 2")),
    ("Ground to Level 3 Plan", ("ground", "level 1", "level 2", "level 3")), ("Lower Ground to Second Floor Plan", ("lower ground", "ground", "first", "second")), ("Level 1, 3 to 5 Plan", ("level 1", "level 3", "level 4", "level 5")), ("Level G to P2 Plan", ()), ("Level Two Plan", ("level 2",)), ("Levels One to Three Plan", ("level 1", "level 2", "level 3")), ("Level 1 & 2 Plan", ("level 1", "level 2")), ("Level P1 Plan", ()), ("Level RF Plan", ()), ("Basement 0 Plan", ()), ("Basement 4 Plan", ("basement 4",)),
])
def test_what_floor_a_line_names(text, floors):
    assert storeys_in(text) == floors


@pytest.mark.parametrize("own,sheet,kind,storey,status", [
    ("FIRST FLOOR|CEILING PLAN", "Plans", "ceiling plan", "first", ""), ("GROUND FLOOR PLAN|AS EXISTING", "Plans", "floor plan", "ground", "existing"), ("GENERAL ARRANGEMENT|GROUND FLOOR", "Plans", "floor plan", "ground", ""),
    ("First Floor Plan", "Steelwork", "structure plan", "first", ""), ("Ground Floor Plan", "Floor Plans and Sections", "floor plan", "ground", ""), ("Floor Plan", "Second Floor", "floor plan", "second", ""),
])
def test_a_title_on_two_lines_and_on_a_sheet_with_its_own(tmp_path, own, sheet, kind, storey, status):
    d, = read(one(sheet, own=own).save(tmp_path / "a.pdf"))[0].drawings
    assert (d.said.kind, d.storey, d.said.status) == (kind, storey, status) and d.box


def test_two_titles_one_over_the_other_are_two():
    assert joined_title("FIRST FLOOR", "CEILING PLAN") and not joined_title("Ground Floor Plan", "First Floor Plan")


def plan(tmp_path, **more):
    return max(read(ground(**more).save(tmp_path / "a.pdf"))[0].drawings, key=lambda d: d.rooms)


def test_the_box_grows_to_rooms_its_lines_join(tmp_path):
    def foot(s):
        for a, b in (((120, 360), (120, 400)), ((120, 400), (220, 400)), ((220, 400), (220, 360))):
            s.line(a, b, 0.2)
        s.text(150, 384, "Dining Room")
    assert plan(tmp_path, after=foot).box[3] >= 400
    assert max(d.box[2] for d in read(ground(after=house_in_single_lines(0.0, 0.1)).save(tmp_path / "b.pdf"))[0].drawings) >= 555      # joined, or a drawing of its own


def test_rooms_no_lines_join_are_kept_for_a_question(tmp_path):
    page, = read(ground(after=lambda s: [s.text(x, 480, r) for x, r in ((90, "Dining Room"), (200, "Study"))]).save(tmp_path / "a.pdf"))
    assert len(page.stray) == 2 and page.drawings[0].box[3] < 380
    page, = read(ground(after=lambda s: [s.text(500, 100 + 6 * k, r) for k, r in enumerate(("Dining Room", "Study", "Bedroom"))]).save(tmp_path / "b.pdf"))
    assert not page.stray                                     # a table


def test_a_plan_beside_the_title_block_is_not_cut(tmp_path):
    s = Sheet()
    s.plan(80, 60, 700, 380)
    s.block("Ground Floor Plan")
    assert read(s.save(tmp_path / "s.pdf"))[0].drawings[0].box[2] >= 780
    assert plan(tmp_path, w=500, h=460).box[3] >= 560


def test_two_large_drawings_are_two(tmp_path):
    page, = read(ground(after=lambda s: s.plan(420, 100, 230, 250, ("Bedroom", "Bathroom"), dims=False)).save(tmp_path / "a.pdf"))
    assert [(d.storey, d.said.kind) for d in page.drawings] == [("ground", "floor plan"), ("ground", "")] and page.drawings[0].box[2] < 340


def test_a_pale_drawing_beside_a_dark_one(tmp_path):
    s = Sheet(grey=0.93)
    s.plan(80, 100, 240, 260, dims=False)
    s.pg.draw_rect((450 / MM, 100 / MM, 560 / MM, 200 / MM), color=(0, 0, 0), fill=(0.2, 0.2, 0.2))
    assert len(view(s.save(tmp_path / "a.pdf"), 0).patches()) == 2


def test_one_numbering_of_the_levels(tmp_path):
    def floors(*titles):
        return [d.storey for p in settled(read(*(one(t).save(tmp_path / f"{len(titles)}{t}.pdf") for t in titles))) for d in p.drawings]
    assert floors("Level -1 Plan", "Ground Floor Plan", "Level 1 Plan") == ["basement", "ground", "first"]
    assert floors("Ground Floor Plan - Level 1", "Level 2 Plan") == ["ground", "first"]
    assert floors("Level 1 Plan", "Level 2 Plan", "Level 3 Plan", "Level 4 Plan") == ["level 1", "level 2", "level 3", "level 4"]


def test_an_item_of_a_list_is_no_title(tmp_path):
    """"D. First Floor Garden Elevation" in a list of open points, nearer the plan than its own title."""
    def notes(s):
        for k, t in enumerate(("C. Shed to be moved", "D. First Floor Garden Elevation", "E. Colour of the gate")):
            s.text(200, 372 + 7 * k, t, 6.4)
    d = plan(tmp_path, own="GA Plan - Ground Floor", after=notes)
    assert (d.title, d.said.kind) == ("GA Plan - Ground Floor", "floor plan")
    assert is_title("1. Ground Floor Plan")                    # alone, with a number: a title


def test_a_fire_diagram_is_a_poorer_plan():
    s = said("Second Floor Fire Diagram")
    assert is_title("Second Floor Fire Diagram") and (s.kind, s.storeys, s.purpose) == ("floor plan", ("second",), "fire")


def only(tmp_path, s, name="a.pdf"):
    return read(s.save(tmp_path / name))[0]


def test_the_sheets_level_does_not_change_the_drawings_own(tmp_path):
    assert only(tmp_path, one("Level 2 Plan", own="Level 1 Plan")).drawings[0].storey == "level 1"
    assert only(tmp_path, one("Second Floor Plan", own="Level 1 Plan"), "b.pdf").drawings[0].storey == "second"


def test_a_small_store_goes_with_the_plan_and_a_large_one_does_not(tmp_path):
    def beside(w):
        def after(s):
            s.wall(345, 110, 345 + w, 116)
            s.wall(345, 110 + w, 345 + w, 116 + w)
            s.wall(345, 110, 351, 116 + w)
            s.text(355, 130, "Store")
        return after
    d, = only(tmp_path, ground(after=beside(45))).drawings
    assert d.box[2] >= 390
    page = only(tmp_path, ground(after=beside(110)), "b.pdf")
    assert len(page.drawings) == 2 and page.drawings[0].box[2] < 345


@pytest.mark.parametrize("number,storey,building,kind,purpose", [
    ("9999-AR-QA-02-DR-A-2000", "second", "qa", "floor plan", "general"), ("9999-ST-QA-B1-DR-S-2000", "basement", "qa", "structure plan", "general"), ("9999-ME-QA-00-DR-E-2000", "ground", "qa", "floor plan", "services"),
    ("9999-AR-ZZ-XX-DR-A-2000", "", "", "floor plan", "general"),
])
def test_a_sheet_number_says_building_level_and_trade(tmp_path, number, storey, building, kind, purpose):
    d, = only(tmp_path, one("Setting Out Plan", number)).drawings
    assert (d.storey, d.said.building, d.said.kind, d.said.purpose) == (storey, building, kind, purpose)


def test_a_number_that_only_the_files_name_confirms(tmp_path):
    s = one("Ground Floor Plan", "")
    s.text(300, 560, "ZQ-1234", 4)
    block = only(tmp_path, s, "ZQ-1234 A.pdf").block
    assert (block.number, block.number_how) == ("ZQ-1234", "printed on the sheet and in the file's name")
    s = one("Ground Floor Plan", "")
    s.text(300, 560, "ZQ-1234", 4)
    assert only(tmp_path, s, "other.pdf").block.number == ""


@pytest.mark.parametrize("printed,revision,unread", [("C02", "C02", ""), ("P03.1", "P03.1", ""), ("Second issue", "", "Second issue"), ("", "", "")])
def test_a_revision_nobody_can_read_is_not_none(tmp_path, printed, revision, unread):
    block = only(tmp_path, ground(rev=printed)).block
    assert (block.revision, block.unread) == (revision, unread)


def test_a_frame_round_three_titles_has_none_of_their_names(tmp_path):
    s = Sheet()
    for k, name in enumerate(("Ground Floor Plan", "First Floor Plan", "Drainage survey plans (GF FF)")):
        s.text(100, 180 + 40 * k, name, 6.5)
    for box in ((40, 60, 46, 460), (600, 60, 606, 460), (40, 60, 606, 66), (40, 454, 606, 460)):
        s.wall(*box)
    page = only(tmp_path, s)
    framed = [d for d in page.drawings if d.box]
    assert [(d.title, d.said.kind) for d in framed] == [("", "")]


@pytest.mark.parametrize("code,storey", [("B4", "basement 4"), ("B0", ""), ("11", "floor 11"), ("RF", ""), ("ZZ", ""), ("LG", "lower ground"), ("M1", "")])
def test_a_level_code_nobody_knows_names_no_floor(tmp_path, code, storey):
    assert only(tmp_path, one("General Arrangement", f"9999-AR-QA-{code}-DR-A-2000")).drawings[0].storey == storey


def test_the_number_of_the_ground_floor():
    said = [(1, "first")] * 12 + [(2, "second")] * 7
    assert ground_level((), [*said, (0, "third")]) == 0
    assert ground_level((), [*said[:3], (0, "third")]) is None               # one of four is no misprint
    assert ground_level(("ground",), [(0, "ground"), (1, "ground")]) is None
    assert (ground_level((), [(1, "ground")]), ground_level(("level 0", "level 1"), ()), ground_level(("level 1",), ())) == (1, 0, None)


def test_titles_that_disagree_leave_a_level_its_number(tmp_path):
    pages = [only(tmp_path, one(t), f"{k}.pdf") for k, t in enumerate(("Ground Floor Plan - Level 0", "Ground Floor Plan - Level 1", "Level 2 Plan"))]
    assert settled(pages)[2].drawings[0].storey == "level 2" and settled([pages[0], pages[2]])[1].drawings[0].storey == "second"


@pytest.mark.parametrize("numbers,buildings", [
    (("9999-AR-QA-00-DR-A-1", "9999-ST-QB-00-DR-S-1"), ["", ""]),             # each maker has a code of its own for the one building
    (("9999-AR-QA-00-DR-A-1", "9999-AR-QB-00-DR-A-2"), ["qa", "qb"]), (("9999-AR-QA-00-DR-A-1", "9999-AR-QB-00-DR-A-2", "9999-ST-QA-00-DR-S-1"), ["qa", "qb", "qa"]),
])
def test_when_the_buildings_in_the_numbers_are_buildings(tmp_path, numbers, buildings):
    pages = [only(tmp_path, one("Ground Floor Plan", n), f"{k}.pdf") for k, n in enumerate(numbers)]
    assert [p.drawings[0].said.building for p in settled(pages)] == buildings


@pytest.mark.parametrize("note,to_scale", [("NTS", False), ("Not to scale", False), ("1 : 50", True)])
def test_a_note_by_the_title_says_not_to_scale(tmp_path, note, to_scale):
    assert only(tmp_path, one("Ground Floor Plan", own="Ground Floor Plan", note=note)).drawings[0].to_scale is to_scale


def test_one_room_name_outside_is_a_note_and_two_are_kept(tmp_path):
    def names(*rooms):
        return lambda s: [s.text(450, 200 + 60 * k, r) for k, r in enumerate(rooms)]
    assert only(tmp_path, ground(after=names("Bathroom"))).stray == ()
    assert len(only(tmp_path, ground(after=names("Bathroom", "Bedroom")), "b.pdf").stray) == 2


@pytest.mark.parametrize("text,floors", [
    ("First to Third Floor Plan", ("first", "second", "third")), ("1st-3rd Floor Plans", ("first", "second", "third")), ("Ground Floor - Third Floor", ("ground", "first", "second", "third")), ("Second/Third Floor Plan", ("second", "third")),
    ("Ground Floor Plan - 12 First Avenue", ("ground",)), ("First to Loft Floor Plan", ()),
])
def test_runs_of_floors_and_streets(text, floors):
    assert storeys_in(text) == floors


@pytest.mark.parametrize("title,kind,purpose,status,also", [
    ("Ground Floor Plan and Site Plan", "floor plan", "general", "", ("site plan",)), ("Ground Floor and Site Plan", "floor plan", "general", "", ("site plan",)), ("Ground Floor Plan with Roof Terrace", "floor plan", "general", "", ("roof plan",)),
    ("Ground Floor Plan showing Roof Over", "floor plan", "general", "", ("roof plan",)), ("Ground Floor Plan & External Works", "floor plan", "general", "", ("site plan",)), ("Landscape and Ground Floor Plan", "floor plan", "general", "", ("site plan",)),
    ("Ground Floor Plan and Door Schedule", "floor plan", "general", "", ("schedule",)), ("Ground Floor Plan - New WC and Shower Room", "floor plan", "general", "", ()), ("Ground Floor Plan & Staircase", "floor plan", "general", "", ()),
    ("Ground Floor WC Plan", "floor plan", "one room", "", ()), ("Ground Floor Plan - Electrical", "floor plan", "services", "", ()), ("Electrical Plan - Ground Floor", "floor plan", "services", "", ()), ("Ground Floor Plan - Flat Type 3", "floor plan", "one flat", "", ()),
    ("Ground Floor Section Plan", "floor plan", "a floor plan or a section", "", ()), ("Ground Floor Plan - Steelwork", "floor plan", "a floor plan or a structure plan", "", ()), ("Reflected Ceiling Plan - Ground Floor", "ceiling plan", "general", "", ()),
    ("Ground Floor Joist Plan", "structure plan", "general", "", ()), ("Plan at First Floor Level", "floor plan", "general", "", ()), ("GA Plan - Ground Floor", "floor plan", "general", "", ()), ("Roof Plan", "roof plan", "general", "", ()),
    ("Ground Floor and First Floor Joist Layout", "structure plan", "general", "", ()), ("Existing Ground Floor", "floor plan", "general", "existing", ()), ("Ground Floor Setting Out Details", "detail", "general", "", ()),
    ("Proposed Rear Extension - Existing Ground Floor Plan", "floor plan", "general", "existing", ("proposed",)), ("Existing House - Ground Floor Plan as Proposed", "floor plan", "general", "proposed", ("existing",)),
    ("Existing and Proposed Ground Floor Plan", "floor plan", "general", "proposed", ("existing",)), ("Existing Plan, Proposed Rear Extension", "floor plan", "general", "proposed", ("existing",)),
])
def test_a_title_says_all_it_names_and_one_place_chooses(title, kind, purpose, status, also):
    s = said(title)
    assert (s.kind, s.purpose, s.status, s.also) == (kind, purpose, status, also)


def test_a_sheet_of_two_kinds():
    assert kinds_in("Ground Floor and Roof Plan") == ("floor plan", "roof plan") and kinds_in("Ground Floor Plan with Roof Terrace") == ("floor plan",)
    assert kinds_in("Ground Floor and First Floor Joist Layout") == ("structure plan",)


def test_a_run_of_floors_is_a_title_and_a_note_is_not():
    assert is_title("First to Third Floor Plan") and not is_title("Refer to Ground Floor Plan")


def block(*cells, size=A1):
    """A plan and the cells of a title block: (x, y, label, value under it)."""
    s = Sheet(size)
    s.plan(80, 100, 240, 260)
    for x, y, label, value in ((741, 504, "Title:", "Ground Floor Plan"), (741, 560, "Scale:", "1 : 50"), *cells):
        s.text(x, y, label, 2)
        if value:
            s.text(x, y + 5, value, 4)
    return s


@pytest.mark.parametrize("cells,number,revision,unread", [
    ((("Drawing No:", "QX/301"), ("Rev:", ""), ("Drawn:", "JB")), "QX/301", "", ""), ((("Drawing No:", "QX/301"), ("Rev:", "Tender"), ("Drawn:", "JB")), "QX/301", "", "Tender"),
    ((("Drawing No:", ""), ("Date:", "12.03.2024"), ("Rev:", "A")), "", "A", ""), ((("Drawing No:", "QX/301"), ("Rev:", ""), ("Size:", "A1")), "QX/301", "", ""),
    ((("Drawing No:", "QX/301 Rev B"), ("Drawn:", "")), "QX/301", "B", ""), ((("Drawing No:", "QX/301"), ("Rev:", "1.2")), "QX/301", "", "1.2"), ((("Drawing No:", "QX/301"), ("Rev:", "102")), "QX/301", "", "102"),
    ((("Drawing No:", "QX/301"), ("Rev:", "2024-03-12")), "QX/301", "", "2024-03-12"), ((("Drawing No:", "QX/301"), ("Rev:", "B 12/03/24")), "QX/301", "B", ""), ((("Drawing No:", "QX/301"), ("Drawn:", "zz")), "QX/301", "", "no place for a revision found"),
])
def test_a_value_stands_in_the_cell_of_its_own_label(tmp_path, cells, number, revision, unread):
    got = only(tmp_path, block(*((741 + 25 * k, 530, *c) for k, c in enumerate(cells)))).block
    assert (got.number, got.revision, got.unread) == (number, revision, unread)


@pytest.mark.parametrize("rows,revision", [(("A", "B", "C"), "C"), (("C", "B", "A"), "C"), (("P01", "P02", "C01"), "C01"), (("A", "2"), ""), (("A", "B", "1.2"), ""), (("1.2", "B", "A"), ""), (("-", "A"), "A"), (("A", "-"), "A"), (("A", "12.03.24", "C"), ""), (("12.03.24", "B"), "")])
def test_in_a_table_of_revisions_the_latest_row_counts(tmp_path, rows, revision):
    s = block((741, 530, "Drawing No:", "QX/301"), (800, 530, "Drawn:", "zz"))
    for x, label in ((780, "Rev"), (795, "Description")):
        s.text(x, 500, label, 2)
    for k, r in enumerate(rows):
        s.text(780, 504 + 4 * k, r, 2.5)
        s.text(795, 504 + 4 * k, "Walls moved", 2.5)
    got = only(tmp_path, s).block
    assert got.revision == revision and bool(got.unread) == (not revision)


@pytest.mark.parametrize("degrees", [90, 180, 270])
def test_a_title_block_that_runs_another_way(tmp_path, degrees):
    s = ground()
    s.done()
    s.pg.set_rotation(degrees)
    s.doc.save(tmp_path / "a.pdf")
    got = read(tmp_path / "a.pdf")[0].block
    assert (got.number, got.revision, got.size, got.scales) == ("QX/301", "A", "A1", ((50, ""),))


def table(s, x, y, rows=5, title="Window Schedule"):
    s.text(x + 5, y - 4, title, 5)
    s.wall(x, y, x + 120, y + 12 * rows + 8)
    for k in range(rows):
        for c, t in enumerate((f"W{k}", ("Kitchen", "Hall", "Lounge", "Study", "Landing")[k % 5], "1200")):
            s.text(x + 5 + 40 * c, y + 10 + 12 * k, t)
    return s


@pytest.mark.parametrize("rooms", [("Bedroom", "Landing", "Study"), ("Zork",)])
def test_a_plan_under_the_title_of_a_table_is_a_drawing(tmp_path, rooms):
    s = ground()
    s.plan(480, 100, 200, 260, rooms, dims=False)
    s.text(500, 94, "Window Schedule", 5)
    got = only(tmp_path, s).drawings
    assert {(d.said.kind, d.box is not None) for d in got} == {("floor plan", True), ("schedule", False), ("", True)}


def test_a_table_is_no_drawing_whatever_rooms_it_lists(tmp_path):
    got = only(tmp_path, table(ground(), 480, 100))
    assert {d.said.kind for d in got.drawings} == {"floor plan", "schedule"} and not got.stray


def thin(s, x=400, y=100, rooms=(("Bedroom", 40, 60), ("Bathroom", 140, 80), ("Study", 45, 150), ("Landing", 150, 160))):
    """A plan in thin lines: no patch."""
    for a, b in (((0, 0), (200, 0)), ((200, 0), (200, 200)), ((200, 200), (0, 200)), ((0, 200), (0, 0)), ((100, 0), (100, 200))):
        s.line((x + a[0], y + a[1]), (x + b[0], y + b[1]), 0.1)
    for r, dx, dy in rooms:
        s.text(x + dx, y + dy, r)
    return s


def test_rooms_on_a_sheet_without_a_plan_are_kept(tmp_path):
    s = Sheet()
    s.wall(60, 100, 250, 200)
    s.titled(60, 240, "Section A-A")
    s.block("", "QX/500")
    assert len(only(tmp_path, thin(s)).stray) == 4
    assert not only(tmp_path, thin(Sheet(), rooms=(("Bathroom:", 40, 60), ("Kitchen fittings", 140, 80), ("Study", 45, 150)))).stray
    in_rows = Sheet()                                          # a table in thin lines: a name, and its values behind it
    for k, r in enumerate(("Kitchen", "Study")):
        in_rows.text(60, 100 + 20 * k, r)
        in_rows.text(85, 100 + 20 * k, "12.5 m2 vinyl")
    assert not only(tmp_path, in_rows).stray


@pytest.mark.parametrize("a,b,later_", [("A", "B", False), ("AA", "Z", True), ("Z", "AA", False), ("P01.2", "P01.1", True), ("P02", "P01.9", True), ("C1", "P9", True), ("T1", "C1", False), ("B", "C2", None), ("X1", "P1", None), ("A", "A", None), ("", "A", False)])
def test_the_order_of_revisions(a, b, later_):
    assert later(a, b) == later_


@pytest.mark.parametrize("line,title", [("Ground Floor Plan", True), ("Ground Floor Plan 12/03/24", False), ("Ground Floor Plan,", False), ("Ground Floor Plan Zork Blim Quax Wibble", True), ("Ground Floor Plan Zork Blim Quax Wibble Snark", False)])
def test_a_title_is_short_and_has_no_date(line, title):
    assert is_title(line) == title


@pytest.mark.parametrize("other,revision,unread", [("C", "", "A / C"), ("A", "A", ""), ("Tender", "A", "")])
def test_a_second_place_for_the_revision(tmp_path, other, revision, unread):
    """Two that are read must agree; a word there, "Issue: tender", leaves the one beside the number."""
    s = ground()
    s.text(741, 470, "Rev:", 2)
    s.text(741, 475, other, 4)
    got = only(tmp_path, s).block
    assert (got.revision, got.unread) == (revision, unread)


def test_a_label_and_its_value_in_one_text(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    for k, t in enumerate(("Title: Ground Floor Plan", "Drawing No QX/301", "Rev B", "Scale: 1 : 50")):
        s.text(741, 504 + 12 * k, t)
    got = only(tmp_path, s).block
    assert (got.number, got.revision) == ("QX/301", "B")


@pytest.mark.parametrize("text,floors", [("Basement 2 Plan", ("basement 2",)), ("Basement 1 of 2", ("basement",)), ("Basement 1/2", ())])
def test_a_sheet_of_the_basement_is_no_basement_2(text, floors):
    assert storeys_in(text) == floors


def test_a_box_does_not_grow_over_the_drawing_beside_it(tmp_path):
    """A name beyond the neighbour, in lines that hang together with the plan."""
    s = Sheet()
    s.plan(60, 100, 150, 260)
    s.titled(60, 400, "Ground Floor Plan")
    s.wall(260, 150, 360, 250)
    s.titled(260, 290, "Section A-A")
    for a, b in (((60, 104), (560, 104)), ((560, 104), (560, 356)), ((560, 356), (60, 356)), ((60, 356), (60, 104))):
        s.line(a, b, 0.5)
    s.text(450, 180, "Bedroom")
    s.text(480, 280, "Study")
    s.block("Ground Floor", "QX/301")
    got = only(tmp_path, s)
    plan = next(d for d in got.drawings if d.said.kind == "floor plan")
    assert plan.box[2] < 260 and len(got.stray) == 2


def test_the_plan_of_a_sheet_with_sections_is_the_drawing_with_rooms(tmp_path):
    kinds = [only(tmp_path, one("Ground Floor Plan and Sections", rooms=r), f"{k}.pdf").drawings[0].said.kind for k, r in enumerate((("Kitchen", "Hall"), ("Zork",)))]
    assert kinds == ["floor plan", ""]


def test_what_is_a_title_among_others(tmp_path):
    s = two_drawings()
    s.titled(80, 400, "Ground Floor Plan")
    s.titled(480, 400, "First Floor Plan", None)                       # no scale by it, and letters as large
    s.text(300, 480, "Second Floor Plan")                              # small letters: a word in a note
    s.text(600, 480, "Not to scale")                                   # by no title
    s.block("Floor Plans")
    got = only(tmp_path, s).drawings
    assert [(d.title, d.to_scale) for d in got] == [("Ground Floor Plan", True), ("First Floor Plan", True)]


def two_drawings():
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.plan(480, 100, 200, 260, ("Bedroom", "Landing"))
    return s


def test_one_name_twice_is_no_plan(tmp_path):
    assert not only(tmp_path, thin(Sheet(), rooms=(("Study", 40, 60), ("Study", 150, 90)))).stray


@pytest.mark.parametrize("cells,number,revision", [
    (((741, 530, "Drawing No:", "QX/301"), (741, 545, "Rev:", ""), (741, 552, "Drawn:", ""), (741, 556, "JB", "")), "QX/301", ""),     # one label under another: its value is not the first one's
    (((741, 530, "Drawing No:", ""), (760, 530, "Rev:", ""), (772, 530, "B2", "")), "", "B2"),                                          # in one row
])
def test_a_value_beyond_another_label_is_not_ours(tmp_path, cells, number, revision):
    got = only(tmp_path, block(*cells)).block
    assert (got.number, got.revision) == (number, revision)


def test_words_that_run_another_way_are_no_value(tmp_path):
    s = block((741, 530, "Drawing No:", "QX/301"), (780, 530, "Rev:", ""))
    s.pg.insert_text((782 / MM, 545 / MM), "C", fontsize=4 / MM, rotate=90)
    assert only(tmp_path, s).block.revision == ""


def test_a_title_block_along_the_left_side(tmp_path):
    """The maker's sign over it is no drawing."""
    s = Sheet()
    s.plan(380, 100, 240, 260)
    s.wall(15, 60, 78, 140)
    for x, y, label, value in ((15, 504, "Title:", "Ground Floor Plan"), (15, 529, "Scale:", "1 : 50"), (55, 529, "Size:", "A1"), (15, 549, "Drawing No:", "QX/301"), (60, 549, "Rev:", "A"), (15, 569, "Drawn:", "zz")):
        s.text(x, y, label, 2)
        s.text(x, y + 5, value, 4)
    assert [d.said.kind for d in only(tmp_path, s).drawings] == ["floor plan"]


def test_the_type_of_a_flat_is_no_building():
    assert said("First Floor Flat Layout - Type 10").building == "" and said("House Type 10 - First Floor Plan").building == "house type 10"


def test_an_attic_says_nothing_about_the_ground_and_one_of_two_is_no_level():
    assert ground_level((), [(3, "attic")]) is None
    assert said("Basement 1 of 2 Floor Plan").storeys == ("basement",) and said("Basement 2 Floor Plan").storeys != ("basement",)


def test_a_line_in_the_size_of_the_notes_is_no_title(tmp_path):
    """No scale by it, and written as small as the rest of the page."""
    s = Sheet()
    s.plan(100, 80, 240, 260)
    for k in range(12):
        s.text(500, 100 + 8 * k, f"note number {k} of the works", 3)
    s.text(120, 350, "First Floor Plan", 3)
    s.block("Ground Floor Plan")
    assert [d.said.storeys for d in only(tmp_path, s).drawings] == [("ground",)]


def test_a_large_drawing_with_no_words_under_the_name_of_a_table_is_kept(tmp_path):
    """No text stands in it, so it is no table: a drawing with no name, asked about. It is the larger one, but the sheet's title belongs to the plan with rooms."""
    s = Sheet()
    s.plan(60, 80, 200, 260)
    s.text(500, 94, "Window Schedule", 5)
    s.text(500, 101, "1 : 50", 3)
    s.plan(480, 104, 220, 240, rooms=(), dims=False)
    s.block("Ground Floor Plan")
    assert sorted((d.said.kind, d.rooms) for d in only(tmp_path, s).drawings if d.box) == [("", 0), ("floor plan", 3)]


@pytest.mark.parametrize("own,sheet,number,against", [
    ("Level P1 Plan", "Ground Floor Plan", "QX/301", (("the sheet's title", "ground"),)), ("Level B0 Plan", "Ground Floor Plan", "QX/301", (("the sheet's title", "ground"),)), ("Level RF Plan", "First Floor", "QX/301", (("the sheet's title", "first"),)),
    ("", "Level P1 Plan", "ZQ-QX-01-DR-A-0101", (("the sheet's number", "first"),)), ("Level P1 Plan", "Plans", "ZQ-QX-01-DR-A-0101", (("the sheet's number", "first"),)), ("Level GA Plan", "First Floor", "QX/301", None),
])
def test_a_level_nobody_knows_takes_no_other_lines_floor(tmp_path, own, sheet, number, against):
    """What the sheet says is kept beside it. "GA" is a kind of plan, no level."""
    page = settled([only(tmp_path, one(sheet, number, own=own))])[0]
    d = next(d for d in page.drawings if d.box)
    assert (d.storey, d.against) == (("", against) if against else ("first", ()))


@pytest.mark.parametrize("own,sheet,number,against", [
    ("First Floor Plan", "Ground Floor Plan", "QX/301", (("the sheet's title", "ground"),)), ("First Floor Plan", "First Floor Plan", "QX/301", ()), ("Plot 1 First Floor Plan", "Plot 2 First Floor Plan", "QX/301", (("the sheet's title", "plot 2"),)),
    ("Ground Floor Plan", "Plans", "ZQ-QX-01-DR-A-0101", (("the sheet's number", "first"),)),
])
def test_what_the_sheet_says_otherwise_is_kept(tmp_path, own, sheet, number, against):
    assert next(d for d in settled([only(tmp_path, one(sheet, number, own=own))])[0].drawings if d.box).against == against


def test_numbers_that_run_ahead_on_two_floors_are_a_way_of_numbering(tmp_path):
    pages = [only(tmp_path, one(f"{name} Floor Plan", f"ZQ-QX-0{k}-DR-A-0{k}01"), f"{k}.pdf") for k, name in enumerate(("Ground", "First"), 1)]
    assert [d.against for p in settled(pages) for d in p.drawings] == [(), ()]


def test_two_sheets_of_one_floor_are_its_parts(tmp_path):
    pages = [only(tmp_path, one(f"Ground Floor Plan Sheet {k} of 2", f"QX/30{k}"), f"{k}.pdf") for k in (1, 2)]
    assert [d.said.part for p in settled(pages) for d in p.drawings] == ["sheet 1", "sheet 2"]
    assert [d.said.part for p in settled(pages[:1]) for d in p.drawings] == [""]


@pytest.mark.parametrize("cells,revision,unread", [
    ((("Drawing No:", "QX/301 Rev B"), ("Rev:", "Tender")), "B", ""), ((("Drawing No:", "QX/301 Rev B"), ("Rev:", "C")), "", "B / C"), ((("Drawing No:", "QX/301 Rev B"), ("Rev:", "B")), "B", ""),
])
def test_a_revision_printed_twice_is_one_only_where_both_say_it(tmp_path, cells, revision, unread):
    got = only(tmp_path, block((741, 530, *cells[0]), (780, 530, *cells[1]), (800, 530, "Drawn:", "zz"))).block
    assert (got.number, got.revision, got.unread) == ("QX/301", revision, unread)


def test_what_stands_under_a_revision_and_is_no_row_of_a_table(tmp_path):
    """The client's name, in other letters."""
    s = block((741, 530, "Drawing No:", "QX/301"), (780, 530, "Rev:", "B"), (800, 530, "Drawn:", "zz"))
    s.text(780, 542, "Zork and Sons", 6)
    assert only(tmp_path, s).block.revision == "B"


@pytest.mark.parametrize("title", ["Ground Floor and Level P1 Plan", "Levels 1 and P2 Plan", "Level 1A Plan", "Floor P1 Plan", "Level 120 Plan"])
def test_one_level_of_several_that_nobody_knows(title):
    """Not a plan of the one we know."""
    assert said(title).storeys == () and said(title).unknown


@pytest.mark.parametrize("own,floors", [("LEVEL P1", ()), ("LEVEL 1", ("ground",)), ("LEVEL 1A", ())])
def test_a_level_alone_with_a_scale_under_it_is_a_title(tmp_path, own, floors):
    """Level 1 is then the number of the ground floor: both say it."""
    d, = (d for d in only(tmp_path, one("Ground Floor Plan", own=own)).drawings if d.box)
    assert (d.title, d.said.kind, d.said.storeys) == (own, "floor plan", floors)


def test_a_sheet_called_by_a_level_nobody_knows(tmp_path):
    assert only(tmp_path, one("Level P1", "ZQ-QX-01-DR-A-0101")).drawings[0].said.unknown


@pytest.mark.parametrize("title,building,part", [
    ("Block A - Flat 3 - Second Floor Plan", "block a", "flat 3"), ("Ground Floor Plan Part Two", "", "2"), ("Ground Floor Part Plan", "", "unnamed"), ("Partial First Floor Plan", "", "unnamed"), ("Flat 3 Ground Floor Plan", "flat 3", ""),
    ("Ground Floor Plan Part 1", "", "1"),
])
def test_a_part_of_a_floor_is_never_the_whole(title, building, part):
    assert (said(title).building, said(title).part) == (building, part)


def test_a_line_with_a_scale_that_is_no_title_but_names_another_floor(tmp_path):
    """Too long for a title, or run up the page: what it says is kept beside the sheet's."""
    long = one("Ground Floor Plan", own="First Floor Plan as sent round to Zork Blim Quax Wibble Snark")
    turned = ground()
    turned.pg.insert_text((340 / MM, 330 / MM), "First Floor Plan 1:50", fontsize=5 / MM, rotate=90)
    same = one("Ground Floor Plan", own="Ground Floor Plan as sent round to Zork Blim Quax Wibble Snark")
    got = [next(d for d in settled([only(tmp_path, s, f"{k}.pdf")])[0].drawings if d.box) for k, s in enumerate((long, turned, same))]
    assert [d.against for d in got] == [(("a line by it", "first"),), (("a line by it", "first"),), ()]


def test_a_level_in_the_number_that_nobody_knows_is_kept_beside(tmp_path):
    got = [next(d for d in settled([only(tmp_path, one("Ground Floor Plan", f"ZQ-QX-{c}-DR-A-0101"), f"{c}.pdf")])[0].drawings if d.box).against for c in ("P1", "00", "ZZ")]
    assert got == [(("the sheet's number", "p1, which we do not know"),), (), ()]


@pytest.mark.parametrize("cells,number,how", [
    ((("Drawing No:", "to follow"),), "", "not read: to follow"), ((("Drawing No:", "QX/301"), ("Sheet No:", "QX/302")), "", "not read: QX/301 / QX/302"), ((("Drawing No:", "QX/301"), ("Sheet No:", "QX/301")), "QX/301", "by its label"),
    ((("Drawing No:", "(ZQ)-301"),), "(ZQ)-301", "by its label"), ((("Drawing No:", "QX/301"), ("Sheet No:", "12.03.24")), "", "not read: QX/301 / 12.03.24"),
])
def test_a_number_is_read_or_said_not_to_be(tmp_path, cells, number, how):
    got = only(tmp_path, block(*((741 + 40 * k, 530, *c) for k, c in enumerate(cells)), (741, 572, "Drawn:", "zz"))).block
    assert (got.number, got.number_how) == (number, how)


def test_the_next_text_is_not_the_number_instead(tmp_path):
    s = block((741, 530, "Drawing No:", "to follow"), (800, 530, "Drawn:", "zz"))
    s.text(741, 540, "12 High", 4)
    assert only(tmp_path, s).block.number == ""


@pytest.mark.parametrize("rows,revision", [(("B", "12.03.24"), ""), (("C", "1.2"), ""), (("A", "-"), "A")])
def test_a_table_with_a_row_not_read_counts_beside_a_revision_that_is(tmp_path, rows, revision):
    s = ground()
    s.text(741, 470, "Rev", 2)
    for k, r in enumerate(rows):
        s.text(741, 474 + 4 * k, r, 2.5)
    got = only(tmp_path, s).block
    assert got.revision == revision and bool(got.unread) == (not revision)


def test_every_scale_of_the_title_block_is_kept(tmp_path):
    two_lines = ground(bscale="1 : 50 @ A1")
    two_lines.text(741, 540, "1 : 100 @ A3", 4)
    two_labels = ground()
    two_labels.text(741, 470, "Scale:", 2)
    two_labels.text(741, 475, "1 : 20", 4)
    assert only(tmp_path, two_lines, "a.pdf").block.scales == ((50, "A1"), (100, "A3"))
    assert sorted(only(tmp_path, two_labels, "b.pdf").block.scales) == [(20, ""), (50, "")]


@pytest.mark.parametrize("own,note,bscale,scales,by", [
    ("Ground Floor Plan", "1 : 30", "1 : 50", (), "not read: 1 : 30"), ("Ground Floor Plan 1:30", "", "1 : 50", (), "not read: Ground Floor Plan 1:30"), ("Ground Floor Plan", "1:100, 1:30", "1 : 50", (), "not read: 1:100, 1:30"),
    ("Ground Floor Plan", "Scale 1:20.", "1 : 50", ((20, ""),), "by its title"), ("Ground Floor Plan", "fall 1:40 to drain", "1 : 50", ((50, ""),), "title block"), ("", "", "1 : 30", (), "not read: 1 : 30"),
    ("", "", "As shown", (), ""), ("", "", "1:1,250", ((1250, ""),), "title block"), ("", "", "1:50.", ((50, ""),), "title block"),
])
def test_a_scale_nobody_uses_is_not_passed_over(tmp_path, own, note, bscale, scales, by):
    d = next(d for d in only(tmp_path, one("Ground Floor Plan", own=own, note=note, bscale=bscale)).drawings if d.box)
    assert (d.scales, d.scale_by) == (scales, by)


@pytest.mark.parametrize("title,building", [
    ("Block A & B Ground Floor Plan", "block a, b"), ("Blocks A and B Ground Floor Plan", "block a, b"), ("Units 1-4 Ground Floor Plan", "unit 1, 2, 3, 4"), ("Plots 1-3 Ground Floor Plan", "plot 1, 2, 3"), ("Plot 1 to 3 Ground Floor Plan", "plot 1, 2, 3"),
    ("Blocks A to C Ground Floor Plan", "block a, b, c"), ("Plots 12-14 & 16 Ground Floor Plan", "plot 12, 13, 14, 16"), ("Plots 7A-7C Ground Floor Plan", "plot 7a, 7b, 7c"), ("Houses 1 and 2 First Floor Plan", "house 1, 2"), ("House Types A, B First Floor Plan", "house type a, b"),
    ("Blocks A1 and B2 First Floor Plan", "block a1, b2"), ("Block A - Ground Floor Plan", "block a"), ("Plot 2 - 1:50 Ground Floor Plan", "plot 2"), ("Plot 01 Ground Floor Plan", "plot 1"), ("Plot 4, 3 Bed House, Ground Floor Plan", "plot 4"),
    ("Plots 7A to 9C Ground Floor Plan", ""), ("Block A First Floor Plan", "block a"),
])
def test_a_list_of_buildings_is_read_in_full(title, building):
    assert said(title).building == building


@pytest.mark.parametrize("title,part", [("Ground Floor Plan Part 1 & 2", "1, 2"), ("Ground Floor Plan Zones A to C", "a, b, c"), ("Ground Floor Plan Part 1 Zone B", "1, b"), ("Ground Floor Plan 1 of 2", "1"), ("Ground Floor Plan Part 1 of 2", "1")])
def test_a_list_of_parts_is_read_in_full(title, part):
    assert said(title).part == part


def test_a_large_line_that_is_no_title_but_names_another_floor(tmp_path):
    d = next(d for d in settled([only(tmp_path, one("Ground Floor Plan", own="First Floor Plan for approval", note=""))])[0].drawings if d.box)
    assert d.against == (("a line by it", "first"),)


@pytest.mark.parametrize("title,building,floors,part", [
    ("Block B - 1-3 Floor Plan", "", (), ""), ("Block B - 1 to 3 Floor Plan", "", (), ""), ("Plot 1 & Plot 2 Ground Floor Plan", "plot 1, 2", ("ground",), ""), ("Block A and Block B Ground Floor Plan", "block a, b", ("ground",), ""),
    ("Plot 1 Ground Floor Plan, Plot 2 First Floor Plan", "plot 1, 2", ("ground", "first"), ""), ("House Type A Plot 3 Ground Floor Plan", "house type a, plot 3", ("ground",), ""), ("Plot 1 to Plot 3 Ground Floor Plan", "plot 1, 2, 3", ("ground",), ""),
    ("Levels -1 to 2 Plan", "", ("level -1", "level 0", "level 1", "level 2"), ""), ("Levels -2 to -1 Plan", "", ("level -2", "level -1"), ""), ("Level 1/2 Plan", "", (), ""), ("Level 1.5 Plan", "", (), ""), ("Ground Floor 12", "", (), ""),
    ("B2 & GF Plans", "", (), ""), ("Basement 1 and 2 Plan", "", ("basement", "basement 2"), ""), ("Ground, First and P2 Plan", "", (), ""), ("Plots 1, 2 & 4X9 Ground Floor Plan", "", ("ground",), ""), ("Ground Floor Plan Part 1.5", "", ("ground",), ""),
    ("Type 1/2 Ground Floor Plan", "", ("ground",), ""), ("L04 3-leaf door plan", "", ("level 4",), ""), ("Levels layout, First Floor", "", ("first",), ""), ("Level 2: 1:50 Plan", "", ("level 2",), ""), ("Ground Floor Plan Part 1 & 2 of the works", "", ("ground",), "1, 2"),
    ("Ground Floor Plan, 3 Bed House", "", ("ground",), ""), ("Ground Floor A1", "", ("ground",), ""), ("01 - Ground Floor Plan", "", ("ground",), ""),
])
def test_a_code_the_reading_did_not_use_makes_the_value_not_read(title, building, floors, part):
    got = said(title)
    assert (got.building, got.storeys, got.part) == (building, floors, part)
    assert floors or got.unknown or got.unread
    assert building or bool(got.unread) == (building == part == "" and any(w in title for w in ("Block", "Plots", "Part", "Type")))


@pytest.mark.parametrize("cells,number,revision,unread,size,size_unread", [
    ((("Drawing No:", "QX/301 Rev P01.1"),), "QX/301", "P01.1", "", "", ""), ((("Drawing No:", "QX/301 Rev 1.2"),), "QX/301", "", "1.2", "", ""), ((("Drawing No:", "QX/301 Rev P01.1"), ("Rev:", "C")), "QX/301", "", "P01.1 / C", "", ""),
    ((("Drawing No:", "QX/301 Rev 1.2"), ("Rev:", "C")), "QX/301", "", "C / 1.2", "", ""), ((("Drawing No:", "QX/301"), ("Rev:", "B - C moved")), "QX/301", "", "B - C moved", "", ""), ((("Drawing No:", "QX/301"), ("Rev:", "B - walls moved")), "QX/301", "B", "", "", ""),
    ((("Drawing No:", "QX/301"), ("Rev:", "B"), ("Size:", "B1")), "QX/301", "B", "", "", "B1"), ((("Drawing No:", "QX/301"), ("Rev:", "B"), ("Size:", "A1"), ("Paper size:", "A3")), "QX/301", "B", "", "", "A1 / A3"),
])
def test_a_cell_is_read_whole_or_not_at_all(tmp_path, cells, number, revision, unread, size, size_unread):
    got = only(tmp_path, block(*((741 + 25 * k, 530, *c) for k, c in enumerate(cells)), (741, 572, "Drawn:", "zz"))).block
    assert (got.number, got.revision, got.unread, got.size, got.size_unread) == (number, revision, unread, size, size_unread)


def test_a_plan_with_no_floor_of_its_own_keeps_what_its_sheet_prints(tmp_path):
    d = next(d for d in only(tmp_path, one("B2 & GF Plans", own="Key Plan of Partitions")).drawings if d.box)
    assert (d.said.storeys, d.said.unknown) == ((), "b2 &")


def test_a_bare_code_with_a_scale_is_no_title(tmp_path):
    assert [d.title for d in only(tmp_path, one("First Floor Plan", own="L01")).drawings if d.box] == ["First Floor Plan"]


@pytest.mark.parametrize("title,floors", [
    ("Levels G-3 Plan", ("ground", "level 1", "level 2", "level 3")), ("Levels G-1 Plan", ("ground", "level 1")), ("Levels B1-2 Plan", ("basement", "ground", "level 1", "level 2")), ("Levels LG-2 Plan", ("lower ground", "ground", "level 1", "level 2")),
    ("Basement 1 & Level 2 Plans", ("basement", "level 2")), ("Basement & Level 1 Plans", ("basement", "level 1")), ("Basement to Level 3 Plans", ("basement", "ground", "level 1", "level 2", "level 3")), ("Level 1-Level 3 Plan", ("level 1", "level 2", "level 3")), ("B1-L03 Plan", ()),
    ("First - Third Floor Plans", ("first", "second", "third")), ("Level 2-Proposed Plan", ("level 2",)), ("Basement 1, 2 and 3 Plans", ("basement", "basement 2", "basement 3")), ("Gnd Floor Plan", ("ground",)),
])
def test_a_dash_between_two_floors_is_a_run(title, floors):
    """And no such run says which number the ground floor has."""
    got = said(title)
    assert (got.storeys, got.twice, bool(got.unknown)) == (floors, None, not floors)


@pytest.mark.parametrize("title,twice", [("Ground Floor - Level 0 Plan", (0, "ground")), ("Level 1-First Floor Plan", (1, "first")), ("Basement - Level -1 Plan", (-1, "basement"))])
def test_one_floor_said_both_ways(title, twice):
    assert (said(title).twice, said(title).storeys) == (twice, (twice[1],))


def test_a_height_beside_a_floor_is_no_code():
    assert (said("Ground Floor 21.350 Plan").storeys, said("Ground Floor 21.350 Plan").unknown) == (("ground",), "")


@pytest.mark.parametrize("title", ["Ground Floor Structure Plan", "First Floor Steel Plan", "First Floor Beam Plan", "Ground Floor Slab Plan"])
def test_a_plan_of_the_structure_is_no_floor_plan(title):
    assert said(title).kind == "structure plan"


def beside(tmp_path, sheet, *titles):
    s = Sheet()
    for x, t in zip((60, 400), titles, strict=True):
        s.plan(x, 100, 240, 260, ("Kitchen", "Hall", "Lounge"))
        s.titled(x, 400, t)
    s.block(sheet)
    return [d for d in settled([only(tmp_path, s)])[0].drawings if d.box]


def test_the_sheets_floor_goes_to_the_plan_that_has_it(tmp_path):
    ground_, upper = beside(tmp_path, "Ground Floor Plan", "Ground Floor Plan", "Upper Floor Plan")
    assert (ground_.said.storeys, upper.said.storeys) == (("ground",), ())
    ground_, first = beside(tmp_path, "Ground Floor Plan", "Ground Floor Plan", "First Floor Plan")
    assert (ground_.against, first.storey, first.against) == ((), "first", ())


def test_the_sheets_status_and_part_fill_in(tmp_path):
    d = next(d for d in only(tmp_path, one("Proposed Plans, Part 2", own="Ground Floor Plan")).drawings if d.box)
    assert (d.said.status, d.said.part) == ("proposed", "2")


def test_one_odd_scale_beside_a_normal_one_keeps_none(tmp_path):
    got = only(tmp_path, ground(bscale="1 : 50, 1 : 30")).block
    assert (got.scales, got.scale_unread) == ((), "1 : 50, 1 : 30")


@pytest.mark.parametrize("cell,scales", [
    *((f"1:50{gap}{by}{gap}{more}", ()) for by in ("/", "&", ",", "-", "+", "or") for gap in ("", " ") for more in ("100", "1:100")),
    ("1 : 50 / 100", ()), ("1:50 / 100 / 200", ()), ("1:50 B", ()), ("1:50 @ A1 / 100 @ A3", ()), ("1:50 1:100", ()), ("1:50 @ A1 / 1:100", ()), ("1:50:20", ()), ("1:2.5", ()), ("1:1,250", ((1250, ""),)),
    ("1:200, A3", ((200, ""),)), ("1:50@A1", ((50, "A1"),)), ("1:50/A1", ((50, ""),)), ("1:50 @ A1 / 1:100 @ A3", ((50, "A1"), (100, "A3"))), ("1:50@A1/1:100@A3", ((50, "A1"), (100, "A3"))), ("1:50 1 of 2", ((50, ""),)),
])
def test_a_scale_is_read_in_full_or_not_at_all(tmp_path, cell, scales):
    got = only(tmp_path, ground(bscale=cell), "cell.pdf").block
    assert (got.scales, got.scale_unread) == (scales, "" if scales else cell)
    for k, (own, note) in enumerate((("Ground Floor Plan", cell), (f"Ground Floor Plan {cell}", ""), ("Ground Floor Plan", f"Plan drawn {cell}"))):
        if "drawn" in note and cell in ("1:50:20", "1:2.5"):         # with other words by it, like "fall 1:40 to drain"
            continue
        d = next(d for d in only(tmp_path, one("Ground Floor Plan", own=own, note=note, bscale="1 : 20"), f"{k}.pdf").drawings if d.box)
        assert (d.scales, d.scale_by) == (scales, "by its title" if scales else f"not read: {note or own}")


def test_a_long_dash_joins_a_code_to_a_scale():
    assert odd_scale("1:50 \u2013 100") and not odd_scale("1:50 @ A1 \u2013 1:100 @ A3")


@pytest.mark.parametrize("own,note,scale", [("Typical Wall Details [1of2] [1:5]", "", 5), ("Typical Wall Details [2of2] [1:5]", "", 5), ("Existing location plan", "1:200, A3", 200), ("Proposed location plan", "1:200, A3", 200)])
def test_a_sheet_count_and_a_paper_size_are_used(tmp_path, own, note, scale):
    assert scale in [n for d in only(tmp_path, one("Plans", own=own, note=note)).drawings if d.title == own for n, _ in d.scales]


def test_the_nearest_paper_size_or_none(tmp_path):
    s = block((741, 530, "Size:", "B1"), (800, 530, "Drawn:", "zz"), (741, 572, "Drawing No:", "QX/301"))
    s.text(741, 540, "A1", 4)
    got = only(tmp_path, s).block
    assert (got.size, got.size_unread) == ("", "B1")


@pytest.mark.parametrize("count", ["Sheet 1 of 2", "Sht 1 of 2"])
def test_a_sheet_of_the_set_is_no_part_of_the_floor(count):
    assert (said(f"Ground Floor Plan {count}").part, said(f"Ground Floor Plan {count}").sheet) == ("", (1, 2))


def test_no_text_stops_the_reading():
    words = sorted({w for v in WORDS.values() for w in str(v).lower().split("'") if w.strip(" ,[]")}) + [*"0123456789", *"-&,/+.:()|abz", "12", "-1", "P1", "1:50", "to", "and", "plot", "block", "level", "rev", "of"] * 12
    pick = random.Random(1290)
    lines = [pick.choice(("", " ")).join(pick.choices(words, k=pick.randint(1, 8))) for _ in range(2_000)]
    for line in lines:
        said(line), is_title(line), kinds_in(line), scales_in(line)
    labels = [p for ps in WORDS["labels"].values() for p in ps[:2]]
    for k in range(0, len(lines), 8):
        read_block([TextItem(i, t, (10.0, 5.0 * i, 60.0, 5.0 * i + 3), 3.0, False) for i, t in enumerate(x for line in lines[k:k + 8] for x in (pick.choice(labels), line))])
