"""Judge v3 as a fixed workflow: pieces from firm words only, a small match per piece, votes, memory, score per kind."""
import json

from evals import judge_flow as F
from evals import judge_nrm as N


def _l(ref, text, unit, qty, code="1.1.1"):
    return {"ref": ref, "description": text, "unit": unit, "quantity": qty, "code": code}


FIRM = [_l("R1", "Trench fill foundations", "m3", 20), _l("R2", "Break out slab, excavate and pour new footings", "item", 1),
        _l("R3", "Scaffolding", "item", 1)]
OURS = [_l("O1", "Concrete trench fill", "m3", 21), _l("O2", "Excavate foundation trenches", "m3", 30),
        _l("O3", "Roof tiles", "m2", 90, code="2.3.1")]
KINDS = {N._key(FIRM[0]): "measured", N._key(FIRM[1]): "package", N._key(FIRM[2]): "running"}


def test_pieces_measured_is_itself_package_asked_running_skipped():
    seen = []

    def call(text):
        seen.append(text)
        return json.dumps({"parts": [{"line": "L1", "pieces": ["break out slab", "excavate", "pour footings"]}]}), 0.01
    p, cost = F.pieces(FIRM, KINDS, call)
    assert p[N._key(FIRM[0])] == ["Trench fill foundations"]
    assert p[N._key(FIRM[1])] == ["break out slab", "excavate", "pour footings"]
    assert N._key(FIRM[2]) not in p and len(seen) == 1 and "Scaffolding" not in seen[0]
    F.pieces(FIRM, KINDS, call, p)
    assert len(seen) == 1                                    # frozen: never asked again


def test_shortlist_is_the_nrm_group():
    assert [o["ref"] for o in F.shortlist(OURS, "1.1")] == ["O1", "O2"]
    assert len(F.shortlist(OURS, None)) == 3


def test_vote_majority_ties_and_missing():
    assert F.vote([0, 0, None]) == (True, 0)
    assert F.vote([0, None]) == (True, None)                  # a tie is not found
    assert F.vote(["missing", "missing"]) == (False, None)
    assert F.vote([1, "missing", 1]) == (True, 1)


def _call_matching(answers):
    calls = []

    def call(text):
        calls.append(text)
        return json.dumps({"pieces": answers}), 0.01
    return call, calls


def test_match_votes_then_remembers():
    pmap = {N._key(FIRM[0]): ["Trench fill foundations"], N._key(FIRM[1]): ["break out slab", "excavate"]}
    call, calls = _call_matching([{"piece": "P1", "ours": "O1"}, {"piece": "P2", "ours": None},
                                  {"piece": "P3", "ours": "O2"}])
    m = F.match(FIRM, OURS, pmap, call, None, votes=3)
    assert m["pieces"] == {0: [0], 1: [None, 1]} and len(calls) == 3
    again = F.match(FIRM, OURS, pmap, call, m["memo"], votes=3)
    assert again["pieces"] == m["pieces"] and len(calls) == 3        # nothing asked: same input, same answer


def test_score_per_kind_package_counts_share_of_pieces():
    s = F.score(FIRM, KINDS, {0: [0], 1: [None, 1]}, OURS)
    assert s["measured"] == 1.0 and s["package"] == 0.5 and s["headline"] == 0.75
    assert s["running_n"] == 1 and s["qty_comparable"] == 1 and s["qty_ok"] == 1     # 21 against 20 m3: within 10%


def test_second_pass_finds_a_piece_filed_under_another_group():
    firm = [_l("R1", "Padstones", "nr", 4, code="2.5.1")]
    ours = [_l("O1", "Brick wall", "m2", 50, code="2.5.1"), _l("O2", "Padstones to steel beams", "nr", 4, code="2.1.1")]

    def call(text):
        pad = [line for line in text.splitlines() if "Padstones to steel" in line]
        return json.dumps({"pieces": [{"piece": "P1", "ours": pad[0].split(" |")[0] if pad else None}]}), 0.01
    pmap = {N._key(firm[0]): ["Padstones"]}
    first = F.match(firm, ours, pmap, call, None, votes=1)
    assert first["pieces"] == {0: [None]}                     # own group (2.5) has no padstones
    again = F.second_pass(firm, ours, pmap, first, call, votes=1)
    assert again["pieces"] == {0: [1]}


def test_named_only_lines_do_not_count_as_measured():
    ours = OURS + [_l("O4", "Provisional sum: footings", "item", 1)]
    s = F.score(FIRM, KINDS, {0: [0], 1: [3, None]}, ours)
    assert s["headline"] == 0.75 and s["headline_measured"] == 0.5


def test_quantity_right_groups_come_from_the_matches():
    firm = [_l("R1", "Brick wall", "m2", 100), _l("R2", "Block wall", "m2", 50), _l("R3", "Kitchen", "item", 1)]
    ours = [_l("O1", "Brick wall front", "m2", 60), _l("O2", "Brick wall back", "m2", 55), _l("O3", "Block", "m2", 90)]
    kinds = {N._key(f): "measured" for f in firm}
    groups = F.match_groups(firm, ours, {"R1": ["O1", "O2"], "R2": ["O3"], "R3": ["O1"]}, kinds)
    assert sorted(map(str, groups)) == sorted(map(str, [{"firm": ["R1"], "ours": ["O1", "O2"]},
                                                        {"firm": ["R2"], "ours": ["O3"]}]))   # item line left out
    q = F.qty_right(firm, ours, groups, kinds)
    assert (q["qty_lines"], q["qty_right"], q["headline_qty"]) == (2, 1, 0.5)   # 115 vs 100 right; 90 vs 50 not


def test_groups_join_when_they_share_a_line():
    firm = [_l("R1", "Walls ground", "m2", 50), _l("R2", "Walls first", "m2", 50)]
    ours = [_l("O1", "All walls", "m2", 105)]
    kinds = {N._key(f): "measured" for f in firm}
    groups = F.match_groups(firm, ours, {"R1": ["O1"], "R2": ["O1"]}, kinds)
    assert len(groups) == 1 and F.qty_right(firm, ours, groups, kinds)["qty_right"] == 2


def test_second_unit_counts_only_where_we_have_none_native():
    firm = [_l("R1", "Sash windows", "nr", 6), _l("R2", "Doors", "nr", 3)]
    ours = [_l("O1", "Sash windows 1023 x 1950", "m2", 11.97) | {"also": {"nr": 6.0}},
            _l("O2", "Doors 900 x 2100", "m2", 5.67) | {"also": {"nr": 3.0}}, _l("O3", "Door sets", "nr", 1)]
    kinds = {N._key(f): "measured" for f in firm}
    groups = [{"firm": ["R1"], "ours": ["O1"]}, {"firm": ["R2"], "ours": ["O2", "O3"]}]
    q = F.qty_right(firm, ours, groups, kinds)
    assert q["qty_right"] == 1          # R1 right from the second unit; R2 compares our native nr (1), not 1 + 3
