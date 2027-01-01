"""The table by house for lengths of walls (W1.551, step 2; design: architecture/design/evals.md, "Walls, metre by metre"). Every size is invented, in metres
with y up, and each sum is worked out by hand beside it."""
from __future__ import annotations

import json
import math

import pytest

from evals import net_gross as ng
from evals import net_gross_walls as nw

F = "Ground floor"


def wall(i, x0, y0, x1, y1, kind="inside", *asks):
    return {"id": i, "kind": kind, "line": [[x0, y0], [x1, y1]], **({"asks": list(asks)} if asks else {})}


def measure(*walls, house="P-999", floor=F):
    return {"form": nw.TRUTH, "houses": {house: {"floors": [{"floor": floor, "walls": list(walls)}]}}}


def reading(*walls, house="P-999", floor=F, **more):
    return {"form": ng.OURS, "houses": {house: {"floors": [{"floor": floor, "lines": [], "ran": True, "walls": [{"asks": [], **w} for w in walls], "lost_walls": [], **more}]}}}


def score(true, ours, **more):
    got, = nw.score(measure(*true), reading(*ours, **more))
    return got


def parts(x):
    return tuple(round(v, 3) for v in (x.over, x.missed, x.net, x.gross, x.warned, x.silent))


T = wall("T1", 0, 0, 6, 0)
CASES = {
    # what: (true, ours, more), (over, missed, net, gross, warned, silent)
    "the same wall, held in two pieces": (([T], [wall("W1", 0, 0, 2.5, 0), wall("W2", 2.5, 0, 6, 0)], {}), (0, 0, 0, 0, 0, 0)),
    "the same wall, drawn the other way round": (([T], [wall("W1", 6, 0, 0, 0)], {}), (0, 0, 0, 0, 0, 0)),
    "2 m too short": (([T], [wall("W1", 0, 0, 4, 0)], {}), (0, 2, -2, 2, 0, 2)),
    "1.5 m too long": (([T], [wall("W1", 0, 0, 7.5, 0)], {}), (1.5, 0, 1.5, 1.5, 0, 1.5)),
    "one missed and one made up, 3 m each: net 0, gross 6": (([wall("T1", 0, 0, 3, 0)], [wall("W1", 0, 5, 3, 5)], {}), (3, 3, 0, 6, 0, 6)),
    "moved 1 m along itself": (([T], [wall("W1", 1, 0, 7, 0)], {}), (1, 1, 0, 2, 0, 2)),
    "300 mm off is held": (([T], [wall("W1", 0, 0.3, 6, 0.3)], {}), (0, 0, 0, 0, 0, 0)),
    "310 mm off is not": (([T], [wall("W1", 0, 0.31, 6, 0.31)], {}), (6, 6, 0, 12, 0, 12)),
    "turned 6 degrees is not held": (([wall("T1", 0, 0, 2, 0)], [wall("W1", 0, 0, 2 * math.cos(math.radians(6)), 2 * math.sin(math.radians(6)))], {}), (2, 2, 0, 4, 0, 4)),
    "held twice: the further one is over": (([T], [wall("W1", 0, 0.05, 6, 0.05), wall("W2", 0, 0.2, 6, 0.2)], {}), (6, 0, 6, 6, 0, 6)),
    "one of ours between two true walls takes the nearer": (([T, wall("T2", 0, 0.4, 6, 0.4)], [wall("W1", 0, 0.25, 6, 0.25, "inside")], {}), (0, 6, -6, 6, 0, 6)),
    "a short end of 0.8 m counts, and is silent": (([T], [wall("W1", 0, 0, 5.2, 0)], {}), (0, 0.8, -0.8, 0.8, 0, 0.8)),
    "an outside wall held as inside": (([wall("T1", 0, 0, 6, 0, "outside")], [wall("W1", 0, 0, 6, 0)], {}), (6, 0, 6, 6, 0, 6)),
    "a question on the wall that is too long": (([T], [wall("W1", 0, 0, 7.5, 0, "inside", "not_new")], {}), (1.5, 0, 1.5, 1.5, 1.5, 0)),
    "a question on its type or its height alone": (([T], [wall("W1", 0, 0, 7.5, 0, "inside", "type", "wall_head", "wall_two")], {}), (1.5, 0, 1.5, 1.5, 0, 1.5)),
    "2 m missed at the end of a wall with a question: 0.5 m of it is warned of": (([T], [wall("W1", 0, 0, 4, 0, "inside", "open_end")], {}), (0, 2, -2, 2, 0.5, 1.5)),
    "3 m missed that stand on an outside wall of ours with a question: the 0.4 m of it that is near": (
        ([wall("T1", 3, 0.1, 3, 3.1)], [wall("O1", 0, 0, 6, 0, "outside", "space")], {}), (0, 3, -3, 3, 0.4, 2.6)),
    "the same with a question that moves no inside wall": (([wall("T1", 3, 0.1, 3, 3.1)], [wall("O1", 0, 0, 6, 0, "outside", "type")], {}), (0, 3, -3, 3, 0, 3)),
    "a wall read and not held, at its place": (
        ([T, wall("T2", 0, 3, 2, 3)], [], {"lost_walls": [{"kind": "inside_wall_lost", "at": [3.0, 0.1]}]}), (0, 8, -8, 8, 6, 2)),
    "one with no place warns of the shortest missed": (([T, wall("T2", 0, 3, 2, 3)], [], {"lost_walls": [{"kind": "inside_wall_lost", "at": None}]}), (0, 8, -8, 8, 2, 6)),
    "two with no place warn of two": (
        ([T, wall("T2", 0, 3, 2, 3)], [], {"lost_walls": [{"kind": "inside_wall_lost", "at": None}] * 2}), (0, 8, -8, 8, 8, 0)),
    "one at a place where no wall is missed warns of nothing": (([T], [], {"lost_walls": [{"kind": "inside_wall_lost", "at": [3.0, 2.0]}]}), (0, 6, -6, 6, 0, 6)),
    "a lost outside wall says nothing of an inside one": (([T], [], {"lost_walls": [{"kind": "outside_wall_lost", "at": None}]}), (0, 6, -6, 6, 0, 6)),
    "a boxing is neither true nor too much": (([wall("B1", 0, 0, 2, 0, "boxing")], [wall("W1", 0, 0, 2, 0)], {}), (0, 0, 0, 0, 0, 0)),
    "a true wall nearer by takes the metres before a boxing": (
        ([T, wall("B1", 0, 0.2, 6, 0.2, "boxing")], [wall("W1", 0, 0.05, 6, 0.05)], {}), (0, 0, 0, 0, 0, 0)),
    "a floor that ran and holds no room: that is no word on its walls": (([T], [], {"told": "no room is held there"}), (0, 6, -6, 6, 0, 6)),
    "a floor that did not run is missed, and told": (([T], [], {"ran": False, "told": "x"}), (0, 6, -6, 6, 6, 0)),
}


@pytest.mark.parametrize("case", CASES)
def test_each_drawn_case_gives_the_sum_by_hand(case):
    (true, ours, more), want = CASES[case]
    assert parts(score(true, ours, **more)) == want


def test_a_wall_turned_four_degrees_is_held_while_it_is_near_and_the_sums_close():
    """4 degrees over 6 m is 0.42 m off at its end, and 0.3 m at 4.29 m along: what lies beyond is missed, and over by as much and the little that a slant is longer."""
    a = math.radians(4)
    x = score([T], [wall("W1", 0, 0, 6 * math.cos(a), 6 * math.sin(a))])
    near = 0.3 / math.tan(a)
    assert x.missed == pytest.approx(6 - near, abs=1e-4) and x.over == pytest.approx(6 - near, abs=1e-4) and x.net == pytest.approx(0, abs=1e-9)


def test_beside_the_table_stands_what_the_metres_do_not_say():
    """Of W1, 6 m: 4 m hold T1 at 0.15 m off, with a question on it, and 2 m are over. T2, 3 m, is held as an outside wall. W3 is 0.1 m too long. B1 takes 2 m of ours."""
    x = score([wall("T1", 0, 0, 4, 0), wall("T2", 0, 5, 3, 5), wall("T3", 0, 8, 2, 8), wall("B1", 0, 9, 2, 9, "either way")],
              [wall("W1", 0, 0.15, 6, 0.15, "inside", "reader"), wall("W2", 0, 5, 3, 5, "outside"), wall("W3", 0, 8, 2.1, 8), wall("W4", 0, 9, 2, 9)])
    got = {k: round(getattr(x, k), 3) for k in ("aside", "off_line", "crumbs", "asked_though_right", "vague")}
    assert got == {"aside": 2, "off_line": 4, "crumbs": 0.1, "asked_though_right": 4, "vague": 2} and x.missed_as == {"outside": 3}
    assert [(a, b, round(m, 2)) for a, b, m in x.stretches] == [("missed", "T2", 3.0)]


@pytest.mark.parametrize("seed", range(40))
def test_on_any_floor_the_metres_close_and_a_floor_laid_on_itself_is_off_by_nothing(seed):
    """Up to 12 true walls anywhere, most of ours near one, some made up. `score` itself stops where net, or warned and silent, do not close."""
    import random
    by = random.Random(seed)

    def some(i):
        x, y, turn, long = by.uniform(0, 10), by.uniform(0, 10), math.radians(by.choice([0, 90, by.uniform(0, 180)])), by.uniform(0.05, 8)
        return wall(i, x, y, x + long * math.cos(turn), y + long * math.sin(turn), by.choice(["inside"] * 4 + ["outside", "boxing"]))
    true = [some(f"T{n}") for n in range(by.randint(1, 12))]
    near = [{"id": f"X{n}", "kind": "inside", "asks": by.choice([[], ["not_new"]]), "line": [[v + by.uniform(-0.2, 0.2) for v in p] for p in t["line"]]} for n, t in enumerate(true)]
    x = score(true, [*near, *({**some(f"W{n}"), "kind": "inside"} for n in range(3))], lost_walls=[{"kind": "inside_wall_lost", "at": None}])
    assert x.warned + x.silent == pytest.approx(x.gross, abs=1e-6) and min(x.over, x.missed, x.silent) >= 0 and sum(x.missed_as.values()) <= x.missed + 1e-6
    itself = score(true, [t for t in true if t["kind"] == "inside"])
    lying_over = itself.gross                                 # two true walls may lie over one another: then each holds itself still
    assert lying_over == pytest.approx(0, abs=1e-6)


def test_a_kind_nobody_knows_a_wall_with_no_length_and_one_id_twice_stop_the_count():
    for true, ours in (([T], [wall("W1", 0, 0, 6, 0, "inside", "wobble")]), ([wall("T1", 0, 0, 6, 0, "fence")], []), ([wall("T1", 1, 1, 1, 1)], []), ([T, T], [])):
        with pytest.raises(ng.Stopped):
            score(true, ours)


def test_a_file_of_ours_with_no_walls_in_it_stops_it():
    mine = reading(wall("W1", 0, 0, 6, 0))
    del mine["houses"]["P-999"]["floors"][0]["walls"]
    with pytest.raises(ng.Stopped, match="make it again"):
        nw.score(measure(T), mine)


def test_a_floor_whose_walls_nobody_measured_has_no_score_and_is_named():
    measured = measure(T)
    measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "walls": None})
    mine = reading(wall("W1", 0, 0, 6, 0))
    mine["houses"]["P-999"]["floors"].append({"floor": "First floor", "ran": True, "walls": [wall("W9", 0, 0, 9, 0) | {"asks": []}], "lost_walls": []})
    got = nw.score(measured, mine)
    assert len(got) == 1 and nw.not_measured(measured) == ["P-999, floor 2"]


@pytest.mark.parametrize("old", [[], ["--old", "{}/o", "--saved"]])
def test_the_command_names_each_floor_whose_walls_nobody_measured_and_a_house_with_none(tmp_path, capsys, old):
    measured = measure(T)
    measured["houses"]["P-999"]["floors"].append({"floor": "First floor", "walls": None})
    measured["houses"]["P-998"] = {"floors": [{"floor": F, "walls": None}]}
    for name, x in (("m", measured), ("n", reading(wall("W1", 0, 0, 6, 0))), ("o", reading(wall("W1", 0, 0, 6, 0)))):
        (tmp_path / name).write_text(json.dumps(x))
    assert nw.main([str(tmp_path / "m"), "--new", str(tmp_path / "n"), *(x.format(tmp_path) for x in old)]) == 0
    assert "Not measured by us, so with no score: P-999, floor 2; P-998, floor 1." in capsys.readouterr().out


def test_the_verdict_on_walls_speaks_of_metres(tmp_path, capsys):
    """2 m more are missed in the new version."""
    for name, x in (("m", measure(T)), ("n", reading(wall("W1", 0, 0, 3, 0))), ("o", reading(wall("W1", 0, 0, 5, 0)))):
        (tmp_path / name).write_text(json.dumps(x))
    assert nw.main([str(tmp_path / "m"), "--old", str(tmp_path / "o"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out.partition("Verdict")[2]
    assert "worse. All together up by 2.0 m;" in got and "P-999 got worse by 2.0 m." in got and "m2" not in got


def test_a_wall_that_an_answer_took_off_its_line_is_none_of_ours():
    """The list keeps it among the walls of the BIM model, and no line counts it."""
    from tests.test_net_gross import listed
    got = listed()
    got["walls"] = {i: {"storey": F, "external": False, "start": [x, 0], "end": [x, -3.0]} for i, x in (("W1", 0), ("W2", 2.0))}
    got["lines"].append({"storey": F, "item": "Inside wall, length along the middle", "what": "60 to 120 mm thick", "quantity": 3.0, "elements": ["W1"], "apart": False})
    assert [w["id"] for w in ng.plain(got, {F: 50})[0]["walls"]] == ["W1"]


def test_our_own_list_gives_its_walls_with_the_questions_that_name_them():
    from tests.test_net_gross import doubt, listed
    got = listed(doubt("not_new", "W1"), doubt("size_walls", "R1"), doubt("inside_wall_lost", at=[1.0, -1.0]), doubt("inside_wall_lost", settled=True))
    got["walls"] = {"W1": {"storey": F, "external": False, "start": [0, 0], "end": [0, -3.0]}, "W2": {"storey": F, "external": True, "start": [0, 0], "end": [4.0, 0]}}
    got["lines"].append({"storey": F, "item": "Inside wall, length along the middle", "what": "60 to 120 mm thick", "quantity": 3.0, "elements": ["W1"], "apart": False})
    floor, = ng.plain(got, {F: 50})
    assert floor["walls"] == [{"id": "W1", "kind": "inside", "line": [[0, 0], [0, -3.0]], "asks": ["not_new"]}, {"id": "W2", "kind": "outside", "line": [[0, 0], [4.0, 0]], "asks": []}]
    assert floor["lost_walls"] == [{"kind": "inside_wall_lost", "at": [1.0, -1.0]}]
    got["lines"][-1]["quantity"] = 2.0
    with pytest.raises(ng.Stopped, match="inside walls"):
        ng.plain(got, {F: 50})


def test_the_command_prints_a_blind_set_in_two_parts_and_two_versions_with_a_verdict(tmp_path, capsys):
    def file(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return str(tmp_path / name)
    m, new, old = file("m", measure(T)), file("n", reading(wall("W1", 0, 0, 4, 0))), file("o", reading(wall("W1", 0, 0, 3, 0)))
    assert nw.main([m, "--new", new]) == 0
    got = capsys.readouterr().out
    assert "1 of 1 floors" in got and "| P-999 | 6.0 | 4.0 | -2.0 (-33%) | 2.0 (33%) |" in got and "missed T1, 2.0 m" in got
    assert nw.main([m, "--old", old, "--new", new, "--saved"]) == 0
    got = capsys.readouterr().out
    assert "Verdict on the length of inside walls: not proven. One house only" in got


# ---- outside walls, and those shared with a neighbour ----------------------------------------------------------------------------------------

def side(i, x0, x1, y=0.0, kind="outside", *asks):
    """One of ours along x, 0.3 m thick: its outer face at `y`, its near face, the one in the room, 0.3 m above it."""
    return {"id": i, "kind": kind, "line": [[x0, y + 0.15], [x1, y + 0.15]], "outer": [[x0, y], [x1, y]], "near": [[x0, y + 0.3], [x1, y + 0.3]], "asks": list(asks)}


def of_kind(kind, true, ours, **more):
    got = nw.score(measure(*true), reading(*ours, **more), kind)
    return got[0] if got else None


O, N = wall("T1", 0, 0, 6, 0, "outside"), wall("T2", 6, 0.3, 10, 0.3, "shared")       # 6 m of open air, and 4 m shared, along its near face
OUTSIDE = {
    # what: (true, ours, more), outside (over, missed, warned, silent), shared (the same)
    "both as they are": (([O, N], [side("W1", 0, 6), side("W2", 6, 10, 0, "shared")], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "a shared wall that we call outside: over there, missed here": (([O, N], [side("W1", 0, 10)], {}), (4, 0, 0, 4), (0, 4, 0, 4)),
    "an outside wall that we call shared": (([O, N], [side("W1", 0, 10, 0, "shared")], {}), (0, 6, 0, 6), (6, 0, 0, 6)),
    "one against earth is an outside wall": (([O | {"earth": True}, N], [side("W1", 0, 6), side("W2", 6, 10, 0, "shared")], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "one that nobody can tell is in neither table": (
        ([O, N | {"kind": "can not tell"}, wall("T3", 0, 9, 2, 9, "shared")], [side("W1", 0, 10), side("W3", 0, 2, 8.7, "shared")], {}), (0, 0, 0, 0), (0, 0, 0, 0)),
    "a question that moves the length and names the wall, 2 m too long": (([O, wall("T3", 0, 9, 1, 9, "shared")], [side("W1", 0, 8, 0, "outside", "not_new")], {}), (2, 0, 2, 0), (0, 1, 0, 1)),
    "the question on an open ring names every wall, and warns of none by that": (
        ([O, wall("T3", 0, 9, 1, 9, "shared")], [side("W1", 0, 8, 0, "outside", "no_ring", "ring_bodies")], {}), (2, 0, 0, 2), (0, 1, 0, 1)),
    "9 m missed in one line, its end 0.4 m from a loose end: all of it": (
        ([wall("T1", 0, 0, 9, 0, "outside"), N | {"line": [[0, 9], [1, 9]]}], [], {"ring_ends": [[-0.4, 0]]}), (0, 9, 9, 0), (0, 1, 0, 1)),
    "the same 0.6 m from it": (([wall("T1", 0, 0, 9, 0, "outside"), N | {"line": [[0, 9], [1, 9]]}], [], {"ring_ends": [[-0.6, 0]]}), (0, 9, 0, 9), (0, 1, 0, 1)),
    "2 m too long, and the loose end is there": (([O, N | {"line": [[0, 9], [1, 9]]}], [side("W1", 0, 8)], {"ring_ends": [[8, 0.15]]}), (2, 0, 2, 0), (0, 1, 0, 1)),
    "an outside wall read and not held, with no place, warns of the shortest missed of each table": (
        ([O, N], [], {"lost_walls": [{"kind": "outside_wall_lost", "at": None}]}), (0, 6, 6, 0), (0, 4, 4, 0)),
    "a side of 10 m, 4 said to be shared, and in truth 6": (
        ([wall("T1", 0, 0, 4, 0, "outside"), wall("T2", 4, 0.3, 10, 0.3, "shared")], [side("W1", 0, 10)], {"part_shared": [{"walls": ["W1"], "m": 4.0}]}), (2, 0, 0, 2), (0, 2, 0, 2)),
    "a side of 10 m, 4 said to be shared, and in truth 3": (
        ([wall("T1", 0, 0, 7, 0, "outside"), wall("T2", 7, 0.3, 10, 0.3, "shared")], [side("W1", 0, 10)], {"part_shared": [{"walls": ["W1"], "m": 4.0}]}), (0, 1, 0, 1), (1, 0, 0, 1)),
}


@pytest.mark.parametrize("case", OUTSIDE)
def test_outside_and_shared_walls_are_two_tables_by_one_rule(case):
    (true, ours, more), *want = OUTSIDE[case]
    got = [of_kind(k, true, ours, **more) for k in ("outside", "shared")]
    assert [tuple(round(v, 3) for v in (x.over, x.missed, x.warned, x.silent)) for x in got] == want


def test_the_same_metres_in_two_tables_are_told_beside_both():
    got = {k: of_kind(k, [O, N], [side("W1", 0, 10)]) for k in ("outside", "shared")}
    assert got["outside"].over_as == {"shared": 4.0} and got["outside"].missed_as == {} and got["shared"].missed_as == {"outside": 4.0}
    said = {k: "\n".join(nw.table("Ours", {"P-999": x}, k)) for k, x in got.items()}
    assert "4.0 m of the over are truly shared" in said["outside"] and "4.0 m of the missed are called outside by us" in said["shared"]


def test_what_is_told_beside_the_outside_walls():
    """3 m of the 6 stand against earth; the ring is open; of a side 4 m are shared and nobody said which."""
    x = of_kind("outside", [wall("T1", 0, 0, 3, 0, "outside") | {"earth": True}, wall("T3", 3, 0, 6, 0, "outside"), N], [side("W1", 0, 10)],
                ring_open=True, part_shared=[{"walls": ["W1"], "m": 4.0}])
    got = "\n".join(nw.table("Ours", {"P-999": x}, "outside"))
    assert "3.0 m of the true stand against earth" in got and "4.0 m shared in part, place not said" in got and "ring open on 1 floor" in got


def test_a_floor_where_nobody_marked_what_is_shared_has_no_score_of_it():
    assert of_kind("shared", [O], [side("W1", 0, 6)]) is None
    measured = measure(O)
    assert nw.not_measured(measured, "shared") == ["P-999, floor 1"] and nw.not_measured(measured, "outside") == []
    measured["houses"]["P-999"]["floors"][0]["shared_marked"] = True
    got, = nw.score(measured, reading(side("W1", 0, 6)), "shared")
    assert (got.true, got.gross) == (0, 0) and nw.not_measured(measured, "shared") == []


def test_the_command_prints_a_table_and_a_verdict_for_each_kind(tmp_path, capsys):
    for name, x in (("m", measure(T | {"id": "T9", "line": [[0, 5], [6, 5]]}, O, N)), ("n", reading(side("W1", 0, 10), wall("W2", 0, 5, 6, 5)))):
        (tmp_path / name).write_text(json.dumps(x))
    assert nw.main([str(tmp_path / "m"), "--old", str(tmp_path / "n"), "--new", str(tmp_path / "n"), "--saved"]) == 0
    got = capsys.readouterr().out
    assert [got.count(f"Verdict on the length of {x}: not proven") for x in ("inside walls", "outside walls", "walls shared with what is not of this job")] == [1, 1, 1]
    assert "never added together" in got


def test_an_outside_wall_with_no_faces_in_our_file_stops_the_count_of_outside_walls():
    with pytest.raises(ng.Stopped, match="make it again"):
        of_kind("outside", [O], [wall("W1", 0, 0, 6, 0, "outside", "x") | {"asks": []}])


@pytest.mark.parametrize("seed", range(40))
def test_on_any_floor_the_metres_of_outside_and_shared_walls_close(seed):
    """Sides of a drawn street, each cut anywhere into true outside, shared and not to be told; some of ours too long, of the wrong kind, or shared in part. What is said
    to be shared comes off the outside walls and goes to the shared ones, no metre more or less."""
    import random
    by, true, ours, said = random.Random(seed), [], [], []
    for n in range(by.randint(1, 5)):
        long, x = by.uniform(3, 12), 0.0
        while x < long:
            to, kind = min(long, x + by.uniform(0.5, 6)), by.choice(["outside", "outside", "shared", "can not tell"])
            true.append(wall(f"T{len(true)}", x, 9 * n + (0.3 if kind == "shared" else 0), to, 9 * n + (0.3 if kind == "shared" else 0), kind))
            x = to
        ours.append(side(f"W{n}", by.uniform(-1, 1), long + by.uniform(-1, 1), 9 * n + by.uniform(-0.1, 0.1), by.choice(["outside", "outside", "shared"]), *by.choice([(), ("not_new",)])))
        if ours[-1]["kind"] == "outside" and by.random() < 0.5:
            said.append({"walls": [f"W{n}"], "m": by.uniform(0.5, 1.9)})
    more = {"part_shared": said, "ring_ends": [[0, 0]], "ring_open": True}
    got = {k: of_kind(k, [*true, wall("T", 50, 50, 51, 50, "shared")], ours, **more) for k in ("outside", "shared")}
    whole = {k: sum(w["line"][1][0] - w["line"][0][0] for w in ours if w["kind"] == k) for k in got}
    m = sum(x["m"] for x in said)
    assert got["outside"].ours + got["outside"].aside == pytest.approx(whole["outside"] - m) and got["shared"].ours + got["shared"].aside == pytest.approx(whole["shared"] + m)
    for x in got.values():
        assert sum(x.missed_as.values()) <= x.missed + 1e-6 and sum(x.over_as.values()) <= x.over + 1e-6
