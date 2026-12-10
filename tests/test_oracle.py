from evals import oracle as O


def test_answers_become_house_quantities_and_assumptions_and_leave_the_question_list():
    house = {"questions": [{"q": "Living room size?", "refs": ["P003:r1"]},
                           {"q": "Roof pitch?", "refs": ["P006"]},
                           {"q": "Paint spec?", "refs": []}],
             "quantities": [{"id": "gf_gia", "value": 100.0}], "assumptions": []}
    answers = [{"q": 1, "answer": "about 32 m2", "source": "drawing",
                "quantities": [{"what": "living room floor", "unit": "m2", "value": 32, "storey": "GF", "how": "P003"}]},
               {"q": 2, "answer": "45 degrees, typical", "source": "practice", "quantities": []},
               {"q": 3, "answer": "cannot tell", "source": "none", "quantities": []},
               {"q": 9, "answer": "out of range", "source": "drawing"}]
    h = O.merge(house, answers, "expert")
    added = [q for q in h["quantities"] if q["id"].startswith("ANS-")]
    assert [q["id"] for q in added] == ["ANS-expert-1-1"] and added[0]["value"] == 32.0
    assert "assumed by simulator" in added[0]["basis"] and added[0]["refs"] == ["ANSWER"]
    assert [x["id"] for x in h["assumptions"]] == ["ANS-expert-1", "ANS-expert-2"]
    assert [q["q"] for q in h["questions"]] == ["Paint spec?"]                 # "cannot tell" stays a question
    assert h["_meta"]["oracle"] == {"arm": "expert", "asked": 3, "answered": 2, "quantities_added": 1}
    assert house["questions"][0]["q"] == "Living room size?" and len(house["quantities"]) == 1   # input untouched


def test_sheets_of_a_question():
    assert O.sheets_of({"refs": ["P003:s1/r1", "P001:p2", "a2", "P003"]}) == ["P001", "P003"]
