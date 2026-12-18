"""The drawing expert's answers, checked by code (design: architecture/design/bim-reader.md, "The drawing expert labels
every candidate"). Red first. No AI here: answers are written by hand.
"""
import pytest

from bim.reader.labels import (
    DISAGREE,
    MISSED,
    check_answer,
    disagreements,
    doubtful,
    questions_of,
    sample_ids,
)

IDS = ["C1", "C2", "C3", "C4", "C5", "C6"]
TILES = ["t01", "t02"]


def good():
    return {"labels": {"C1": "outside wall", "C2": "outside wall", "C3": "inside wall", "C4": "not a wall",
                       "C5": "outside wall", "C6": "not a wall"}, "missed_here": ["t02"]}


def test_a_good_answer_passes():
    got = check_answer(good(), IDS, TILES)
    assert got.problems == []
    assert got.labels["C3"] == "inside wall" and got.missed == ["t02"]


def test_an_answer_as_json_text_passes():
    import json
    assert check_answer(json.dumps(good()), IDS, TILES).problems == []


@pytest.mark.parametrize("change,word", [
    (lambda a: a["labels"].update({"C9": "outside wall"}), "unknown id"),
    (lambda a: a["labels"].pop("C2"), "not answered"),
    (lambda a: a["labels"].update({"C1": "wall"}), "not in the set"),
    (lambda a: a["labels"].update({"C1": 3}), "not in the set"),
    (lambda a: a.update({"thickness": 0.3}), "a number"),
    (lambda a: a.update({"note": "C1 is 300 mm thick"}), "a number"),
    (lambda a: a["missed_here"].append("t07"), "unknown tile"),
    (lambda a: a.pop("labels"), "no labels"),
])
def test_a_bad_answer_is_refused_with_the_reason(change, word):
    a = good()
    change(a)
    got = check_answer(a, IDS, TILES)
    assert got.problems and any(word in p for p in got.problems), got.problems


def test_text_that_is_not_json_is_refused():
    assert check_answer("the walls are C1 and C2", IDS, TILES).problems


def test_the_sample_is_every_fifth_id():
    ids = [f"C{i}" for i in range(1, 23)]
    assert sample_ids(ids) == ["C5", "C10", "C15", "C20"]


def test_doubtful_cases():
    info = {"C1": {"thickness": 0.30, "finders": 1, "poly": [(0, 0), (10, 0), (10, 0.3), (0, 0.3)]},
            "C2": {"thickness": 0.05, "finders": 1, "poly": [(0, 5), (10, 5), (10, 5.05), (0, 5.05)]},
            "C3": {"thickness": 0.30, "finders": 1, "poly": [(2, 0.1), (6, 0.1), (6, 0.4), (2, 0.4)]},
            "C4": {"thickness": 0.30, "finders": 2, "poly": [(20, 0), (25, 0), (25, 0.3), (20, 0.3)]},
            "C5": {"thickness": 0.30, "finders": 1, "poly": [(30, 0), (35, 0), (35, 0.3), (30, 0.3)]}}
    labels = {"C1": "outside wall", "C2": "outside wall", "C3": "outside wall", "C4": "not a wall",
              "C5": "inside wall"}
    got = doubtful(labels, info)
    assert "C2" in got                        # outside, but thinner than 100 mm
    assert {"C1", "C3"} <= got                # outside, overlapping another outside one
    assert "C4" in got                        # not a wall, found by two finders
    assert "C5" not in got


def test_expert_and_checker_disagree():
    exp = {"C1": "outside wall", "C2": "not a wall", "C3": "inside wall"}
    chk = {"C1": "outside wall", "C2": "outside wall"}
    assert disagreements(exp, chk) == ["C2"]


def test_disagreements_and_missed_walls_become_questions():
    qs = questions_of(["C2", "C7"], ["t02"])
    assert (DISAGREE, ("C2", "C7")) in qs and (MISSED, ("t02",)) in qs
    assert questions_of([], []) == []
