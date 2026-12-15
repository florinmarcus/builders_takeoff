"""Golden bug W1.69 (tech-golden.md, golden bug register; ADR 0066): a rebuild rule adds a twin and nothing freezes.
F-007 (3 of 4 inventories): the key set listed the consumer unit on mains_dist.consumer_unit_nr (5.8.1); rebuild rule
rung5 or legend25 then added power.consumer_unit_nr (5.8.2) from the services legend. `build` resolves twins
(W1.63) before its check; `rebuild` did not: the twin check failed, exit 2, not frozen, and the legend items stayed
on the catch-all 5.8.other, which the house never measures. Invented job T-L2 only (a legend row added): no firm's
text, no model.
"""
import json

import pytest

from extract import keyset as KS
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]


def _run(tmp, rules):
    """T-L2 with a sixth legend row, Consumer unit, held with the fused spur on the catch-all; the consumer unit also
    listed on its 5.8.1 node, as the F-007 key sets did. Built, frozen, then the rules through `rebuild`."""
    out = T.scan(tmp)
    p = out / "transcripts" / "P005.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        '["S5", "Fused spur"]]', '["S5", "Fused spur"], ["S6", "Consumer unit"]]'), encoding="utf-8")

    def edit(a):
        a["entries"].append(T.entry(["e21", "mains_dist.consumer_unit_nr", ["gf"], "plan_label", "P005",
                                     "Consumer unit", []]))
        next(e for e in a["entries"] if e["id"] == "e20")["rows"] = ["sch2.r5", "sch2.r6"]
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0,
                            prompt=KS.PROMPT_V1)
    f = KS.freeze(KS.run_folder(out, T.DIC, KS.PROMPT_V1), ks, probs)
    for rule in rules:
        assert KS.rebuild(out, f.parent, T.DIC, rule) == 0, rule              # old code: 2, the twin check
    return json.loads(f.read_text(encoding="utf-8")), f


def _cus(ks):
    return sorted((e["node"], e["outcome"], e.get("counted_in")) for e in ks["entries"]
                  if e["node"].endswith("consumer_unit_nr"))


@pytest.mark.parametrize("rules", [("rung5",), ("legend25",)])
def test_w169_a_rebuild_resolves_the_twin_it_adds_and_freezes(tmp_path, rules):
    ks, f = _run(tmp_path, rules)
    assert KS.verify(f) and ks["version"] == 2
    assert _cus(ks) == [("mains_dist.consumer_unit_nr", "listed", None),
                        ("power.consumer_unit_nr", "question", "e21")]
    twin = next(e["id"] for e in ks["entries"] if e["node"] == "power.consumer_unit_nr")
    assert twin in json.loads((f.parent / "changelog.json").read_text(encoding="utf-8"))[-1]["entries"]
    assert KS.twins(ks, T.DIC) == []


@pytest.mark.parametrize("rules", [("rung5", "lumps"), ("rung5", "legend25"), ("legend25",)])
def test_w169_the_legend_items_leave_the_catch_all(tmp_path, rules):
    """Every legend row on the catch-all has its own entry (the consumer unit through its twin): the catch-all is
    counted in them, so its rows are not left on a node the house never measures."""
    ks, _ = _run(tmp_path, rules)
    e20 = next(e for e in ks["entries"] if e["id"] == "e20")
    assert e20["node"] == "5.8.other" and e20["outcome"] == "question" and e20.get("counted_in")
    assert [e["node"] for e in ks["entries"] if e["outcome"] == "listed"
            and e["node"].endswith(("consumer_unit_nr", "fused_spur_nr"))] == ["mains_dist.consumer_unit_nr",
                                                                               "power.fused_spur_nr"]


def test_w169_the_specs_pass_counts_a_new_twin_in_not_out(tmp_path):
    """Rule `specs`: the cached pass adds the board on 5.8.2 from a spec item. It is counted in the listed 5.8.1
    entry (a question naming it), not dropped by the twin check (old code: left out, logged in `dropped`)."""
    ks, f = _run(tmp_path, ())
    new = T.entry(["s1", "power.consumer_unit_nr", ["gf"], "spec_item", "P005", "Consumer unit", []])
    (f.parent / "pass-specs.json").write_text(json.dumps({"answers": [{"entries": [new], "questions": []}]}),
                                              encoding="utf-8")
    assert KS.rebuild(f.parent.parent.parent, f.parent, T.DIC, "specs") == 0
    ks = json.loads(f.read_text(encoding="utf-8"))
    assert _cus(ks) == [("mains_dist.consumer_unit_nr", "listed", None),
                        ("power.consumer_unit_nr", "question", "e21")]
    assert json.loads((f.parent / "pass-specs.json").read_text(encoding="utf-8"))["dropped"] == []
