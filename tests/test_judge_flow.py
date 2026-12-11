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


def test_ours_split_finishes_an_item_from_unclaimed_lines_only():
    firm = [_l("R1", "Screed", "m2", 400), _l("R2", "Tiles", "m2", 50)]
    ours = [_l("O1", "65 screed on insulation, ground floor", "m2", 280),
            _l("O2", "65 screed on resilient layer, upper floor", "m2", 130),      # same item, nobody matched it
            _l("O3", "65 screed to plant room", "item", 1),                        # other unit: stays out
            _l("O4", "Provisional sum: 65 screed to lobby", "m2", 30),             # provisional: stays out
            _l("O5", "Floor tiles to WC", "m2", 50)]
    kinds = {N._key(f): "measured" for f in firm}
    got = {"R1": ["O1"], "R2": ["O5"]}
    assert F.qty_right(firm, ours, F.match_groups(firm, ours, got, kinds), kinds)["qty_right"] == 1    # 280 vs 400
    groups = F.match_groups(firm, ours, got, kinds, ("ours_split",))
    assert {"firm": ["R1"], "ours": ["O1", "O2"]} in groups
    assert F.qty_right(firm, ours, groups, kinds, ("ours_split",))["qty_right"] == 2                    # 410 vs 400


def test_ours_split_skips_a_line_that_fits_two_items():
    firm = [_l("R1", "Screed GF", "m2", 100), _l("R2", "Screed FF", "m2", 100)]
    ours = [_l("O1", "65 screed GF", "m2", 100), _l("O2", "65 screed FF", "m2", 100), _l("O3", "65 screed SF", "m2", 90)]
    kinds = {N._key(f): "measured" for f in firm}
    groups = F.match_groups(firm, ours, {"R1": ["O1"], "R2": ["O2"]}, kinds, ("ours_split",))
    assert all("O3" not in g["ours"] for g in groups)


def test_firm_split_adds_his_unmatched_line_to_the_total_but_never_scores_it():
    firm = [_l("R1", "Single doors", "nr", 25, "2.8.1"), _l("R2", "Double doors", "nr", 7, "2.8.1")]
    ours = [_l("O1", "Internal door set, single", "nr", 35, "2.8.1")]
    kinds = {N._key(f): "measured" for f in firm}
    got = {"R1": ["O1"], "R2": [None]}
    assert F.qty_right(firm, ours, F.match_groups(firm, ours, got, kinds), kinds)["qty_right"] == 0     # 35 vs 25
    groups = F.match_groups(firm, ours, got, kinds, ("firm_split",))
    assert {"firm": ["R1"], "ours": ["O1"], "firm_extra": ["R2"]} in groups
    q = F.qty_right(firm, ours, groups, kinds, ("firm_split",))
    assert q["qty_right"] == 1 and q["qty_lines"] == 2                                                   # 35 vs 32; R2 not right


def test_layers_count_a_repeated_area_once_but_not_a_repeated_count():
    firm = [_l("R1", "Linings", "m2", 200), _l("R2", "Plastering", "m2", 200),
            _l("R3", "Sockets GF", "nr", 10), _l("R4", "Sockets FF", "nr", 10)]
    ours = [_l("O1", "Board and skim", "m2", 190), _l("O2", "Sockets", "nr", 20)]
    kinds = {N._key(f): "measured" for f in firm}
    groups = F.match_groups(firm, ours, {"R1": ["O1"], "R2": ["O1"], "R3": ["O2"], "R4": ["O2"]}, kinds)
    assert F.qty_right(firm, ours, groups, kinds)["qty_right"] == 2                    # 190 vs 400 wrong; 20 vs 20
    assert F.qty_right(firm, ours, groups, kinds, ("layers",))["qty_right"] == 4       # 190 vs 200
