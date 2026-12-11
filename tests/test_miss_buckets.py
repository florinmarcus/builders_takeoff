"""Sorting the judge's misses into buckets: evidence by shared words, misses from the flow, answers checked."""
import json

from evals import judge_nrm as N
from evals import miss_buckets as M


LINES = [("P001", "Steel beam over new opening, padstones by engineer", {"steel", "beam", "opening", "padstones", "engineer"}),
         ("P002", "Kitchen layout", {"kitchen", "layout"})]


def test_evidence_needs_two_shared_words_unless_one_word_piece():
    assert M.evidence("steel beam", LINES) == ["P001 | Steel beam over new opening, padstones by engineer"]
    assert M.evidence("steel lintel", LINES) == []
    assert M.evidence("padstones", LINES)[0].startswith("P001")


def test_misses_are_pieces_with_nothing_found():
    firm = [{"ref": "R1", "description": "Form opening", "unit": "item", "quantity": 1}]
    pmap = {N._key(firm[0]): ["form opening", "steel beam"]}
    assert M.misses(firm, pmap, {"R1": ["O3", None]}) == [{"firm": "R1", "piece": "steel beam"}]


def test_sort_keeps_known_buckets_and_refs_only():
    ms = [{"firm": "R1", "piece": "steel beam"}, {"firm": "R1", "piece": "padstones"}]
    ours = [{"ref": "O1", "description": "Steel beam 203UB", "unit": "nr", "quantity": 1}]

    def call(text):
        return json.dumps({"pieces": [{"piece": "M1", "bucket": "we_have_it", "ours": "O1"},
                                      {"piece": "M2", "bucket": "nonsense", "ours": "O9"}]}), 0.01
    done, _ = M.sort_job(ms, ours, LINES, call)
    assert done[0]["bucket"] == "we_have_it" and done[0]["ours"] == "O1"
    assert done[1]["bucket"] is None and done[1]["ours"] is None
