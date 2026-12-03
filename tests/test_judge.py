"""P107: the judge pairs firm lines with ours by meaning. A fake call stands in for Claude."""
import json

import pytest

from evals import judge as J

FIRM = [{"ref": "R1", "description": "12.5mm plasterboard on dabs", "unit": "m2", "quantity": 100},
        {"ref": "R2", "description": "Bath, hot and cold feeds", "unit": "nr", "quantity": 4},
        {"ref": "R3", "description": "Mortar plasticiser 5 litres", "unit": "nr", "quantity": 5}]
OURS = [{"ref": "5.1", "description": "Dry lining to external walls", "unit": "m2", "quantity": 90},
        {"ref": "11.2", "description": "Bathroom suites: WC, basin, bath", "unit": "nr", "quantity": 4}]
GOOD = {"verdicts": [{"firm": "F1", "ours": "O1", "kind": "same"}, {"firm": "F2", "ours": "O2", "kind": "within"},
                     {"firm": "F3", "ours": None, "kind": "none"}]}


def fake(answers):
    sent = []

    def call(text):
        sent.append(text)
        a = answers.pop(0)
        return (a if isinstance(a, str) else json.dumps(a)), 0.1
    call.sent = sent
    return call


def test_render_uses_tags_not_refs():
    text = J.render(FIRM, OURS, 0)
    assert "F1 | m2 | 12.5mm plasterboard on dabs" in text and "O2 | nr | Bathroom suites" in text
    assert "R1" not in text.split("FIRM (")[1] and "5.1" not in text.split("OURS (")[1].split("\n", 1)[1]


def test_judge_maps_back_and_summarises():
    res = J.judge(FIRM, OURS, fake([GOOD]))
    assert res["verdicts"][0] == {"ours": 0, "kind": "same"}
    assert res["verdicts"][1] == {"ours": 1, "kind": "within"}
    assert res["verdicts"][2] == {"ours": None, "kind": "none"}
    s = J.summary(res, 3)
    assert (s["same"], s["within"], s["unjudged"]) == (1, 1, 0)
    assert s["same_share"] == pytest.approx(1 / 3, abs=1e-3)
    assert s["same_or_within_share"] == pytest.approx(2 / 3, abs=1e-3)


def test_bad_refs_and_kinds_count_as_none_and_missing_is_unjudged():
    ans = {"verdicts": [{"firm": "F1", "ours": "O9", "kind": "same"}, {"firm": "F2", "ours": "O1", "kind": "maybe"},
                        {"firm": "F7", "ours": "O1", "kind": "same"}]}
    res = J.judge(FIRM, OURS, fake([ans]))
    assert res["verdicts"][0]["kind"] == "none" and res["verdicts"][1]["kind"] == "none"
    assert 2 not in res["verdicts"] and res["unjudged"] == 1


def test_garbled_answer_is_retried_once_then_unjudged():
    res = J.judge(FIRM, OURS, fake(["sorry, no", "```json\n" + json.dumps(GOOD) + "\n```"]))
    assert res["calls"] == 2 and res["unjudged"] == 0
    res = J.judge(FIRM, OURS, fake(["no", "still no"]))
    assert res["calls"] == 2 and res["unjudged"] == 3


def test_batches_number_firm_lines_on():
    call = fake([{"verdicts": [{"firm": "F1", "ours": "O1", "kind": "same"},
                               {"firm": "F2", "ours": None, "kind": "none"}]},
                 {"verdicts": [{"firm": "F3", "ours": "O2", "kind": "same"}]}])
    res = J.judge(FIRM, OURS, call, chunk=2)
    assert res["calls"] == 2 and "F3 | nr | Mortar" in call.sent[1]
    assert res["verdicts"][2] == {"ours": 1, "kind": "same"}


def test_no_lines_of_ours_is_all_none_without_a_call():
    res = J.judge(FIRM, [], fake([]))
    assert res["calls"] == 0 and all(v["kind"] == "none" for v in res["verdicts"].values())


def test_markdown_has_counts_only():
    rep = {"prompt_sha256": "a" * 64, "jobs": {"F-001": {"loop": J.summary(J.judge(FIRM, OURS, fake([GOOD])), 3)
                                                          | {"ours_lines": 2, "seconds": 1.0}}}}
    md = J.to_markdown(rep)
    assert "| F-001 | loop | 3 | 2 | 33% | 67% | 0 |" in md
    assert "plasterboard" not in md and "Bathroom" not in md
