"""Which inside walls look out of the house (W1.511; design: architecture/design/bim-model-inside.md, "An inside wall that looks out"). Every house is drawn here, every size invented, and
the metres are worked out by hand."""
from __future__ import annotations

import json

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.seen_through import looks_out
from bim.joblist import held as h
from tests import joblist_house as d
from tests.test_joblist_not_counted import G
from tests.test_seen_through import box, court, strip, wings, without


def of(a, st=G):
    """By the reading's own ids."""
    held = h.hold([h.Reading(st, a, d.doors(), 50, "P-1")])
    own = {i: k for (_, k), i in held.ids.items()}
    return {own[i]: [round(g.length(p), 2) for p in x] for i, x in looks_out(list(held.model.walls.values()), held.model.rooms.values()).items()}


def taken(a, *walls):
    """The same reading with these outside walls taken for inside walls."""
    for i in walls:
        a["walls"][i]["external"] = False
    return a


def test_a_good_house_has_none():
    assert of(d.upper()) == {} and of(d.ground()) == {} and of(court()) == {}


@pytest.mark.parametrize(("wall", "long"), [("S", [8.0]), ("E", [6.0]), ("N", [8.0]), ("W", [6.0])])
def test_an_outside_wall_taken_for_an_inside_one_looks_out(wall, long):
    """As far as rooms stand behind it: on the long sides 5.0 and 2.9 m, and the partition of 0.1 m between them."""
    assert of(taken(d.upper(), wall)) == {wall: long}


def test_two_of_them_are_two():
    assert of(taken(d.upper(), "S", "E")) == {"S": [8.0], "E": [6.0]}


def test_a_wall_beside_a_room_we_do_not_hold_does_not():
    """The room is refused, its outside walls stand: the look meets them from the inside."""
    assert of(without(d.upper(), "R2")) == {}


def test_a_wall_that_looks_across_a_yard_at_the_houses_outer_face_does():
    """Two wings 4.0 m apart, a room in each: the wall of one wing that looks at the other, 4.0 m long inside."""
    assert of(taken(wings(), "E1")) == {"E1": [3.6, 0.1]}           # but for the 0.3 m where the back wall of the yard meets it


def test_only_the_part_of_a_wall_that_looks_out_is_named():
    """The Study's wing goes on 1.5 m past the Bedroom's wall W1, held as one inside wall: only what lies past the other wing looks out."""
    a = d.upper()
    a["walls"]["E"]["external"] = False                      # 6.0 m; a porch of 1.5 m stands before its south end, held as a room between walls of its own
    a["walls"] |= {i: {**w, "id": i} for i, w in {"PE": d.wall(((9.6, -d.T), (9.6, 1.8)), ((9.3, 0), (9.3, 1.5)), True), "PN": d.wall(((9.6, 1.8), (8.3, 1.8)), ((9.3, 1.5), (8.3, 1.5)), True)}.items()}
    a["rooms"]["R9"] = box("Store", 8.3, 0, 9.3, 1.5, [("S", "b"), ("PE", "b"), ("PN", "b"), ("E", "a")])
    assert of(a)["E"] == [4.2]                                # from the porch's outer face, y = 1.8, to 6.0


def test_known_limit_two_such_walls_that_look_at_each_other_hide_each_other():
    assert of(taken(wings(), "E1", "W2")) == {}


def test_known_limit_a_room_refused_with_its_outside_wall_missing_makes_a_partition_look_out():
    a = without(d.upper(), "R2")
    del a["walls"]["E"]
    assert of(a) == {"P": [6.0]}


def test_a_line_with_no_room_beside_it_is_not_named():
    """A garden wall held as an inside wall: no room behind either side."""
    assert "X" not in of(strip(external=False), G)


def test_the_count_for_the_known_floors_tells_each_storey_once():
    from proto.w1511.count import rows
    one, = rows(h.hold([h.Reading(G, taken(d.upper(), "S"), d.doors(), 50, "P-1")]))
    wall, = one["walls"]
    assert (wall["wall"], [x["long_m"] for x in wall["parts"]], wall["roof_behind"]) == ("S", [8.0], False) and one["ring_open"]
    assert {tuple(wall["parts"][0][k]) for k in ("from", "to")} == {(0.0, -0.15), (8.0, -0.15)}


def test_the_count_reads_a_house_as_its_file_holds_it(tmp_path, capsys):
    pytest.importorskip("pymupdf")
    from proto.w1511.count import main
    files = {"walls.json": taken(d.upper(), "S"), "doors.json": d.doors()}
    for name, x in files.items():
        (tmp_path / name).write_text(json.dumps(x), encoding="utf-8")
    both = [[str(tmp_path / name) for name in files]] * 2
    (tmp_path / "HOUSE.json").write_text(json.dumps({"job": "drawn", "sheet": "P-1", "page": 1, "storeys": [
        {"name": G, "plan": "none.pdf", "box_mm": [0, 0, 200, 200], "scale": 50, "readings": both}]}), encoding="utf-8")
    main([str(tmp_path / "HOUSE.json")])
    row = json.loads(capsys.readouterr().out)
    assert row["house"] == "drawn" and [(x["wall"], len(x["parts"])) for x in row["walls"]] == [("S", 1)]
