"""W1.587: each room of the draft is found on the picture of the second stop (design: architecture/design/draft.md, "Where a room is"). Houses drawn by code, every name
and size invented."""
from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

from bim import faults
from bim.bimmodel import geometry as g
from bim.draft import workbook
from bim.draft.beside import Beside
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.floor_said import place_of
from bim.joblist.scope import place
from bim.run import listing, on_picture, part
from bim.run.listing import Storey
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_not_of_this_home import Real, read
from tests.test_part_of_job import three_on_the_right
from tests.test_run_parts import F, G
from tests.test_shared_sides import Job

openpyxl = pytest.importorskip("openpyxl")
COLUMN = workbook.ON_PICTURE


def numbered(r):
    return part.numbered({"rooms": part.seen(hh.hold([r]), r.storey)})


def drafted(*readings):
    of = [Storey(r.storey, r, marked=on_picture.marked({"shared": numbered(r)}, {})) for r in readings]
    works = listing.works(of, {})
    return replace(listing.draft(of, works), on_picture=on_picture.rooms(of, works)), works


@pytest.mark.parametrize("seed", range(60))
def test_each_line_has_the_number_that_stands_in_its_room_and_no_two_rooms_have_one(seed):
    (readings, _), _ = random_house(random.Random(seed))
    got, works = drafted(*(replace(r, seen=(HIGH,)) for r in readings))
    shown = {(r.storey, x["room"]): x["at"] for r in readings for x in numbered(r).get("rooms", ())}
    rooms = {(r.storey, i): r for w in works for i, r in w.both[0].model.rooms.items()}
    lines = [x.line for x in got.lines if x.line.room]
    assert lines and all((x.storey, x.room) in got.on_picture for x in lines)
    for (st, i), said in got.on_picture.items():
        word, n = said.split()
        assert word == "room" and g.point_in(shown[st, int(n)], rooms[st, i].points)
    assert len({(st, said) for (st, _), said in got.on_picture.items()}) == len(got.on_picture)


def test_two_rooms_that_became_one_have_both_numbers_and_one_nobody_saw_has_none():
    r = read(three_on_the_right())
    m = hh.hold([r]).model
    by = {x.names[0]: x for x in m.rooms.values()}
    a, b = place(by["Store"]), place(by["Garage"])
    two = {"rooms": [{"room": 7, "at": a}, {"room": 2, "at": a}, {"room": 4, "at": b}]}
    of = [Storey(G, r, marked=two)]
    assert on_picture.rooms(of, listing.works(of, {})) == {(G, by["Store"].id): "rooms 2 and 7", (G, by["Garage"].id): "room 4"}
    space = {"spaces": [{"space": place_of(by["Store"]), "letter": "B"}]}
    of = [Storey(G, r, marked=space)]
    assert on_picture.rooms(of, listing.works(of, {})) == {(G, by["Store"].id): "space B"}
    assert on_picture.rooms([Storey(G, r)], listing.works(of, {})) == {}


def rows(book, name):
    its = [[c for c in r] for r in book[name].iter_rows(min_row=3)]
    return [c.value for c in its[0]], its[1:]


def test_the_workbook_has_the_number_beside_the_storey_with_a_link_and_names_each_picture(tmp_path):
    r = read(three_on_the_right())
    got, _ = drafted(r)
    book = openpyxl.load_workbook(workbook.write(got, "a job", tmp_path / "a.xlsx", beside=Beside(pictures={G: ("pictures/ground-floor.png", "pictures/ground-floor walls.png")})))
    heads, lines = rows(book, "Draft take-off")
    assert heads[:4] == ["Ref", "Storey", COLUMN, "Description"] and heads[4:6] == ["Quantity", "Unit"]
    store = next(x for x in lines if x[3].value == "Floor, area to finish: Store")
    number = got.on_picture[G, next(x.line.room for x in got.lines if x.line.what == "Store")]
    assert store[2].value == number and store[2].hyperlink.target == "pictures/ground-floor.png" and store[4].value == pytest.approx(5.8, abs=0.05) and store[4].number_format == "0.00"
    total = next(x for x in lines if x[3].value and "total of the storey" in x[3].value)
    assert not total[2].value and total[2].hyperlink is None
    first = " ".join(str(x[0].value) for x in book["Read me first"].iter_rows())
    assert "Ground floor: pictures/ground-floor.png, pictures/ground-floor walls.png." in first
    heads, asked = rows(book, "Questions")
    assert heads[-1] == workbook.ROOMS and heads[:-1] == [name for name, _ in workbook.QUESTIONS]
    flat = next(x for x in asked if "ceiling flat" in str(x[1].value))
    assert flat[-1].value == "Ground floor: room 1, room 2, room 3, room 4"


def test_with_no_numbers_the_workbook_is_as_it_was(tmp_path):
    got, _ = drafted(read(three_on_the_right()))
    book = openpyxl.load_workbook(workbook.write(replace(got, on_picture={}), "a job", tmp_path / "a.xlsx"))
    assert rows(book, "Draft take-off")[0] == [name for name, _ in workbook.COLUMNS] and rows(book, "Questions")[0] == [name for name, _ in workbook.QUESTIONS]
    assert "pictures" not in " ".join(str(x[0].value) for x in book["Read me first"].iter_rows())


def test_the_run_hands_on_the_numbers_it_asked_with_and_the_picture_that_was_seen(tmp_path):
    job = Job(tmp_path, Real({G: (three_on_the_right(), d.doors()), F: (d.upper(), d.doors())}))
    job.look()
    done = job.end()
    asked = {x["floor"]: x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())]}
    store = next(x["room"] for x in asked[G]["rooms"] if x["called"].startswith("Store"))
    line = next(x.line for x in done.draft.lines if x.line.what == "Store" and x.line.item == li.FLOOR)
    assert done.draft.on_picture[G, line.room] == f"room {store}" and {st for st, _ in done.draft.on_picture} == {G, F}
    assert {st: (folder / "picture.png").exists() for st, folder in job.steps.pictures.items()} == {G: True, F: True}


def test_a_floor_looked_at_again_has_the_picture_of_the_reading_the_draft_stands_on(tmp_path):
    job = Job(tmp_path, Real({G: (three_on_the_right(), d.doors())}))
    job.look(Ground={"says": "another scale", "scale": 20, "sure": True})
    job.look()
    done = job.end()
    (folder,) = job.steps.pictures.values()
    assert folder.name.endswith("-20-True") and len(list((tmp_path / "gate2").iterdir())) == 2 and done.draft.on_picture


def test_what_lays_two_runs_side_by_side_sees_every_cell_but_the_new_column(tmp_path, capsys):
    """A draft of before beside one of now: the same but for the column and its line; and a number that moved is still seen."""
    from tools import same_runs
    got, _ = drafted(read(three_on_the_right()))
    line = got.groups[0].lines[0]
    moved = replace(line, line=replace(line.line, quantity=line.line.quantity + 1))
    other = replace(got, groups=(replace(got.groups[0], lines=(moved, *got.groups[0].lines[1:])), *got.groups[1:]))
    for name, x, pictures in (("old", replace(got, on_picture={}), {}), ("new", got, {G: ("pictures/ground-floor.png",)}), ("moved", other, {G: ("pictures/ground-floor.png",)})):
        (at := tmp_path / name / "P-901" / "draft").mkdir(parents=True)
        workbook.write(x, "a job", at / "x.xlsx", ["One note."], Beside(pictures=pictures))
    assert same_runs.main(tmp_path / "old", tmp_path / "new") == 0 and "read over, as the draft before had none: the column 'On the picture'" in capsys.readouterr().out
    assert same_runs.main(tmp_path / "new", tmp_path / "new") == 0 and "read over" not in capsys.readouterr().out
    assert same_runs.main(tmp_path / "old", tmp_path / "moved") == 1
    assert same_runs.main(tmp_path / "new", tmp_path / "old") == 1                                 # the numbers were there and are gone


def test_the_pictures_are_copied_by_names_that_hold_no_words_of_the_sheet(tmp_path):
    a, b = tmp_path / "gate2" / "a", tmp_path / "gate2" / "b"
    for folder, names in ((a, ("picture.png", "walls.png")), (b, ())):
        folder.mkdir(parents=True)
        for n in names:
            (folder / n).write_bytes(n.encode())
    to = tmp_path / "draft"
    to.mkdir()
    assert on_picture.copied({G: a, F: b}, to) == {G: ("pictures/ground-floor.png", "pictures/ground-floor walls.png")}
    assert {p.name: p.read_bytes() for p in (to / "pictures").iterdir()} == {"ground-floor.png": b"picture.png", "ground-floor walls.png": b"walls.png"}
    assert on_picture.copied({}, tmp_path) == {} and not (tmp_path / "pictures").exists()


def test_a_picture_that_can_not_be_copied_costs_its_floor_the_link_and_never_the_draft(tmp_path, monkeypatch):
    for name in "ab":
        (tmp_path / name).mkdir()
        (tmp_path / name / "picture.png").write_bytes(b"seen")
    real = on_picture.shutil.copyfile

    def copy(a, b):
        if a.parent.name == "a":
            raise PermissionError("no")
        return real(a, b)
    monkeypatch.setattr(on_picture.shutil, "copyfile", copy)
    monkeypatch.setenv(faults.LOG, str(tmp_path / "log"))
    assert on_picture.copied({G: tmp_path / "a", F: tmp_path / "b"}, tmp_path) == {F: ("pictures/first-floor.png",)}
    (said,) = map(json.loads, (tmp_path / "log").read_text().splitlines())
    assert (said["floor"], said["recovered"]) == (G, "this floor has no picture beside the draft") and "PermissionError" in said["error"]


def test_from_drawn_sheets_to_the_workbook_and_its_pictures(tmp_path):
    pytest.importorskip("pymupdf")
    from tests import run_house as rh
    run = rh.Job(tmp_path, (G,))
    run.sheets()
    run.go()
    seen = (next(iter(run.open(2).values())) / "picture.png").read_bytes()
    run.yes()
    run.doubts()
    path, = (run.run / "draft").glob("*.xlsx")
    heads, lines = rows(openpyxl.load_workbook(path), "Draft take-off")
    at = heads.index(COLUMN)
    links = {x[at].hyperlink.target for x in lines if x[at].hyperlink}
    assert {x[at].value for x in lines if x[at].value} == {"room 1", "room 2"} and links == {"pictures/ground-floor.png"}
    assert (path.parent / links.pop()).read_bytes() == seen
