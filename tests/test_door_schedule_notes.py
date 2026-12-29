"""Sizes a door schedule prints with words beside them, and headings in two storeys (W1.316). Every number is invented."""
import pytest

from bim.joblist.answers import work
from bim.joblist.held import Reading, hold
from bim.reader.job.door_offer import sizes
from bim.reader.job.door_schedule import read_pages
from bim.reader.job.door_tags import printed_size
from tests.joblist_house import door, doors, ground
from tests.test_inside_doors import table

HOLE = ["Ref", "Location", "Structural opening size"]


def rows(cell, heads=HOLE, **more):
    return read_pages([table(heads, [["D1", "Lobby", cell], ["D2", "Den", "810 x 2060"]], wide=70, **more)])


@pytest.mark.parametrize(("cell", "note"), [("820 x 2100 TBC", "TBC"), ("TBC 820 x 2100", "TBC"), ("820 x 2100 mm Double TBC", "Double TBC"), ("820 x 2100\nto be agreed", "to be agreed")])
def test_the_one_size_of_a_cell_is_read_and_the_words_beside_it_are_its_doubt(cell, note):
    r = rows(cell)["D1"]
    assert (r.hole_w, r.hole_h, r.unread) == (0.820, 2.100, "")
    assert r.notes == (f'the door schedule prints "{note}" beside the size',)
    s = printed_size(r, 1, 0.80)
    assert s.doubts == r.notes
    assert sizes(s, "Q1", 0.8, "Q2", "Q3")[0].basis.value == "assumed"                    # never "schedule"


def test_a_size_alone_is_as_sure_as_before():
    r = rows("820 x 2100 TBC")["D2"]
    assert (r.hole_w, r.hole_h, r.unread, r.notes) == (0.810, 2.060, "", ())


@pytest.mark.parametrize("cell", ["*", "TBC", "820 x 2100 or 900 x 2100 TBC", "2 no. 820 x 2100", "790+440 x 2050", "2/640 x 2050", "820 x 2100 (2ft 7)", "820 x 2100 frame", "clear 820 x 2100",
                                  "leaf 820 x 2100", "820 x 2100 x TBC", "8200 x 2100 TBC", "820 TBC"])
def test_a_cell_that_is_not_one_size_and_plain_words_gives_none(cell):
    r = rows(cell)["D1"]
    assert (r.hole_w, r.hole_h, r.leaves, r.notes) == (None, None, (), ()) and "prints what is not read" in r.unread


def test_a_size_with_words_never_stands_beside_one_read_without():
    r = read_pages([table(["Ref", "Structural size", "Structural opening size"], [["D1", "900 x 2100", "820 x 2100 TBC"]], wide=70)])["D1"]
    assert (r.hole_w, r.notes) == (0.900, ()) and "prints what is not read" in r.unread


def test_two_sizes_with_words_that_differ_give_none():
    r = read_pages([table(["Ref", "Structural size", "Structural opening size"], [["D1", "900 x 2100 TBC", "820 x 2100 TBC"]], wide=70)])["D1"]
    assert (r.hole_w, r.notes) == (None, ()) and "prints what is not read" in r.unread


# ---- a heading in two storeys ----------------------------------------------------------------------------------------

X = [10, 35, 60, 85, 110, 135, 165, 195, 245]                # ref, room, leaf w, leaf h, opening w, opening h, fire, finish: the columns' rules


def storeys(cells, parted=False, across=True):
    """A schedule whose two pairs of sizes stand under a heading of their own. `parted`: the upright inside each pair runs right up. `across`: a rule parts the storeys."""
    words, rules = [], []

    def put(text, middle, y):
        at = middle - (1.6 * len(text)) / 2
        for w in text.split():
            words.append((w, (at, y, at + 1.6 * len(w), y + 2)))
            at += 1.6 * (len(w) + 1)
    put("DOOR SCHEDULE", 90, 14)
    for (a, b), t in zip(((0, 1), (1, 2), (6, 7), (7, 8)), ("REF", "ROOM", "FIRE RATING", "FINISH"), strict=True):
        put(t, (X[a] + X[b]) / 2, 25)
    for (a, b), t in zip(((2, 4), (4, 6)), ("DOOR LEAF", "STRUCTURAL OPENING"), strict=True):
        put(t, (X[a] + X[b]) / 2, 21.5)
    for i, t in enumerate(("WIDTH", "HEIGHT") * 2, 2):
        put(t, (X[i] + X[i + 1]) / 2, 28.5)
    ys = [20, 32, *(40 + 8 * n for n in range(len(cells)))]
    rules += [((X[0], y), (X[-1], y)) for y in ys] + [((X[2], 26), (X[6], 26))] * across
    rules += [((x, 26 if i in (3, 5) and not parted else 20), (x, ys[-1])) for i, x in enumerate(X)]
    for n, row in enumerate(cells):
        for i, t in enumerate(row):
            put(t, (X[i] + X[i + 1]) / 2, 35 + 8 * n)
    return words, rules


CELLS = [["D1", "Lobby", "800", "2050", "900", "2110", "FD30"], ["D2", "Den", "740", "2050", "", "", "-"], ["D3", "Den", "", "To match", "pocket doors", "", "-"], ["D4", "Hall", "2/640", "2050", "1400", "2110", "-"]]


def test_a_heading_over_two_columns_belongs_to_both():
    s = read_pages([storeys(CELLS)])
    assert (s["D1"].hole_w, s["D1"].hole_h, s["D1"].leaves, s["D1"].unread) == (0.900, 2.110, ((0.800, 2.050),), "")
    assert (s["D2"].hole_w, s["D2"].leaves, s["D2"].unread) == (None, ((0.740, 2.050),), "")          # a pocket door: the leaf alone
    assert (s["D3"].hole_w, s["D3"].leaves) == (None, ()) and s["D3"].unread                           # words where a size is due
    assert s["D4"].leaves == () and s["D4"].unread                                                      # two leaves in one cell: never 640 for the pair


@pytest.mark.parametrize("how", [{"parted": True}, {"across": False}])
def test_a_heading_no_rules_show_to_stand_over_both_is_given_to_neither(how):
    s = read_pages([storeys(CELLS, **how)])
    assert s["D1"].unread and s["D1"].hole_h is None


# ---- on the list ---------------------------------------------------------------------------------------------------

TBC = 'the door schedule prints "TBC" beside the size'


def list_of(a, found):
    return hold([Reading("Ground floor", a, found, 50, "P-1")])


def noted(n, wall, place, **more):
    return door(n, wall, place, hole_w=[0.9, "assumed"], hole_h=[2.1, "assumed"], leaf_w=None, leaf_h=None, doubts=[TBC], by_schedule=[TBC], **more)


def test_one_note_on_many_doors_is_one_question_and_each_door_carries_it():
    h = list_of(ground(), doors(noted(1, "P", (5.05, 3.0)), noted(2, "V", (1.0, 3.95)), outside=[
        {"id": "K1", "wall": "E", "at": [8.15, 3.0], "mark": "D7", "hole": [0.9, 2.1], "by_schedule": [TBC]}]))
    asked = [d for d in h.doubts if "TBC" in d.text]
    assert [d.kind for d in asked] == ["schedule"]
    assert set(h.model.openings) <= set(asked[0].about) and len(h.model.openings) == 3
    assert {o.width.basis.value for o in h.model.openings.values()} == {"assumed"}
    assert len([q for q in h.model.questions.values() if "TBC" in q.cause]) == 1


def test_a_note_on_one_door_is_that_doors_own_question():
    h = list_of(ground(), doors(noted(1, "P", (5.05, 3.0))))
    assert [d.kind for d in h.doubts if "TBC" in d.text] == ["door"]


def test_a_tag_at_no_one_place_keeps_the_note():
    h = list_of(ground(), doors(loose=[{"mark": "D7", "at": [6.5, -0.5], "hole": [0.9, 2.1], "by_schedule": [TBC]}]))
    o, = h.model.openings.values()
    assert o.width.basis.value == "assumed" and any("TBC" in d.text for d in h.doubts)


def test_the_one_question_is_answered_once_for_all_its_doors():
    found = doors(noted(1, "P", (5.05, 3.0)), noted(2, "V", (1.0, 3.95)))
    pair = [[Reading("Ground floor", ground(), found, 50, "P-1")]] * 2
    spot, = (s for q in work(pair).open if q.id == "schedule" for s in q.spots)
    assert len([i for i in spot.about[0] if i.startswith("O")]) == 2
    assert not [q for q in work(pair, said={spot.place: "yes"}).open if q.id == "schedule"]


def test_the_question_keeps_its_place_when_an_answer_takes_one_of_its_doors_out():
    found = doors(noted(1, "P", (5.05, 3.0)), {**noted(2, "V", (1.0, 3.95)), "doubts": [TBC, "two tags"]})
    pair = [[Reading("Ground floor", ground(), found, 50, "P-1")]] * 2

    def places(kind, **more):
        return [s.place for q in work(pair, **more).questions if q.id == kind for s in q.spots]
    door_, = places("door")
    assert places("schedule", said={door_: "no"}) == places("schedule") != []


# ---- a heading with words we do not know ---------------------------------------------------------------------------

SURVEY = "Size (structural openings as per survey)"
PLAIN = "size structural openings as per survey"
TRAPS = ["Structural opening size incl. lintel", "Structural opening lintel width", "Leaf vision panel width", "Leaf kick plate width", "Active leaf width", "Leaf glass size"]


def heads(heading, *cells):
    return [table(["Ref", "Location", heading], [[f"D{n}", "Lobby", c] for n, c in enumerate(cells, 1)], wide=80)]


def test_a_heading_with_words_we_do_not_know_is_asked_about_and_gives_nothing_till_then():
    asked = {}
    r = read_pages(heads(SURVEY, "820 x 2100 TBC", "*"), asked=asked)
    assert {k: (x["kind"], x["cells"]) for k, x in asked.items()} == {PLAIN: ("hole", ["820 x 2100 TBC"])}
    assert all(x.hole_w is None and x.unread for x in r.values())


@pytest.mark.parametrize("said", ["", "leaf"])
def test_an_answer_the_heading_does_not_bear_out_gives_nothing(said):
    assert read_pages(heads(SURVEY, "820 x 2100"), {PLAIN: said}) == read_pages(heads(SURVEY, "820 x 2100"))


def test_a_size_the_ai_let_through_is_read_by_code_and_never_sure():
    r = read_pages(heads(SURVEY, "820 x 2100 TBC", "810 x 2060", "*", "2 no. 820 x 2100"), {PLAIN: "hole"})
    assert [(x.hole_w, x.hole_h, len(x.notes)) for x in r.values()] == [(0.820, 2.100, 2), (0.810, 2.060, 1), (None, None, 0), (None, None, 0)]
    assert r["D1"].notes[0] == r["D2"].notes[0] and SURVEY in r["D2"].notes[0]          # one cause, in the same words
    s = printed_size(r["D2"], 1, 0.80)
    assert sizes(s, "Q1", 0.8, "Q2", "Q3")[0].basis.value == "assumed"


def test_a_width_and_a_height_the_ai_let_through_are_one_size():
    t = [table(["Ref", "Leaf width as survey", "Leaf height as survey"], [["D1", "790", "2050"], ["D2", "790 TBC", "2050"]], wide=60)]
    r = read_pages(t, {"leaf width as survey": "leaf", "leaf height as survey": "leaf"})["D1"]
    assert r.leaves == ((0.790, 2.050),) and r.notes


@pytest.mark.parametrize("heading", TRAPS)
def test_the_ai_is_asked_about_a_trap_and_code_alone_reads_nothing_there(heading):
    asked = {}
    r = read_pages(heads(heading, "820 x 2100"), asked=asked)["D1"]
    assert len(asked) == 1 and (r.hole_w, r.leaves) == (None, ())


@pytest.mark.parametrize("heading", ["Structural opening size", "Clear opening size", "Frame size", "Glass size", "Opening size", "Frame / leaf size as survey", "Leaf 1 size as survey"])
def test_a_heading_code_knows_or_that_names_no_one_thing_is_not_asked_about(heading):
    asked = {}
    read_pages(heads(heading, "820 x 2100"), asked=asked)
    assert asked == {}


def test_two_columns_with_one_heading_are_not_asked_about():
    asked, t = {}, [table(["Ref", SURVEY, SURVEY], [["D1", "820 x 2100", "900 x 2100"]], wide=80)]
    assert read_pages(t, {PLAIN: "hole"}, asked)["D1"].hole_w is None and asked == {}
