"""What the list and the draft say of a floor that is closed only because its outside walls touch (W1.505; design: architecture/design/questions.md, "Outside walls that only touch").
The house is `joblist_house`, every value made up."""
from __future__ import annotations

import pytest

from bim.bimmodel import Basis
from bim.draft import causes
from bim.joblist import lines as li
from bim.joblist.answers import work
from bim.joblist.held import Reading, hold
from bim.joblist.questions import ASKED
from bim.run import listing
from bim.run.listing import Storey
from tests import joblist_house as d
from tests.test_run_parts import F, G, tagged

TWO = (li.OUTSIDE_WALL, li.ROUND)


def butted(a=None):
    """The storey, its south and north walls full length, the east and west walls stopping at their sides."""
    a = a or d.ground()
    for i in ("E", "W"):
        for f in ("face_a", "face_b"):
            x = a["walls"][i][f][0][0]
            up = a["walls"][i][f][0][1] < a["walls"][i][f][1][1]
            a["walls"][i][f] = [[x, 0.0], [x, d.IN_Y]] if up else [[x, d.IN_Y], [x, 0.0]]
    for i in ("S", "N"):
        for f in ("face_a", "face_b"):
            y = a["walls"][i][f][0][1]
            right = a["walls"][i][f][0][0] < a["walls"][i][f][1][0]
            a["walls"][i][f] = [[-d.T, y], [d.IN_X + d.T, y]] if right else [[d.IN_X + d.T, y], [-d.T, y]]
    return a


def add(a, **walls):
    a["walls"].update({i: {**d.wall(*faces, True), "id": i} for i, faces in walls.items()})
    return a


def porch(wide, a=None):
    """Against the south wall, `wide` by 2.0 m inside walls 0.2 m thick."""
    y, x = -d.T, 1.2 + wide
    return add(a or butted(), P1=(((1, y - 2), (1, y)), ((1.2, y - 2), (1.2, y))), P2=(((1, y - 2.2), (x + 0.2, y - 2.2)), ((1, y - 2), (x + 0.2, y - 2))),
               P3=(((x, y - 2), (x, y)), ((x + 0.2, y - 2), (x + 0.2, y))))


def read(a, st=G):
    return (Reading(st, a, d.doors(), 50, "GF"),)


def kinds(h):
    return [x.kind for x in h.doubts]


def run(a, **said):
    r = read(a)
    places = {q.id: s.place for q in work([r, r]).questions for s in q.spots}
    return work([r, r], said={places[k]: v for k, v in said.items()})


def two(w):
    return {x.item: x for x in w.lines if x.item in TWO}


def asked(w, kind="ring_bodies"):
    return [s for q in w.open if q.id == kind for s in q.spots]


def test_it_is_one_question_that_marks_each_place_and_the_lengths_are_assumed():
    w = run(butted())
    spot, = asked(w)
    assert w.both[0].model.is_closed(G) and not {"no_ring", "unfilled"} & set(kinds(w.both[0]))
    assert sorted((x > 4, y > 3) for x, y in spot.at) == [(False, False), (False, True), (True, False), (True, True)]          # the four corners
    got = two(w)
    assert got[li.ROUND].quantity == pytest.approx(30.4, abs=0.003) and got[li.OUTSIDE_WALL].quantity == pytest.approx(29.2, abs=0.003)
    assert {(x.known, x.basis) for x in got.values()} == {(Basis.ASSUMED, Basis.ASSUMED)} and all("touch all the way round" in x.how for x in got.values())


@pytest.mark.parametrize(("key", "basis"), [("yes", Basis.SAID), ("unknown", Basis.ASSUMED)])
def test_a_yes_settles_it_and_dont_know_does_not(key, basis):
    was, now = two(run(butted())), two(run(butted(), ring_bodies=key))
    assert {x.basis for x in now.values()} == {basis} and [x.quantity for x in now.values()] == [x.quantity for x in was.values()]


def test_a_no_leaves_the_floor_open_in_doubt_and_nothing_more_is_asked_of_it():
    w = run(butted(), ring_bodies="no")
    got = two(w)
    assert set(got) == {li.OUTSIDE_WALL} and got[li.OUTSIDE_WALL].basis is Basis.ASSUMED and not w.both[0].model.is_closed(G)
    x = got[li.OUTSIDE_WALL]
    assert x.quantity == pytest.approx(8.6 * 2 + d.IN_Y * 2) and "added up as read" in x.how and x.how.count("you said: no, they do not") == 1
    assert not asked(w) and not asked(w, "no_ring")
    of = [Storey(G, read(butted())[0])]
    place, = (s.place for v in listing.works(of, {}) for s in asked(v))
    reply, = listing.draft(of, listing.works(of, {place: "no"})).replies
    assert reply.said == "No, they do not" and reply.did.startswith("We leave the outside walls of this floor open")


def test_a_yes_holds_for_the_places_that_were_shown():
    """Another reading, in which the walls meet half a metre further on: it is asked again."""
    place, = (s.place for s in asked(run(butted())))
    a = butted()
    a["rooms"] = {}
    for w in a["walls"].values():
        w["face_a"], w["face_b"] = ([[x + 0.5, y] for x, y in w[f]] for f in ("face_a", "face_b"))
    r = read(a)
    now = work([r, r], said={place: "yes"})
    spot, = asked(now)
    assert spot.place != place and {x.basis for x in two(now).values()} == {Basis.ASSUMED}


def test_a_ring_that_meets_end_to_end_has_no_such_question():
    h = hold(read(d.ground()))
    assert not {"ring_bodies", "beside"} & set(kinds(h)) and {x.basis for x in li.lines(h) if x.item in TWO} == {Basis.CALCULATED}


def test_a_wall_missing_is_still_the_old_question():
    a = butted()
    del a["walls"]["E"]
    a["rooms"].pop("R3")
    h = hold(read(a))
    assert not h.model.is_closed(G) and "no_ring" in kinds(h) and "ring_bodies" not in kinds(h)


def test_the_readings_own_question_on_it_reaches_nobody():
    a = butted()
    a["questions"] = [{"id": "Q1", "cause": "the outside walls do not close: external walls end near (8.15, 0.00) with no wall to meet", "elements": ["E"]}]
    w, plain = run(a), run(butted())
    assert [q.id for q in w.questions] == [q.id for q in plain.questions] and w.lines == plain.lines


def test_an_outside_wall_left_out_of_the_way_round_is_named_with_its_length():
    """As on a known floor with two dormer pieces: two short outside walls shut a pocket of 0.64 m2 in a corner."""
    a = add(butted(), N1=(((0.8, 0), (0.8, 0.9)), ((0.9, 0), (0.9, 0.9))), N2=(((0, 0.8), (0.8, 0.8)), ((0, 0.9), (0.8, 0.9))))
    a["rooms"] = {}
    spot, = asked(run(a))
    assert "outside walls of 0.90 m and 0.80 m" in spot.text and len(spot.at) == 4


@pytest.mark.parametrize("said", [{}, {"ring_bodies": "yes"}, {"ring_bodies": "unknown"}])
def test_the_length_line_itself_names_the_outside_walls_that_are_not_in_it_whatever_is_answered(said):
    """After a yes the question is gone, and its words with it: a length would stand sure with a wall missing and no word of it."""
    a = add(butted(), N1=(((0.8, 0), (0.8, 0.9)), ((0.9, 0), (0.9, 0.9))), N2=(((0, 0.8), (0.8, 0.8)), ((0, 0.9), (0.8, 0.9))))
    a["rooms"] = {}
    of = two(run(a, **said))
    assert len(of) == 2 and all("not in it, as no part of the way round: outside walls of 0.90 m and 0.80 m" in x.how for x in of.values())
    assert {x.basis for x in of.values()} == {Basis.SAID if said.get("ring_bodies") == "yes" else Basis.ASSUMED}
    assert not any("not in it" in x.how for x in two(run(butted(), **said)).values())
    porch_ = two(run(porch(1.8), ring_bodies="yes", beside="out"))               # so too of a porch, all of whose walls are left out
    assert all(x.how.partition("outside walls of ")[2].startswith("2.00 m and 2.00 m and 2.20 m;") for x in porch_.values())


def test_the_picture_rings_the_places_and_marks_only_the_walls_that_the_question_names():
    pictures = pytest.importorskip("proto.w1451.pictures", reason="needs the PDF tools")
    a = add(butted(), N1=(((0.8, 0), (0.8, 0.9)), ((0.9, 0), (0.9, 0.9))), N2=(((0, 0.8), (0.8, 0.8)), ((0, 0.9), (0.8, 0.9))))
    a["rooms"] = {}
    m = hold(read(a)).model
    assert {round(w.length, 2) for w in m.walls.values() if not pictures.only_rings("ring_bodies", m, G, w.id) and w.external} == {0.9, 0.8}
    b = d.ground()
    b["walls"]["E"]["external"] = False                       # an open ring: an inside wall that looks out is marked, no outside wall is
    m = hold(read(b)).model
    assert {w.external for w in m.walls.values() if not pictures.only_rings("no_ring", m, G, w.id)} == {False}
    assert not any(pictures.only_rings("open_end", m, G, i) for i in m.walls)
    assert not any(pictures.only_rings("no_ring", m, G, i, rings=False) for i in m.walls)            # two rings have no loose end: nothing to ring, so the walls are marked


@pytest.mark.parametrize("said", [{}, {"ring_bodies": "yes"}])
def test_the_stretch_of_an_outside_wall_inside_the_house_is_told_and_keeps_the_inside_lengths_in_doubt(said):
    """The south wall in two pieces; between them a wall read as outside, 0.3 m of it on the way round and the rest inside. No answer puts that stretch in a length."""
    a = butted()
    a["rooms"] = {}
    for f in ("face_a", "face_b"):
        y = a["walls"]["S"][f][0][1]
        a["walls"]["S"][f] = [[-d.T, y], [3.0, y]]
    y0, y1 = sorted({a["walls"]["S"]["face_a"][0][1], a["walls"]["S"]["face_b"][0][1]})
    add(a, S2=(((3.3, y0), (d.IN_X + d.T, y0)), ((3.3, y1), (d.IN_X + d.T, y1))), X=(((3.0, y0), (3.0, 2.0)), ((3.3, y0), (3.3, 2.0))))
    w = run(a, **said)
    d_, = (x for x in w.both[0].doubts if x.kind == "runs_in")
    assert w.both[0].model.is_closed(G) and "for 2.00 m." in d_.text and not asked(w, "runs_in")
    inside = [x for x in w.lines if x.item == li.INSIDE_WALL]
    assert inside and {x.basis for x in inside} == {Basis.ASSUMED}


def with_spine(st, far):
    """The south wall in two pieces, and between them a wall read as outside that runs on into the house to y = `far`."""
    a = butted(d.ground() if st == G else d.upper())
    a["rooms"] = {}
    y0, y1 = sorted({a["walls"]["S"]["face_a"][0][1], a["walls"]["S"]["face_b"][0][1]})
    for f in ("face_a", "face_b"):
        a["walls"]["S"][f] = [[-d.T, a["walls"]["S"][f][0][1]], [3.0, a["walls"]["S"][f][0][1]]]
    return add(a, S2=(((3.3, y0), (d.IN_X + d.T, y0)), ((3.3, y1), (d.IN_X + d.T, y1))), X=(((3.0, y0), (3.0, far)), ((3.3, y0), (3.3, far))))


def test_two_such_walls_in_one_job_are_two_cases_of_one_question_in_the_draft():
    of = [Storey(st, Reading(st, with_spine(st, far), tagged(1 + 10 * n, 1.5), 50, f"P-{n}")) for n, (st, far) in enumerate(((G, 2.0), (F, 1.5)))]
    one, = (x for x in listing.draft(of, listing.works(of, {})).causes if "run on into the house" in x.text)
    assert "2.00 m" in one.text and "1.50 m" in one.text


def test_two_such_walls_on_one_floor_are_both_told_also_where_they_are_as_long():
    """As on a known floor, its two dormer cheeks: the same words twice would pass for one wall."""
    a = with_spine(G, 2.0)
    for f in ("face_a", "face_b"):
        a["walls"]["S2"][f][1] = [6.0, a["walls"]["S2"][f][0][1]]
    y0, y1 = sorted({a["walls"]["S"]["face_a"][0][1], a["walls"]["S"]["face_b"][0][1]})
    add(a, S3=(((6.3, y0), (d.IN_X + d.T, y0)), ((6.3, y1), (d.IN_X + d.T, y1))), Y=(((6.0, y0), (6.0, 2.0)), ((6.3, y0), (6.3, 2.0))))
    of = [x for x in run(a).both[0].doubts if x.kind == "runs_in"]
    assert len(of) == 2 and len({x.about for x in of}) == 2 and all("2.00 m and 2.00 m" in x.text for x in of)


def test_every_kind_whose_cases_are_listed_has_words_to_stand_above_them():
    """Else two cases of it in one job stop the draft. But for kinds that are no question by themselves: asked as another (`of`), or what an answer took out, which is always settled."""
    never = {"room_right", "size_inside", "faces_out", "door_out", "lone_door_out", "wall_out"}
    assert {k for k in causes.LISTED if not causes.HEAD.get(k) and k not in ASKED} == never


def test_a_porch_is_asked_about_and_in_no_length():
    w = run(porch(1.8))
    spot, = asked(w, "beside")
    assert "3.6 m2" in spot.text and len(spot.about[0]) == 3 and spot.at and two(w)[li.ROUND].quantity == pytest.approx(30.4, abs=0.003)
    now = run(porch(1.8), ring_bodies="yes")
    assert {x.basis for x in two(now).values()} == {Basis.ASSUMED}                       # the porch is a question of its own
    assert {x.basis for x in two(run(porch(1.8), ring_bodies="yes", beside="out")).values()} == {Basis.SAID}


def test_a_no_to_the_porch_keeps_both_lengths_in_doubt_and_moves_nothing():
    """What a part of the house that we left out should do to the lengths is a later piece."""
    was, now = run(porch(1.8)), run(porch(1.8), ring_bodies="yes", beside="in")
    assert {x.basis for x in two(now).values()} == {Basis.ASSUMED} and not asked(now, "beside")
    assert all(x.how.count("you said: no, it is part of the house") == 1 for x in two(now).values())
    assert [x.quantity for x in now.lines] == [x.quantity for x in was.lines]
    assert "such as an open porch, and not a space under the roof that is part of the house" in asked(was, "beside")[0].text


def test_a_porch_held_as_a_room_is_said_to_be_counted_and_no_answer_makes_its_floor_sure():
    """Its walls are in no outside length, and its 3.60 m2 are still in the floor: the question says so, and "outside" takes nothing off."""
    a, y = porch(1.8), -d.T
    a["rooms"]["R9"] = d.room("RG9", ["Porch"], d.loop(((1.2, y - 2), "wall", "P2", "b"), ((3.0, y - 2), "wall", "P3", "a"), ((3.0, y), "wall", "S", "a"), ((1.2, y), "wall", "P1", "b")), 3.6)
    a["names_read"].append({"name": "Porch", "at": d.at(2.1, y - 1)})
    was = run(a)
    spot, = asked(was, "beside")
    assert "we hold it as a room and count it: Porch, 3.60 m2. Is it outside, such as an open porch," in spot.text and "in no floor" not in spot.text
    now = run(a, ring_bodies="yes", beside="out")
    floors = {x.what: x for x in now.lines if x.item == li.FLOOR}
    assert floors["Porch"].quantity == pytest.approx(3.6) and {floors["Porch"].basis, floors[li.TOTAL].basis} == {Basis.ASSUMED}
    assert [x.quantity for x in now.lines] == [x.quantity for x in was.lines] and not asked(now, "beside")


def test_a_porch_that_an_inside_wall_parts_in_two_rooms_names_both():
    """1.0 and 2.4 m2 on the two sides of it, wherever the one place lies by which the space is marked."""
    a, y = porch(1.8), -d.T
    a["walls"]["M"] = {**d.wall(((1.7, y - 2), (1.7, y)), ((1.8, y - 2), (1.8, y))), "id": "M"}
    for i, name, x0, x1, left, right in (("R8", "Bins", 1.2, 1.7, ("P1", "b"), ("M", "a")), ("R9", "Porch", 1.8, 3.0, ("M", "b"), ("P3", "a"))):
        a["rooms"][i] = d.room(f"G{i}", [name], d.loop(((x0, y - 2), "wall", "P2", "b"), ((x1, y - 2), "wall", *right), ((x1, y), "wall", "S", "a"), ((x0, y), "wall", *left)), 2 * (x1 - x0))
        a["names_read"].append({"name": name, "at": d.at((x0 + x1) / 2, y - 1)})
    w = run(a)
    spot, = asked(w, "beside")
    assert "Bins, 1.00 m2" in spot.text and "Porch, 2.40 m2" in spot.text
    now = run(a, ring_bodies="yes", beside="out")
    assert {x.basis for x in now.lines if x.item == li.FLOOR and x.what in ("Bins", "Porch", li.TOTAL)} == {Basis.ASSUMED}


def test_a_second_space_over_a_tenth_of_the_house_stays_open():
    h = hold(read(porch(2.6)))                                # 5.2 m2 beside 48.0
    assert not h.model.is_closed(G) and "no_ring" in kinds(h)


def test_no_floor_or_room_moves_by_it():
    """Beside the same house with its corners whole."""
    def rooms(a):
        return [(x.item, x.what, round(x.quantity, 6)) for x in li.lines(hold(read(a))) if x.item in li.ROOM]
    assert rooms(butted()) == rooms(d.ground())


def too_small():
    """The Garage and its outside walls were not read, and the wall P beside it was taken for an outside wall: the walls that were read touch all the way round without them, and the rooms fill it."""
    a = d.ground()
    for i in ("E", "P"):
        a["walls"].pop(i)
    a["rooms"].pop("R3")
    a["names_read"] = [n for n in a["names_read"] if n["name"] != "Garage"]
    a["walls"]["E"] = {**d.wall(((5.0 + d.T, 0), (5.0 + d.T, d.IN_Y)), ((5.0, 0), (5.0, d.IN_Y)), True), "id": "E"}
    for i in ("S", "N"):
        for f in ("face_a", "face_b"):
            a["walls"][i][f] = [[max(-d.T, min(5.0 + d.T, x)), y] for x, y in a["walls"][i][f]]
    for room in a["rooms"].values():
        for loop in room["loops"]:
            for e in loop:
                e["id"] = "E" if e.get("id") == "P" else e.get("id")
                e["face"] = "b" if e["id"] == "E" else e.get("face")
    return a


@pytest.mark.parametrize(("said", "sure"), [({}, False), ({"ring_bodies": "unknown"}, False), ({"ring_bodies": "yes"}, True), ({"ring_bodies": "no"}, False)])
def test_the_floor_and_ceiling_totals_rest_on_the_question_until_a_yes(said, sure):
    """A room and its outside walls may be missing, and the check fits all the same: the total would be too small with no word of it (the architect)."""
    w = run(too_small(), **said)
    assert w.both[0].model.is_closed(G) == (said.get("ring_bodies") != "no")
    for item in (li.FLOOR, li.CEILING):
        x, = (x for x in w.lines if (x.item, x.what) == (item, li.TOTAL))
        by = {y.asks for y in x.own if y.moves(item)}
        assert by == (set() if sure else {"ring_bodies"} if said.get("ring_bodies") != "no" else {"unfilled"})
    assert "unfilled" not in kinds(w.both[0]) or said.get("ring_bodies") == "no"


def test_the_draft_has_both_lengths_in_doubt_and_the_question_once():
    of = [Storey(G, Reading(G, butted(), tagged(1, 1.5), 50, "P-1")), Storey(F, Reading(F, d.upper(), tagged(11, 1.5), 50, "P-2"))]
    x = listing.draft(of, listing.works(of, {}))
    got = {(y.line.storey, y.line.item): y for y in x.lines if y.line.item in TWO}
    assert {k: y.state for k, y in got.items()} == {(G, i): "In doubt" for i in TWO} | {(F, i): "No doubt found" for i in TWO}
    assert sum("touch all the way round" in c.text for c in x.causes) == 1
