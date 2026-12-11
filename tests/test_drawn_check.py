"""The stricter drawings check: pages picked from the index, verdicts checked, only "not_shown" leaves the score."""
import json

from evals import drawn_check as D


INDEX = {"P001": "plan | Ground floor plan | rooms", "P002": "section | Section A | walls"}


def test_pick_keeps_known_pages_only():
    def call(text):
        return json.dumps({"picks": [{"piece": "M1", "pages": ["P002", "P999", "P001"]}]}), 0.01
    assert D.pick(["make good"], INDEX, call) == {0: ["P002", "P001"]}


def test_check_rejects_unknown_verdicts_and_pages():
    answers = iter([json.dumps({"verdict": "maybe"}),
                    json.dumps({"verdict": "implied", "page": "P009", "quote": "opening", "why": "x"})])

    def call(text):
        return next(answers), 0.01
    v = D.check("make good", {"P001": "text"}, call)
    assert v["verdict"] == "implied" and v["page"] is None


def test_only_not_shown_leaves_the_score():
    flow = {"R1": ["O1", None], "R2": [None]}
    misses = [{"drawn": {"verdict": "implied"}}, {"drawn": {"verdict": "not_shown"}}, {}]
    assert D.drawable(flow, misses) == (3, 1, 1)
