from pathlib import Path

from evals import grill as G


HOUSE = {"questions": [{"q": "Ceiling finish upstairs?"}],
         "quantities": [{"id": "gf_ceil", "what": "GF ceilings", "unit": "m2", "value": 98.0},
                        {"id": "roof", "what": "roof slope", "unit": "m2", "value": 150.0}],
         "assumptions": []}


def test_one_question_at_a_time_then_the_changes_confirmed_and_corrected():
    seen = []

    def ask(prompt, cwd):
        seen.append(prompt)
        n = prompt.count("\n  estimator: ")
        if n == 0:
            return {"q": 1, "round": "story", "question": "A two-storey house, 200 m2. Right?",
                    "recommended": "yes"}, 0.1
        if n == 1:
            return {"q": 2, "round": "gap", "question": "Ceilings GF only, 98 m2 (gf_ceil). Whole house?",
                    "recommended": "about 200", "targets": ["gf_ceil"]}, 0.1
        return {"done": True, "summary": "two-storey house",
                "changes": [{"replaces": "gf_ceil", "value": 205, "unit": "m2", "how": "Q2"},
                            {"replaces": None, "what": "loft hatch", "value": 1, "unit": "nr"}]}, 0.1

    def answer(prompt, cwd):
        if "proceed with these changes" in prompt:
            return {"confirm": True, "corrections": [{"replaces": "gf_ceil", "value": 210, "unit": "m2"}]}, 0.05
        assert prompt.count("\n1. ") == 1                               # one question per answer
        return {"answers": [{"q": 1, "answer": "yes, 210 m2", "source": "firm"}]}, 0.05

    res = G.session(HOUSE, "firm", ask, answer, None, "firm lines", Path("."))
    assert [t["round"] for t in res["turns"]] == ["story", "gap"] and res["ended"] == "done"
    assert "Q1 (story)" in seen[1] and "estimator: yes, 210 m2" in seen[2]   # each question sees the answers before it
    h = G.apply(HOUSE, res["changes"] + res["corrections"], "firm")
    q = {x["id"]: x for x in h["quantities"]}
    assert q["gf_ceil"]["value"] == 210.0 and q["gf_ceil"]["was"] == 98.0 and q["roof"]["value"] == 150.0
    assert q["GRL-firm-2"]["value"] == 1.0
    assert h["_meta"]["grill"] == {"arm": "firm", "changes": 3, "replaced": 1, "added": 1}
    assert HOUSE["quantities"][0]["value"] == 98.0


def test_the_question_cap_ends_the_grill():
    def ask(prompt, cwd):
        if "end now" in prompt:
            return {"done": True, "changes": []}, 0.0
        return {"question": "more?", "recommended": "yes"}, 0.0

    res = G.session(HOUSE, "firm", ask, lambda p, c: ({"answers": [{"answer": "no"}]}, 0.0), None, "", Path("."),
                    max_q=3)
    assert len(res["turns"]) == 3 and res["changes"] == [] and res["corrections"] == []
