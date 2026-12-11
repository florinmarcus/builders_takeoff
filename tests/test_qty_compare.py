"""McNemar on quantity right: firm lines sharing a group are one cluster, and a side counts only stable rights."""
from evals import qty_compare as Q


def _d(groups):
    return {"qty_groups": groups}


def test_clusters_join_lines_grouped_together_in_any_draft():
    a = _d([{"firm": ["R1", "R2"], "ours": ["O1"], "right": []}])
    b = _d([{"firm": ["R3"], "ours": ["O2"], "right": ["R3"]}])
    cl = Q.clusters({"R1", "R2", "R3", "R4"}, [a, b])
    assert sorted(sorted(c) for c in cl) == [["R1", "R2"], ["R3"], ["R4"]]


def test_a_side_counts_a_cluster_right_only_when_every_draft_has_it_all_right():
    cl = [{"R1", "R2"}, {"R3"}]
    d1 = _d([{"firm": ["R1", "R2"], "ours": [], "right": ["R1", "R2"]}, {"firm": ["R3"], "ours": [], "right": ["R3"]}])
    d2 = _d([{"firm": ["R1", "R2"], "ours": [], "right": ["R1"]}, {"firm": ["R3"], "ours": [], "right": ["R3"]}])
    assert Q.side_right(cl, [d1, d2]) == [False, True]
