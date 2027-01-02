"""A person gives one door height for the house, and the doors whose height was not read come off the wall areas (W1.534; design:
architecture/design/run-door-height.md). The house is `joblist_house.py`, every size invented: 2.4 m high, two doors of 0.9 m in the wall
between the kitchen (22.0 m round) and the garage; numbers by hand."""
from __future__ import annotations

import json
import re

import pytest

from bim.joblist import height_said
from bim.joblist import lines as li
from bim.joblist.held import Reading
from bim.run import how_high
from bim.run.gates import Refused
from tests import joblist_house as d
from tests.test_run_height import AREAS, DOORS_IN, F, G, Job, Rooms, cells

ASKS = "How high are the inside doors, in metres: the door itself, or the hole in the wall?"
NONE = [None, "missing"]


def unread(n, y, **more):
    return d.door(n, "P", (5.05, y), **{"hole_h": NONE, "leaf_h": NONE, **more})


def house(tmp_path, *doors, first=None, up=(), **by_floor):
    """`first`: what is said of the doors on the ground floor; `up`: the doors upstairs."""
    tall = {"ceiling_m": 2.4, "walls_stop": "yes"}
    j = Job(tmp_path, Rooms({G: (d.ground(), d.doors(*doors)), F: (d.upper(), d.doors(*up))}))
    return j.height(**{"Ground": {**tall, **({"doors": first} if first is not None else {})}, "First": {**tall, **by_floor}})


def line(got, item, st=G, what=""):
    return next(x for x in got.draft.lines if (x.line.storey, x.line.item) == (st, item) and x.line.what.startswith(what))


def left_in(got):
    return [x for x in got.draft.lines if x.line.still_in]


@pytest.mark.parametrize(("said", "high", "words"), [
    ({"m": 2.05, "of": "hole"}, 2.05, "2 at 2.050 m, as you gave it"),
    ({"m": 1.98, "of": "door"}, 2.03, "2 at 2.030 m, the door of 1.980 m you gave and 50 mm for its frame")])
def test_each_door_with_no_height_comes_off_at_the_one_that_was_given(tmp_path, said, high, words):
    """The kitchen: 22.0 x 2.4 = 52.80, less 2 x 0.9 m at that height."""
    got = house(tmp_path, unread(1, 1.0), unread(2, 4.5), first=said).end()
    gross, net, kitchen = line(got, AREAS[0]), line(got, AREAS[1]), line(got, li.ROOM_WALLS, what="Kitchen")
    off = 2 * 0.9 * high
    assert kitchen.line.quantity == pytest.approx(52.8 - off, abs=0.005) and net.line.quantity == pytest.approx(gross.line.quantity - off, abs=0.005)
    assert words in net.how and words in kitchen.how and net.state == "By your answer" and "less its doors" in kitchen.description
    assert left_in(got) == [] and not any(DOORS_IN in w for x in got.draft.lines for w in x.words)


def test_a_height_that_was_read_stays_and_the_line_says_how_many_of_each(tmp_path):
    got = house(tmp_path, d.door(1, "P", (5.05, 1.0)), unread(2, 4.5), first={"m": 2.0, "of": "hole"}).end()
    net = line(got, AREAS[1])
    assert line(got, AREAS[0]).line.quantity - net.line.quantity == pytest.approx(0.9 * 2.1 + 0.9 * 2.0)
    assert "1 at 2.000 m, as you gave it; 1 at the height read" in net.how


def test_nothing_else_moves_and_the_doors_own_line_still_says_that_its_height_was_not_read(tmp_path):
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    was, now = (house(at, unread(1, 1.0), unread(2, 4.5), first=x).end() for at, x in ((one, None), (two, {"m": 2.0, "of": "hole"})))
    areas = {li.ROOM_WALLS, AREAS[1]}
    def rest(got):
        return [(x.line.key, x.line.quantity, x.description, x.state) for x in got.draft.lines if x.line.item not in areas]
    assert rest(was) == rest(now) and any("height not read" in y[2] for y in rest(now))


@pytest.mark.parametrize("said", ["unknown", {"m": "unknown"}])
def test_not_known_is_the_draft_as_it_was(tmp_path, said):
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    was, now = (house(at, unread(1, 1.0), first=x).end() for at, x in ((one, None), (two, said)))
    assert cells(was) == cells(now) and left_in(now)


def test_it_is_asked_on_the_first_floor_and_the_next_one_shows_it_and_takes_it(tmp_path):
    j = Job(tmp_path, Rooms({G: (d.ground(), d.doors(unread(1, 1.0))), F: (d.upper(), d.doors(unread(2, 1.0)))}))
    asked = {q["floor"]: q["text"] for q in (json.loads((x / "question.json").read_text()) for x in j.go().folders)}
    assert asked[G].count(ASKS) == 1 and ASKS not in asked[F]
    ground, upper = (next((tmp_path / "gate2").glob(f"{x}-*")) for x in ("ground-floor", "first-floor"))
    j.say(ground, says="yes", height={"ceiling_m": 2.4, "walls_stop": "yes", "doors": {"m": 2.05, "of": "hole"}})
    j.go()
    assert "The inside doors are taken as 2.05 m high here, as you gave it for the Ground floor." in json.loads((upper / "question.json").read_text())["text"]
    j.say(upper, says="yes", height={"ceiling_m": 2.4, "walls_stop": "yes"})
    got = j.end()
    assert left_in(got) == [] and "1 at 2.050 m, as you gave it for the Ground floor" in line(got, AREAS[1], F).how


def test_a_number_changed_on_a_floor_holds_for_that_floor_alone(tmp_path):
    got = house(tmp_path, unread(1, 1.0), up=(unread(2, 1.0),), first={"m": 2.05, "of": "hole"}, doors={"m": 2.2, "of": "hole"}).end()
    assert "2.050 m" in line(got, AREAS[1], G).how and "2.200 m" in line(got, AREAS[1], F).how


def test_a_floor_may_say_that_it_is_not_known_there(tmp_path):
    got = house(tmp_path, unread(1, 1.0), up=(unread(2, 1.0),), first={"m": 2.05, "of": "hole"}, doors="unknown").end()
    assert {x.line.storey for x in left_in(got)} == {F, li.HOUSE}


def test_a_door_higher_than_its_wall_comes_off_to_the_top_of_it(tmp_path):
    """2.9 m given, and the wall is 2.4 m high: 0.9 x 2.4 = 2.16 m2."""
    got = house(tmp_path, unread(1, 1.0), first={"m": 2.9, "of": "hole"}).end()
    net = line(got, AREAS[1])
    assert line(got, AREAS[0]).line.quantity - net.line.quantity == pytest.approx(2.16) and "1 to the top of its wall, as 2.900 m, as you gave it, is higher" in net.how


def test_a_room_lower_than_the_door_says_up_to_this_ceiling(tmp_path):
    """The garage is 3.0 m high and the kitchen 2.4: the wall between goes up to 3.0, and a door of 2.8 m comes off the kitchen up to 2.4 m."""
    j = Job(tmp_path, Rooms({G: (d.ground(), d.doors(unread(1, 1.0))), F: (d.upper(), d.doors())}))
    got = j.height(Ground={"ceiling_m": 2.4, "rooms": {"Garage": 3.0}, "doors": {"m": 2.8, "of": "hole"}}).end()
    kitchen, garage = (line(got, li.ROOM_WALLS, what=x) for x in ("Kitchen", "Garage"))
    assert kitchen.line.quantity == pytest.approx(52.8 - 0.9 * 2.4) and "1 at 2.800 m, as you gave it, up to this ceiling" in kitchen.how
    assert "2.800 m, as you gave it" in garage.how and "up to this ceiling" not in garage.how


@pytest.mark.parametrize("place", ["an open way", "an outside wall"])
def test_an_open_way_and_a_door_in_an_outside_wall_take_no_given_height(tmp_path, place):
    one = unread(1, 1.0, kind="opening", leaf="not said", leaf_w=None, leaf_h=None, mark=None) if place == "an open way" else {**unread(1, 1.0), "wall": "S", "at": [2.5, 0.15]}
    got = house(tmp_path, one, first={"m": 2.05, "of": "hole"}).end()
    kitchen = line(got, li.ROOM_WALLS, what="Kitchen")
    assert len(kitchen.line.still_in) == 1 and kitchen.line.quantity == pytest.approx(52.8) and "as you gave it" not in kitchen.how


def test_a_printed_height_that_cannot_be_is_not_hidden_by_a_given_one(tmp_path):
    """Printed 2.6 m, and a person gives the walls 2.4 m with a door up to it: the wall goes up to the door, as before, whatever is given."""
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    tall = d.door(1, "P", (5.05, 1.0), hole_h=[2.6, "schedule"], leaf_h=[2.54, "schedule"])
    was, now = (house(at, tall, first=x).end() for at, x in ((one, None), (two, {"m": 2.0, "of": "hole"})))
    assert cells(was)[:-1] == cells(now)[:-1]                # all but the first sheet, which says what was typed


@pytest.mark.parametrize(("said", "says"), [
    ({"m": 20, "of": "hole"}, "20 m is no door height: an inside door is 1.8 to 3 m high. Give it in metres, as 2.05"), ({"m": 1.2, "of": "door"}, "1.2 m is no door height"),
    ({"m": 2.0}, "say of what: 'door', the door itself, or 'hole', the hole in the wall"), ({"m": 2.0, "of": "frame"}, "say of what"), ({"m": [2], "of": "door"}, "a number of metres, or 'unknown'"),
    ({"m": True, "of": "door"}, "a number of metres, or 'unknown'"), ({"m": 2.0, "of": "door", "who": "me"}, "may not hold 'who'"), (2.0, "is no answer"), ("two", "is no answer")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(tmp_path, said, says):
    with pytest.raises(Refused, match=re.escape(says)):
        house(tmp_path, unread(1, 1.0), first=said).go()


def test_the_first_sheet_says_the_doors_in_words_of_their_own_and_no_ceiling_that_nobody_typed(tmp_path):
    """Given for the ground floor, with no ceiling height there; the first floor takes it, and has a ceiling height."""
    j = Job(tmp_path, Rooms({G: (d.ground(), d.doors(unread(1, 1.0))), F: (d.upper(), d.doors())}))
    got = j.height(Ground={"doors": {"m": 2.05, "of": "hole"}}, First={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    ground, first = (next(x for x in got.notes if x.startswith(f"{f} (")) for f in (G, F))
    assert ground.endswith("Its inside doors with no height read are taken as 2.050 m, as you gave it.") and "ceiling height" not in ground
    assert first.endswith("You typed its ceiling height: 2.4 m. The inside walls stop there. Its inside doors with no height read are taken as 2.050 m, as you gave it for the Ground floor.")


def test_with_no_ceiling_height_it_changes_nothing(tmp_path):
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    was, now = (Job(at, Rooms({G: (d.ground(), d.doors(unread(1, 1.0))), F: (d.upper(), d.doors())})).height(**x).end()
                for at, x in ((one, {}), (two, {"Ground": {"doors": {"m": 2.0, "of": "hole"}}})))
    assert cells(was)[:-1] == cells(now)[:-1]                # all but the first sheet, which says what was typed


@pytest.mark.parametrize("how", ["with an unknown ceiling", "from another floor"])
def test_a_door_height_alone_answers_nothing_on_the_inside_walls(tmp_path, how):
    """A sheet prints the height of the first floor, and nobody said where its walls stop: it is still asked."""
    from bim.bimmodel import Source
    from bim.joblist import by_eye as eye

    class Printed(Rooms):
        def reading(self, f, at):
            from dataclasses import replace
            r = super().reading(f, at)
            return replace(r, seen=(*r.seen, eye.Height(2.4, Source("P-9", 1, "2400 printed")))) if f.name == F else r
    j = Job(tmp_path, Printed({G: (d.ground(), d.doors()), F: (d.upper(), d.doors(unread(1, 1.0)))}))
    said = {"m": 2.05, "of": "hole"}
    if how == "from another floor":
        j.height(Ground={"ceiling_m": 2.4, "walls_stop": "yes", "doors": said}, First=None)
    else:
        j.height(Ground=None, First={"ceiling_m": "unknown", "doors": said})
    got = j.end()
    assert [x for x in j.put if x.startswith("wall_")] and "2.050 m" in line(got, AREAS[1], F).how


def test_the_real_steps_hand_it_on_to_the_list():
    pytest.importorskip("pymupdf")
    from dataclasses import asdict

    from bim.joblist.height_said import DoorSaid, HeightSaid, seen
    from proto.w1272 import house as h
    x = HeightSaid(2.4, True, "2026-01-02T03:04+00:00", (((6.5, 3.0), None),), DoorSaid(1.98, True, "Ground floor"))
    assert h.as_said(Reading(G, {}, {}, 50, "P-1"), {"height_said": json.loads(json.dumps(asdict(x)))}).seen == seen(x, "P-1", 1)


def test_a_door_as_drawn_keeps_its_own_line_and_the_area_says_that_its_height_was_typed(tmp_path):
    """W1.532 with W1.534: no size is printed for it, so its width is as drawn and in no doubt. The height is the person's: the area never looks read."""
    plain = unread(1, 1.0, mark=None, hole_w=[0.9, "scaled"], leaf_w=None, leaf_h=None, doubts=["no size is printed for it"])
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    was, now = (house(at, plain, first=x).end() for at, x in ((one, None), (two, {"m": 2.05, "of": "hole"})))
    doors = [next(x for x in got.draft.lines if x.line.item == li.INSIDE_DOOR) for got in (was, now)]
    assert doors[0].description == doors[1].description and "height not read" in doors[1].description and "width as drawn" in doors[1].description
    net, kitchen = line(now, AREAS[1]), line(now, li.ROOM_WALLS, what="Kitchen")
    assert net.state == "By your answer" and all("1 at 2.050 m, as you gave it" in x.how for x in (net, kitchen)) and left_in(now) == []
    assert all(x.state == "In doubt" for x in left_in(was)) and len(left_in(was)) >= 4


def test_a_later_floor_that_says_only_yes_needs_no_time_and_the_door_keeps_the_time_it_was_given_at(tmp_path):
    """Times are not asked for where nothing was typed. The height was typed for the ground floor, so its source says that floor's time."""
    given = {"answered": "2026-03-02T09:02:00+00:00", "height": {"ceiling_m": 2.4, "walls_stop": "yes", "doors": {"m": 2.05, "of": "hole"}}}
    asks = {"height": {"rooms": {}}}
    house_ = ("Ground floor", how_high.taken(given, G, asks).door)
    for later in ({}, {"answered": "2026-03-02T11:30:00+00:00"}):
        said = how_high.with_doors(how_high.taken(later, F, asks), house_)
        door, = height_said.seen(said, "P-1", 1)
        assert door.source.how == "typed by you at the second stop, 2026-03-02T09:02+00:00" and "for the Ground floor" in door.words
    own = how_high.taken({**given, "answered": "2026-03-02T11:30:00+00:00", "height": {"ceiling_m": 2.5}}, F, asks)
    ceiling, door = height_said.seen(how_high.with_doors(own, house_), "P-1", 1)
    assert "11:30" in ceiling.source.how and "09:02" in door.source.how
