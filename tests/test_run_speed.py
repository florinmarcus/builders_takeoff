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
