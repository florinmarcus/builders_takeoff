"""Golden bug W1.83 (tech-golden.md, golden bug register; ADR 0066), cause K27: a rule counts the kept twin in itself.
Real inventory shape: the consumer unit listed on mains_dist.consumer_unit_nr (5.8.1) holding the services legend
row, its twin power.consumer_unit_nr (5.8.2, from the legend) a question counted in it (W1.69). Rule `lumps` (alone or
inside `legend25`) mapped the twin's legend row to the kept entry through counted_in, then retired the kept entry
"counted in" itself: the rebuild's check refused both (exit 2, not frozen). Invented job T-L2 only (a legend row
added): no firm's text, no model.
"""
import json

import pytest

from extract import keyset as KS
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]


def _frozen_with_twin(tmp):
    """T-L2 with a sixth legend row, Consumer unit, on the 5.8.1 entry's rows; rung5 adds the 5.8.2 twin from the
    legend and resolves it (W1.69): the frozen v2 holds the twin counted in the 5.8.1 entry, as the real one did."""
    out = T.scan(tmp)
    p = out / "transcripts" / "P005.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        '["S5", "Fused spur"]]', '["S5", "Fused spur"], ["S6", "Consumer unit"]]'), encoding="utf-8")

    def edit(a):
        a["entries"].append(T.entry(["e21", "mains_dist.consumer_unit_nr", ["gf"], "plan_label", "P005",
                                     "Consumer unit", ["sch2.r6"]]))
        next(e for e in a["entries"] if e["id"] == "e20")["rows"] = ["sch2.r5"]
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0,
                            prompt=KS.PROMPT_V1)
    f = KS.freeze(KS.run_folder(out, T.DIC, KS.PROMPT_V1), ks, probs)
    assert KS.rebuild(out, f.parent, T.DIC, "rung5") == 0
    return out, f


@pytest.mark.parametrize("rule", ["lumps", "legend25"])
def test_w183_a_rule_never_counts_the_kept_twin_in_itself(tmp_path, rule):
    out, f = _frozen_with_twin(tmp_path)
    assert KS.rebuild(out, f.parent, T.DIC, rule) == 0                      # old code: 2, counted_in itself
    ks = json.loads(f.read_text(encoding="utf-8"))
    assert KS.verify(f) and ks["version"] == 3
    cus = sorted((e["node"], e["outcome"], e.get("counted_in")) for e in ks["entries"]
                 if e["node"].endswith("consumer_unit_nr"))
    assert cus == [("mains_dist.consumer_unit_nr", "listed", None), ("power.consumer_unit_nr", "question", "e21")]
    assert all(e.get("counted_in") != e["id"] for e in ks["entries"])
