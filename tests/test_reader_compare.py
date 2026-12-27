"""W1.269: a before and after of the drawing reader. Every expected number is worked out by hand, beside it. Ids and scores
are made up; the counts of the W1.267 case are those in architecture/design/bim-model-inside.md."""
import json
import subprocess
import sys

import pytest

from evals import compare as old
from evals import paired
from evals import reader_compare as C
from evals import reader_scores as S
from evals.reader_scores import BadScores, Record


def floor(job, name, passed, items, piece="rooms", wrong=()):
    """The first `passed` items of a floor pass."""
    return [Record(piece, job, f"{job}_{name}", f"R{n}", n < passed, int(n in wrong)) for n in range(items)]


def jobs(passes, items=10):
    """One floor a job: passes[i] items pass in job i."""
    return [r for i, k in enumerate(passes) for r in floor(f"F-{100 + i}", "ground", k, items)]


def one(before, after):
    (r,) = C.compare(before, after)
    return r


# ---- the statistics

def test_least_p_of_our_number_of_jobs():
    # Every job moves the same way: 2 / 2^n.
    assert [paired.least_p(n) for n in (5, 6, 7, 8)] == [2 / 32, 2 / 64, 2 / 128, 2 / 256]
    # One job against: 2 (1 + n) / 2^n. 7 to 1 is 18 / 256 = 0.070, 8 to 1 is 20 / 512 = 0.039.
    assert paired.binom_p(1, 7) == 18 / 256 and paired.binom_p(1, 8) == 20 / 512


def test_the_old_comparison_uses_the_same_p():
    assert old.binom_p is paired.binom_p


def test_bootstrap_of_equal_sides_is_zero_and_of_a_balanced_change_is_round_zero():
    assert paired.bootstrap([(10, 5, 5), (20, 8, 8), (5, 1, 1)])["change"] == (0, 0)
    low, high = paired.bootstrap([(10, 5, 7), (10, 7, 5), (10, 4, 5), (10, 5, 4)])["change"]
    assert low < 0 < high


def test_bootstrap_by_hand_on_two_units():
    # Drawn: both the first (1/4), both the second (1/4), one of each (1/2). Changes: 0, 0.4 and 0.2.
    got = paired.bootstrap([(10, 5, 5), (10, 5, 9)])
    assert got["change"] == (0, 0.4) and got["before"] == (0.5, 0.5) and got["after"] == (0.5, 0.9)


def test_bootstrap_of_one_job_with_the_whole_gain_touches_zero():
    # That job is in no draw of 8 with chance (7/8)^8 = 34%, far over 2.5%.
    low, high = paired.bootstrap([(10, 5, 9)] + [(10, 5, 5)] * 7)["change"]
    assert low == 0 < high


def test_bootstrap_seed_is_fixed():
    many = [(10 + n, n, n + n % 3) for n in range(8)]
    assert paired.bootstrap(many) == paired.bootstrap(many) == paired.bootstrap(many, seed=paired.SEED)
    assert paired.bootstrap(many) != paired.bootstrap(many, seed=1)


def test_bootstrap_needs_two_units():
    assert paired.bootstrap([(10, 5, 9)]) is None and paired.bootstrap([]) is None
    with pytest.raises(ValueError, match="no item"):
        paired.bootstrap([(10, 5, 9), (0, 0, 0)])


# ---- the verdict

def w1267(fourth):
    """19 floors of 8 jobs, 347 rooms: B-004's fourth floor 42 rooms, its four others 111 (97 sure), 7 jobs' 14 floors 194 (128)."""
    out = floor("B-004", "4", fourth, 42)
    for n, (sure, rooms) in enumerate([(25, 28), (24, 28), (24, 28), (24, 27)]):
        out += floor("B-004", f"other{n}", sure, rooms)
    sizes = [14] * 12 + [13] * 2
    sure = [9] * 12 + [10] * 2
    for n, (k, rooms) in enumerate(zip(sure, sizes)):
        out += floor(f"F-{101 + n // 2}", f"f{n % 2}", k, rooms)
    return out


def test_w1267_looks_proved_by_room_and_is_not_by_floor():
    r = one([w1267(23)], [w1267(30)])
    assert (r.all.items, r.all.passed_before, r.all.passed_after) == (347, (248,), (255,))
    assert (r.all.lost, r.all.won, r.all.p) == (0, 7, 2 / 128)              # 0.016
    assert (r.floors.count, r.floors.better, r.floors.worse, r.floors.p) == (19, 1, 0, 1)
    assert (r.jobs.count, r.jobs.better, r.jobs.worse, r.jobs.p) == (8, 1, 0, 1)
    assert r.floors.ranges["change"][0] == r.jobs.ranges["change"][0] == 0
    assert r.verdict == C.UNCLEAR
    assert C.kept_words(r) == "not proved on more than 1 floor of 1 job"
    assert "not proved on more than 1 floor of 1 job" in C.to_text([r])


def test_better_needs_six_jobs_better_and_none_worse():
    five, six = [7] * 5 + [5] * 3, [7] * 6 + [5] * 2
    assert one([jobs([5] * 8)], [jobs(five)]).verdict == C.UNCLEAR          # 5 to 0: p = 0.0625
    r = one([jobs([5] * 8)], [jobs(six)])                                   # 6 to 0: p = 0.031
    assert r.verdict == C.BETTER and r.jobs.p == 2 / 64 and C.kept_words(r) is None
    assert one([jobs([5] * 8)], [jobs([7] * 7 + [4])]).verdict == C.UNCLEAR  # 7 to 1: p = 0.070


def test_four_jobs_of_eight_move_the_range_off_zero_but_prove_nothing():
    # None of the four is drawn with chance (4/8)^8 = 0.4%, under 2.5%: the range alone would say proved. By job p = 2 / 16.
    r = one([jobs([5] * 8)], [jobs([9] * 4 + [5] * 4)])
    assert r.jobs.ranges["change"][0] > 0 and r.jobs.p == 2 / 16 and r.verdict == C.UNCLEAR


def test_enough_jobs_better_but_a_range_across_zero_is_not_better():
    # 9 small jobs win 1 each, a large one loses 5 (p = 2 / 32 there): by job 9 to 1, p = 22 / 1024 = 0.021. The large job
    # is drawn twice or more with chance 26%, and then 8 won stand against 10 lost.
    before = jobs([5] * 9) + floor("F-200", "ground", 60, 100)
    after = jobs([6] * 9) + floor("F-200", "ground", 55, 100)
    r = one([before], [after])
    assert r.jobs.p == 22 / 1024 and (r.all.won, r.all.lost) == (9, 5)
    assert r.jobs.ranges["change"][0] < 0 and r.verdict == C.UNCLEAR


def test_too_few_jobs():
    r = one([jobs([5] * 5)], [jobs([9] * 5)])                               # all five better: p = 0.0625
    assert r.verdict == C.TOO_FEW and r.all.p < 0.05
    assert one([jobs([5] * 5)], [jobs([5] * 5)]).verdict == C.UNCLEAR       # nothing moved: no test is needed


def test_worse_by_job_by_items_and_by_sign():
    # One job loses 6, none won: 2 / 64. Few jobs do not hide it.
    r = one([jobs([8, 5])], [jobs([2, 5])])
    assert r.verdict == C.WORSE and "F-100" in r.why
    # Six jobs lose 1 each: no job alone, 2 / 64 over items.
    r = one([jobs([5] * 6)], [jobs([4] * 6)])
    assert r.verdict == C.WORSE and "over all items" in r.why
    # Six jobs lose 1 each, a seventh wins 5, an eighth is still: over items 6 to 5, by job 6 to 1 is p = 0.125.
    assert one([jobs([5] * 8)], [jobs([4] * 6 + [10, 5])]).verdict == C.UNCLEAR
    # Eight jobs lose 1 each, a ninth wins 5: over items 8 to 5, by job 8 to 1.
    r = one([jobs([5] * 9)], [jobs([4] * 8 + [10])])
    assert r.verdict == C.WORSE and "more jobs worse" in r.why


def test_a_new_wrong_with_no_flag_is_worse_whatever_is_won():
    before = jobs([5] * 8)
    after = jobs([9] * 7) + floor("F-107", "ground", 9, 10, wrong=(9,))
    r = one([before], [after])
    assert r.jobs.p < 0.05 and r.verdict == C.WORSE and (r.all.wrong_before, r.all.wrong_after, r.all.new_wrong) == (0, 1, 1)
    # One gone and another new is still a new one.
    r = one([floor("F-100", "g", 5, 10, wrong=(8,))], [floor("F-100", "g", 5, 10, wrong=(9,))])
    assert (r.all.wrong_before, r.all.wrong_after, r.all.new_wrong) == (1, 1, 1) and r.verdict == C.WORSE
    # One gone, none new.
    assert one([floor("F-100", "g", 5, 10, wrong=(8,))], [floor("F-100", "g", 5, 10)]).verdict == C.UNCLEAR


def test_two_readings_a_flip_is_noise_and_not_won_or_lost():
    # Before: items 0-4 pass, then 0-6: items 5 and 6 flip. After: 0-7 in both. Only item 7 is won.
    r = one([floor("F-100", "g", 5, 10), floor("F-100", "g", 7, 10)], [floor("F-100", "g", 8, 10)] * 2)
    assert (r.all.lost, r.all.won, r.all.noise_before, r.all.noise_after) == (0, 1, 2, 0)
    assert r.by_reading == ((0, 3), (0, 1)) and "lost / won: 1: 0 / 3, 2: 0 / 1." in C.to_text([r])


def test_a_job_is_worse_only_beyond_its_own_noise():
    # Items 0-5 lost in both readings, p = 2 / 64. Six flips before: 6 is not more than 6. Five: worse.
    def side(k, top):
        return floor("F-100", "g", k, 30), floor("F-100", "g", top, 30)
    noisy = one(side(6, 12), side(0, 0))
    assert (noisy.all.lost, noisy.all.noise_before) == (6, 6) and not noisy.by_job["F-100"].worse
    assert one(side(6, 11), side(0, 0)).by_job["F-100"].worse


def test_one_reading_measures_no_noise():
    r = one([jobs([5, 5])], [jobs([5, 6])])
    assert r.all.noise_before is None and "noise is not measured" in C.to_text([r])


def test_an_item_a_floor_or_a_reading_on_one_side_only_stops():
    ten, nine = floor("F-100", "g", 5, 10), floor("F-100", "g", 5, 9)
    with pytest.raises(BadScores, match="one side only: rooms F-100 F-100_g R9"):
        C.compare([ten], [nine])
    with pytest.raises(BadScores, match="one side only"):
        C.compare([ten], [ten + floor("F-101", "g", 5, 10)])
    with pytest.raises(BadScores, match="2 readings before, 1 after"):
        C.compare([ten, ten], [ten])
    with pytest.raises(BadScores, match="not the items of the first reading"):
        C.compare([ten, nine], [ten, nine])
    with pytest.raises(BadScores, match="twice in one reading"):
        C.compare([ten + ten], [ten])


def test_a_floor_read_once_of_two_counts_on_the_reading_made():
    once, twice = floor("F-100", "g", 5, 10), floor("F-101", "g", 5, 10)
    r = one([once + twice, twice], [once + twice, twice])
    assert r.part_read == 1 and r.all.items == 20 and "1 floor not read in every reading" in C.to_text([r])


def test_floors_read_once_are_counted_by_job_and_floor():
    # A file of records may call a floor "g" in every job.
    def g(job):
        return [Record("walls", job, "g", "W1", True)]
    r = one(*[[g("F-100") + g("F-101") + g("F-102"), g("F-102")]] * 2)
    assert r.part_read == 2 and r.floors.count == 3


def test_an_item_not_scored_is_not_a_reading_not_made():
    # Three floors with a stair each, which is never scored. Only F-102's is read once of twice.
    def g(job):
        return floor(job, "g", 5, 10) + [Record("rooms", job, f"{job}_g", "stair", None)]
    r = one(*[[g("F-100") + g("F-101") + g("F-102"), g("F-100") + g("F-101")]] * 2)
    assert r.part_read == 1 and r.floors.count == 3
    r = one(*[[g("F-100"), g("F-100")]] * 2)
    assert r.part_read == 0 and "not read in every reading" not in C.to_text([r])


def test_an_item_scored_in_one_reading_only_stops():
    def g(passed):
        return [Record("walls", "F-100", "g", "W1", passed)]
    with pytest.raises(BadScores, match="walls F-100 g W1: scored in one reading and not in another"):
        C.compare([g(True)], [g(None)])


def test_nothing_to_compare_stops():
    with pytest.raises(BadScores, match="no item"):
        C.compare([[]], [[]])
    with pytest.raises(BadScores, match="0 readings before"):
        C.compare([], [])


def test_a_piece_with_nothing_scored_and_one_job_print_without_a_range():
    watched = [Record("doors", "F-100", "g", "false-doors", None, 1)]
    r = one([watched], [watched])
    assert (r.all.items, r.jobs.count, r.verdict) == (0, 0, C.UNCLEAR) and r.all.wrong_after == 1
    assert "No range: it needs two jobs or more." in C.to_text([r])


def test_no_words_for_keeping_a_change_that_loses_as_much_as_it_wins():
    ten = [r.item for r in floor("F-100", "g", 5, 10)]
    before = [Record("rooms", "F-100", "g", i, n < 5) for n, i in enumerate(ten)]
    after = [Record("rooms", "F-100", "g", i, 0 < n < 6) for n, i in enumerate(ten)]
    r = one([before], [after])
    assert (r.all.lost, r.all.won) == (1, 1) and C.kept_words(r) is None


def test_pieces_apart_then_together_and_one_worse_makes_it_worse():
    rooms = [jobs([k] * 8) for k in (5, 9)]
    doors = [[Record("doors", r.job, r.floor, r.item, r.passed, w) for r in jobs([5] * 8)] for w in (0, 1)]
    got = {r.piece: r.verdict for r in C.compare([rooms[0] + doors[0]], [rooms[1] + doors[0]])}
    assert got == {"doors": C.UNCLEAR, "rooms": C.BETTER, "together": C.BETTER}
    got = {r.piece: r.verdict for r in C.compare([rooms[0] + doors[0]], [rooms[1] + doors[1]])}
    assert got == {"doors": C.WORSE, "rooms": C.BETTER, "together": C.WORSE}


def test_a_piece_that_is_worse_is_not_hidden_by_another_that_gains():
    # Doors lose 6 (p = 2 / 64), rooms win 6 in the same job: together 6 to 6, p = 1.
    def side(rooms, doors):
        return [floor("F-100", "g", rooms, 10) + floor("F-100", "g", doors, 10, "doors")]
    doors, rooms, whole = C.compare(side(2, 8), side(8, 2))
    assert (doors.verdict, rooms.verdict, whole.all.p) == (C.WORSE, C.TOO_FEW, 1)
    assert whole.verdict == C.WORSE and whole.why == "worse for doors"


# ---- the adapter

def room_score(plan, results, off=(), merged=None):
    return {"plan": plan, "held_out_with_no_flag": list(off), "merged_with_no_flag": merged or {},
            "rows": [{"id": f"R{n}", "name": "made-up name", "scored": s, "result": x, "basis": "scaled"}
                     for n, (x, s) in enumerate(results)]}


def door(n, found=True, sure=False, size="no size listed", doubts=(), **more):
    return {"id": f"D{n}", "found": found, "sure": sure, "size": size, "doubts": list(doubts), **more}


def test_rooms_adapter():
    score = room_score("F-100_ground", [("held", True), ("held, more than 10% out", True), ("assumed", True),
                                        ("not held", True), ("not held", False)], off=["R1"], merged={"S9": ["R3", "R4"]})
    got = S.room_records(score)
    assert [r.passed for r in got] == [True, False, False, False, None]
    assert [r.wrong for r in got] == [0, 1, 0, 1, 1]                        # R4 is not scored, and still watched
    assert [r.passed for r in S.room_records(score, "found")] == [True, True, True, False, None]
    assert got[0] == Record("rooms", "F-100", "F-100_ground", "R0", True) and "made-up name" not in repr(got)


def test_rooms_scored_before_merged_rooms_were_seen_are_refused():
    score = room_score("F-100_ground", [("held", True)])
    del score["merged_with_no_flag"]
    with pytest.raises(BadScores, match="score it again"):
        S.room_records(score)


def test_doors_adapter():
    score = {"false_no_flag": 2, "rows": [
        door(0, sure=True, size="within 10%"), door(1, size="wrong"), door(2, size="wrong", doubts=["asked"]),
        door(3, tag_right=False), door(4, found=False, size="none held")]}
    got = S.door_records(score, "F-100_ground")
    assert [(r.item, r.passed, r.wrong) for r in got] == [
        ("false-doors", None, 2), ("D0", True, 0), ("D1", True, 1), ("D2", True, 0), ("D3", True, 1), ("D4", False, 0)]
    assert [r.passed for r in S.door_records(score, "F-100_ground", "width")] == [None, True, False, False, None, False]
    assert [r.passed for r in S.door_records(score, "F-100_ground", "sure")][1:] == [True, False, False, False, False]


def test_a_question_or_a_result_the_adapter_does_not_know_is_refused():
    rooms, doors = room_score("F-100_ground", [("held", True)]), {"false_no_flag": 0, "rows": [door(0)]}
    with pytest.raises(BadScores, match="must be one of: sure, found"):
        S.room_records(rooms, "shure")
    with pytest.raises(BadScores, match="must be one of: found, sure, width"):
        S.door_records(doors, "F-100_ground", "place")
    with pytest.raises(BadScores, match="R0: a room result"):
        S.room_records(room_score("F-100_ground", [("nearly", True)]))
    with pytest.raises(BadScores, match="D0: a door size result"):
        S.door_records({"false_no_flag": 0, "rows": [door(0, size="nearly")]}, "F-100_ground")
    with pytest.raises(BadScores, match="plan id"):
        S.room_records(room_score("ground", [("held", True)]))


def test_the_plan_of_a_door_file_with_no_rooms_beside_it(tmp_path):
    text = json.dumps({"false_no_flag": 0, "rows": [door(0)]})
    named, lost = tmp_path / "F-100_ground" / "r1", tmp_path / "somewhere"
    for folder in (named, lost):
        folder.mkdir(parents=True)
        (folder / "door_score.json").write_text(text)
    assert {(r.job, r.floor) for r in S.read(str(named))} == {("F-100", "F-100_ground")}
    with pytest.raises(BadScores, match="which plan"):
        S.read(str(lost))
    (tmp_path / "somewhere" / "doors").mkdir()                              # the rooms' score.json above it names the plan
    (lost / "door_score.json").rename(lost / "doors" / "door_score.json")
    (lost / "score.json").write_text(json.dumps(room_score("F-101_ground", [("held", True)])))
    assert {(r.piece, r.floor) for r in S.read(str(lost))} == {("rooms", "F-101_ground"), ("doors", "F-101_ground")}


def test_a_file_not_in_the_scorers_form_is_refused(tmp_path):
    for text in ("{}", "[]", "not json"):
        (tmp_path / "score.json").write_text(text)
        with pytest.raises(BadScores, match="not in the form"):
            S.read(str(tmp_path))


def test_a_door_not_held_has_no_doubts_in_the_file():
    # The scorer writes `doubts` only for a door it holds.
    row = {"id": "D0", "found": False, "sure": False, "size": "none held", "why": "the wall there is not held"}
    assert S.door_records({"false_no_flag": 0, "rows": [row]}, "F-100_ground")[1].wrong == 0


def test_more_false_doors_with_no_flag_is_worse():
    def side(n):
        return [S.door_records({"false_no_flag": n, "rows": [door(0)]}, "F-100_ground")]
    assert one(side(1), side(2)).verdict == C.WORSE and one(side(2), side(1)).verdict == C.UNCLEAR


def test_a_record_holds_ids_only():
    for bad in ({"item": "a room name"}, {"job": "Some firm"}, {"passed": "yes"}, {"wrong": -1}):
        with pytest.raises(BadScores):
            Record(**{"piece": "rooms", "job": "F-100", "floor": "g", "item": "R1", "passed": True, **bad})


def save(base, reading, passes):
    """The scratch layout: a folder a plan, a folder a reading in it, the doors in a folder inside that."""
    for i, k in enumerate(passes):
        plan = f"F-{100 + i}_ground"
        run = base / plan / reading
        (run / "doors").mkdir(parents=True)
        (run / "score.json").write_text(json.dumps(room_score(plan, [("held" if n < k else "assumed", True) for n in range(10)])))
        (run / "doors" / "door_score.json").write_text(json.dumps({"false_no_flag": 0, "rows": [door(0)]}))


def test_the_command_on_saved_folders(tmp_path):
    for side, passes in (("before", [5] * 8), ("after", [7] * 6 + [5] * 2)):
        for reading in ("r1", "r2"):
            save(tmp_path / side, reading, passes)
    args = [f"{tmp_path}/{side}/*/{r}" for side in ("before", "after") for r in ("r1", "r2")]
    done = subprocess.run([sys.executable, "-m", "evals.reader_compare", "--before", *args[:2], "--after", *args[2:]],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "## rooms: better" in done.stdout and "## doors: no clear change" in done.stdout and "## together: better" in done.stdout
    assert "| all | 80 | 40 / 40 | 52 / 52 | 0 | 12 | 0 | 0 |" in done.stdout and "made-up name" not in done.stdout


def test_a_folder_with_both_readings_or_none_stops(tmp_path, capsys):
    save(tmp_path / "a", "r1", [5])
    save(tmp_path / "a", "r2", [5])
    both = str(tmp_path / "a")
    assert C.main(["--before", both, "--after", both]) == 2 and "own folder or pattern" in capsys.readouterr().err
    (tmp_path / "empty").mkdir()
    assert C.main(["--before", str(tmp_path / "empty"), "--after", both]) == 2 and "no score.json" in capsys.readouterr().err


def test_a_file_of_records(tmp_path):
    f = tmp_path / "walls.json"
    f.write_text(json.dumps([{"piece": "walls", "job": "F-100", "floor": "g", "item": "W1", "passed": True}]))
    assert S.read(str(f)) == [Record("walls", "F-100", "g", "W1", True)]
    f.write_text(json.dumps([{"piece": "walls", "job": "F-100", "floor": "g", "item": "W1", "passed": True, "name": "x"}]))
    with pytest.raises(BadScores, match="nothing else"):
        S.read(str(f))


def test_nothing_that_reads_a_firms_lines_is_imported():
    code = "import sys, evals.reader_compare; print(sorted(m for m in sys.modules if m.split('.')[0] in ('evals', 'ai', 'takeoff')))"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "['evals', 'evals.paired', 'evals.reader_compare', 'evals.reader_scores']"
