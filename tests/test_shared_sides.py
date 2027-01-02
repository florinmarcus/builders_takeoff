"""A person says at the second stop which sides of a floor join a neighbour's house, and those metres stand on a line of their own (W1.531; design:
architecture/design/run.md, "A wall shared with a neighbour"). The house is `joblist_house`, 8.0 x 6.0 m inside walls of 0.3 m, every size invented; metres by hand."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim.bimmodel import quantities as qty
from bim.joblist import doubts as db
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.held import Reading
from bim.joblist.sides import SharedSaid, sides_of
from bim.run import listing, shared
from bim.run.gates import Refused
from bim.run.listing import Storey
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_outside_in_draft import short
from tests.test_ring_questions import add, butted, with_spine
from tests.test_run_parts import Fake, F, G, tagged
from tests.test_run_parts import Job as Base

WHEN = "2026-03-02T09:02+00:00"
OUT, ROUND, SHARED, SHARED_ROUND = li.OUTSIDE_WALL, li.ROUND, db.SHARED_WALL, db.SHARED_ROUND
WORDS = li.SHARED[False]


def model(a, st=G):
    return hh.hold([Reading(st, a, d.doors(), 50, "P-1")]).model


def side(a, which, st=G):
    """The side whose middle lies furthest south, east, north or west."""
    x, far = {"S": (1, min), "N": (1, max), "W": (0, min), "E": (0, max)}[which]
    return far(sides_of(model(a, st), st), key=lambda s: s.at[x])


def said(a, *which, st=G):
    return SharedSaid(WHEN, tuple((side(a, w[0], st).place, n, w[1]) for n, w in enumerate((x if isinstance(x, tuple) else (x, None) for x in which), 1)))


def drafted(ground, g=None, up=None, f=None, **more):
    up = up or d.upper()
    of = [Storey(G, Reading(G, ground, tagged(1, 1.5), 50, "P-1"), told={"shared": g}), Storey(F, Reading(F, up, tagged(11, 1.5), 50, "P-2"), told={"shared": f})]
    return listing.draft(of, listing.works(of, more.pop("answers", {})), **more)


def walls(x, st=G):
    return {y.line.item: y for y in x.lines if y.line.storey == st and y.line.item in (OUT, ROUND, SHARED, SHARED_ROUND)}


def metres(x, st=G):
    return {i: round(y.line.quantity, 3) for i, y in walls(x, st).items()}


# ---- the sides, and each one's part of the lengths ------------------------------------------------------------------------------------------

def test_a_box_has_four_sides_and_their_parts_make_up_both_lengths():
    """Along the middle 8.3 and 6.3 m, round the outside 8.6 and 6.6."""
    m = model(d.ground())
    of = sides_of(m, G)
    assert sorted((round(s.middle, 3), round(s.outer, 3)) for s in of) == [(6.3, 6.6), (6.3, 6.6), (8.3, 8.6), (8.3, 8.6)]
    assert sum(s.middle for s in of) == pytest.approx(qty.centre_line(m, G).number, abs=1e-6) and sum(s.outer for s in of) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-6)


def test_where_walls_only_touch_the_sides_are_as_long_as_with_whole_corners_and_add_up_too():
    """The ends of the south and the north wall show 0.3 m on the east and the west side: they are a part of that side."""
    m = model(butted())
    of = sides_of(m, G)
    assert sorted((round(s.middle, 2), round(s.outer, 2)) for s in of) == [(6.3, 6.6), (6.3, 6.6), (8.3, 8.6), (8.3, 8.6)]
    assert sum(s.middle for s in of) == pytest.approx(qty.centre_line(m, G).number, abs=1e-6) and sum(s.outer for s in of) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-6)


def test_a_step_in_a_side_that_only_touches_is_a_part_of_the_wall_that_makes_it():
    a = butted()
    a["rooms"] = {}
    s = a["walls"].pop("S")
    for i, x0, x1, out in (("S1", -d.T, 3.0, 0.0), ("S2", 3.0, d.IN_X + d.T, 0.1)):
        w = {f: [[x0, s[f][0][1]], [x1, s[f][1][1]]] for f in ("face_a", "face_b")}
        low = min(w, key=lambda f: w[f][0][1])
        w[low] = [[x, y - out] for x, y in w[low]]
        a["walls"][i] = {**s, **w, "id": i}
    m = model(a)
    of = sides_of(m, G)
    assert m.body_ring(G) and len(of) == 5 and sum(x.outer for x in of) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-6)
    assert sum(x.middle for x in of) == pytest.approx(qty.centre_line(m, G).number, abs=1e-6)


def test_a_wall_that_runs_on_into_the_house_leaves_no_metre_out_of_the_sides():
    """Its own width shows inside, at its far end, and is a part of the side it starts from: 8.0 m inside, 8.6 m outside."""
    m = model(with_spine(G, 2.0))
    south = [s for s in sides_of(m, G) if s.at[1] < 0]
    assert m.is_closed(G) and m.body_ring(G)[0].runs_in
    assert sum(s.middle for s in south) == pytest.approx(8.3, abs=0.001) and sum(s.outer for s in south) == pytest.approx(8.6, abs=0.002)
    assert sum(s.middle for s in sides_of(m, G)) == pytest.approx(qty.centre_line(m, G).number, abs=1e-6)


def split(a, at, thick=None):
    """The south wall held as two that go on from one another at x = `at`; `thick`: how much thicker the second is, on its outside."""
    s = a["walls"].pop("S")
    a["rooms"] = {}
    for i, k in (("S1", 0), ("S2", 1)):
        w = {f: [list(p) for p in s[f]] for f in ("face_a", "face_b")}
        for f in w:
            left = min((0, 1), key=lambda n, f=f: w[f][n][0])
            w[f][1 - left if k == 0 else left][0] = at
        if k and thick:
            out = min(w, key=lambda f: w[f][0][1])
            w[out] = [[x, y - thick] for x, y in w[out]]
        a["walls"][i] = {**s, **w, "id": i}
    return a


def test_two_walls_that_go_on_from_one_another_are_one_side_and_a_change_of_thickness_cuts_it():
    assert len(sides_of(model(split(d.ground(), 3.0)), G)) == 4
    assert side(split(d.ground(), 3.0), "S").middle == pytest.approx(8.3)
    thin = [s for s in sides_of(model(split(d.ground(), 3.0, 0.005)), G)]
    assert len(thin) == 4                                     # 5 mm is how it was drawn, and no other wall
    m = model(split(d.ground(), 3.0, 0.1))
    of = sides_of(m, G)
    assert len(of) == 5 and sum(s.middle for s in of) == pytest.approx(qty.centre_line(m, G).number, abs=1e-6)
    assert sum(s.outer for s in of) == pytest.approx(qty.outer_girth(m, G).number, abs=1e-6)


def porch_in_line():
    """The east wall runs on south of the house as a wall of an open porch, 2.0 m long and as thick: in one line with it, and none of the way round."""
    a = butted()
    for f in ("face_a", "face_b"):
        a["walls"]["E"][f] = [[x, -d.T if y == 0.0 else y] for x, y in a["walls"]["E"][f]]
        a["walls"]["S"][f] = [[min(x, d.IN_X), y] for x, y in a["walls"]["S"][f]]
    return add(a, P1=(((5.8, -2.3), (5.8, -0.3)), ((6.0, -2.3), (6.0, -0.3))), P2=(((5.8, -2.5), (8.3, -2.5)), ((5.8, -2.3), (8.3, -2.3))),
               P3=(((8.0, -2.3), (8.0, -0.3)), ((8.3, -2.3), (8.3, -0.3))))


def test_a_side_is_as_long_as_what_of_it_is_in_the_lengths_though_another_wall_goes_on_in_its_line():
    a = porch_in_line()
    m, s = model(a), side(a, "E")
    assert m.is_closed(G) and len(s.walls) == 2 and (round(s.long, 2), round(s.middle, 2), round(s.outer, 2)) == (6.3, 6.3, 6.6)
    asked = {"sides": shared.seen(m, G)}
    assert [x["long_m"] for x in asked["sides"] if x["place"] == s.place] == [6.3]
    with pytest.raises(Refused, match="7 m is not a part of its 6.30 m"):
        shared.taken({**AT, "shared": {s.place: 7}}, G, asked)


def test_a_part_longer_than_the_side_is_now_is_cut_and_says_what_was_typed():
    """Typed while the outside walls were open, say, and closed by a later answer."""
    got = walls(drafted(porch_in_line(), said(porch_in_line(), ("E", 7.0))))
    assert round(got[SHARED].line.quantity, 2) == 6.3 and round(got[SHARED_ROUND].line.quantity, 2) == 6.6
    assert "you gave 7.00 m of it, and no more than 6.30 m is in this length" in got[SHARED].line.how
    assert "no more than 6.60 m" in got[SHARED_ROUND].line.how and "as you gave it" not in got[SHARED].line.how


def test_a_side_keeps_its_place_whether_the_ring_closes_or_not():
    a = butted()
    place = side(a, "S").place
    of = [Storey(G, Reading(G, a, tagged(1, 1.5), 50, "P-1"))]
    ring, = (s.place for w in listing.works(of, {}) for q in w.open if q.id == "ring_bodies" for s in q.spots)
    opened = listing.works(of, {ring: "no"})[0].both[0].model
    assert not opened.is_closed(G) and place in {s.place for s in sides_of(opened, G)}


# ---- what the draft says ---------------------------------------------------------------------------------------------------------------------

def test_with_no_answer_nothing_changes():
    x = drafted(d.ground())
    assert metres(x) == {OUT: 29.2, ROUND: 30.4} and all(WORDS in y.line.how for y in walls(x).values())


def test_none_moves_no_number_and_takes_the_warning_off_that_floor_alone():
    was, x = drafted(d.ground()), drafted(d.ground(), SharedSaid(WHEN))
    assert [(y.ref, y.line.quantity, y.state) for y in x.lines] == [(y.ref, y.line.quantity, y.state) for y in was.lines]
    assert not any("shared with a neighbour is counted in" in y.how for y in walls(x).values()) and all("shared with a neighbour is counted in" in y.how for y in walls(x, F).values())
    assert all("no side joins a neighbour's house, by your answer at the second stop" in y.how for y in walls(x).values())


@pytest.mark.parametrize(("which", "want"), [
    (("E",), {OUT: 22.9, SHARED: 6.3, ROUND: 23.8, SHARED_ROUND: 6.6}),                                  # a semi
    (("E", "W"), {OUT: 16.6, SHARED: 12.6, ROUND: 17.2, SHARED_ROUND: 13.2}),                            # the middle of a terrace
    ((("S", 3.5),), {OUT: 25.7, SHARED: 3.5, ROUND: 26.9, SHARED_ROUND: 3.5})])                          # 3.5 m of the south side
def test_the_shared_metres_stand_on_lines_of_their_own_and_both_add_up_to_the_length_as_it_was(which, want):
    a = d.ground()
    x = drafted(a, said(a, *which))
    assert metres(x) == want and metres(x, F) == metres(drafted(a), F)                                    # the floor above is asked by itself
    one = walls(x)[SHARED]
    assert one.state == "By your answer" and "joins a neighbour's house, by your answer at the second stop, 2026-03-02T09:02+00:00" in one.line.how
    assert ("as you gave it" in one.line.how) == (which == (("S", 3.5),))
    assert all("less " in walls(x)[i].line.how and "on a line of its own" in walls(x)[i].line.how for i in (OUT, ROUND)) and not any(WORDS in y.line.how for y in walls(x).values())


def test_no_other_line_moves():
    a = d.ground()
    def rest(x):
        return [(y.line.key, y.line.quantity, y.state, y.line.how) for y in x.lines if y.line.item not in (OUT, ROUND, SHARED, SHARED_ROUND)]
    assert rest(drafted(a, said(a, "E"))) == rest(drafted(a))


def test_an_open_floor_has_its_one_length_in_two_parts_and_both_are_in_doubt():
    a = short(d.ground())
    x = drafted(a, said(a, "E"))
    got = walls(x)
    assert set(got) == {OUT, SHARED} and got[OUT].line.quantity + got[SHARED].line.quantity == pytest.approx(walls(drafted(a))[OUT].line.quantity)
    assert got[SHARED].line.quantity == pytest.approx(5.3) and {y.state for y in got.values()} == {"In doubt"}


def test_a_floor_closed_only_by_touching_is_parted_by_the_face_of_the_side_and_both_keep_the_question():
    a = butted()
    x = drafted(a, said(a, "S"))
    got = walls(x)
    assert {i: round(y.line.quantity, 2) for i, y in got.items()} == {OUT: 20.9, SHARED: 8.3, ROUND: 21.8, SHARED_ROUND: 8.6} and {y.state for y in got.values()} == {"In doubt"}
    assert all(any("touch all round" in w for w in y.words) for y in got.values())


@pytest.mark.parametrize(("which", "want"), [(("E",), {OUT: 22.9, SHARED: 6.3, ROUND: 23.8, SHARED_ROUND: 6.6}), (("E", "W"), {OUT: 16.6, SHARED: 12.6, ROUND: 17.2, SHARED_ROUND: 13.2})])
def test_such_a_floor_gives_the_same_metres_as_one_with_whole_corners(which, want):
    a = butted()
    assert {i: round(v, 2) for i, v in metres(drafted(a, said(a, *which))).items()} == want


def test_a_job_that_is_not_all_new_says_so_on_both_parts():
    a = d.ground()
    got = walls(drafted(a, said(a, "E"), all_new=False))
    assert {y.state for y in got.values()} == {"In doubt"} and all(listing.SOME_STAYS in y.line.how for y in got.values())


def test_a_side_that_is_not_held_any_more_moves_nothing_and_is_told():
    a = d.ground()
    x = drafted(a, SharedSaid(WHEN, (("6.30 m at 99.00;3.00", 2, None),)))
    assert metres(x) == {OUT: 29.2, ROUND: 30.4}
    assert all("what you said of side 2 (6.30 m at 99.00;3.00) is not used: no such side is held now" in y.line.how for y in walls(x).values())


# ---- the second stop -------------------------------------------------------------------------------------------------------------------------

QUESTION = {"sides": [{"side": 1, "place": "8.30 m at 4.00;-0.15", "long_m": 8.3, "at": [4.0, -0.15]}, {"side": 2, "place": "6.30 m at 8.15;3.00", "long_m": 6.3, "at": [8.15, 3.0]}]}
AT = {"answered": "2026-03-02T09:02:00+00:00"}


def test_an_answer_goes_by_the_place_of_a_side():
    assert shared.taken({**AT, "shared": {"6.30 m at 8.15;3.00": "all", "8.30 m at 4.00;-0.15": 3.5}}, G, QUESTION) == SharedSaid(
        WHEN, (("6.30 m at 8.15;3.00", 2, None), ("8.30 m at 4.00;-0.15", 1, 3.5)))
    assert shared.taken({**AT, "shared": "none"}, G, QUESTION) == SharedSaid(WHEN) and shared.taken(AT, G, QUESTION) is None


@pytest.mark.parametrize(("bad", "words"), [
    ({"2": "all"}, "not by its number"), ("yes", "is no answer"), ({}, "is no answer"), (["x"], "is no answer"), ({"6.30 m at 8.15;3.00": True}, "a number of metres"),
    ({"6.30 m at 8.15;3.00": 6.3}, "All of it is 'all'"), ({"6.30 m at 8.15;3.00": 0}, "is not a part of"), ({"6.30 m at 8.15;3.00": "half"}, "a number of metres")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(bad, words):
    with pytest.raises(Refused, match=words):
        shared.taken({**AT, "shared": bad}, G, QUESTION)


def test_it_is_not_asked_where_outside_walls_are_not_the_persons_work_or_none_is_held():
    assert shared.asked(QUESTION, ()) == QUESTION and shared.asked(QUESTION, ("Outside walls",)) == {} and shared.asked({"sides": []}, ()) == {} and shared.asked({}, ()) == {}


class Sides(Fake):
    """As the real steps do: the question holds the sides of the floor as they are held."""
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        return replace(got, seen={**got.seen, "sides": shared.seen(hh.hold([super().reading(f, at)]).model, f.name)})


class Job(Base):
    def end(self):
        while isinstance(got := self.go(), Stop):
            self.say(got.folders[0], choice="unknown")
        return got


def test_from_the_second_stop_to_the_draft(tmp_path):
    """The ground floor joins on one side; the floor above, an answer of its own, on none."""
    job = Job(tmp_path, Sides({G: (d.ground(), d.doors()), F: (d.upper(), d.doors())}))
    place = side(d.ground(), "E").place
    job.look(Ground={"says": "yes", "shared": {place: "all"}}, First={"says": "yes", "shared": "none"})
    asks = [json.loads(p.read_text()) for p in sorted((tmp_path / "gate2").glob("*/question.json"))] or [json.loads(p.read_text()) for p in sorted(tmp_path.rglob("gate2/*/question.json"))]
    assert len(asks) == 2 and all("Does a side of this house join a neighbour's?" in q["text"] and [x["side"] for x in q["sides"]] == [1, 2, 3, 4] and "shared" in q["how_to_answer"] for q in asks)
    done = job.end()
    assert metres(done.draft) == {OUT: 22.9, SHARED: 6.3, ROUND: 23.8, SHARED_ROUND: 6.6} and metres(done.draft, F) == {OUT: 29.2, ROUND: 30.4}
    notes = " ".join(done.notes) if hasattr(done, "notes") else ""
    assert "You typed which sides join a neighbour's house: side" in notes and "neighbour's house: none." in notes


@pytest.mark.parametrize(("not_yours", "numbers"), [([], 4), (["Outside walls"], 0)])
def test_the_picture_has_the_numbers_of_the_sides_only_where_they_are_asked_about(tmp_path, not_yours, numbers):
    drawn = []

    class Steps(Sides):
        def show_floor(self, f, at, got, to):
            drawn.append(len(got.seen["sides"]))
            super().show_floor(f, at, got, to)
    job = Job(tmp_path, Steps({G: (d.ground(), d.doors()), F: (d.upper(), d.doors())}), not_yours=not_yours)
    job.go()
    assert drawn == [numbers, numbers]


def test_two_short_sides_beside_each_other_have_labels_that_can_both_be_read(tmp_path):
    pictures, pymupdf = (pytest.importorskip(x, reason="needs the PDF tools") for x in ("proto.w1451.pictures", "pymupdf"))
    pdf = pymupdf.open()
    pdf.new_page(width=600, height=400)
    pdf.save(tmp_path / "x.pdf")
    s = pictures.Sheet(tmp_path / "x.pdf", 0, (0, 0, 200, 140))
    for n in range(4):
        s.beside(s.at(100 + n, 70), f"side {n}", pictures.BLUE)
    assert not any(a.intersects(b) for k, a in enumerate(s.taken) for b in s.taken[k + 1:])


def test_so_too_at_the_edge_of_the_picture(tmp_path):
    pictures, pymupdf = (pytest.importorskip(x, reason="needs the PDF tools") for x in ("proto.w1451.pictures", "pymupdf"))
    pdf = pymupdf.open()
    pdf.new_page(width=600, height=400)
    pdf.save(tmp_path / "x.pdf")
    s = pictures.Sheet(tmp_path / "x.pdf", 0, (0, 0, 200, 140))
    for n in range(6):
        s.beside(s.at(0, 0), f"side {n}", pictures.BLUE)
    assert not any(a.intersects(b) for k, a in enumerate(s.taken) for b in s.taken[k + 1:])
