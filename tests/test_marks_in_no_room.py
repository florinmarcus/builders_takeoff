"""The mark of a space in no room on the picture of the second stop (W1.492; design: architecture/design/run.md, "What the picture of gate 2 may claim").
Drawn floors with made-up sizes; the picture is looked at by what is put on it and by its pixels."""
from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")          # the BIM group

from bim.joblist import held as h
from bim.joblist import not_counted as nc
from bim.run.gates import Floor, Page
from proto.w1451 import pictures
from tests import joblist_house as d
from tests.test_joblist_not_counted import G
from tests.test_space_in_no_room import beside

BOX = (-10.0, -130.0, 190.0, 30.0)                            # the house is drawn from y = 0 up, so above the top of the page
SEEN = {"line_mm": None, "scale_check": "No printed size checks this scale."}


@pytest.fixture
def plan(tmp_path):
    pdf = pymupdf.open()
    pdf.new_page(width=200 * pictures.PT, height=160 * pictures.PT)
    pdf.save(to := tmp_path / "plan.pdf")
    return to


def shown(plan, tmp_path, a, marks, name="p.png"):
    seen = {**SEEN, **({"in_no_room": marks} if marks else {})}
    pictures.floor(plan, Floor(G, Page("plan.pdf", 1), BOX, "P-1"), h.Reading(G, a, d.doors(), 50, "P-1"), seen, to := tmp_path / name)
    return to


def test_the_mark_stands_in_the_space_with_its_size(plan, tmp_path, monkeypatch):
    a, drawn = beside(), []
    monkeypatch.setattr(pictures.Sheet, "marks", lambda self, of, real=pictures.Sheet.marks: drawn.extend(of) or real(self, of))
    of = nc.marks(nc.not_counted(h.hold([h.Reading(G, a, d.doors(), 50, "P-1")])))
    pix = pymupdf.Pixmap(str(shown(plan, tmp_path, a, of)))
    (p, text), = drawn
    zoom = pictures.SIDE / 200                                # points a mm; the garage is 5.1 to 8.0 m across, 130 mm is its middle
    assert text == "about 17.4 m2, in no room: a room, or outside?" and (p.x, p.y) == pytest.approx(((130 + 10) * zoom, (-60 + 130) * zoom))
    assert any(pix.pixel(int(p.x) + r, int(p.y)) != (255, 255, 255) for r in range(5, 40))


def test_a_floor_with_none_has_the_picture_it_had(plan, tmp_path):
    one, two = (shown(plan, tmp_path, d.ground(), [], n) for n in ("a.png", "b.png"))
    assert one.read_bytes() == two.read_bytes() and nc.marks(nc.not_counted(h.hold([h.Reading(G, d.ground(), d.doors(), 50, "P-1")]))) == []


def test_the_run_hands_the_mark_to_the_picture_and_the_words_to_the_question():
    from proto.w1451.steps import left_out
    a, whole = (left_out(h.hold([h.Reading(G, x, d.doors(), 50, "P-1")]), (), BOX, 50) for x in (beside(), d.ground()))
    assert a["in_no_room"][0]["at"] == [6.5, 3.0] and "about 17.4 m2" in a["not_counted"][0] and whole == {"not_counted": [], "spaces": []}


def test_a_place_outside_the_picture_has_no_mark_and_the_question_says_so():
    """Seen on a real floor: its words were pushed onto the kitchen's wall, and a person read the kitchen."""
    from proto.w1451.steps import left_out
    held = h.hold([h.Reading(G, beside(), d.doors(), 50, "P-1")])
    said = "about 17.4 m2 between walls, in no room (we cannot tell if it is a room or outside)"
    for box in ((-10.0, -130.0, 125.0, 30.0), (-10.0, -50.0, 190.0, 30.0)):                 # the place is at 130 mm across and 60 mm up
        assert left_out(held, (), box, 50) == {"not_counted": [f"{said}, beyond the edge of this picture"], "spaces": []}
    assert left_out(held, (), (-10.0, -70.0, 135.0, 30.0), 50)["not_counted"] == [said]


def test_the_words_of_a_mark_leave_the_letter_of_a_space_beside_it_in_sight():
    s = pictures.Sheet.__new__(pictures.Sheet)
    s.doc = pymupdf.open()
    s.on, s.taken = s.doc.new_page(width=900, height=700), []
    s.letter([[pymupdf.Point(*p) for p in ((400, 320), (500, 320), (500, 420), (400, 420))]], "A")
    s.marks([(pymupdf.Point(450, 300), "about 17.4 m2, in no room")])
    letter, _, words = s.taken
    assert letter.width > 40 and letter.contains(pymupdf.Point(450, 370)) and not words.intersects(letter)


def test_marks_close_together_and_on_other_words_can_all_be_read():
    s = pictures.Sheet.__new__(pictures.Sheet)
    s.doc = pymupdf.open()
    s.on, s.taken = s.doc.new_page(width=900, height=700), []
    s.words(pymupdf.Point(450, 345), "not counted", pictures.GREY, 16)
    s.marks([(pymupdf.Point(*p), "about 17.4 m2, in no room: a room, or outside?") for p in ((450, 300), (460, 310), (455, 640), (450, 680))])
    boxes = s.taken
    assert len(boxes) == 9 and all((a & b).is_empty for n, a in enumerate(boxes) for b in boxes[n + 1:] if a.width > 60 or b.width > 60)
    assert all(b in s.on.rect for b in boxes if b.width > 60)


def test_a_wall_our_code_left_out_is_on_the_picture_where_it_was_read(plan, tmp_path):
    """W1.558: in the colour of a wall in doubt, with its words."""
    a = d.ground()
    a["not_held"] = [*a["not_held"], {"id": "T9", "what": "wall", "rule": "left out", "message": "Our code could not finish.", "external": False, "at": [6.5, 3.0],
                                      "line": [[6.0, 3.0], [7.0, 3.0]], "length_m": 1.0}]
    was, now = (pymupdf.Pixmap(str(shown(plan, tmp_path, x, [], n))) for x, n in ((d.ground(), "was.png"), (a, "now.png")))
    zoom = pictures.SIDE / 200
    x0, x1, y = (6.0 * 20 + 10) * zoom, (7.0 * 20 + 10) * zoom, (-60 + 130) * zoom
    for x in (x0 + 3, x1 - 3):                                # its two ends, either side of the words
        r, _, b = now.pixel(int(x), int(y))
        assert was.pixel(int(x), int(y)) != (r, _, b) and r > 200 > 120 > b
    assert was.pixel(int(x0) - 12, int(y)) == now.pixel(int(x0) - 12, int(y))
