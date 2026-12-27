"""The front door (W1.274): made-up sheets, drawn here, every name and number invented. Design: bim-reader-job.md, "The drawing list as built"."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from bim.reader.job.drawing_list import (
    nameless,
    read_page,
    renamed,
)
from bim.reader.job.level_sheet import read_level_sheet
from bim.reader.job.page_view import patches_of, thick, view
from bim.reader.job.plan_choice import choose, much_smaller, not_in_folder
from bim.reader.job.revisions import drop_old
from bim.reader.job.scale_check import check, dimensions
from bim.reader.job.titles import is_title, said, scales_in

ROOT = Path(__file__).resolve().parents[1]
MM = 25.4 / 72
A3, A1 = (420, 297), (841, 594)


class Sheet:
    """One page, drawn in paper mm."""

    def __init__(self, size=A1, doc=None, grey=0.0):
        self.grey = grey
        self.doc = doc or pymupdf.open()
        self.size = size
        self.pg = self.doc.new_page(width=size[0] / MM, height=size[1] / MM)
        self.ops = []                                       # one stream for all lines: a call for each is slow

    def text(self, x, y, s, mm=3.0):
        self.pg.insert_text((x / MM, y / MM), s, fontsize=mm / MM)

    def line(self, a, b, w=0.25):
        self.ops.append(f"{w / MM:.3f} w {a[0] / MM:.2f} {(self.size[1] - a[1]) / MM:.2f} m {b[0] / MM:.2f} {(self.size[1] - b[1]) / MM:.2f} l S")

    def wall(self, x0, y0, x1, y1):
        """A hatched strip."""
        self.pg.draw_rect((x0 / MM, y0 / MM, x1 / MM, y1 / MM), color=(self.grey,) * 3, width=0.3 / MM)
        for k in range(int((x1 - x0 + y1 - y0) / 1.5)):
            d = k * 1.5
            a = (x0 + d, y0) if d <= x1 - x0 else (x1, y0 + d - (x1 - x0))
            b = (x0, y0 + d) if d <= y1 - y0 else (x0 + d - (y1 - y0), y1)
            self.line(a, b, 0.2)

    def plan(self, x, y, w, h, rooms=("Kitchen", "Hall", "Lounge"), scale=50, dims=True):
        t = 6
        for box in ((x, y, x + w, y + t), (x, y + h - t, x + w, y + h), (x, y, x + t, y + h), (x + w - t, y, x + w, y + h), (x + w / 2, y, x + w / 2 + t, y + h)):
            self.wall(*box)
        for i, r in enumerate(rooms):
            self.text(x + 12 + (i % 2) * w / 2, y + 25 + 25 * i, r)
        if dims:
            for k, parts in enumerate(((1.0,), (0.4, 0.6), (0.25, 0.35, 0.4))):
                self.dims(x, y - 14 - 8 * k, [w * p for p in parts], scale)

    def dims(self, x, y, parts, scale):
        self.line((x, y), (x + sum(parts), y), 0.1)
        for p in [0, *parts]:
            x += p
            self.line((x - 1, y + 1), (x + 1, y - 1), 0.2)
            if p:
                self.text(x - p / 2 - 4, y - 0.8, str(round(p * scale)), 2.5)

    def titled(self, x, y, s, scale="1 : 50"):
        self.text(x, y, s, 6.5)
        if scale:
            self.text(x, y + 7, scale, 4)

    def block(self, title, number="QX/300", rev="A", scale="1 : 50", size="A1"):
        w, h = self.size
        x, y = w - 100, h - 90
        for dx, dy, label, value in ((0, 0, "Title:", title), (0, 25, "Scale:", scale), (40, 25, "Size:", size), (0, 45, "Drawing No:", number), (60, 45, "Rev:", rev), (0, 65, "Drawn:", "zz")):
            self.text(x + dx, y + dy, label, 2)
            self.text(x + dx, y + dy + 5, value, 4)

    def done(self):
        xref = self.doc.get_new_xref()
        self.doc.update_object(xref, "<<>>")
        self.doc.update_stream(xref, (f"q {self.grey} G\n" + "\n".join(self.ops) + "\nQ").encode())
        self.pg.insert_text((1, 1), " ", fontsize=1)         # so that the page has a content list to add to
        self.doc.xref_set_key(self.pg.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [xref, *self.pg.get_contents()]) + "]")

    def save(self, to):
        self.done()
        self.doc.save(to)
        return to


def two_plans(tmp_path, name="a.pdf", title="Floor Plans", number="QX/300", rev="A", **more):
    s = Sheet()
    for x, t, rooms in ((60, "Ground Floor Plan", ("Kitchen", "Hall", "Lounge")), (400, "First Floor Plan", ("Bedroom", "Landing", "Bathroom"))):
        s.plan(x, 100, 240, 260, rooms, **more)
        s.titled(x, 400, t)
    s.block(title, number, rev)
    return s, tmp_path / name


def read(*files):
    pages, n = [], 1
    for f in files:
        for i in range(pymupdf.open(f).page_count):
            pages.append(read_page(len(pages) + 1, view(f, i), n))
            n += len(pages[-1].drawings)
    return pages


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


def test_the_plan_beats_the_electric_plan(tmp_path):
    (a, fa), (b, fb) = two_plans(tmp_path), two_plans(tmp_path, "b.pdf", "Electric Plans", "QX/400", dims=False)
    got = choose(read(b.save(fb), a.save(fa)))
    assert [(p.storey, p.drawing) for p in got.plans] == [("ground", "D3"), ("first", "D4")]
    assert "services" in got.plans[0].why
    assert {i for i, _ in got.left_out} == {"D1", "D2"}
    assert not got.questions


def test_only_an_electric_plan_is_asked_about(tmp_path):
    s, f = two_plans(tmp_path, title="Electric Plans")
    got = choose(read(s.save(f)))
    assert len(got.plans) == 2 and [q.cause for q in got.questions] == ["only a poorer plan of a floor"]


def test_two_plans_nothing_tells_apart_are_a_question(tmp_path):
    (a, fa), (b, fb) = two_plans(tmp_path), two_plans(tmp_path, "b.pdf", number="QX/310")
    got = choose(read(a.save(fa), b.save(fb)), {"D1": 3, "D3": 9})
    assert got.plans[0].drawing == "D3"
    q, = got.questions                                       # one a cause, both floors in it
    assert q.cause == "which plan of a floor to measure" and "ground" in q.unclear and "first" in q.unclear and len(q.where) == 4


def test_a_plan_that_names_its_rooms_goes_first(tmp_path):
    """An engineer's plans, "Level 1" for the first floor, more dimensions and no room."""
    (a, fa), e = two_plans(tmp_path), Sheet()
    for x, t in ((60, "Ground Floor Plan"), (400, "Level 1 Plan")):
        e.plan(x, 100, 240, 260, ())
        e.titled(x, 400, t)
    e.block("General Arrangement", "ZZ/100")
    got = choose(read(a.save(fa), e.save(tmp_path / "e.pdf")), {"D1": 3, "D2": 3, "D3": 9, "D4": 9})
    assert [(p.storey, p.drawing) for p in got.plans] == [("ground", "D1"), ("first", "D2")]
    assert [q.cause for q in got.questions] == ["which plan of a floor to measure"]


def test_a_plan_of_one_flat_or_one_room_is_no_floor(tmp_path):
    a, fa = two_plans(tmp_path)
    files = [a.save(fa)]
    for k, title in enumerate(("First Floor Flat Layout - Type 10", "First Floor En-suite 2 Plan")):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.block(title, f"QX/60{k}")
        files.append(s.save(tmp_path / f"{k}.pdf"))
    got = choose(read(*files), {"D3": 9, "D4": 9})
    assert [(p.building, p.storey, p.drawing) for p in got.plans] == [("", "ground", "D1"), ("", "first", "D2")] and not got.questions
    alone = choose(read(files[1]))                            # nothing better in the folder: used, and asked about
    assert len(alone.plans) == 1 and "only a poorer plan of a floor" in {q.cause for q in alone.questions}


@pytest.mark.parametrize("a,b,kept", [("A", "B", "B"), ("P2", "P10", "P10"), ("P4", "C1", "C1"), ("S0", "P1", "P1"), ("", "A", "A")])
def test_an_older_revision_is_left_out(tmp_path, a, b, kept):
    files = []
    for rev in (a, b):
        s, f = two_plans(tmp_path, f"r{rev}.pdf", rev=rev)
        files.append(s.save(f))
    pages, asks = drop_old(read(*files))
    assert [p.block.revision for p in pages if not p.instead] == [kept] and not asks
    got = choose(pages)
    assert len(got.plans) == 2 and not got.questions
    assert any(f"revision {kept} is used" in why for _, why in got.left_out)


def test_an_older_revision_that_shows_more_drawings_is_left_out(tmp_path):
    a, b = Sheet(), Sheet()
    for s, rev in ((a, "C01"), (b, "C04")):
        s.plan(80, 100, 240, 260)
        s.titled(80, 400, "GA Plan - Ground Floor")
        s.block("GA Ground Floor Plan", "QX/300", rev)
    b.wall(450, 100, 600, 300)
    b.titled(450, 340, "Section A-A")
    pages, asks = drop_old(read(a.save(tmp_path / "a.pdf"), b.save(tmp_path / "b.pdf")))
    assert [p.block.revision for p in pages if not p.instead] == ["C04"] and not asks


def test_a_plan_of_the_whole_floor_goes_before_its_parts(tmp_path):
    files = []
    for k, title in enumerate(("GA Ground Floor Plan", "GA Part Plan - Ground Floor 1of2", "GA Part Plan - Ground Floor 2of2")):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.block(title, f"QX/30{k}")
        files.append(s.save(tmp_path / f"{k}.pdf"))
    got = choose(read(*files), {"D1": 3, "D2": 9, "D3": 9})
    assert [p.drawing for p in got.plans] == ["D1"] and [q.cause for q in got.questions] == ["which plan of a floor to measure"]
    assert sorted(p.part for p in choose(read(*files[1:])).plans) == ["1", "2"]


def test_revisions_no_rule_can_order_are_a_question(tmp_path):
    (a, fa), (b, fb) = two_plans(tmp_path, rev="3"), two_plans(tmp_path, "b.pdf", rev="B")
    b.text(300, 500, "another note")
    _, asks = drop_old(read(a.save(fa), b.save(fb)))
    assert [q.cause for q in asks] == ["which revision is the latest"]


def test_one_number_on_different_sheets_is_no_revision(tmp_path):
    a, b = Sheet(), Sheet()
    for s, t in ((a, "Ground Floor Plan"), (b, "First Floor Plan")):
        s.plan(80, 100, 240, 260)
        s.titled(80, 400, t)
        s.block(t, "QX/300", "A" if s is a else "B")
    pages, _ = drop_old(read(a.save(tmp_path / "a.pdf"), b.save(tmp_path / "b.pdf")))
    assert not any(p.instead for p in pages)


def test_a_file_name_proves_nothing(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.block("Ground Floor Plan")
    got, = choose(read(s.save(tmp_path / "First Floor Plan rev Z.pdf"))).plans
    assert got.storey == "ground"


def test_a_sheet_with_no_words_goes_to_the_ai_and_is_asked_about(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260, rooms=(), dims=False)
    pages = read(s.save(tmp_path / "Ground floor plan.pdf"))
    assert [d.id for d in nameless(pages)] == ["D1"]
    assert not choose(pages).plans and [q.cause for q in choose(pages).questions] == ["drawings nobody has named"]
    got = choose([renamed(pages[0], {"D1": ("floor plan", "ground", "")})])
    assert len(got.plans) == 1 and "a floor named from its picture" in {q.cause for q in got.questions}


def test_a_plan_that_does_not_say_its_floor_is_asked_about(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.block("Proposed Layout")
    got = choose(read(s.save(tmp_path / "a.pdf")))
    assert not got.plans and got.questions[0].cause == "which floor a plan shows"


def test_a_floor_named_on_an_elevation_and_drawn_on_no_plan(tmp_path):
    a, fa = two_plans(tmp_path)
    e = Sheet()
    e.wall(100, 100, 300, 250)
    e.titled(100, 290, "Front Elevation")
    e.text(60, 120, "Second Floor FFL")
    e.text(60, 180, "First Floor FFL")
    e.block("Elevations", "QX/500")
    got = choose(read(a.save(fa), e.save(tmp_path / "e.pdf")))
    q, = got.questions
    assert q.cause == "a floor with no plan" and "second" in q.unclear and "first" not in q.unclear


def test_a_sheet_referred_to_and_not_sent(tmp_path):
    a, fa = two_plans(tmp_path)
    a.text(60, 500, "Refer to drawing QX/075")
    a.text(60, 504, "for the notes")
    a.text(60, 520, "see QX/300")
    q, = not_in_folder(read(a.save(fa)))
    assert "QX/075" in q.unclear and "QX/300" not in q.unclear and "for the notes" in q.unclear


def scale_of(f, size, scales=((50, ""),)):
    v = view(f, 0)
    return check(dimensions(read_level_sheet(f, 0, None, None, "D1")), scales, v.paper, size)


def test_the_scale_is_checked(tmp_path):
    s, f = two_plans(tmp_path)
    got = scale_of(s.save(f), "A1")
    assert (got.scale, got.how, got.doubts) == (50, "checked", ()) and got.fit >= 10


def test_a_sheet_printed_at_half_size(tmp_path):
    s = Sheet(A3)
    s.plan(60, 80, 160, 130, scale=100)
    got = scale_of(s.save(tmp_path / "a.pdf"), "A1")
    assert (got.scale, got.how, got.stated, got.doubts) == (100, "from the dimensions", 50, ())


def test_a_wrong_stated_scale_and_one_that_cannot_be_checked(tmp_path):
    s, f = two_plans(tmp_path, scale=100)
    assert (scale_of(s.save(f), "A1").scale, scale_of(f, "A1").how) == (100, "from the dimensions")
    t, g = two_plans(tmp_path, "b.pdf", dims=False)
    got = scale_of(t.save(g), "A1")
    assert (got.scale, got.how) == (50, "stated") and "could not be checked" in got.doubts[0]
    assert scale_of(g, "A1", ()).scale is None


def test_one_scale_for_each_paper_size():
    dims = [(100.0 * n, n) for n in (20, 30, 40, 50, 60)]
    assert check(dims, ((50, "A1"), (100, "A3")), "A3", "").doubts == ()
    assert check(dims, ((50, ""), (100, "")), "A3", "A3").doubts == ()      # the dimensions say which
    assert check(dims[:2], ((50, ""), (100, "")), "A3", "A3").doubts


def test_a_line_of_the_revision_table_is_no_title(tmp_path):
    """The sheet's own plan was lost to the note, and the other plan of the floor went ahead with no question."""
    a, b = Sheet(), Sheet()
    for s, title, number in ((a, "GA First Floor Plan", "QX/301"), (b, "First Floor Setting Out Plan", "QX/310")):
        s.plan(80, 100, 240, 260)
        s.block(title, number)
    for y in (90, 104):                                       # the framed revision table, joined to the plan
        a.wall(320, y, 835, y + 3)
    a.text(340, 100, "14/03/21 Window schedule references added.", 3)
    got = choose(read(a.save(tmp_path / "a.pdf"), b.save(tmp_path / "b.pdf")))
    assert len(got.plans) == 1 and [q.cause for q in got.questions] == ["which plan of a floor to measure"] and len(got.questions[0].where) == 2


def test_the_boxes_of_the_title_block_are_no_drawing(tmp_path):
    s = Sheet()
    s.plan(80, 100, 655, 380)
    for y in range(20, 500, 40):                              # a column of framed boxes, hard against the plan
        s.wall(738, y, 835, y + 4)
    s.text(745, 470, "The Studio 7 Made Up Road Nowhere", 4)
    s.block("Ground Floor Plan")
    d, = read(s.save(tmp_path / "a.pdf"))[0].drawings
    assert d.box[2] == pytest.approx(739, abs=8)


def test_the_pages_of_a_report_are_no_revisions(tmp_path):
    files = []
    for k in range(3):
        s = Sheet()
        s.text(100, 100, f"Paragraph {k} about the ground")
        s.block("Report on the soil", "QX/900", "")
        files.append(s.save(tmp_path / f"{k}.pdf"))
    assert not drop_old(read(*files))[1]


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


def test_one_sheet_sent_twice_is_no_question(tmp_path):
    s, f = two_plans(tmp_path, number="", rev="")
    s.save(f)
    (tmp_path / "b.pdf").write_bytes(f.read_bytes())
    pages, asks = drop_old(read(f, tmp_path / "b.pdf"))
    got = choose(pages)
    assert len(got.plans) == 2 and not asks and not got.questions and {w for _, w in got.left_out} == {"the same sheet as P1"}


def test_a_built_up_sheet_number_says_building_and_storey(tmp_path):
    files = []
    for house in ("ABC", "DEF"):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.block("Proposed Floor Plan", f"9999-QX-{house}-01-DR-A-2600")
        files.append(s.save(tmp_path / f"{house}.pdf"))
    got = choose(read(*files))
    assert {(p.building, p.storey) for p in got.plans} == {("abc", "first"), ("def", "first")} and not got.questions


def test_a_plan_named_and_not_found_is_a_question(tmp_path):
    a, fa = two_plans(tmp_path)
    s = Sheet()
    s.block("Ground Floor Plan", "QX/301")
    got = choose(read(a.save(fa), s.save(tmp_path / "b.pdf")))
    assert len(got.plans) == 2 and "a plan we cannot find on its sheet" in {q.cause for q in got.questions}


def causes(got):
    return {q.cause for q in got.questions}


def houses(tmp_path, *sheets):
    """One sheet for each (title, note under it, number, revision)."""
    files = []
    for k, (title, note, number, rev) in enumerate(sheets):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.titled(80, 400, title, None)
        s.text(80, 407, note, 4)
        s.block(title, number, rev)
        files.append(s.save(tmp_path / f"h{k}.pdf"))
    return read(*files)


def test_another_building_or_part_left_out_is_a_question(tmp_path):
    pages = houses(tmp_path, ("Plot 1 Ground Floor Plan", "1 : 50", "QX/1", "A"), ("Plot 2 Ground Floor Plan", "Not to scale", "QX/2", "A"))
    q, = [q for q in choose(pages).questions if q.cause == "a floor with no plan"]
    assert "ground floor of plot 2" in q.unclear and "plot 1" not in q.unclear
    pages = houses(tmp_path, ("Ground Floor Plan Part 1", "1 : 50", "QX/1", "A"), ("Ground Floor Plan Part 2", "Not to scale", "QX/2", "A"))
    q, = [q for q in choose(pages).questions if q.cause == "a floor with no plan"]
    assert "part 2" in q.unclear and "part 1" not in q.unclear


def test_two_buildings_are_no_revisions_of_each_other(tmp_path):
    pages, _ = drop_old(houses(tmp_path, ("Plot 1 Ground Floor Plan", "1 : 50", "QX/300", "A"), ("Plot 2 Ground Floor Plan", "1 : 50", "QX/300", "B")))
    assert not any(p.instead for p in pages)


def test_each_building_has_its_own_ceiling_plan(tmp_path):
    plans = [(f"Plot {k} Ground Floor Plan", "1 : 50", f"QX/{k}", "A") for k in (1, 2)]
    named = [(f"Plot {k} Ground Floor Ceiling Plan", "1 : 50", f"QX/1{k}", "A") for k in (2, 1)]
    assert [(p.building, p.ceiling) for p in choose(houses(tmp_path, *plans, *named)).plans] == [("plot 1", "D4"), ("plot 2", "D3")]
    unnamed = ("Ground Floor Ceiling Plan", "1 : 50", "QX/20", "A")
    assert [p.ceiling for p in choose(houses(tmp_path, *plans, unnamed)).plans] == ["", ""]
    assert [p.ceiling for p in choose(houses(tmp_path, plans[0], unnamed)).plans] == ["D2"]


def test_an_existing_plan_stands_back_or_is_asked_about(tmp_path):
    old, new = (("Existing Ground Floor Plan", "1 : 50", "QX/1", "A"), ("Proposed Ground Floor Plan", "1 : 50", "QX/2", "A"))
    got = choose(houses(tmp_path, old, new), {"D1": 9, "D2": 3})
    assert [p.drawing for p in got.plans] == ["D2"] and not got.questions
    assert got.left_out == [("D1", "existing, and there is a proposed plan of the ground floor")]
    alone = choose(houses(tmp_path, old))
    assert [p.drawing for p in alone.plans] == ["D1"] and causes(alone) == {"only an existing plan of a floor"}


def test_a_floor_whose_plans_are_all_left_out_is_a_question(tmp_path):
    (a, fa), files = two_plans(tmp_path), []
    for k, title in enumerate(("Second Floor Demolition Plan", "Third Floor Plan", "Attic Plan and Section")):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.titled(80, 400, title, None)
        s.text(80, 407, "Not to scale", 4)
        s.block(title, f"QX/70{k}")
        files.append(s.save(tmp_path / f"{k}.pdf"))
    got = choose(read(a.save(fa), *files))
    q, = [q for q in got.questions if q.cause == "a floor with no plan"]
    assert len(got.plans) == 2 and "second" in q.unclear and "third" in q.unclear and "attic" in q.unclear and "first" not in q.unclear


def test_a_sheet_of_several_drawings_nobody_can_tell_apart_is_a_question(tmp_path):
    (a, fa), s = two_plans(tmp_path), Sheet()
    s.plan(80, 100, 240, 260, rooms=(), dims=False)
    pages = read(a.save(fa), s.save(tmp_path / "b.pdf"))
    got = choose([pages[0], renamed(pages[1], {"D3": ("more than one drawing here", "", "")})])
    assert len(got.plans) == 2 and causes(got) == {"a sheet of several drawings we cannot tell apart"}


def test_a_later_sheet_that_shows_other_floors_does_not_replace_the_first(tmp_path):
    """The job's number read as the sheet's, and one title on both."""
    files = []
    for rev, t in (("A", "Ground Floor Plan"), ("B", "First Floor Plan")):
        s = Sheet()
        s.plan(80, 100, 240, 260)
        s.titled(80, 400, t)
        s.block("Proposed Floor Plans", "QX/300", rev)
        files.append(s.save(tmp_path / f"{rev}.pdf"))
    pages, _ = drop_old(read(*files))
    assert not any(p.instead for p in pages)


def test_a_plan_much_smaller_than_the_others_is_a_question(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.titled(80, 400, "Ground Floor Plan")
    s.plan(400, 100, 100, 110, dims=False)
    s.titled(400, 250, "Second Floor Plan")
    s.block("Floor Plans")
    page, = read(s.save(tmp_path / "a.pdf"))
    got = choose([page])
    by = {d.id: d for d in page.drawings}
    q, = much_smaller([(p, by[p.drawing], 50) for p in got.plans])
    assert "second" in q.unclear and "ground" not in q.unclear
    assert not much_smaller([(p, by[p.drawing], 50 if p.storey == "ground" else 100) for p in got.plans])


def test_a_row_of_a_table_is_no_title(tmp_path):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.titled(80, 400, "Ground Floor Plan", None)
    s.wall(490, 60, 600, 170)
    s.text(500, 193, "First Floor Plan", 6.5)
    s.text(570, 193, "123.4", 6.5)
    s.block("Ground Floor Plan")
    assert {d.storey for d in read(s.save(tmp_path / "a.pdf"))[0].drawings} <= {"ground", ""}


def test_lines_that_stop_short_do_not_change_the_scale():
    dims = [(100.0 * n, n - 3) for n in (20, 25, 33, 41, 58, 66, 68, 69, 70, 71)]      # 3 mm short each; the long ones agree on 1:104.5 by chance
    got = check(dims, ((100, ""),), "A1", "A1")
    assert (got.scale, got.how) == (100, "checked")
    mixed = [(100.0 * n * k, n) for n, k in zip(range(20, 50), [1.04] * 9 + [1 + 0.03 * j for j in range(2, 23)], strict=True)]
    got = check(mixed, ((100, ""),), "A1", "A1")                                       # 9 of 30 agree on a scale nobody uses
    assert (got.scale, got.how) == (100, "stated") and got.doubts


def test_from_a_folder_to_settings(tmp_path):
    up = tmp_path / "up"
    up.mkdir()
    a, _ = two_plans(tmp_path)
    a.done()
    second = Sheet(doc=a.doc)                                 # a later page of one file
    second.plan(80, 100, 240, 260, ("Bedroom", "Store"))
    second.titled(80, 400, "Second Floor Plan")
    second.block("Second Floor Plan", "QX/301")
    second.save(up / "all.pdf")
    (up / "again.pdf").write_bytes((up / "all.pdf").read_bytes())
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(ROOT / "proto/w1274/start.py"), str(up), str(out), "--no-ai"], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    rec = json.loads((out / "record.json").read_text())
    assert [f["floor"] for f in rec["floors"]] == ["Ground floor", "First floor", "Second floor"] and not rec["questions"]
    assert any("the same file" in x["why"] and x["end"] == "left out" for x in rec["ledger"])
    (up / "broken.pdf").write_bytes(b"no pdf")
    subprocess.run([sys.executable, str(ROOT / "proto/w1274/start.py"), str(up), str(tmp_path / "out2"), "--no-ai"], check=True, capture_output=True)
    assert "broken.pdf" in json.loads((tmp_path / "out2/questions/Q1.json").read_text())["unclear"]
    cfg = json.loads((out / "settings/second-floor/config.json").read_text())
    assert cfg["scale"] == 50 and cfg["plan_number"] == "QX/301" and pymupdf.open(cfg["plan"]).page_count == 1
    assert cfg["plan_box_mm"] == pytest.approx([72, 92, 328, 368], abs=5)
