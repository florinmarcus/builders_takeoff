"""One page of an upload: its title block, its titles and its drawings, each with a box (W1.282). Sheets drawn here, every name and number invented.
Design: bim-reader-job.md, "The drawing list as built", rules 2, 3 and 4."""
from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from bim.reader.job.drawing_list import nameless, renamed, settled
from bim.reader.job.page_view import patches_of, thick, view
from bim.reader.job.storeys import storeys_in
from bim.reader.job.titles import is_title, joined_title, said, scales_in
from tests.front_door_sheets import (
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


def test_two_pale_plans_with_the_same_words_are_two_sheets(tmp_path):
    a, b = pale_plan(tmp_path / "a.pdf"), pale_plan(tmp_path / "b.pdf", 200)
    assert not view(a, 0).same_as(view(b, 0))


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
    assert nameless([page]) == [page.drawings[1]]
    named = renamed(page, {page.drawings[1].id: ("floor plan", "first", "existing")}).drawings[1]
    assert (named.said.kind, named.storey, named.said.status, named.named_by) == ("floor plan", "first", "existing", "the AI")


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
    """"F. Ground Floor North Elevation" in a list of open points, nearer the plan than its own title."""
    def notes(s):
        for k, t in enumerate(("E. Junction with the shed", "F. Ground Floor North Elevation", "G. Extent of the roof")):
            s.text(200, 372 + 7 * k, t, 6.4)
    d = plan(tmp_path, own="GA Plan - Ground Floor", after=notes)
    assert (d.title, d.said.kind) == ("GA Plan - Ground Floor", "floor plan")
    assert is_title("1. Ground Floor Plan")                    # alone, with a number: a title


def test_a_fire_diagram_is_a_poorer_plan():
    s = said("Fire Diagram - First Floor")
    assert is_title("Fire Diagram - First Floor") and (s.kind, s.storeys, s.purpose) == ("floor plan", ("first",), "fire")
