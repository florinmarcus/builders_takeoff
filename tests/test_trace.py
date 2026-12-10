import json
import threading
import time
from pathlib import Path

from evals import grill as G
from extract import progress, trace

HOUSE = {"questions": [], "assumptions": [],
         "quantities": [{"id": "gf_ceil", "what": "GF ceilings", "unit": "m2", "value": 98.0, "refs": ["P001:d4"]}]}


def test_the_route_says_each_step_in_words_when_bt_trace_is_set(tmp_path, monkeypatch):
    out, t = tmp_path / "out", tmp_path / "job"
    out.mkdir()
    (out / "pages.json").write_text(json.dumps({"pages": [{}, {}, {}]}), encoding="utf-8")
    monkeypatch.setenv("BT_TRACE", str(t))
    progress.update(out, "J", "pages", "running")
    progress.update(out, "J")                                   # a live refresh with no change: no new line
    progress.update(out, "J", "pages", "done")
    ev = trace.events(t)
    assert [e["say"] for e in ev] == ["Opening the drawings", "Opened the drawings: 3 pages"]
    assert ev[-1]["station"] == "read" and ev[-1]["pct"] == 3


def test_no_trace_without_bt_trace(tmp_path, monkeypatch):
    monkeypatch.delenv("BT_TRACE", raising=False)
    progress.update(tmp_path, "J", "pages", "running")
    assert not list(tmp_path.glob("**/trace.jsonl"))


def test_the_customer_answers_each_question_in_the_page_word_for_word(tmp_path):
    pages = tmp_path / "pages" / "P001"
    pages.mkdir(parents=True)
    (pages / "overview.png").write_bytes(b"png")
    t = tmp_path / "job"
    t.mkdir()

    def ask(prompt, cwd):
        if "estimator: " not in prompt:
            return {"question": "Ceilings GF only, 98 m2. Whole house?", "recommended": "yes, about 200",
                    "targets": ["gf_ceil"], "round": "gap"}, 0.1
        return {"done": True, "changes": [{"replaces": "gf_ceil", "value": 120, "unit": "m2"}]}, 0.1

    def page():                                                  # the live page: answers what it is shown
        for n, text in ((1, "no, only the ground floor and the garage, 120 m2"), (2, "Yes")):
            while not any(e.get("q", {}).get("n") == n for e in trace.events(t)):
                time.sleep(0.05)
            with open(t / trace.ANSWERS, "a", encoding="utf-8") as f:
                f.write(json.dumps({"q": n, "text": text}) + "\n")

    th = threading.Thread(target=page)
    th.start()
    person = G.human(HOUSE, tmp_path / "pages", t)
    res = G.session(HOUSE, "human", ask, None, tmp_path / "pages", "", Path("."), 3, person)
    th.join(5)
    assert res["turns"][0]["answer"] == "no, only the ground floor and the garage, 120 m2"
    asked = [e for e in trace.events(t) if e.get("state") == "waiting"]
    assert asked[0]["q"]["img"] == "q1.png" and (t / "q1.png").exists()
    assert "Proceed with these 1 changes" in asked[1]["q"]["text"]
    assert res["changes"][0]["value"] == 120
