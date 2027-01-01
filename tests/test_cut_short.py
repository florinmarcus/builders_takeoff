"""Why no wall is held where a person sees one (W1.564, issue 593). A house drawn by code goes through the run once; then what the AI is made to have traced is changed by
hand, and the walls are read again. Every size is invented: 8.0 x 6.0 m inside walls 300 mm thick (`tests/run_house.py`)."""
from __future__ import annotations

import json
import shutil
from types import SimpleNamespace

import pytest

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")
from evals import cut_short as cs
from tests.run_house import AT, D, Job, T, W

G = "Ground floor"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    job = Job(tmp_path_factory.mktemp("made"))
    job.sheets()
    job.go()
    job.yes()
    job.doubts(lambda q: "unknown")
    return job.run


def on_plan(x, y):
    """A place of the house as the BIM model has it: metres on the sheet, y up. The sheet is at 1:50."""
    return AT[0] * 0.05 + x, -AT[1] * 0.05 + y


def again(run, tmp_path, change=lambda walls: walls):
    """The ground floor read again, its traces changed."""
    at = tmp_path / "floor"
    shutil.copytree(cs.saved_floors(run)["ground-floor"], at)
    f = at / "run" / "again" / "glass" / "trace.json"
    got = json.loads(f.read_text())
    got["walls"] = change(got["walls"])
    f.write_text(json.dumps(got))
    return cs.Again.of(at)


CORNER = on_plan(W + T / 2, D + T / 2)                       # where the east wall meets the north wall, on their middles
E1 = cs.Place("P-901/1/E1", (CORNER,))


def near_corner(x):
    """The end of an outside wall that is nearest to that corner."""
    import math
    return cs.Place("P-901/1/E1", (min((p for w in x.b.model.walls.values() if w.external for p in (w.start, w.end)), key=lambda p: math.dist(p, CORNER)),))


def without(i):
    return lambda walls: [w for w in walls if w["id"] != i]


def with_(i, **more):
    return lambda walls: [{**w, **(more if w["id"] == i else {})} for w in walls]


def test_a_corner_that_is_held_and_a_place_where_no_wall_ends(made, tmp_path):
    x = again(made, tmp_path)
    assert cs.why(x, E1) == cs.MEETS and cs.why(x, cs.Place("E2", (on_plan(4, 3),))) == cs.GONE


@pytest.mark.parametrize(("change", "want"), [
    (without("T3"), cs.NEVER),
    (with_("T3", side="inside"), "held, as an inside wall"),
    (with_("T3", face_a=[2460, 715, 740, 690], face_b=[2400, 775, 800, 750]), "traced, and refused: not measured"),          # along no drawn line
])
def test_a_wall_that_nobody_offered_one_that_was_refused_and_one_held_as_inside(made, tmp_path, change, want):
    x = again(made, tmp_path, change)
    assert cs.why(x, near_corner(x)) == want


def test_a_place_along_a_line_is_asked_about_at_its_middle(made, tmp_path):
    line = cs.Place("P-901/1/L1", (on_plan(W, D + T / 2), on_plan(0, D + T / 2)))
    assert cs.why(again(made, tmp_path, without("T3")), line) == cs.NEVER
    (tmp_path / "b").mkdir()
    assert cs.why(again(made, tmp_path / "b", with_("T3", side="inside")), line) == "held, as an inside wall"


def test_a_wall_held_in_parts_is_not_told_as_cut_where_its_parts_meet(made, tmp_path):
    x = again(made, tmp_path)
    assert [s for s, _ in x.stages("T3")][0] == ""
    x.b.held["W99"] = {"id": "T3/2"}
    assert "" not in [s for s, _ in x.stages("T3")]
    del x.b.held["W99"]                                       # one part held, the other refused: the part is still shorter than the whole
    for h in x.b.held.values():
        h["id"] = {"T3": "T3.1"}.get(h["id"], h["id"])
    assert "" not in [s for s, _ in x.stages("T3.1")]


@pytest.mark.parametrize("held", ["S3", "S3/1", "S3.2", "S9", "S3+S4"])
def test_a_strip_that_is_held_in_parts_or_in_another_wall_is_not_told_as_unheld(held):
    """S9: the wall that S3 gave way to. S3+S4: one wall of two layers."""
    w = SimpleNamespace(layers=SimpleNamespace(walls=[(SimpleNamespace(id="S3+S4"), ("S3", "S4"))]), done=SimpleNamespace(gave_way=[("S3", "S9")]))
    x = SimpleNamespace(b=SimpleNamespace(held={"W1": {"id": held}}), w=w)
    assert "S3" in cs._taken(x) and "S3" not in cs._taken(SimpleNamespace(b=SimpleNamespace(held={"W1": {"id": "S7"}}), w=w))


@pytest.mark.parametrize(("ends", "want"), [
    ((10.0, 9.95, 9.95, 9.95), ""), ((10.0, 9.2, 9.2, 9.2), "when it was measured"), ((10.0, 10.0, 10.0, 9.4), "when the ring"), ((9.0, 9.9, 9.9, 9.9), ""),
])
def test_the_step_that_took_most_off_an_end_is_named(ends, want):
    names = ("", "when it was measured", "when its ends were run on", "when the ring")
    x = SimpleNamespace(stages=lambda _: [(s, (((0, 0), (e, 0)), ((0, 0.3), (e, 0.3)))) for s, e in zip(names, ends, strict=True)])
    assert cs._cut(x, "T1", SimpleNamespace(start=(0, 0.15), end=(ends[-1], 0.15)), 1) == want


@pytest.mark.parametrize("end", [None, 1])
def test_an_end_that_the_reading_asks_about_says_why_it_was_left(made, tmp_path, end):
    """Most such ends do not say which end of the wall they are, only where."""
    from bim.reader.job.ends import Slit
    x = again(made, tmp_path, without("T3"))
    place = near_corner(x)
    wall = next(h["id"] for i, h in x.b.held.items() if place.at[0] in (x.b.model.walls[i].start, x.b.model.walls[i].end))
    for at, want in ((place.at[0], "held, and its end is asked about: a third wall"), (on_plan(0, 0), cs.NEVER)):
        left = SimpleNamespace(left=(Slit(wall, "T9", at, 0.05, "a third wall", end=end),))
        now = cs.Again(x.b, SimpleNamespace(ends=SimpleNamespace(run=SimpleNamespace(left=left.left, walls=())), settled=[], as_found={}, layers=x.w.layers, done=x.w.done), x.trace)
        assert cs.why(now, place) == want


@pytest.mark.parametrize(("says", "stop"), [({"P-901/1/E1": ""}, "no answer yet"), ({}, "no answer yet"), ({"P-901/1/E1": "wall with both faces draw"}, "is no answer")])
def test_an_id_with_no_answer_or_a_wrong_one_stops_the_count(says, stop):
    with pytest.raises(SystemExit, match=stop):
        cs.places([{"house": "P-901", "number": 1, "gaps": [], "alone": [["P-901/1/E1", [0, 0]]]}], says)


def test_what_a_floor_lacks_is_a_room_or_the_warning_alone():
    ring = [[0, 0], [4, 0], [4, 3], [0, 3]]
    got = {"rooms": {"R1": {"storey": G, "loops": [ring]}}, "doubts": []}
    assert cs.cost(got, G, [(1, 1)]) == cs.ALONE and cs.cost(got, G, []) == cs.cost(got, G, None) == cs.NOT_CHECKED and cs.cost(got, G, [(1, 1), (6, 1)]) == "1 room names in no room"
    got["doubts"] = [{"kind": k, "storey": G, "settled": s} for k, s in (("room_lost", False), ("space", True), ("faces_out", False), ("no_ring", False))]
    assert cs.cost(got, G, []) == "1 rooms refused, inside walls that may be outside"


def test_names_outside_a_closed_ring_by_whether_a_room_holds_them():
    way = [["W1", p, [0, 0]] for p in ([0, 0], [4, 0], [4, 3], [0, 3])]
    got = {"around": {G: {"outside": way}}, "rooms": {"R2": {"storey": G, "loops": [[[5, 0], [6, 0], [6, 1], [5, 1]]]}}}
    assert cs.outside_names(got, G, [(1, 1), (5.5, 0.5), (9, 9)]) == (1, 1)
    assert cs.outside_names(got, G, [(1, 1)]) == (0, 0) and cs.outside_names(got, G, []) is cs.outside_names(got, G, None) is cs.outside_names({**got, "around": {}}, G, [(1, 1)]) is None


def test_the_command_goes_from_the_answers_to_the_two_tables(made, tmp_path, capsys):
    """One floor is closed by now; of another house the list has no outside length, as its ring is open, and a room's name stands in no room."""
    folder = tmp_path / "said"
    folder.mkdir()
    rows = [{"house": h, "number": 1, "gaps": [], "alone": [[f"{h}/1/E1", CORNER], [f"{h}/1/E2", CORNER]]} for h in ("P-901", "P-902")]
    (folder / "rows.json").write_text(json.dumps(rows))
    (folder / "say.json").write_text(json.dumps({f"{h}/1/{e}": w for h in ("P-901", "P-902") for e, w in (("E1", cs.WHICH), ("E2", "none of these"))}))
    made, other = (shutil.copytree(made, tmp_path / n) for n in ("one", "other"))
    f, = (other / "list").rglob("list.json")
    got = json.loads(f.read_text())
    got["lines"] = [x for x in got["lines"] if x["item"] not in cs.ROUND]
    got["rooms"].popitem()
    f.write_text(json.dumps(got))
    assert cs.main([str(folder), f"P-901={made}", f"P-902={other}"]) == 0
    said = capsys.readouterr().out
    assert f"| P-901/1/E1 | {cs.CLOSED} | - |" in said and f"| P-902/1/E1 | {cs.MEETS} | 1 room names in no room |" in said and "E2" not in said
    assert "1 floors with such a place are open. 0 of them lack nothing" in said and not any(w in said for w in ("Kitchen", "Study", G))
    f.write_text(json.dumps({**got, "rooms": {}, "doubts": []}))
    for g in (made, other):                                   # no name was read on either: one floor closes, one is open, and neither passes for clean
        (at := g / "floors" / "ground-floor" / cs.saved_floors(g)["ground-floor"].name / "run" / "again" / "glass" / "answers.json").write_text(
            json.dumps({k: v for k, v in json.loads(at.read_text()).items() if k != "names_read"}))
    assert cs.main([str(folder), f"P-901={made}", f"P-902={other}"]) == 0
    said = capsys.readouterr().out
    assert "0 of them lack nothing that their list shows but the warning, and of 1 nobody can tell" in said and "P-901 floor 1 closes, and was not checked for names outside its ring" in said
    gate = other / "gate1" / "answer.json"
    gate.write_text(json.dumps({**json.loads(gate.read_text()), "floors": []}))
    with pytest.raises(SystemExit, match="1 places have no row, P-902/1/E1 first"):
        cs.main([str(folder), f"P-901={made}", f"P-902={other}"])
    with pytest.raises(SystemExit, match="no run is given for P-902"):
        cs.main([str(folder), f"P-901={made}"])
