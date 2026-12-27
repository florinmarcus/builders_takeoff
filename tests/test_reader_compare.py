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


def alone(*floors):
    """Each floor is a job of its own."""
    return [[f] for f in floors]


def test_margin_of_equal_sides_is_zero_and_of_a_balanced_change_is_round_zero():
    assert paired.margin(alone((10, 5, 5), (20, 8, 8), (5, 1, 1))) == (0, 0)
    low, high = paired.margin(alone((10, 5, 7), (10, 7, 5), (10, 4, 5), (10, 5, 4)))
    assert low < 0 < high


def test_margin_by_hand_on_two_jobs_and_on_two_floors_of_one_job():
    # Drawn: both the first (1/4), both the second (1/4), one of each (1/2). Changes: 0, 0.4 and 0.2.
    assert paired.margin(alone((10, 5, 5), (10, 5, 9))) == (0, 0.4)
    assert paired.margin([[(10, 5, 5), (10, 5, 9)]]) == (0, 0.4)


def test_margin_draws_jobs_first_then_floors_within_them():
    # Job 1 gains 4 of 10 on each of ten floors, job 2 nothing on its one. Both draws are job 2 with chance 1/4: low is 0.
    # If all 11 floors were drawn alike, a draw with no gain at all would have chance (1/11)^11, and low would be over 0.2.
    low, high = paired.margin([[(10, 5, 9)] * 10, [(10, 5, 5)]])
    assert low == 0 and high == 0.4


def test_margin_of_one_job_with_the_whole_gain_touches_zero():
    # That job is in no draw of 8 with chance (7/8)^8 = 34%, far over 2.5%.
    low, high = paired.margin(alone((10, 5, 9), *[(10, 5, 5)] * 7))
    assert low == 0 < high


def test_margin_seed_is_fixed():
    many = alone(*[(10 + n, n, n + n % 3) for n in range(8)])
    assert paired.margin(many) == paired.margin(many, seed=paired.SEED) and paired.DRAWS == 2000
    assert len({paired.margin(many, seed=n) for n in range(5)}) > 1


def test_margin_needs_two_floors_with_items():
    assert paired.margin(alone((10, 5, 9))) is None and paired.margin([]) is None
    for bad in ([[(10, 5, 9)], [(0, 0, 0)]], [[(10, 5, 9), (10, 5, 9)], []]):
        with pytest.raises(ValueError, match="cannot be drawn"):
            paired.margin(bad)


# ---- the verdict

def w1267(sure, elsewhere=(97, 128)):
    """19 floors of 8 jobs, 347 rooms. `sure`: the numbers of the sure rooms on B-004's fourth floor, 42 rooms. `elsewhere`: how
    many are sure on its four others (111 rooms), and on the 14 floors of the 7 other jobs (194 rooms)."""
    out = [Record("rooms", "B-004", "B-004_4", f"R{n}", n in sure) for n in range(42)]
    left, rest = elsewhere
    for n, (k, rooms) in enumerate([(left - 72, 28), (24, 28), (24, 28), (24, 27)]):
        out += floor("B-004", f"other{n}", k, rooms)
    for n in range(14):
        out += floor(f"F-{101 + n // 2}", f"f{n % 2}", 9 if n else rest - 117, 14 if n < 12 else 13)
    return out


def test_w1267_one_reading_looks_proved_by_room_and_is_not():
    r = one([w1267(range(23))], [w1267(range(30))])
    assert (r.all.items, r.all.passed_before, r.all.passed_after) == (347, (248,), (255,))
    assert (r.all.won, r.all.lost, r.all.p) == (7, 0, 2 / 128)              # 0.016
    assert (r.floors.count, r.floors.better, r.floors.worse, r.floors.p) == (19, 1, 0, 1)
    assert (r.jobs.count, r.jobs.better, r.jobs.worse, r.jobs.p) == (8, 1, 0, 1)


def test_w1267_two_readings_is_not_proven_one_job_only():
    # Fourth floor, reading 1: 23 sure to 30, reading 2: 25 to 32. Rooms 25 to 30 are the 6 won in both; 23 and 24 flipped before,
    # 24 and 31 flip after. Elsewhere reading 2 has 2 fewer, on both sides, and those flip too.
    here, there = (97, 128), (96, 127)
    before = [w1267(range(23), here), w1267(range(25), there)]
    after = [w1267([*range(24), *range(25, 31)], here), w1267(range(32), there)]
    r = one(before, after)
    assert (r.all.passed_before, r.all.passed_after) == ((248, 248), (255, 255))
    assert (r.all.won, r.all.lost, r.all.p) == (6, 0, 2 / 64) and r.all.noise_before == r.all.noise_after == 4
    assert r.gain == pytest.approx(7 / 347) and r.margin[0] == 0
    assert r.verdict == C.NOT_PROVEN and r.why == "one job only; the margin holds 0"
    text = C.to_text([r], "walls of several layers")
    assert "## rooms: not proven: one job only" in text and "Change: walls of several layers" in text
    assert 'Then say: "not proven; not proved on more than 1 floor of 1 job"' in text


def test_better_needs_p_the_margin_and_two_jobs():
    r = one([jobs([5] * 8)], [jobs([7] * 6 + [5] * 2)])                     # 12 to 0
    assert r.verdict == C.BETTER and C.kept_words(r) is None and not r.few_jobs
    # 5 to 0 over items is p = 0.0625, though the margin is above 0.
    r = one([jobs([5] * 8)], [jobs([6] * 5 + [5] * 3)])
    assert r.margin[0] > 0 and r.verdict == C.NOT_PROVEN and r.why == "p is not under 0.05 for it"
    # Two of 8 jobs, 8 to 0: neither is drawn with chance (6/8)^8 = 10%.
    r = one([jobs([5] * 8)], [jobs([9] * 2 + [5] * 6)])
    assert r.verdict == C.NOT_PROVEN and r.why == "the margin holds 0"
    # One job of many floors.
    many = [[x for n in range(6) for x in floor("F-100", f"f{n}", k, 10)] for k in (5, 7)]
    r = one([many[0]], [many[1]])
    assert r.margin == pytest.approx((0.2, 0.2)) and r.verdict == C.NOT_PROVEN and r.why == "too few jobs: 1"
    # Every job won on, and only one of two won on: with both margins clear of 0 the second still stops.
    r = one([floor("F-100", "g", 5, 100) + floor("F-101", "g", 5, 100)], [floor("F-100", "g", 25, 100) + floor("F-101", "g", 5, 100)])
    assert r.why.startswith("one job only")


def test_judge_one_job_only_stops_a_clear_margin():
    t = C.tally(C.pair([jobs([1, 5])], [jobs([9, 5])]))
    by_job = {"F-100": C.tally(C.pair([jobs([1])], [jobs([9])])), "F-101": C.tally(C.pair([jobs([5])], [jobs([5])]))}
    assert C.judge(t, by_job, (0.1, 0.5)) == (C.NOT_PROVEN, "one job only")


def test_better_on_known_floors_is_never_said_alone():
    r = one([jobs([5] * 8)], [jobs([7] * 8)])
    assert C.words(r, unseen=False) == "better on known floors: helps us decide, not proof" and C.words(r, unseen=True) == "better"
    known, unseen = C.to_text([r]), C.to_text([r], unseen=True)
    assert "Verdict: **better on known floors: helps us decide, not proof**." in known and "seen before" in known
    assert "Verdict: **better**." in unseen and "8 jobs, unseen" in unseen


def test_the_warning_when_few_jobs_take_the_margin_off_zero():
    # None of the four is drawn with chance (4/8)^8 = 0.4%, under 2.5%: the margin leaves 0. By job p = 2 / 16.
    r = one([jobs([5] * 8)], [jobs([9] * 4 + [5] * 4)])
    assert r.margin[0] > 0 and r.jobs.p == 2 / 16 and r.few_jobs and r.verdict == C.BETTER
    assert "by job p = 0.125. With few jobs it does that too easily" in C.to_text([r])
    assert "too easily" not in C.to_text([one([jobs([5] * 8)], [jobs([7] * 6 + [5] * 2)])])


def test_a_large_job_that_loses_holds_the_margin_on_zero():
    # 9 small jobs win 1 each, a large one loses 5. It is drawn twice or more with chance 26%, and then at most 8 won stand
    # against 10 lost. Over items 9 to 5 is no p.
    before = jobs([5] * 9) + floor("F-200", "ground", 60, 100)
    r = one([before], [jobs([6] * 9) + floor("F-200", "ground", 55, 100)])
    assert (r.all.won, r.all.lost) == (9, 5) and r.margin[0] < 0 < r.margin[1]
    assert r.verdict == C.NOT_PROVEN and r.why == "p is not under 0.05 for it; the margin holds 0"
    assert C.harmed(r) == ["F-200 F-200_ground: 5 lost, 0 won"]


def test_worse_by_p_and_by_the_margin():
    r = one([jobs([8, 5])], [jobs([2, 5])])                                 # 0 to 6: p = 2 / 64; the margin holds 0
    assert r.verdict == C.WORSE and r.why == "p under 0.05 against it"
    r = one([jobs([5] * 5)], [jobs([4] * 5)])                               # 0 to 5: p = 0.0625, every draw loses 1 of 10
    assert r.verdict == C.WORSE and r.why == "the whole margin is below 0" and r.margin == pytest.approx((-0.1, -0.1))
    r = one([jobs([5] * 8)], [jobs([4] + [5] * 7)])
    assert r.verdict == C.NOT_PROVEN and r.why.startswith("nothing won")


def test_nothing_won_or_lost():
    r = one([jobs([5] * 5)], [jobs([5] * 5)])
    assert r.verdict == C.NOT_PROVEN and r.why == "no item is won or lost" and "Where it got worse: nowhere." in C.to_text([r])


def test_a_new_wrong_with_no_flag_is_worse_whatever_is_won():
    before = jobs([5] * 8)
    after = jobs([9] * 7) + floor("F-107", "ground", 9, 10, wrong=(9,))
    r = one([before], [after])
    assert r.verdict == C.WORSE and (r.all.wrong_before, r.all.wrong_after, r.all.new_wrong) == (0, 1, 1)
    assert C.harmed(r) == ["F-107 F-107_ground: 0 lost, 4 won, 1 new wrong with no flag"]
    # One gone and another new is still a new one.
    r = one([floor("F-100", "g", 5, 10, wrong=(8,))], [floor("F-100", "g", 5, 10, wrong=(9,))])
    assert (r.all.wrong_before, r.all.wrong_after, r.all.new_wrong) == (1, 1, 1) and r.verdict == C.WORSE
    # One gone, none new.
    assert one([floor("F-100", "g", 5, 10, wrong=(8,))], [floor("F-100", "g", 5, 10)]).verdict == C.NOT_PROVEN


def test_two_readings_a_flip_is_noise_and_not_won_or_lost():
    # Before: items 0-4 pass, then 0-6: items 5 and 6 flip. After: 0-7 in both. Only item 7 is won.
    r = one([floor("F-100", "g", 5, 10), floor("F-100", "g", 7, 10)], [floor("F-100", "g", 8, 10)] * 2)
    assert (r.all.lost, r.all.won, r.all.noise_before, r.all.noise_after) == (0, 1, 2, 0)
    assert r.by_reading == ((3, 0), (1, 0)) and "b / c: 1: 3 / 0, 2: 1 / 0." in C.to_text([r])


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
    assert (r.all.items, r.jobs.count, r.verdict) == (0, 0, C.NOT_PROVEN) and r.all.wrong_after == 1
    assert "95% margin none, one floor only" in C.to_text([r]) and "not measured" in C.to_text([r])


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
    assert got == {"doors": C.NOT_PROVEN, "rooms": C.BETTER, "together": C.BETTER}
    got = {r.piece: r.verdict for r in C.compare([rooms[0] + doors[0]], [rooms[1] + doors[1]])}
    assert got == {"doors": C.WORSE, "rooms": C.BETTER, "together": C.WORSE}


def test_a_piece_that_is_worse_is_not_hidden_by_another_that_gains():
    # Doors lose 6 (p = 2 / 64), rooms win 6 in the same job: together 6 to 6, p = 1.
    def side(rooms, doors):
        return [floor("F-100", "g", rooms, 10) + floor("F-100", "g", doors, 10, "doors")]
    doors, rooms, whole = C.compare(side(2, 8), side(8, 2))
    assert (doors.verdict, rooms.verdict, whole.all.p) == (C.WORSE, C.NOT_PROVEN, 1)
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
    assert one(side(1), side(2)).verdict == C.WORSE and one(side(2), side(1)).verdict == C.NOT_PROVEN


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
    done = subprocess.run([sys.executable, "-m", "evals.reader_compare", "--before", *args[:2], "--after", *args[2:],
                           "--change", "a made-up change", "--unseen"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "## rooms: better\n" in done.stdout and "Change: a made-up change" in done.stdout and "## doors: not proven: no item" in done.stdout and "## together: better" in done.stdout
    assert "| all | 80 | 40 / 40 | 52 / 52 | 12 | 0 | 0 | 0 | 0 |" in done.stdout and "made-up name" not in done.stdout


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
