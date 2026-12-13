"""W1.34 run speed: model calls side by side under a limit, and answers kept by input hash (opt-in). Same answers in,
same bytes out. Synthetic inputs only."""
import json
import threading
import time

from evals import judge_flow as F
from evals import judge_nrm as N
from extract import llm
from extract import transcribe as T


# ---- the answer cache (extract.llm.cached): keyset, house8, draft with --cache DIR

def _counting(answers):
    asked = []

    def call(prompt):
        asked.append(prompt)
        return answers.get(prompt, ""), 0.5, 12.0
    return call, asked


def test_cache_is_off_without_a_folder():
    call, _ = _counting({})
    assert llm.cached(call, "opus") is call


def test_cache_reads_back_the_same_answer_cost_and_seconds(tmp_path):
    call, asked = _counting({"q": '{"a": 1}'})
    c = llm.cached(call, "opus", tmp_path)
    assert c("q") == ('{"a": 1}', 0.5, 12.0) and len(asked) == 1
    assert c("q") == ('{"a": 1}', 0.5, 12.0) and len(asked) == 1         # same model and prompt: not asked again
    assert llm.cached(call, "opus", tmp_path)("q") == ('{"a": 1}', 0.5, 12.0) and len(asked) == 1  # a rerun
    llm.cached(call, "sonnet", tmp_path)("q")
    c("q ")
    assert len(asked) == 3                                                # another model, another prompt: asked


def test_cache_keeps_no_empty_answer(tmp_path):
    call, asked = _counting({})
    c = llm.cached(call, "opus", tmp_path)
    c("stalled")
    c("stalled")
    assert len(asked) == 2 and not list(tmp_path.rglob("*.json"))


def test_cache_key_is_the_model_and_the_prompt():
    assert llm.answer_key("opus", "x") == llm.answer_key("opus", "x") != llm.answer_key("opus", "x ")
    assert llm.answer_key("opus", "x") != llm.answer_key("sonnet", "x")


# ---- judge votes side by side: the same pieces and memo as one after another

FIRM = [{"ref": f"R{i}", "description": f"Firm item {i}", "unit": "m2", "quantity": i, "code": "2.5.1"}
        for i in range(1, 7)]
OURS = [{"ref": f"O{i}", "description": f"Our item {i}", "unit": "m2", "quantity": i, "code": "2.5.1"}
        for i in range(1, 5)]


def _judge_call(delay=0.0):
    seen, lock, live, peak = [], threading.Lock(), [0], [0]

    def call(text):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
            seen.append(text)
        time.sleep(delay)
        ps = [ln.split(" |")[0] for ln in text.splitlines() if ln.startswith("P") and " |" in ln]
        with lock:
            live[0] -= 1
        return json.dumps({"pieces": [{"piece": p, "ours": "O1" if int(p[1:]) % 2 else None} for p in ps]}), 0.01
    return call, seen, peak


def test_votes_run_side_by_side_and_give_the_same_answer(monkeypatch):
    pmap = {N._key(f): [f["description"]] for f in FIRM}
    monkeypatch.setattr(F, "CHUNK", 2)                         # 3 chunks x 3 votes = 9 calls
    monkeypatch.setattr(F, "WORKERS", 1)
    call, seen, _ = _judge_call()
    one = F.match(FIRM, OURS, pmap, call, None, votes=3)
    monkeypatch.setattr(F, "WORKERS", 4)
    call2, seen2, peak = _judge_call(delay=0.05)
    many = F.match(FIRM, OURS, pmap, call2, None, votes=3)
    assert len(seen) == len(seen2) == 9 and peak[0] > 1 and peak[0] <= 4
    assert json.dumps(one, sort_keys=True) == json.dumps(many, sort_keys=True)


# ---- transcribe --keep-same: a page read from the same input is not read again

def _page(tmp_path, ref="P001"):
    return {"ref": ref, "file": "a.pdf", "page": 1, "sha256": "abc", "render": {"tiles": ["t1", "t2"]}}


def _write(tmp_path, page, **over):
    meta = {"schema": "transcript.v1", "ref": page["ref"], "file": "a.pdf", "page": 1, "sha256": "abc",
            "prompt": T.PROMPT.name, "prompt_sha256": T.prompt_sha(), "model": "default", "cost_usd": 0.5,
            "seconds": 100.0, "tiles": 2, "error": False} | over
    (tmp_path / T.FOLDER).mkdir(exist_ok=True)
    (tmp_path / T.FOLDER / f"{page['ref']}.md").write_text(T.front_matter(meta) + "## Title block\n", encoding="utf-8")


def test_a_transcript_from_the_same_input_is_kept(tmp_path):
    page = _page(tmp_path)
    assert T.kept(tmp_path, page, None) is None
    _write(tmp_path, page)
    assert T.kept(tmp_path, page, None)["seconds"] == 100.0
    assert T.kept(tmp_path, page, "opus") is None                              # another model
    for over in ({"sha256": "other"}, {"prompt_sha256": "old"}, {"tiles": 3}, {"error": True}):
        _write(tmp_path, page, **over)
        assert T.kept(tmp_path, page, None) is None, over


def test_keep_same_asks_no_model_for_a_kept_page(tmp_path, monkeypatch, capsys):
    page = _page(tmp_path)
    _write(tmp_path, page)
    before = (tmp_path / T.FOLDER / "P001.md").read_bytes()
    monkeypatch.setattr(T, "drawing_pages", lambda out, refs=None: [page])
    monkeypatch.setattr(T, "claude_runner", lambda *a: (lambda cwd, prompt: (_ for _ in ()).throw(AssertionError)))
    assert T.main([str(tmp_path), "--keep-same"]) == 0
    assert "P001: kept" in capsys.readouterr().out
    assert (tmp_path / T.FOLDER / "P001.md").read_bytes() == before


# ---- one limit for every model call of a run (extract.slots), and a wait on a rate limit

import subprocess  # noqa: E402
import sys  # noqa: E402

from extract import slots  # noqa: E402

HOLD = """import sys, time
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from extract import slots
with slots.slot(2, Path(sys.argv[2])):
    print("in", flush=True)
    time.sleep(1.5)
"""


def test_a_slot_is_held_across_processes(tmp_path):
    root = str(__import__("pathlib").Path(__file__).resolve().parents[1])
    ps = [subprocess.Popen([sys.executable, "-c", HOLD, root, str(tmp_path)], stdout=subprocess.PIPE, text=True)
          for _ in range(2)]
    for p in ps:
        assert p.stdout.readline().strip() == "in"           # both slots taken by the two children
    t0 = time.monotonic()
    with slots.slot(2, tmp_path, poll=0.05):
        waited = time.monotonic() - t0
    for p in ps:
        p.wait()
    assert waited > 0.5                                       # a third waited for a slot to come free


def test_slots_limit_threads_too_and_none_means_no_limit(tmp_path, monkeypatch):
    monkeypatch.delenv(slots.ENV_N, raising=False)
    with slots.slot() as s:
        assert s is None
    live, peak, lock = [0], [0], threading.Lock()

    def work(_):
        with slots.slot(3, tmp_path, poll=0.01):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.05)
            with lock:
                live[0] -= 1
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(10) as ex:
        list(ex.map(work, range(20)))
    assert peak[0] == 3


def _done(stdout="", stderr="", code=0):
    return subprocess.CompletedProcess([], code, stdout, stderr)


def test_only_an_error_answer_is_read_for_a_rate_limit():
    assert slots.limited(_done(json.dumps({"is_error": True, "result": "API Error: 429 rate_limit_error"})))
    assert slots.limited(_done(json.dumps({"is_error": True, "result": "Overloaded"})))
    assert slots.limited(_done("", "Error: 529 overloaded", 1))
    assert not slots.limited(_done(json.dumps({"is_error": False, "result": "wall 429 mm, rate limit sign"})))
    assert not slots.limited(_done(json.dumps({"is_error": True, "result": "budget exceeded"})))


def test_a_rate_limited_call_is_asked_again_after_a_wait(monkeypatch):
    answers = [_done(json.dumps({"is_error": True, "result": "429 rate limit"})), _done(json.dumps({"result": "ok"}))]
    monkeypatch.setattr(slots.subprocess, "run", lambda *a, **k: answers.pop(0))
    waits = []
    p = slots.run(["claude"], "q", 10, sleep=waits.append)
    assert json.loads(p.stdout)["result"] == "ok" and waits == [30]
    monkeypatch.setattr(slots.subprocess, "run", lambda *a, **k: _done(json.dumps({"is_error": True, "result": "429"})))
    waits.clear()
    assert json.loads(slots.run(["claude"], "q", 10, backoff=(1, 2), sleep=waits.append).stdout)["is_error"]
    assert waits == [1, 2]                                      # gives up after the last wait, answer as it came


# ---- the rung runner (extract.rung)

from extract import rung  # noqa: E402


def _t(i, needs=(), lock=None, phases=((1.0,),)):
    return {"id": i, "cmd": [], "needs": list(needs), "lock": lock, "mock": {"phases": [list(p) for p in phases]}}


def test_rung_starts_each_step_when_its_needs_are_done(tmp_path):
    plan = [_t("house:A:d1", phases=((2.0,),)), _t("house:A:d2", phases=((4.0,),)),
            _t("draft:A:d1", ["house:A:d1"]), _t("draft:A:d2", ["house:A:d2"]),
            _t("judge:A:d1", ["draft:A:d1"], lock="memo:A", phases=((3.0,),)),
            _t("judge:A:d2", ["draft:A:d2"], lock="memo:A", phases=((3.0,),))]
    rep = rung.run(plan, tmp_path, limit=8, mock=True, scale=0.1)
    t = rep["tasks"]
    assert t["house:A:d2"]["start"] < t["house:A:d1"]["end"]          # both houses at once
    assert t["judge:A:d1"]["start"] < t["house:A:d2"]["end"]          # judge d1 overlaps house d2
    assert t["judge:A:d2"]["start"] >= t["judge:A:d1"]["end"] - 0.5   # one memo: d1 then d2
    assert t["judge:A:d2"]["start"] >= t["draft:A:d2"]["end"] - 0.5
    assert json.loads((tmp_path / "rung-log.json").read_text())["wall"] == rep["wall"]


def _peak(monkeypatch):
    live, peak, lock, real = [0], [0], threading.Lock(), slots.slot

    @__import__("contextlib").contextmanager
    def counted(*a, **k):
        with real(*a, **k) as s:
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            try:
                yield s
            finally:
                with lock:
                    live[0] -= 1
    monkeypatch.setattr(slots, "slot", counted)
    return peak


def test_rung_holds_the_whole_rung_to_its_call_limit(tmp_path, monkeypatch):
    plan = [_t(f"house:{j}", phases=((1.0, 1.0, 1.0),)) for j in "ABCD"]      # 12 calls
    peak = _peak(monkeypatch)
    rung.run(plan, tmp_path / "a", limit=3, mock=True, scale=0.1)
    assert peak[0] == 3
    peak[0] = 0
    rung.run(plan, tmp_path / "b", limit=12, mock=True, scale=0.5)
    assert peak[0] > 3


def test_rung_skips_what_needs_a_failed_step_and_runs_real_commands(tmp_path):
    ok = [sys.executable, "-c", "import os; print(os.environ['BT_CALL_SLOTS'])"]
    plan = [{"id": "a", "cmd": ok, "log": str(tmp_path / "a.log")},
            {"id": "b", "cmd": [sys.executable, "-c", "raise SystemExit(3)"]},
            {"id": "c", "cmd": ok, "needs": ["b"]}, {"id": "d", "cmd": ok, "needs": ["a"]}]
    rep = rung.run(plan, tmp_path / "out", limit=5)
    assert [rep["tasks"][i].get("exit") for i in "abd"] == [0, 3, 0]
    assert rep["tasks"]["c"] == {"exit": None, "state": "skipped"}
    assert (tmp_path / "a.log").read_text().strip() == "5"


def test_rung_plan_needs_come_first():
    assert rung.check([_t("b", ["a"]), _t("a")]) == ["b: needs a, which is not before it"]
    assert rung.check([_t("a"), _t("a")]) == ["a: twice"]
