"""The table by house for lengths of walls (W1.551, step 2; design: architecture/design/evals-by-house.md, "Walls, metre by metre"). Every size is invented, in metres
with y up, and each sum is worked out by hand beside it."""
from __future__ import annotations

import json
import math

import pytest

from evals import net_gross as ng
from evals import net_gross_walls as nw
from evals import our_walls as ow

F = "Ground floor"


def wall(i, x0, y0, x1, y1, kind="inside", *asks):
    return {"id": i, "kind": kind, "line": [[x0, y0], [x1, y1]], **({"asks": list(asks)} if asks else {})}


def measure(*walls, house="P-999", floor=F):
    return {"form": nw.TRUTH, "houses": {house: {"floors": [{"floor": floor, "walls": list(walls), "looked_for": ["inside", "outside"]}]}}}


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
    assert "worse. All together up by 2.0 m;" in got and "P-999 got worse by 2.0 m; on P-999 more is wrong with no word, by 2.0 m." in got and "m2" not in got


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
    "one outside wall read and not held, with no place, warns of one missed wall: the shortest of both tables": (
        ([O, N], [], {"lost_walls": [{"kind": "outside_wall_lost", "at": None}]}), (0, 6, 0, 6), (0, 4, 4, 0)),
    "the same at a place on the outside wall": (([O, N], [], {"lost_walls": [{"kind": "outside_wall_lost", "at": [2.0, 0.1]}]}), (0, 6, 6, 0), (0, 4, 0, 4)),
    "two of them warn of both": (([O, N], [], {"lost_walls": [{"kind": "outside_wall_lost", "at": None}] * 2}), (0, 6, 6, 0), (0, 4, 4, 0)),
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


def test_a_wall_in_two_pieces_and_shared_in_the_middle_of_one_keeps_each_metre_once():
    """W1 shows outside in two places, 10 m and 2 m. 4 m in the middle of the first are shared, and so was said: 8 m stay outside, and all is right."""
    true = [wall("T1", 0, 0, 3, 0, "outside"), wall("T2", 3, 0.3, 7, 0.3, "shared"), wall("T3", 7, 0, 10, 0, "outside"), wall("T4", 12, 0, 14, 0, "outside")]
    got = {k: of_kind(k, true, [side("W1", 0, 10), side("W1/2", 12, 14)], part_shared=[{"walls": ["W1", "W1/2"], "m": 4.0}]) for k in ("outside", "shared")}
    assert [(x.true, round(x.ours, 6), round(x.gross, 6)) for x in got.values()] == [(8, 8, 0), (4, 4, 0)]


@pytest.mark.parametrize("at", [None, [20.5, 0.1]])
def test_a_question_on_a_lost_wall_is_not_spent_on_a_leftover_of_rounding(at):
    """T1 is held but for 0.04 mm at its end. T5, 2 m, is the wall that we lack."""
    x = of_kind("outside", [wall("T1", 0, 0, 6.00004, 0, "outside"), wall("T5", 20, 0, 22, 0, "outside")], [side("W1", 0, 6)], lost_walls=[{"kind": "outside_wall_lost", "at": at}])
    assert (round(x.missed, 3), round(x.warned, 3), round(x.silent, 3)) == (2, 2, 0)


def test_the_same_metres_in_two_tables_are_told_beside_both():
    got = {k: of_kind(k, [O, N], [side("W1", 0, 10)]) for k in ("outside", "shared")}
    assert got["outside"].over_as == {"shared": 4.0} and got["outside"].missed_as == {} and got["shared"].missed_as == {"outside": 4.0}
    said = {k: "\n".join(nw.table("Ours", {"P-999": x}, k)) for k, x in got.items()}
    assert "4.0 m of the over are truly shared" in said["outside"] and "4.0 m of the missed are called outside by us" in said["shared"]


def test_the_mean_of_two_readings_holds_for_what_is_told_beside_the_table_too():
    """One reading calls the 4 m shared wall outside, the other calls it shared."""
    wrong, right = ({"P-999": of_kind("outside", [O, N], ours)} for ours in ([side("W1", 0, 10)], [side("W1", 0, 6), side("W2", 6, 10, 0, "shared")]))
    for of in ([wrong, right], [right, wrong]):
        got, = ng._mean(of).values()
        assert (got.over, got.over_as) == (2, {"shared": 2})


def test_beside_the_table_stands_what_a_wall_not_held_warns_of_alone():
    """6 m of T1 are missed, and a lost wall of unknown length warns of all. Of these a question on W1, which ends where T1 begins, warns of 0.5 m by itself."""
    lost = {"lost_walls": [{"kind": "inside_wall_lost", "at": [3.0, 0.0]}]}
    x, y = score([T], [], **lost), score([wall("T0", -3, 0, 0, 0), T], [wall("W1", -3, 0, 0, 0, "inside", "not_new")], **lost)
    assert (x.warned, x.by_lost) == (6, 6) and (round(y.warned, 3), round(y.by_lost, 3)) == (6, 5.5)
    assert "6.0 m warned of by a wall read and not held alone" in "\n".join(nw.table("Ours", {"P-999": x}))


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


# ---- outside walls out of our own list ---------------------------------------------------------------------------------------------------------

def drawn_list(tmp_path):
    """The drawn house of the list's own tests, 8.6 x 6.6 m over its outer faces, its walls 0.3 m thick: as the product writes it."""
    from pathlib import Path

    from tests.test_joblist import drawn_house
    house, setting, saved = drawn_house(tmp_path)
    house.main(Path(saved("house.json", setting)), tmp_path / "out")
    return json.loads((tmp_path / "out" / "list.json").read_text())


def around(shared=(), **more):
    """What is true of its ground floor: four sides, of which these, by number, are shared: then 0.3 m further in, and as long as the room."""
    outer = [((-0.3, -0.3), (8.3, -0.3)), ((8.3, -0.3), (8.3, 6.3)), ((8.3, 6.3), (-0.3, 6.3)), ((-0.3, 6.3), (-0.3, -0.3))]
    near = [((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))]
    return [wall(f"T{n}", *(near if n in shared else outer)[n][0], *(near if n in shared else outer)[n][1], "shared" if n in shared else "outside") for n in range(4)]


def a_place(got, n):
    """What an answer of the second stop calls the side that the wall `n` of the ground floor is."""
    w = [w for w in got["walls"].values() if w["storey"] == F and w["external"]][n]
    (x0, y0), (x1, y1) = w["start"], w["end"]
    return f"{math.dist(w['start'], w['end']):.2f} m at {(x0 + x1) / 2 + 0.0:.2f};{(y0 + y1) / 2 + 0.0:.2f}"


def said(*sides):
    from bim.joblist.sides import SharedSaid
    return SharedSaid("1 Jan 2027, 10:00", tuple((place, n, part) for n, (place, part) in enumerate(sides, 1)))


@pytest.mark.parametrize(("part", "outside", "shared"), [(None, (21.8, 0), (8, 0)), (3.0, (27.4, 5.6), (8 * 3 / 8.6, 0))])
def test_a_list_that_the_product_wrote_and_a_side_that_a_person_said_is_shared(tmp_path, part, outside, shared):
    """Its first side is shared, 8 m in the room and 8.6 outside. Said of all of it: both tables are right. Said of 3 m of it: 5.6 m stay outside walls, and are over."""
    got = drawn_list(tmp_path)
    floor = ng.plain(got, {F: 50, "First floor": 50}, shared={F: said((a_place(got, 0), part))})[0]
    assert "ring_open" not in floor and floor["round"] == pytest.approx(30.4)
    for kind, (mine, over) in (("outside", outside), ("shared", shared)):
        x, = nw.score(measure(*around(shared=[0])), {"form": ng.OURS, "houses": {"P-999": {"floors": [floor]}}}, kind)
        assert (x.ours, x.over) == (pytest.approx(mine), pytest.approx(over, abs=1e-6)), kind


@pytest.mark.parametrize("metres", [8.6, 3.0])
def test_a_list_that_parts_the_shared_length_off_already_has_the_same_way_round(tmp_path, metres):
    """Today the draft parts it, after the list is written. A list that holds both lines has the same length in two."""
    got = drawn_list(tmp_path)
    line = next(x for x in got["lines"] if (x["storey"], x["item"]) == (F, ow.ROUND))
    got["lines"].append({**line, "item": ow.SHARED_ROUND, "quantity": metres})
    line["quantity"] -= metres
    floor = ng.plain(got, {F: 50, "First floor": 50}, shared={F: said((a_place(got, 0), None if metres == 8.6 else metres))})[0]
    assert floor["round"] == pytest.approx(30.4)
    for kind in ("outside", "shared"):
        assert nw.score(measure(*around(shared=[0])), {"form": ng.OURS, "houses": {"P-999": {"floors": [floor]}}}, kind)


@pytest.mark.parametrize(("part", "ours"), [(None, 21.8), (3.0, 27.4)])
def test_a_side_that_is_not_of_this_home_is_no_wall_of_ours_as_in_the_draft(tmp_path, part, ours):
    """W1.571: the first side, 8.6 m outside, is a garden wall. Said so, the draft has its metres on a sheet apart, and they are neither right nor over."""
    from bim.joblist.sides import SharedSaid
    got = drawn_list(tmp_path)
    of = SharedSaid("1 Jan 2027, 10:00", None, ((a_place(got, 0), 1, part),))
    floor = ng.plain(got, {F: 50, "First floor": 50}, shared={F: of})[0]
    assert floor["round"] == pytest.approx(ours) and "part_shared" not in floor
    x, = nw.score(measure(*around()[1:]), {"form": ng.OURS, "houses": {"P-999": {"floors": [floor]}}}, "outside")
    assert (x.ours, x.over) == (pytest.approx(ours), pytest.approx(ours - 21.8, abs=1e-6))


def test_an_answer_that_names_a_room_as_not_of_this_home_can_be_read(tmp_path):
    """Alone and with a side: the scorer reads the answer by the question's sides and its rooms."""
    from bim.run import gates
    for n, more in enumerate(({}, {"S": "all"})):
        run = tmp_path / str(n)
        at = run / "gate2" / f"{gates.slug(F)}-abc"
        at.mkdir(parents=True)
        (at / "question.json").write_text(json.dumps({"sides": [{"side": 1, "place": "S", "long_m": 6.0}], "rooms": [{"room": 1, "place": "R", "called": "Terrace", "at": [1, 1]}]}))
        (at / "answer.json").write_text(json.dumps({"says": "yes", "shown": "2027-01-01T10:00:00+00:00", "answered": "2027-01-01T10:01:00+00:00", "shared": {"R": "not of this home", **more}}))
        (run / "status.jsonl").write_text(json.dumps({"step": "reading", "floor": F, "state": "done", "at": f"floors/{gates.slug(F)}/abc"}) + "\n")
        got = ow.said_of(run)[F]
        assert got.rooms and got.sides == ((("S", 1, None),) if more else None)


def test_a_side_that_is_not_held_now_counts_for_nothing_as_in_the_draft(tmp_path):
    floor = ng.plain(drawn_list(tmp_path), {F: 50, "First floor": 50}, shared={F: said(("9.99 m at 1.00;1.00", None))})[0]
    assert not [w for w in floor["walls"] if w["kind"] == "shared"] and "part_shared" not in floor


def test_the_sides_go_by_the_names_that_the_draft_gives_them(tmp_path):
    """`a_place` and the tool name a side as `sides.sides_of` does, which wrote the question."""
    from bim.joblist import held, sides
    from tests.test_joblist_answers import random_house
    import random
    pair, asks = random_house(random.Random(3))
    m = held.hold(pair[0], asks).model
    st = pair[0][0].storey
    got = {"walls": {i: {"storey": w.storey, "external": w.external, "start": w.start, "end": w.end, "faces": [w.face_a, w.face_b]} for i, w in m.walls.items()}, "rooms": {}, "lines": []}
    for s in sides.sides_of(m, st):
        mine = ow.walls_of(got, st, [], said((s.place, None)))["walls"]
        assert {w["id"] for w in mine if w["kind"] == "shared"} == set(s.walls) != set()


def test_faces_that_do_not_add_up_to_the_lists_own_length_stop_the_outside_walls_alone(tmp_path):
    floor = ng.plain(drawn_list(tmp_path), {F: 50, "First floor": 50})[0]
    mine = {"form": ng.OURS, "houses": {"P-999": {"floors": [{**floor, "round": 30.0}]}}}
    assert nw.score(measure(*around()), mine)
    with pytest.raises(ng.Stopped, match="own length round the outside"):
        nw.score(measure(*around()), mine, "outside")


def of_model(m, st="00"):
    """What `list.json` holds of the walls of a BIM model with no rooms."""
    from bim.bimmodel import quantities as qty
    way = qty.way_round(m, st)
    return {"walls": {i: {"storey": w.storey, "external": w.external, "start": w.start, "end": w.end, "faces": [w.face_a, w.face_b]} for i, w in m.walls.items()}, "rooms": {},
            "lines": [{"storey": st, "item": "Outside wall, length round the outside", "what": "all", "quantity": qty.outer_girth(m, st).number, "elements": list(m.walls), "apart": False}],
            "around": {st: {"outside": way[0], "inside": way[1]}}}


def test_walls_that_stop_at_each_others_side_are_scored_along_the_drafts_own_line():
    """10 x 8 m over all, 36 m round, and our line has it. The bare faces add up to 34.8: the ends that show at the corners are in none of them."""
    from tests import test_body_ring as br
    got = of_model(br.closed(br.model(br.BOX)))
    assert sum(math.dist(*w["faces"][0]) for w in got["walls"].values()) == pytest.approx(34.8)
    mine = ow.walls_of(got, "00", [])
    assert [round(math.dist(*w["outer"]), 2) for w in mine["walls"]] == [10, 8, 10, 8] and [round(math.dist(*w["near"]), 2) for w in mine["walls"]] == [9.4, 7.4, 9.4, 7.4]
    true = [wall("T1", 0, 0, 10, 0, "outside"), wall("T2", 10, 0, 10, 8, "outside"), wall("T3", 10, 8, 0, 8, "outside"), wall("T4", 0.3, 7.7, 0.3, 0.3, "shared")]
    x, y = (nw.score(measure(*true), {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": F, "ran": True, **ow.walls_of(got, "00", [], said((a_side(got, "W4"), None)))}]}}}, k)[0]
            for k in ("outside", "shared"))
    assert (round(x.true, 2), round(x.gross, 2)) == (28, 0) and (round(y.true, 2), round(y.gross, 2)) == (7.4, 0)


def a_side(got, i):
    w = got["walls"][i]
    (x0, y0), (x1, y1) = w["start"], w["end"]
    return f"{math.dist(w['start'], w['end']):.2f} m at {(x0 + x1) / 2 + 0.0:.2f};{(y0 + y1) / 2 + 0.0:.2f}"


def test_a_second_wall_behind_one_is_in_no_length_and_holds_nothing():
    """A leaf of 3 m stands at the inner side of the south wall: it is no part of the way round."""
    from tests import test_body_ring as br
    got = of_model(br.closed(br.model((*br.BOX, br.across(3, 6, 0.3, 0.5)))))
    mine = ow.walls_of(got, "00", [])["walls"]
    assert [w["id"] for w in mine if w.get("in_no_length")] == ["W5"]


def rings():
    """Houses of `test_body_ring`, each shut in another way, and the wall on the north side of each: corners where one wall stops at the other's side, a leaf behind a
    wall, a wall that runs on into the house, a corner that an inside wall's piece closes, a step of both faces, a thicker stretch, and a niche at a window."""
    from tests import test_body_ring as br
    half, rest = br.across(0, 5, 0, 0.3), (br.NORTH, br.WEST)
    return {"butted": (br.model(br.BOX), "W3"), "second leaf": (br.model((*br.BOX, br.across(3, 6, 0.3, 0.5))), "W3"), "runs in": (br.spine(), "W4"),
            "corner piece": (br.ell(br.upright(0.3, 5, 5.7, 6)), "W5"), "step": (br.model((half, br.across(5, 10, -0.1, 0.2), br.upright(0.2, 7.7, 9.7, 10), *rest)), "W4"),
            "thicker": (br.model((half, br.across(5, 10, -0.1, 0.3), br.EAST, *rest)), "W4"),
            "niche": (br.model((half, br.across(5, 7, 0.1, 0.3), br.across(7, 10, 0, 0.3), br.EAST, *rest)), "W5")}


@pytest.mark.parametrize("which", ["butted", "second leaf", "runs in", "corner piece", "step", "thicker", "niche"])
@pytest.mark.parametrize("part", ["none", "all", 2.0])
def test_a_ring_laid_on_itself_is_off_by_nothing_in_any_table(which, part):
    """The truth is our own way round, one wall of it shared: whole, or as somebody said of 2 m of it."""
    from tests import test_body_ring as br
    m, north = rings()[which]
    got = of_model(br.closed(m))
    told = None if part == "none" else said((a_side(got, north), None if part == "all" else part))
    mine = ow.walls_of(got, "00", [], told)
    plain = [w for w in ow.walls_of(got, "00", [])["walls"] if "outer" in w]
    true = [wall(f"T{n}", *w["outer"][0], *w["outer"][1], "outside") for n, w in enumerate(plain) if part == "none" or w["id"] != north]
    if part != "none":
        it, = (w for w in plain if w["id"] == north)
        (ax, ay), (bx, by) = it["near"]
        cut = 1 if part == "all" else part / math.dist(*it["outer"])
        true.append(wall("S", ax, ay, ax + (bx - ax) * cut, ay + (by - ay) * cut, "shared"))
        if part != "all":
            (ax, ay), (bx, by) = it["outer"]
            true.append(wall("N", ax + (bx - ax) * cut, ay + (by - ay) * cut, bx, by, "outside"))
    measured = measure(*true)
    measured["houses"]["P-999"]["floors"][0]["shared_marked"] = True
    for kind in ("outside", "shared"):
        x, = nw.score(measured, {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": F, "ran": True, **mine}]}}}, kind)
        assert x.gross == pytest.approx(0, abs=0.01), (kind, x)


@pytest.mark.parametrize("seed", range(25))
def test_our_pieces_add_up_to_the_lists_own_length_on_any_drawn_house(seed):
    import random

    from bim.joblist import held
    from tests.test_joblist_answers import random_house
    pair, asks = random_house(random.Random(seed))
    m = held.hold(pair[0], asks).model
    for st in (st for st in m.storeys if m.is_closed(st)):
        mine = ow.walls_of(of_model(m, st), st, [])
        assert sum(math.dist(*w["outer"]) for w in mine["walls"] if w["kind"] != "inside" and not w.get("in_no_length")) == pytest.approx(mine["round"], abs=0.005)


@pytest.mark.parametrize("old", [[], ["--old", "{}/n", "--saved"]])
def test_what_nobody_measured_has_no_table_and_no_verdict(tmp_path, capsys, old):
    """Nothing is marked as shared on any floor: no row of 0.0, which would read as right."""
    for name, x in (("m", measure(O)), ("n", reading(side("W1", 0, 6)))):
        (tmp_path / name).write_text(json.dumps(x))
    assert nw.main([str(tmp_path / "m"), "--new", str(tmp_path / "n"), *(x.format(tmp_path) for x in old)]) == 0
    got = capsys.readouterr().out
    what = "walls shared with what is not of this job"
    assert f"No score of the length of {what}: nobody measured it, P-999, floor 1." in got and f"{what}, m" not in got and f"Verdict on the length of {what}" not in got
    assert "outside walls, m" in got


def test_a_list_from_before_the_way_round_has_no_score_for_outside_walls_and_says_so(tmp_path, capsys):
    got = drawn_list(tmp_path)
    capsys.readouterr()
    del got["around"]
    for name, x in (("m", measure(*around(shared=[0]))), ("n", {"form": ng.OURS, "houses": {"P-999": {"floors": [ng.plain(got, {F: 50, "First floor": 50})[0]]}}})):
        (tmp_path / name).write_text(json.dumps(x))
    assert nw.main([str(tmp_path / "m"), "--new", str(tmp_path / "n")]) == 0
    said_ = capsys.readouterr().out
    assert "Ours: inside walls, m" in said_ and "Ours: outside walls" not in said_
    assert all(f"No score of the length of {x}: the list of P-999 was made before" in said_ for x in ("outside walls", "walls shared with what is not of this job"))


def test_an_open_ring_gives_its_loose_ends_and_no_length_of_its_own():
    from tests.test_net_gross import doubt, listed
    got = listed(doubt("no_ring", "W2", at=[4.0, 0.3]), doubt("no_ring", "W2", at=[0.0, 0.3], settled=True))
    got["walls"] = {"W2": {"storey": F, "external": True, "start": [0, 0.15], "end": [4.0, 0.15], "faces": [[[0, 0.3], [4.0, 0.3]], [[0, 0], [4.0, 0]]]}}
    got["around"] = {}
    floor, = ng.plain(got, {F: 50})
    assert floor["ring_open"] and "no_way_round" not in floor
    assert floor["ring_open"] and floor["ring_ends"] == [[4.0, 0.3]] and "round" not in floor
    assert floor["walls"][0]["outer"] == [[0, 0.3], [4.0, 0.3]] and floor["walls"][0]["near"] == [[0, 0], [4.0, 0]]


@pytest.mark.parametrize("stands", ["b", "a"])
def test_the_answer_that_counts_is_that_of_the_reading_the_run_names_last(tmp_path, stands):
    """Two scales were tried: each has its folder at the second stop, and the sides of the one that stands are taken."""
    for key, side in (("a", "1.00 m at 0.00;0.00"), ("b", "2.00 m at 0.00;0.00")):
        at = tmp_path / "gate2" / f"ground-floor-{key}"
        at.mkdir(parents=True)
        (at / "question.json").write_text(json.dumps({"sides": [{"side": 1, "place": side, "long_m": 1.0, "at": [0, 0]}]}))
        (at / "answer.json").write_text(json.dumps({"says": "yes", "shared": {side: "all"}, "answered": "2027-01-01T10:00+00:00"}))
    (tmp_path / "status.jsonl").write_text("".join(json.dumps({"step": "reading", "state": "done", "floor": F, "at": f"floors/ground-floor/{k}"}) + "\n" for k in ("ab" if stands == "b" else "ba")) + '{"st')
    assert ow.said_of(tmp_path)[F].sides[0][0] == {"a": "1.00 m at 0.00;0.00", "b": "2.00 m at 0.00;0.00"}[stands]


# ---- a kind that nobody measured (the scorer's trial of W1.577) ---------------------------------------------------------------------------------------

IN, OUTER, SHARED = wall("T1", 0, 0, 6, 0), wall("T2", 0, 9, 6, 9, "outside"), wall("T3", 0, 5, 6, 5, "shared")


def houses(*floors):
    """Floors of the measure; ours has on each the one inside wall, and no other."""
    names = [f"Floor {n}" for n in range(len(floors))]
    return ({"form": nw.TRUTH, "houses": {"P-999": {"floors": [{"floor": n, **f} for n, f in zip(names, floors, strict=True)]}}},
            {"form": ng.OURS, "houses": {"P-999": {"floors": [{"floor": n, "lines": [], "ran": True, "walls": [{**IN, "id": "W1", "asks": []}], "lost_walls": []} for n in names]}}})


def told(kind, *floors):
    """The floors with a score, by number, each with its true and our metres; and those that are named as not measured."""
    measured, mine = houses(*floors)
    return [(x.number, x.true, x.ours) for x in nw.score(measured, mine, kind)], [x.removeprefix("P-999, floor ") for x in nw.not_measured(measured, kind)]


def test_a_kind_of_wall_that_no_floor_of_a_house_has_was_measured_by_nobody():
    """In both directions. What nobody can tell does not show that somebody looked; nor does a floor with no walls at all."""
    vague = [wall("T8", 0, 7, 2, 7, "either way"), wall("T9", 0, 8, 2, 8, nw.UNSURE), wall("T7", 3, 7, 4, 7, "boxing")]
    assert told("inside", {"walls": [OUTER, *vague]}, {"walls": [OUTER, SHARED]}) == ([], ["1", "2"])
    assert told("outside", {"walls": [IN, *vague]}, {"walls": None}) == ([], ["1", "2"]) == told("shared", {"walls": [IN, *vague]}, {"walls": None})
    assert told("inside", {"walls": [OUTER]}, {"walls": [IN]}) == ([(1, 0, 6), (2, 6, 6)], [])                       # one floor has one: then none on the other is an answer


def test_a_floor_says_which_kind_is_not_whole_and_that_wins_over_its_list():
    """The other floors keep their score, and so do the other kinds."""
    ground, first = {"walls": [OUTER, IN], "not_measured": ["inside"]}, {"walls": [OUTER, IN]}
    assert told("inside", ground, first) == ([(2, 6, 6)], ["1"]) and told("outside", ground, first) == ([(1, 6, 0), (2, 6, 0)], [])
    assert told("shared", {"walls": [IN, SHARED], "not_measured": ["shared"]}, {"walls": [SHARED]}) == ([(2, 6, 0)], ["1"])


def test_somebody_looked_and_there_is_none_stays_a_measured_nought():
    assert told("inside", {"walls": [OUTER], "looked_for": ["inside"]}) == ([(1, 0, 6)], [])
    assert told("shared", {"walls": [OUTER], "shared_marked": True}) == ([(1, 0, 0)], []) == told("shared", {"walls": [OUTER], "looked_for": ["shared"]})


def test_a_word_or_a_wall_that_is_no_kind_stops_the_count():
    for floor in ({"walls": [IN], "not_measured": ["insde"]}, {"walls": [IN], "looked_for": ["boxing"]}, {"walls": [wall("T1", 0, 0, 6, 0, "insde")]}):
        with pytest.raises(ng.Stopped, match="kind"):
            told("inside", floor)


def test_the_command_names_such_a_house_and_the_others_have_their_sums(tmp_path, capsys):
    (one, mine), (two, ours) = houses({"walls": [OUTER]}), houses({"walls": [IN]})
    one["houses"]["P-998"], mine["houses"]["P-998"] = two["houses"]["P-999"], ours["houses"]["P-999"]
    for name, x in (("m", one), ("n", mine)):
        (tmp_path / name).write_text(json.dumps(x))
    nw.main([str(tmp_path / "m"), "--old", str(tmp_path / "n"), "--new", str(tmp_path / "n"), "--saved"])
    got = capsys.readouterr().out.split("Verdict on")[0]
    assert "Not measured by us, so with no score: P-999, floor 1." in got and "| all | 6.0 | 6.0 | +0.0 (+0%) | 0.0 (0%) |" in got and "| P-999 |" not in got


def test_a_blind_set_calls_no_house_whole_by_the_floors_that_were_measured_alone(tmp_path, capsys):
    """The ground floor did not run, and nobody measured its inside walls: "1 of 1 floors, and 1 of 1 houses whole" would hide it."""
    measured, mine = houses({"walls": [OUTER, IN], "not_measured": ["inside"]}, {"walls": [OUTER, IN]})
    mine["houses"]["P-999"]["floors"][0] |= {"ran": False, "walls": [], "told": "x"}
    for name, x in (("m", measured), ("n", mine)):
        (tmp_path / name).write_text(json.dumps(x))
    nw.main([str(tmp_path / "m"), "--new", str(tmp_path / "n")])
    got = capsys.readouterr().out
    assert "1. Did it run? 1 of 1 floors whose inside walls were measured." in got and "1. Did it run? 1 of 2 floors whose outside walls were measured. Not: P-999, floor 1: 6.0 m" in got
    assert "with no score: P-999, floor 1." in got and "houses whole" not in got
