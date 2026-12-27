"""W1.273: the holes a red team found in evals/reader_compare.py, one group a point of the brief. Every value is made up, but for the
committed list of known floors, which is checked against the totals published in architecture/design/bim-model-inside.md."""
import json

import pytest

from evals import reader_compare as C
from evals import reader_scores as S
from evals.reader_scores import BadScores, Record


def floor(job, passed, items=10, piece="rooms", wrong=(), name="g"):
    """The first `passed` items of a floor pass; those in `wrong` are wrong with no flag."""
    return [Record(piece, job, f"{job}_{name}", f"R{n}", n < passed, int(n in wrong)) for n in range(items)]


def one(before, after, **more):
    (r,) = C.compare(before, after, **more)
    return r


def eight(k, wrong=()):
    return [r for n in range(8) for r in floor(f"F-{100 + n}", k, wrong=wrong)]


# ---- 1: a new silent error counts when every reading after has it and none before

def test_a_silent_error_in_one_reading_of_two_is_shown_and_is_not_worse():
    ok, bad = floor("F-100", 5), floor("F-100", 5, wrong=(9,))
    r = one([ok, ok], [ok, bad])
    assert r.verdict == C.NOT_PROVEN and r.all.new_wrong == 0
    assert "- Look at these, wrong with no flag in some readings only: F-100 F-100_g R9 (after: 0 / 1, before: 0 / 0)." in C.to_text([r])
    r = one([ok, ok], [bad, bad])
    assert r.verdict == C.WORSE and r.all.new_wrong == 1 and "Look at these" not in C.to_text([r])
    # In one reading before and both after: not in neither before.
    r = one([ok, bad], [bad, bad])
    assert r.verdict == C.NOT_PROVEN and "R9 (after: 1 / 1, before: 0 / 1)" in C.to_text([r])


def test_with_one_reading_any_new_silent_error_counts_and_the_report_says_why():
    r = one([floor("F-100", 5)], [floor("F-100", 5, wrong=(9,))])
    assert r.verdict == C.WORSE and r.why == "1 new wrong with no flag (1 on a floor with one reading a side, where any new one counts)"
    # The same for a floor read once where another was read twice.
    a, b, bad = floor("F-100", 5), floor("F-101", 5), floor("F-101", 5, wrong=(9,))
    r = one([a + b, a], [a + bad, a])
    assert r.verdict == C.WORSE and "one reading a side" in r.why


def test_false_doors_are_a_count_and_only_what_every_reading_adds_is_new():
    def side(*counts):
        return [[Record("doors", "F-100", "F-100_g", "false-doors", None, n)] for n in counts]
    r = one(side(0, 1), side(3, 2))
    assert r.all.new_wrong == 1 and r.verdict == C.WORSE                    # at least 2 after, at most 1 before
    assert one(side(0, 1), side(3, 1)).all.new_wrong == 0


# ---- 2: a cured silent error is a win

def test_a_cured_silent_error_is_a_win_though_the_item_becomes_a_question():
    # Before: R0 passes and is wrong with no flag. After: it is a question, so it does not pass.
    before = [Record("rooms", "F-100", "g", "R0", True, 1)]
    after = [Record("rooms", "F-100", "g", "R0", False, 0)]
    r = one([before] * 2, [after] * 2)
    assert (r.all.won, r.all.lost, r.all.cured) == (1, 0, 1)
    # In one reading only it is neither won nor lost.
    r = one([before] * 2, [before, after])
    assert (r.all.won, r.all.lost, r.all.cured) == (0, 0, 0) and r.gain == 0


def test_cures_on_every_job_are_better():
    # One item cured on each of 8 jobs, nothing else moves: 8 to 0, p = 2 / 256; each job gains 1 of 10.
    r = one([eight(5, wrong=(4,))] * 2, [[r for r in eight(4)]] * 2)
    assert (r.all.won, r.all.lost) == (8, 0) and r.gain == pytest.approx(0.1) and r.verdict == C.BETTER


def test_a_cure_on_an_item_that_is_not_scored_counts():
    def side(n):
        return [Record("doors", f"F-{100 + j}", "g", "false-doors", None, n) for j in range(8)]
    r = one([side(1)] * 2, [side(0)] * 2)
    assert (r.all.items, r.all.won, r.all.lost) == (0, 8, 0) and r.verdict == C.BETTER
    assert (r.jobs.count, r.jobs.better, r.floors.better) == (8, 8, 8)


def test_an_item_wrong_with_no_flag_is_no_pass():
    r = one([floor("F-100", 5, wrong=(0,))], [floor("F-100", 5, wrong=(0,))])
    assert r.all.passed_before == r.all.passed_after == (4,)


# ---- 3: one file is one reading

def rooms_file(folder, plan, results, **more):
    folder.mkdir(parents=True, exist_ok=True)
    rows = [{"id": f"R{n}", "scored": True, "result": x} for n, x in enumerate(results)]
    (folder / "score.json").write_text(json.dumps({"plan": plan, "held_out_with_no_flag": [], "merged_with_no_flag": {}, "rows": rows, **more}))
    return str(folder)


def test_the_same_file_as_two_readings_is_refused(tmp_path, capsys):
    a = rooms_file(tmp_path / "a", "F-100_g", ["held"])
    b = rooms_file(tmp_path / "b", "F-100_g", ["held"], metres=1)
    copy = rooms_file(tmp_path / "copy", "F-100_g", ["held"])
    assert C.main(["--before", a, a, "--after", a, b]) == 2 and "readings 1 and 2 before share a file" in capsys.readouterr().err
    assert C.main(["--before", a, b, "--after", a, copy]) == 2 and "readings 1 and 2 after have the same content" in capsys.readouterr().err
    assert C.main(["--before", a, b, "--after", a, b]) == 0


def test_a_copied_reading_with_a_floor_less_is_refused_and_one_copied_floor_is_named(tmp_path, capsys):
    for reading, extra in (("r1", 1), ("r2", 1), ("r3", 2)):
        rooms_file(tmp_path / reading / "one", "F-100_g", ["held"])
        rooms_file(tmp_path / reading / "two", "F-101_g", ["held"], metres=extra)
    r1, r2, r3 = (str(tmp_path / r) for r in ("r1", "r2", "r3"))
    (tmp_path / "r2" / "two" / "score.json").unlink()
    assert C.main(["--before", r1, r2, "--after", r1, r3]) == 2 and "have the same content" in capsys.readouterr().err
    assert C.main(["--before", r1, r3, "--after", r1, r3]) == 0
    assert "Careful: readings 1 and 2 before have the same content for F-100_g: is one a copy?" in capsys.readouterr().out


# ---- 4: what is missing is said

KNOWN = {"rooms": {"F-100": [10, 10], "F-101": [10], "F-102": [8]}}


def three(k):
    return floor("F-100", k, name="g") + floor("F-100", k, name="f") + floor("F-101", k)


def test_no_better_while_a_listed_floor_is_missing_without_a_reason():
    side = [three(2)] * 2, [three(8)] * 2
    assert one(*side).verdict == C.BETTER
    r = one(*side, known=KNOWN)
    assert r.verdict == C.NOT_PROVEN and r.why == "listed floors are missing and no reason is given (--missing-because)"
    assert one(*side, known=KNOWN, because="the page is a picture").verdict == C.BETTER
    assert one(*side, known=KNOWN, because="  ").verdict == C.NOT_PROVEN
    assert one(*side, known={"rooms": {"F-100": [10, 10], "F-101": [10]}}).verdict == C.BETTER
    # Two floors of 10 rooms are listed on F-100, and one is there. Worse stays worse.
    fewer = {"rooms": {"F-100": [10, 10, 10], "F-101": [10]}}
    assert one(*side, known=fewer).verdict == C.NOT_PROVEN and one(*reversed(side), known=fewer).verdict == C.WORSE


def test_the_floors_are_printed_with_what_is_missing():
    r = C.compare([three(2)] * 2, [three(8)] * 2, known=KNOWN)
    text = C.floors_text(r, {**KNOWN, "doors": {"F-100": [4, 3]}})
    assert "- rooms: 3 of 4 listed floors, 30 of 38 items. F-100_f 10, F-100_g 10, F-101_g 10." in text
    assert "- **Missing, rooms:** F-102 8 items." in text and "**No reason given for what is missing (--missing-because), so nothing here can be \"better\".**" in text
    assert "- **Missing, doors:** all 2 listed floors, 7 items: doors are not compared." in text
    assert "Reason given: \"a picture\"" in C.floors_text(r, KNOWN, "a picture") and "No reason" not in C.floors_text(r, KNOWN, "a picture")
    whole = {"rooms": {"F-100": [10, 10], "F-101": [10]}}
    assert "eason given" not in C.floors_text(r, whole) and "Missing" not in C.floors_text(r, whole)


def test_missing_doors_stop_better_for_rooms_too():
    rooms, known = [[three(k)] * 2 for k in (2, 8)], {"rooms": {"F-100": [10, 10], "F-101": [10]}, "doors": {"F-100": [4], "F-101": [3]}}
    assert one(*rooms, known=known).verdict == C.NOT_PROVEN                 # no door scores at all
    short, full = floor("F-100", 2, 4, "doors"), floor("F-100", 2, 4, "doors") + floor("F-101", 2, 3, "doors")
    for doors, verdict in ((short, C.NOT_PROVEN), (full, C.BETTER)):
        got = {r.piece: r.verdict for r in C.compare(*[[s + doors for s in side] for side in rooms], known)}
        assert got == {"rooms": verdict, "doors": C.NOT_PROVEN}
    assert one(*rooms, known=known, because="rooms only: no door code changed").verdict == C.BETTER


def test_two_jobs_with_a_floor_of_the_same_name_are_two_floors():
    def side(sure):
        return [Record("rooms", job, "g", f"R{n}", True, 0, n < sure, True, 0) for job, rooms in (("F-100", 4), ("F-101", 3)) for n in range(rooms)]
    r = C.compare([side(3)], [side(2)])
    assert "- rooms: 2 of 2 listed floors, 7 of 7 items. F-100 g 4, F-101 g 3." in C.floors_text(r, {"rooms": {"F-100": [4], "F-101": [3]}})
    assert "- rooms: 2 floors, 7 items. F-100 g 4, F-101 g 3." in C.floors_text(r, None)
    assert "Not in the list, rooms: F-101 g 3 items." in C.floors_text(r, {"rooms": {"F-100": [4]}})
    text = C.to_text(r)
    assert "- **Sure falls:** F-100 g 1 no longer sure, 0 newly sure (3 to 2); F-101 g 1 no longer sure, 0 newly sure (3 to 2)." in text and "| F-100 g | 4 |" in text and "| F-101 g | 3 |" in text


def test_items_missing_from_a_floor_on_both_sides_are_said():
    short = [r for r in three(2) if (r.job, r.item) != ("F-101", "R9")]
    r = C.compare([short], [short], known=KNOWN)
    text = C.floors_text(r, KNOWN)
    assert "- rooms: 2 of 4 listed floors, 20 of 38 items." in text and "F-101 10 items; F-102 8 items" in text and "Not in the list, rooms: F-101_g 9 items." in text


def test_doors_with_no_printed_width_are_still_counted():
    # Asked for the width, a door with no size listed is not scored. It is a counted door all the same.
    score = {"false_no_flag": 0, "rows": [{"id": f"D{n}", "found": True, "sure": False, "size": x, "doubts": ["asked"]}
                                          for n, x in enumerate(["within 10%", "no size listed"])]}
    r = C.compare(*[[S.door_records(score, "F-100_g", "width")]] * 2)
    assert "2 of 2 items" in C.floors_text(r, {"doors": {"F-100": [2]}})


def test_the_committed_list_is_the_published_one():
    known = C.known_floors()
    assert {p: (sum(map(len, jobs.values())), sum(map(sum, jobs.values()))) for p, jobs in known.items()} == {
        "rooms": (19, 257 + 98), "doors": (19, 118 + 133 + 93)}
    assert set(known["rooms"]) == set(known["doors"]) == {"B-004", *(f"F-0{n}" for n in ("02", "05", "07", "08", "09", "11", "12"))}
    assert sum(known["rooms"]["B-004"]) == 42 + 111 and {p: len(j["B-004"]) for p, j in known.items()} == {"rooms": 5, "doors": 5}


def test_the_command_prints_the_floors_first(tmp_path, capsys):
    a, b = (rooms_file(tmp_path / r, "F-005_g", ["held"] * 14, metres=r) for r in "ab")
    assert C.main(["--before", a, b, "--after", a, b, "--missing-because", "a small run"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("## Floors compared") and "- rooms: 1 of 19 listed floors, 14 of 355 items. F-005_g 14." in out
    assert "Reason given: \"a small run\"" in out


# ---- 5: known jobs are not unseen

def test_unseen_is_refused_for_a_listed_job(tmp_path, capsys):
    a = rooms_file(tmp_path / "a", "F-005_g", ["held"] * 14)
    assert C.main(["--before", a, "--after", a, "--unseen"]) == 2
    assert "--unseen, but the reader has read F-005 before" in capsys.readouterr().err
    new = rooms_file(tmp_path / "new", "F-900_g", ["held"] * 14)
    assert C.main(["--before", new, "--after", new, "--unseen"]) == 0
    out = capsys.readouterr().out
    assert "none of these jobs is in the list of known floors" in out and "Missing" not in out


# ---- 6: a verdict for each piece, none for all

def test_no_verdict_for_rooms_and_doors_together():
    before = eight(2) + [r for n in range(8) for r in floor(f"F-{100 + n}", 5, piece="doors")]
    after = eight(8) + [r for n in range(8) for r in floor(f"F-{100 + n}", 5 - (n < 2), piece="doors")]
    results = C.compare([before], [after])
    assert {r.piece: r.verdict for r in results} == {"doors": C.NOT_PROVEN, "rooms": C.BETTER}
    assert "together" not in C.to_text(results)


# ---- 7: sure, questions, found

def doors(sure, found, items=10, job="F-100"):
    """All found doors pass the default question; `sure` of them are sure."""
    rows = [{"id": f"D{n}", "found": n < found, "sure": n < sure, "size": "no size listed", **({"doubts": [] if n < sure else ["asked"]} if n < found else {})}
            for n in range(items)]
    return S.door_records({"false_no_flag": 0, "rows": rows}, f"{job}_g")


def test_a_fall_from_sure_to_question_is_shown_and_said():
    r = one([doors(8, 9), doors(7, 9)], [doors(2, 9), doors(2, 9)])
    text = C.to_text([r])
    assert r.verdict == C.NOT_PROVEN and r.why == "no item is won or lost"
    assert "- **Sure falls:** F-100_g 5 no longer sure, 0 newly sure (8 / 7 to 2 / 2). In all 8 / 7 to 2 / 2." in text
    assert "| F-100_g | 10 | 8 / 7 | 2 / 2 | 1 / 2 | 7 / 7 | 9 / 9 | 9 / 9 |" in text
    assert "Sure falls" not in C.to_text([one([doors(2, 9)] * 2, [doors(2, 9)] * 2)])


def test_a_fall_on_one_floor_is_said_though_the_total_holds():
    r = one([doors(8, 9) + doors(2, 9, job="F-101")], [doors(5, 9) + doors(5, 9, job="F-101")])
    assert "- **Sure falls:** F-100_g 3 no longer sure, 0 newly sure (8 to 5). In all 10 to 10." in C.to_text([r])


def test_a_wrong_one_is_not_sure_so_a_cure_is_no_fall():
    before = [Record("doors", "F-100", "g", "D0", True, 1, sure=True, found=True)]
    after = [Record("doors", "F-100", "g", "D0", True, 0, sure=False, found=True)]
    text = C.to_text([one([before], [after])])
    assert "Sure falls" not in text and "| F-100 g | 1 | 0 | 0 | 0 | 1 | 1 | 1 |" in text
    # Found, 11% out, nobody told: neither sure nor a question.
    silent = [[Record("rooms", "F-100", "g", "R0", False, 1, sure=False, found=True)]]
    assert "| F-100 g | 1 | 0 | 0 | 0 | 0 | 1 | 1 |" in C.to_text([one(silent, silent)])


def test_records_with_no_sure_or_found_say_so():
    assert "Sure, questions and found: not in these records." in C.to_text([one([floor("F-100", 5)], [floor("F-100", 5)])])


# ---- 8: how many could be checked

def test_how_many_could_be_checked():
    score = {"plan": "F-100_g", "held_out_with_no_flag": ["R1"], "merged_with_no_flag": {"S1": ["R4", "R5"]}, "rows": [
        {"id": "R0", "scored": True, "result": "held", "off_percent": 1.0}, {"id": "R1", "scored": True, "result": "held, more than 10% out", "off_percent": 20.0},
        {"id": "R2", "scored": True, "result": "held"},                     # nothing printed to check it by
        {"id": "R3", "scored": True, "result": "assumed", "off_percent": 30.0},                           # flagged
        {"id": "R4", "scored": True, "result": "not held"}, {"id": "R5", "scored": False, "result": "not held"}]}
    assert [r.checked for r in S.room_records(score)] == [1, 1, 0, 0, 1, 1]
    text = C.to_text([one([S.room_records(score)], [S.room_records(score)])])
    assert "- Wrong with no flag: before 3 of 4 that could be checked, after 3 of 4. New 0, cured 0." in text
    door = {"found": True, "sure": False}
    got = S.door_records({"false_no_flag": 2, "rows": [
        {"id": "D0", **door, "size": "within 10%", "doubts": []}, {"id": "D1", **door, "size": "wrong", "doubts": ["asked"]},
        {"id": "D2", **door, "size": "no size listed", "doubts": []}, {"id": "D3", **door, "size": "none held", "tag_right": True, "doubts": []},
        {"id": "D4", "found": False, "sure": False, "size": "none held"}]}, "F-100_g")
    assert [r.checked for r in got] == [2, 1, 0, 0, 1, 0]


def test_nothing_checked_is_not_nothing_wrong():
    plain = {"false_no_flag": 0, "rows": [{"id": "D0", "found": True, "sure": False, "size": "no size listed", "doubts": []}]}
    side = [S.door_records(plain, "F-100_g")]
    assert "before 0 of 0 that could be checked, after 0 of 0. New 0, cured 0. **Nothing could be checked: 0 says nothing.**" in C.to_text([one(side, side)])
    assert "before 0, after 0; how many could be checked is not in these records" in C.to_text([one([floor("F-100", 5)], [floor("F-100", 5)])])


# ---- 9: a job where nothing passes on either side

def test_a_job_where_nothing_passes_is_left_out_of_the_range_and_named():
    live = [floor("F-100", k) + floor("F-101", k) for k in (4, 6)]
    dead = floor("F-102", 0, items=30)
    with_it, without = one([live[0] + dead], [live[1] + dead]), one([live[0]], [live[1]])
    assert with_it.margin == without.margin == pytest.approx((0.2, 0.2)) and with_it.gain == without.gain == pytest.approx(0.2)
    assert with_it.nothing_passes == ("F-102",) and without.nothing_passes == ()
    assert "Left out of the gain and its range, nothing passes there on either side: F-102." in C.to_text([with_it])
    # One pass on one side is enough to stay in.
    assert one([live[0] + dead], [live[1] + floor("F-102", 1, items=30)]).nothing_passes == ()


# ---- 10: the try

def test_the_try_is_printed(tmp_path, capsys):
    r = [one([floor("F-100", 5)], [floor("F-100", 5)])]
    assert "Try: 3 on these floors" in C.to_text(r, attempt=3) and "Try: not stated (--try)" in C.to_text(r)
    a = rooms_file(tmp_path / "a", "F-900_g", ["held"])
    assert C.main(["--before", a, "--after", a, "--try", "2"]) == 0 and "Try: 2 on these floors" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        C.main(["--before", a, "--after", a, "--try", "0"])


# ---- the record's new fields

def test_a_record_that_cannot_be_is_refused():
    for bad, why in (({"sure": True, "found": False}, "sure and not found"), ({"sure": "yes"}, "sure is not true"), ({"found": 1}, "found is not true"),
                     ({"checked": -1}, "checked is not a count"), ({"wrong": 2, "checked": 1}, "more wrong than could be checked")):
        with pytest.raises(BadScores, match=why):
            Record("rooms", "F-100", "g", "R1", True, **bad)


# ---- the fresh review of 27 Dec 2026, five findings

def test_a_reading_after_that_is_the_one_before_is_said_loudly(tmp_path, capsys):
    a1, a2, b2 = (rooms_file(tmp_path / n / "one", "F-900_g", ["held"], metres=n) for n in ("a1", "a2", "b2"))
    assert C.main(["--before", a1, a2, "--after", a1, b2]) == 0
    out = capsys.readouterr().out
    assert out.startswith("## Floors compared\n\n- **Reading 1 after is identical to reading 1 before, all through: was the change run?**\n")
    # In the other order too: reading 2 after is reading 1 before.
    assert C.main(["--before", a1, a2, "--after", b2, a1]) == 0
    assert "**Reading 2 after is identical to reading 1 before, all through" in capsys.readouterr().out


def test_floors_identical_on_both_sides_are_named(tmp_path, capsys):
    for side in ("before", "after"):
        rooms_file(tmp_path / side / "one", "F-900_g", ["held"])
        rooms_file(tmp_path / side / "two", "F-901_g", ["held"], metres=side)
    before, after = str(tmp_path / "before"), str(tmp_path / "after")
    assert C.main(["--before", before, "--after", after]) == 0
    out = capsys.readouterr().out
    assert "- Identical before and after, reading 1 before and reading 1 after: F-900_g rooms." in out and "all through" not in out
    # A file of records is held against the other floor by floor.
    for side, passed in (("x", True), ("y", False)):
        rows = [{"piece": "rooms", "job": j, "floor": "g", "item": "R1", "passed": p} for j, p in (("F-900", True), ("F-901", passed))]
        (tmp_path / f"{side}.json").write_text(json.dumps(rows))
    assert C.main(["--before", str(tmp_path / "x.json"), "--after", str(tmp_path / "y.json")]) == 0
    assert "reading 1 before and reading 1 after: F-900 g rooms." in capsys.readouterr().out


def test_fewer_false_doors_are_shown_and_not_won():
    def side(n):
        return [Record("doors", f"F-{100 + j}", "g", "false-doors", None, n) for j in range(8)]
    r = one([side(9)] * 2, [side(8)] * 2)
    assert (r.all.won, r.all.cured, r.gain) == (0, 0, 0) and r.verdict == C.NOT_PROVEN
    assert "- Fewer wrong with no flag, but not none in every reading, so not won: F-100 g false-doors (after: 8 / 8, before: 9 / 9); F-101" in C.to_text([r])
    r = one([side(9)] * 2, [side(0)] * 2)
    assert (r.all.won, r.all.cured) == (8, 8) and "- Fewer" not in C.to_text([r])
    # A single item cured in one reading of two.
    bad, ok = floor("F-100", 5, wrong=(9,)), floor("F-100", 5)
    assert "- Fewer wrong with no flag, but not none in every reading, so not won: F-100 F-100_g R9 (after: 0 / 1, before: 1 / 1)." in C.to_text([one([bad, bad], [ok, bad])])


def test_a_floor_with_no_second_reading_is_named_and_stops_better():
    known = {"rooms": {f"F-{100 + n}": [10] for n in range(8)}}
    first = [r for r in eight(2) if r.job == "F-100"], [r for r in eight(8) if r.job == "F-100"]
    side = [eight(2), first[0]], [eight(8), first[1]]
    r = one(*side, known=known)
    assert r.verdict == C.NOT_PROVEN and r.why == "listed floors have no second reading and no reason is given (--missing-because)"
    text = C.floors_text([r], known)
    assert "- **No second reading, rooms:** F-101_g, F-102_g, F-103_g, F-104_g, F-105_g, F-106_g, F-107_g." in text and "No reason given" in text
    assert one(*side, known=known, because="stopped half way").verdict == C.BETTER
    # One reading a side for all is the same gap; two for all is none.
    assert one([eight(2)], [eight(8)], known=known).verdict == C.NOT_PROVEN
    assert one([eight(2)] * 2, [eight(8)] * 2, known=known).verdict == C.BETTER
    # A floor the list does not hold is not held to it.
    more = one([eight(2) + floor("F-900", 2), eight(2)], [eight(8) + floor("F-900", 2), eight(8)], known=known)
    assert more.verdict == C.BETTER and "No second reading" not in C.floors_text([more], known)


def test_a_reading_not_made_is_a_dash_and_not_a_nought():
    one_of_two = C.compare([doors(8, 9) + doors(5, 9, job="F-101"), doors(8, 9)], [doors(8, 9) + doors(5, 9, job="F-101"), doors(8, 9)])
    text = C.to_text(one_of_two)
    assert "| F-101_g | 10 | 5 / - | 5 / - | 4 / - | 4 / - | 9 / - | 9 / - |" in text and "| F-101 | 10 | 9 / - | 9 / - |" in text
    assert "1 floor not read in every reading (F-101_g): counted on the readings made." in text


def test_sure_is_counted_by_item():
    def side(sure):
        return [Record("doors", "F-100", "g", f"D{n}", True, 0, n in sure, True, 0) for n in range(12)]
    r = one([side(range(5))] * 2, [side(range(5, 10))] * 2)
    assert "- **Sure falls:** F-100 g 5 no longer sure, 5 newly sure (5 / 5 to 5 / 5). In all 5 / 5 to 5 / 5." in C.to_text([r])
    # Fewer in all is a fall too, though no item falls in both readings.
    r = one([side(range(5))] * 2, [side(range(5)), side(range(1))])
    assert "- **Sure falls:** F-100 g 0 no longer sure, 0 newly sure (5 / 5 to 5 / 1)." in C.to_text([r])


def test_records_that_do_not_tell_sure_do_not_break_the_report():
    def side(told):
        return [Record("rooms", "F-100", "g", f"R{n}", True, 0, *((True, True) if n < told else (None, None))) for n in range(4)]
    for before, after in ((4, 0), (0, 4), (4, 3), (3, 0)):
        for second in (after, 4):
            text = C.to_text([one([side(before)] * 2, [side(after), side(second)])])
            assert "Sure falls" not in text and "## rooms: not proven" in text
    # One floor of two whose records after say nothing: its cells are dashes.
    def two(told):
        return [Record("rooms", "F-100", "g", "R1", True, 0, True, True), Record("rooms", "F-101", "g", "R1", None, 0, *told)]
    assert "| F-101 g | 1 | 1 / 1 | - | 0 / 0 | - | 1 / 1 | - |" in C.to_text([one([two((True, True))] * 2, [two((None, None))] * 2)])


def test_a_won_item_is_not_also_listed_as_not_won():
    def side(passed, wrong):
        return [Record("rooms", "F-100", "g", "R1", passed, wrong)]
    r = one([side(True, 1), side(False, 0)], [side(True, 0)] * 2)
    assert r.all.won == 1 and "Fewer wrong with no flag" not in C.to_text([r])
