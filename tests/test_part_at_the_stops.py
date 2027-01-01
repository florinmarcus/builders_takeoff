"""The stops ask what is theirs, and the draft holds that alone, with the rest on a sheet of its own (W1.543; design: architecture/design/part-of-a-job.md).
The house is `joblist_house`; every name and size is invented."""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace

import pytest

from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.scope import PartSaid, place
from bim.run import large_gap, listing, part
from bim.run.gates import Floor, Page, Refused
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_joblist_doubts import NOT_PRINTED, drawn
from tests.test_joblist_heights import high
from tests.test_part_of_job import three_on_the_right
from tests.test_run_parts import F, Fake, G
from tests.test_shared_sides import AT, Job
from tests.test_space_in_no_room import missing

SHEET = "Not your work"
ROOMS = [{"place": "5.70 m2 at 6.50;1.00", "called": "Store, 5.70 m2", "at": [6.5, 1.0]}, {"place": "9.00 m2 at 2.00;2.00", "called": "a space with no name read, 9.00 m2", "at": [2.0, 2.0]}]
QUESTION = part.asked({"rooms": ROOMS}, True)
FLOORS = [Floor(n, Page(f"{n}.pdf", 1), (0, 0, 1, 1), "P-1") for n in (G, F)]


class Parts(Fake):
    """As the real steps do: the question holds the rooms as they are held, and the reading takes what was said of them."""
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        return replace(got, seen={**got.seen, "rooms": part.seen(hh.hold([super().reading(f, at)]), f.name)}) if not got.failed else got

    def reading(self, f, at):
        return replace(super().reading(f, at), part=f.part)


def job(tmp_path, ground=None, **more):
    return Job(tmp_path, Parts({G: (ground or three_on_the_right(), d.doors(d.door(1, "P", (5.05, 1.5)), d.door(3, "V", (1.0, 3.95)))), F: (d.upper(), d.doors())}), **more)


def questions(tmp_path):
    return {x["floor"]: x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())]}


def sums(lines, *, but=()):
    """Each floor and item, without the totals."""
    got = Counter()
    for x in lines:
        if x.line.what != li.TOTAL and x.line.item not in but:
            got[x.line.storey, x.line.item] += x.line.quantity
    return {k: round(v, 6) for k, v in got.items()}


def places(question, *names):
    return [r["place"] for r in question["rooms"] if r["called"].split(",")[0] in names]


# ---- the first stop ------------------------------------------------------------------------------------------------------------------------------

def test_it_is_asked_once_and_a_whole_job_is_asked_nothing_more(tmp_path):
    assert part.not_my_floors({}, FLOORS) is None and part.not_my_floors({"only_a_part": False}, FLOORS) is None
    assert part.not_my_floors({"only_a_part": True}, FLOORS) == () and part.not_my_floors({"only_a_part": True, "not_my_floors": [F]}, FLOORS) == (F,)
    run = job(tmp_path)
    run.go()
    text = json.loads((tmp_path / "gate1" / "question.json").read_text())
    assert text["text"].count("Is the whole job yours, or only a part of it?") == 1 and '"only_a_part"' in text["how_to_answer"]
    assert not any("rooms" in x or "not yours" in x["text"] for x in questions(tmp_path).values())


@pytest.mark.parametrize(("got", "words"), [
    ({"only_a_part": "yes"}, "not true or false"), ({"not_my_floors": [F]}, "only_a_part is not true"), ({"only_a_part": True, "not_my_floors": "x"}, "must be a list"),
    ({"only_a_part": True, "not_my_floors": ["Loft"]}, "no floor of this answer"), ({"only_a_part": True, "not_my_floors": [F, G]}, "names every floor")])
def test_a_first_answer_that_cannot_be_is_refused(got, words):
    with pytest.raises(Refused, match=words):
        part.not_my_floors(got, FLOORS)


def test_a_whole_job_has_the_draft_it_always_had(tmp_path):
    drafts = []
    for name, more in (("a", {}), ("b", {"only_a_part": False}), ("c", {"only_a_part": True})):
        (tmp_path / name).mkdir()
        run = job(tmp_path / name, **more)
        run.look(**({} if name != "c" else {n: {"says": "yes", "not_mine": "none"} for n in ("Ground", "First")}))
        drafts.append(run.end())
    assert drafts[0].draft == drafts[1].draft == drafts[2].draft and not drafts[0].draft.not_theirs
    assert "YOUR PART" not in "\n".join((*drafts[0].notes, *drafts[1].notes)) and "You said that all its rooms are yours" in "\n".join(drafts[2].notes)


# ---- a floor that is not theirs ------------------------------------------------------------------------------------------------------------------

def test_a_floor_that_is_not_theirs_is_not_read_and_never_called_not_measured(tmp_path):
    run = job(tmp_path, only_a_part=True, not_my_floors=[F])
    run.look(Ground={"says": "yes", "not_mine": "none"})
    got = run.end()
    assert {name for name, _ in run.steps.log} == {G} and list(questions(tmp_path)) == [G] and F not in (tmp_path / "status.jsonl").read_text()
    assert {x.line.storey for x in got.draft.lines} == {G} and not any(x.storey == F or x.name == listing.NO_FLOOR for x in got.draft.not_measured)
    notes = "\n".join(got.notes)
    assert f"Not your work, and not read, so its amounts are not known: {F}." in notes and "NOT MEASURED" not in notes
    ceilings = [x for x in got.draft.lines if x.line.item == li.CEILING and not x.is_total]
    assert ceilings and all("the floor above is not your work and was not read" in y.found for x in ceilings for y in x.line.doubts if y.kind == "open_above")
    assert all(any(y.kind == "open_above" for y in x.line.doubts) for x in ceilings)


def test_a_total_of_the_house_says_of_your_part_and_names_what_could_not_be_read_apart(tmp_path):
    floors = {n: (d.ground() if n == G else d.upper(), d.doors()) for n in (G, F, "Second floor", "Loft")}
    run = Job(tmp_path, Parts(floors, fails={"Loft": "no scale"}), only_a_part=True, not_my_floors=["Second floor"])
    run.look(Ground={"says": "yes", "not_mine": "none"}, First={"says": "yes", "not_mine": "none"})
    got = run.end()
    x, = (x for x in got.draft.lines if x.line.storey == li.HOUSE and x.line.item == li.FLOOR)
    assert x.description == "Floor, area to finish: total of your part of the house, without Loft" and "the Second floor is not in it: it is not your work" in x.how
    assert "NOT MEASURED: Loft. " in "\n".join(got.notes)


# ---- rooms that are not theirs -------------------------------------------------------------------------------------------------------------------

def test_the_question_numbers_each_room_and_an_answer_goes_by_its_place():
    assert [x["room"] for x in QUESTION["rooms"]] == [1, 2] and part.asked({"rooms": ROOMS}, False) == {} and part.asked({"rooms": []}, True) == {}
    a, b = (x["place"] for x in ROOMS)
    assert part.taken({**AT, "not_mine": [a]}, G, QUESTION) == PartSaid(((6.5, 1.0),), ((2.0, 2.0),))
    assert part.taken({**AT, "not_mine": "none"}, G, QUESTION) == PartSaid((), ((6.5, 1.0), (2.0, 2.0))) and part.taken(AT, G, QUESTION) is None
    assert part.typed({"not_mine": [b]}, part.taken({"not_mine": [b]}, G, QUESTION), QUESTION) == " Not your work here, as you said: a space with no name read, 9.00 m2."
    assert "Nobody said which of its rooms are not yours" in part.typed({}, None, QUESTION) and part.typed({}, None, {}) == ""


@pytest.mark.parametrize(("bad", "words"), [(["1"], "not by its number or name"), (["Store"], "what stands there is no room"), ([1], "not by its number or name"), ("all", "is no answer"), ("Kitchen", "what stands there is no answer"), ([], "is no answer"), ({"1": "x"}, "is no answer")])
def test_an_answer_that_cannot_be_is_refused(bad, words):
    with pytest.raises(Refused, match=words):
        part.taken({**AT, "not_mine": bad}, G, QUESTION)


def test_rooms_given_where_nobody_was_asked_are_refused():
    with pytest.raises(Refused, match="no room was asked about here"):
        part.taken({**AT, "not_mine": "none"}, G, {})


def test_from_the_first_stop_to_the_sheet_of_the_rest(tmp_path):
    """The store and the garage are not theirs. The two sheets add up to the draft of the whole house, item by item."""
    (tmp_path / "whole").mkdir(), (tmp_path / "part").mkdir()
    whole = job(tmp_path / "whole")
    whole.look()
    all_, run = whole.end(), job(tmp_path / "part", only_a_part=True)
    run.go()
    asked = questions(tmp_path / "part")
    assert all("Which rooms on this floor are not yours?" in x["text"] and '"not_mine"' in x["how_to_answer"] for x in asked.values())
    run.look(Ground={"says": "yes", "not_mine": places(asked[G], "Store", "Garage")}, First={"says": "yes", "not_mine": "none"})
    got = run.end()
    mine, rest = sums(got.draft.lines, but=(li.OUTSIDE_WALL, li.ROUND)), sums(got.draft.not_theirs)
    assert {k: round(mine.get(k, 0) + rest.get(k, 0), 4) for k in mine | rest} == {k: round(v, 4) for k, v in sums(all_.draft.lines, but=(li.OUTSIDE_WALL, li.ROUND)).items()}
    assert {x.line.what for x in got.draft.not_theirs if x.line.item == li.FLOOR} == {"Store", "Garage", li.TOTAL} and {x.line.storey for x in got.draft.not_theirs} == {G}
    assert not {"Store", "Garage"} & {x.line.what for x in got.draft.lines}
    notes, totals = "\n".join(got.notes), {x.line.storey: x.description for x in got.draft.lines if x.is_total and x.line.item == li.FLOOR}
    assert got.notes[0].startswith("ONLY YOUR PART") and {x.description for x in got.draft.not_theirs if x.is_total} == {
        "Floor, area to finish: total of these rooms", "Ceiling, area: total of these rooms"}
    assert notes.count("ONLY YOUR PART") == 1 and "Not your work here, as you said: " in notes and "Store, " in notes and "Garage, " in notes and f"Some rooms are not yours on: {G}." in notes
    assert totals == {G: "Floor, area to finish: total of your part of the storey", F: "Floor, area to finish: total of the storey", li.HOUSE: "Floor, area to finish: total of your part of the house"}
    assert "Store" not in (tmp_path / "part" / "status.jsonl").read_text()


def test_no_doubt_of_the_whole_is_lost_between_the_draft_and_the_sheet(tmp_path):
    """The ceiling of the store is in doubt: its own sheet says so, and nobody is asked about it."""
    (tmp_path / "whole").mkdir(), (tmp_path / "part").mkdir()
    whole = job(tmp_path / "whole")
    whole.look()
    all_, run = whole.end().draft, job(tmp_path / "part", only_a_part=True)
    run.go()
    run.look(Ground={"says": "yes", "not_mine": places(questions(tmp_path / "part")[G], "Store")}, First={"says": "yes", "not_mine": "none"})
    got = run.end().draft

    def on(lines):
        return {(y.kind, y.storey, y.text, y.about) for x in lines for y in (*x.line.doubts, *x.line.own)}
    assert on(all_.lines) == on(got.lines) | on(got.not_theirs) and on(got.not_theirs) - on(got.lines)
    ceiling, = (x for x in got.not_theirs if x.line.item == li.CEILING and x.line.what == "Store")
    assert (ceiling.state, ceiling.words) == ("In doubt", ("The ceiling is taken as flat.",))
    assert not any(y.answer for x in got.not_theirs for y in x.line.doubts if y.kind == "ceiling") and len(got.causes) == len(all_.causes)


def test_two_rooms_of_one_name_and_one_with_none_are_left_out_each_by_itself(tmp_path):
    a = three_on_the_right()
    a["names_read"] = [{**x, "name": "Store"} if x["name"] == "Garage" else x for x in a["names_read"] if x["name"] != "Utility"]
    a["rooms"]["R4"]["names"], a["rooms"]["R2"]["names"] = ["Store"], []
    asked = part.seen(hh.hold([hh.Reading(G, a, d.doors(), 50, "P-1")]), G)
    stores, bare = [x for x in asked if x["called"].startswith("Store")], [x for x in asked if "no name" in x["called"]]
    assert len(stores) == 2 and len(bare) == 1 and len({x["place"] for x in asked}) == len(asked) == 4
    for n, x in enumerate([*stores, *bare]):
        (to := tmp_path / str(n)).mkdir()
        run = job(to, a, only_a_part=True)
        run.look(Ground={"says": "yes", "not_mine": [x["place"]]}, First={"says": "yes", "not_mine": "none"})
        rest = [y.line.quantity for y in run.end().draft.not_theirs if y.line.item == li.FLOOR and not y.is_total]
        assert len(rest) == 1 and x["called"].endswith(f"{rest[0]:.2f} m2")


def test_a_floor_where_no_room_is_theirs_is_no_gap_of_the_draft(tmp_path):
    run = job(tmp_path, only_a_part=True)
    run.go()
    run.look(Ground={"says": "yes", "not_mine": "none"}, First={"says": "yes", "not_mine": [x["place"] for x in questions(tmp_path)[F]["rooms"]]})
    got = run.end()
    assert not any(x.storey == F and x.why.startswith("No ") for x in got.draft.not_measured)
    assert {x.line.storey for x in got.draft.lines if x.line.room} == {G} and {x.line.storey for x in got.draft.not_theirs} == {F}


def test_an_answer_at_the_third_stop_holds_on_both_sheets(tmp_path):
    """One that nothing of theirs hangs on is not asked; one that is asked, on the ceilings of both lists, is taken in the one where it was asked."""
    run = job(tmp_path, only_a_part=True)
    run.go()
    run.look(Ground={"says": "yes", "not_mine": places(questions(tmp_path)[G], "Store")}, First={"says": "yes", "not_mine": "none"})
    put = []
    while isinstance(got := run.go(), Stop):
        q = json.loads((got.folders[0] / "question.json").read_text())
        put.append(q)
        run.say(got.folders[0], choice="flat" if q["question"] == "ceiling" else "unknown")
    assert put and not any("Store" in x for q in put for x in q["says"] if q["question"] != "ceiling")
    ceilings = {x.line.what: (x.state, bool(x.words)) for x in (*got.draft.lines, *got.draft.not_theirs) if x.line.item == li.CEILING and x.line.storey == G and not x.is_total}
    assert ceilings["Garage"] == ("By your answer", False) and ceilings["Store"] == ("In doubt", True)
    assert f"ceiling|{G}|R4" in put[0]["places"] and not any(f"ceiling|{G}|R3" in q["places"] for q in put)


def test_the_same_through_drawn_sheets_and_the_real_steps(tmp_path):
    """On a job of PDFs: the numbers on the picture, the floor that is not read, the saved list with its own checks, and the sheet in the workbook."""
    pytest.importorskip("pymupdf", reason="needs the PDF tools")
    import openpyxl

    from tests import run_house as rh
    run = rh.Job(tmp_path, (G, F))
    run.sheets()
    first = run.run / "gate1" / "answer.json"
    first.write_text(json.dumps({**json.loads(first.read_text()), "only_a_part": True, "not_my_floors": [F]}))
    run.go()
    assert {floor for floor, step in run.asked if step != "job"} == {G} and list(run.open(2)) == [G]
    folder, = run.open(2).values()
    asked = json.loads((folder / "question.json").read_text())
    assert [x["room"] for x in asked["rooms"]] == list(range(1, len(asked["rooms"]) + 1)) and len(asked["rooms"]) > 1
    out = asked["rooms"][0]
    run.answer(folder, says="yes", not_mine=[out["place"]])
    run.doubts()
    got = run.draft()
    name = out["called"].split(",")[0]
    book = openpyxl.load_workbook(next((run.run / "draft").glob("*.xlsx")))
    rest = [[c.value for c in r] for r in book["Not your work"].iter_rows(min_row=4)]
    floors = [r for r in rest if r[2].startswith("Floor, area") and name in r[2]]
    assert floors and f"{floors[0][3]:.2f} m2" in out["called"] and not any(name in str(r[2]) for r in got["lines"])
    assert f"Not your work here, as you said: {out['called']}." in got["first"] and f"amounts are not known: {F}." in got["first"] and "A check of the list did not pass" not in got["first"]
    assert name not in (run.run / "status.jsonl").read_text() and not any(F in str(r[2]) for r in got["missing"])
    saved, = run.run.rglob("list/list.json")
    assert not any(x["what"] == name for x in json.loads(saved.read_text())["lines"])


def drafted(ground, doors, *others, seen=()):
    """The draft of one floor without the rooms named."""
    r = hh.Reading(G, ground, doors, 50, "P-1", seen=seen)
    rooms = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
    out = [x for x in rooms if set(x.names) & set(others)]
    of = [listing.Storey(G, replace(r, part=PartSaid(tuple(map(place, out)), tuple(place(x) for x in rooms if x not in out))))]
    return listing.draft(of, listing.works(of, {}), others=listing.rest(of, []))


def test_a_door_that_may_be_missing_from_their_part_is_asked_about_though_no_door_line_is_theirs():
    """The one door held is between the store and the garage, which are not theirs; the schedule has one more, and nobody knows where."""
    doors = {**d.doors(d.door(2, "Q", (6.5, 2.05))), "tags_with_no_door": ["D9"]}
    got = drafted(three_on_the_right(), doors, "Store", "Garage")
    assert not any(x.line.item == li.INSIDE_DOOR for x in got.lines) and any(x.line.item == li.INSIDE_DOOR for x in got.not_theirs)
    assert any("D9" in " ".join((c.text, *map(str, c.cases))) for c in got.causes)
    # a doubt on the door that is not theirs is no question of the draft
    doors = d.doors(d.door(1, "P", (5.05, 4.5)), d.door(2, "Q", (6.5, 2.05), doubts=["two tags stand by it"]))
    assert any("two tags" in w for x in drafted(three_on_the_right(), doors, "Store", "Garage").not_theirs for w in x.words)
    assert not any("two tags" in " ".join((c.text, *map(str, c.cases))) for c in drafted(three_on_the_right(), doors, "Store", "Garage").causes)


@pytest.mark.parametrize(("others", "has", "not_"), [
    ((), ("between Store and Garage, 2.9", "and Store and Garage, 6.000 m"), ()),
    (("Store", "Garage"), (), ("between Store and Garage",)), (("Kitchen", "Garage"), ("between Store and Garage, 2.9", "2.000 m"), ("6.000 m",))])
def test_only_the_metres_of_their_part_wait_for_a_height(others, has, not_):
    """A height is known for the utility alone."""
    got = drafted(three_on_the_right(), d.doors(), *others, seen=(high(2.4, "Utility"),))
    said = " ".join(x.why for x in got.not_measured if x.name.startswith("Inside walls that wait"))
    assert all(x in said for x in has) and not any(x in said for x in not_)


def test_a_gap_is_large_beside_the_whole_floor_and_not_beside_their_rooms():
    """17.4 m2 are in no room, beside 29.59 m2 that are listed; 4.0 m2 would be no large part of them, though it is of the utility's 4.0."""
    for m2, says in ((17.4, True), (4.0, False)):
        r = hh.Reading(G, missing(f"an empty space of {m2:.2f} m2 at (6.50, 3.00) is no room: a room or a shaft not held?"), d.doors(), 50, "P-1")
        rooms = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
        kitchen, = (x for x in rooms if "Kitchen" in x.names)
        said = PartSaid((place(kitchen),), tuple(place(x) for x in rooms if x is not kitchen))
        whole, mine = (large_gap.notes(listing.works([listing.Storey(G, replace(r, part=x))], {})) for x in (None, said))
        assert mine == whole and bool(mine) is says


def test_the_widths_as_drawn_are_told_of_their_doors_alone():
    doors = d.doors(drawn(1, 1.0, NOT_PRINTED), drawn(2, 2.05, NOT_PRINTED, wall="Q", x=6.5))
    r = hh.Reading(G, three_on_the_right(), doors, 50, "P-1")
    rooms = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
    out = [x for x in rooms if set(x.names) & {"Store", "Garage"}]
    said = PartSaid(tuple(map(place, out)), tuple(place(x) for x in rooms if x not in out))
    told = [listing.as_drawn(listing.works([listing.Storey(G, replace(r, part=x))], {}))[0].split(":")[0] for x in (None, said)]
    assert told == ["2 inside doors", "1 inside door"]


def test_what_their_part_has_no_line_of_is_named_though_the_rest_has_one():
    """A height is known for the store alone, and the one door is beyond: their walls have no area, and no door is theirs."""
    got = drafted(three_on_the_right(), d.doors(d.door(2, "Q", (6.5, 2.05))), "Store", "Garage", seen=(high(2.4, "Store"),))
    assert any(x.line.item == li.ROOM_WALLS for x in got.not_theirs) and not any(x.line.item == li.ROOM_WALLS for x in got.lines)
    for name in ("Walls of the rooms, area (plaster, tiling, paint)", "Inside doors"):
        x, = (x for x in got.not_measured if x.name == name)
        assert x.why.endswith(listing.SOME_THERE) and len(x.why) > len(listing.SOME_THERE) + 5
    assert {x.name for x in got.not_measured if listing.SOME_THERE in x.why} == {
        "Walls of the rooms, area (plaster, tiling, paint)", "Inside doors", "Inside walls, area"}
