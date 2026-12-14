"""W1.50, P164: the route end to end, scan to review file (extract/route.py; extract.md, "The route end to end").

Tech golden L3 and L3B replays (no model, no firm data): the stored scan (pages.json, transcripts) and the model's
answers by prompt hash go through `route.main`. Each stage runs in this process in place of its own process (the
route's `_run`), so the recorded answers stand in for the model. Three cases: a box house to a review file; a key set
with test 1 misses nobody accepted stops before the house with the misses as questions; a refused house stops before
the draft with its problems as questions.
"""
import copy
import json
from pathlib import Path

import pytest

from extract import draft, fillcheck, house8, keyset, llm, progress, review_file, route, route_stops, trace
from tests.tech_golden.l3 import run as R

pytestmark = [pytest.mark.techgolden]

MAINS = {"extract.keyset": keyset.main, "extract.house8": house8.main, "extract.draft": draft.main,
         "extract.review_file": review_file.main}


def _route(tmp_path, monkeypatch, job: str, run: str = "run-1", accept: bool = True,
           trace_to: Path | None = None, mains: dict | None = None) -> tuple[int, Path, list[str]]:
    """route.main on a stored tech golden run: the scan's outputs are the stored ones (the scan steps are
    tests/test_tech_golden_l2_specs.py's); every
    house route stage's main runs in this process on the recorded answers. Returns (exit, OUT, the stages run)."""
    case = R.CASES[job]
    fx = case.fixtures / run
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    for f in (fx / "transcripts").iterdir():
        (out / "transcripts" / f.name).write_bytes(f.read_bytes())
    (out / "pages.json").write_bytes((fx / "pages.json").read_bytes())
    model = R.Model(json.loads((fx / "answers.json").read_text(encoding="utf-8")), live=False)
    monkeypatch.setattr(llm, "claude_call", model.factory)
    monkeypatch.setattr(draft, "claude_call", model.factory)
    monkeypatch.setattr(llm, "claude_model", model.typed)
    ran, use = [], MAINS | (mains or {})

    def run_here(name, args, log, o, j, total=None):
        progress.update(o, j, name, "running", total)
        ran.append(args[0])
        code = use[args[0]](args[1:]) if args[0] in use else 0      # a scan step: its output is there
        progress.update(o, j, name, "failed" if code else "done")
        return code
    monkeypatch.setattr(route, "_run", run_here)
    monkeypatch.setattr(route, "scan", lambda a, log: ([], []))   # the scan's outputs are the stored ones
    if trace_to:
        monkeypatch.setenv("BT_TRACE", str(trace_to))
    else:
        monkeypatch.delenv("BT_TRACE", raising=False)
    more = ["--accept-test1", str(fx / R.ACCEPT)] if accept else []
    code = route.main([str(tmp_path / "job"), "--out", str(out), "--run", str(tmp_path / "run"), "--job", job, *more])
    return code, out, ran


HOUSE_ROUTE = ["extract.keyset", "extract.house8", "extract.draft", "extract.review_file"]


@pytest.mark.parametrize("job", ["T-L3", "T-L3B"])
def test_route_runs_a_box_house_to_a_review_file(tmp_path, monkeypatch, job):
    code, out, ran = _route(tmp_path, monkeypatch, job, trace_to=tmp_path / "trace")
    stop = out / route_stops.FILE
    assert code == 0, stop.read_text(encoding="utf-8") if stop.exists() else ""
    assert [m for m in ran if m in MAINS] == HOUSE_ROUTE
    doc = json.loads((out / "review" / "review.v1.json").read_text(encoding="utf-8"))
    from takeoff.review import validate
    assert validate(doc) == []
    lines = [ln for s in doc["sections"] for ln in s["lines"]]
    assert lines and all(ln.get("source", {}).get("drawing") or ln.get("questions") for ln in lines)
    assert not (out / route_stops.FILE).exists()
    said = [e["say"] for e in trace.events(tmp_path / "trace")]
    assert any(s.startswith("Listed the work the drawings show") for s in said)
    assert any(s.startswith("Review file ready:") for s in said)
    steps = json.loads((out / progress.FILE).read_text(encoding="utf-8"))["steps"]
    assert all(steps[s] == "done" for s in ("keyset", "test1", "house", "draft", "review"))
    # resumable: a rerun finds every stage's valid output and runs nothing again
    code2, _, ran2 = _route_again(tmp_path, monkeypatch, out, job)
    assert code2 == 0 and [m for m in ran2 if m in MAINS] == []


def _route_again(tmp_path, monkeypatch, out, job):
    ran = []

    def run_here(name, args, log, o, j, total=None):
        ran.append(args[0])
        return MAINS[args[0]](args[1:]) if args[0] in MAINS else 0
    monkeypatch.setattr(route, "_run", run_here)
    fx = R.CASES[job].fixtures / "run-1"
    code = route.main([str(tmp_path / "job"), "--out", str(out), "--run", str(tmp_path / "run"), "--job", job,
                       "--accept-test1", str(fx / R.ACCEPT)])
    return code, out, ran


def test_route_stops_before_the_house_on_test1_misses_nobody_accepted(tmp_path, monkeypatch):
    """Fail early: no accept file, so the stored key set's test 1 misses stop the run with exit 4 before any house
    call; each miss is a question in route.stopped.json and in the live page's trace, word for word."""
    code, out, ran = _route(tmp_path, monkeypatch, "T-L3B", accept=False, trace_to=tmp_path / "trace")
    assert code == fillcheck.REFUSED == 4
    assert [m for m in ran if m in MAINS] == ["extract.keyset"]
    misses = json.loads((R.CASES["T-L3B"].fixtures / "run-1" / R.ACCEPT).read_text(encoding="utf-8"))["misses"]
    stopped = json.loads((out / route_stops.FILE).read_text(encoding="utf-8"))
    assert stopped["stage"] == "test1" and stopped["exit"] == 4
    assert len(stopped["questions"]) == len(misses)
    assert all(m in q for m, q in zip(misses, stopped["questions"]))
    assert not list((out / "house8").glob("*/house.json"))
    assert list((out / "house8").glob(f"*/{fillcheck.REFUSED_FILE}"))
    last = trace.events(tmp_path / "trace")[-1]
    assert last["state"] == "stopped" and last["station"] == "house" and last["questions"] == stopped["questions"]
    assert not (out / "review").exists()


def test_route_stops_before_the_draft_when_the_house_is_refused(tmp_path, monkeypatch):
    """A house that lost a group (group 8.4's answers taken away, as tech golden L3B's lost-group case) is refused at
    the house (exit 2, house.failed.json); the route stops before the draft with the house's problems as questions."""
    from extract.measurement import validate_house
    build = house8.build

    def lost_group(out, ks_path, dic, call, **kw):
        h = build(out, ks_path, dic, call, **kw)
        ks = json.loads(Path(ks_path).read_text(encoding="utf-8"))
        nodes = keyset.dict_nodes(dic)
        sketch = {e["id"] for e in ks["entries"] if (nodes.get(e["node"]) or {}).get("group") == "8.4"}
        h = copy.deepcopy(h)
        for k in ("results", "quantities", "questions"):
            h[k] = [x for x in h.get(k) or [] if x.get("entry") not in sketch]
        h["_meta"]["problems"] = validate_house(ks, h, nodes, dic["enums"])
        return h
    monkeypatch.setattr(house8, "build", lost_group)
    code, out, ran = _route(tmp_path, monkeypatch, "T-L3B")
    assert code == 2
    assert [m for m in ran if m in MAINS] == ["extract.keyset", "extract.house8"]
    stopped = json.loads((out / route_stops.FILE).read_text(encoding="utf-8"))
    assert stopped["stage"] == "house" and stopped["exit"] == 2
    assert any("NRM group 8.4 lost:" in q for q in stopped["questions"])
    assert list((out / "house8").glob("*/house.failed.json")) and not list((out / "house8").glob("*/house.json"))
    assert not (out / "draft13").exists() and not (out / "review").exists()


def test_older_route_tail_is_still_there_for_the_grill(tmp_path, monkeypatch):
    """--older keeps the whole house and draft v5 (evals.live and the grill read OUT/house.json, OUT/draft.json)."""
    out = tmp_path / "out"
    out.mkdir()
    (out / "pages.json").write_text('{"pages": []}', encoding="utf-8")
    (out / "scrapbook.json").write_text('{"entries": []}', encoding="utf-8")
    (out / "specs.json").write_text('{"items": []}', encoding="utf-8")
    ran = []

    def step(name, args, log, o, j, total=None):
        ran.append(args[0])
        if args[0] == "extract.draft":
            (out / "draft.json").write_text("{}", encoding="utf-8")
        return 0
    monkeypatch.setattr(route, "_run", step)
    monkeypatch.setattr(route, "spec_pages_unsent", lambda o: False)
    assert route.main([str(tmp_path / "job"), "--out", str(out), "--run", str(tmp_path / "run"), "--job", "T",
                       "--older"]) == 0
    assert ran == ["extract.house", "extract.draft"] and (tmp_path / "run" / "T" / "draft.json").exists()


def test_test1_questions_name_each_miss_and_a_test1_that_could_not_run():
    assert route_stops.test1_questions({"unaccepted": ["storey ff: no floor finish"]})[0].startswith(
        "Test 1: storey ff: no floor finish. Is this work on the job?")
    assert "could not run" in route_stops.test1_questions({"error": "no pages.json", "unaccepted": []})[0]


def _stopped(out: Path) -> dict:
    return json.loads((out / route_stops.FILE).read_text(encoding="utf-8"))


@pytest.mark.parametrize("exit_code,want", [(2, route_stops.KEYSET_FAILED), (3, route_stops.MODEL_ANSWER)])
def test_route_stops_when_the_key_set_is_not_frozen(tmp_path, monkeypatch, exit_code, want):
    """The key set's checks failed (exit 2, problems.json) or a model answer stayed wrong (3): no keyset.json, the
    route stops with 5 or 3 before test 1, the problems as questions, no house folder."""
    def failed(argv):
        folder = keyset.run_folder(Path(argv[0]), json.loads(keyset.DICTIONARY.read_text(encoding="utf-8")),
                                   Path(argv[argv.index("--prompt") + 1]))
        folder.mkdir(parents=True)
        (folder / "problems.json").write_text('["e3: node not in the dictionary"]', encoding="utf-8")
        return exit_code
    code, out, ran = _route(tmp_path, monkeypatch, "T-L3", mains={"extract.keyset": failed})
    assert code == want
    st = _stopped(out)
    assert st["stage"] == "keyset" and st["exit"] == want
    assert st["questions"] == ["The list of work failed a check: e3: node not in the dictionary."]
    assert [m for m in ran if m in MAINS] == ["extract.keyset"] and not (out / "house8").exists()


def test_route_stops_when_the_key_set_step_writes_no_key_set(tmp_path, monkeypatch):
    """Exit 0 but no keyset.json is still a stop, never a pass."""
    code, out, _ = _route(tmp_path, monkeypatch, "T-L3", mains={"extract.keyset": lambda argv: 0})
    assert code == route_stops.KEYSET_FAILED and _stopped(out)["stage"] == "keyset"
    assert "wrote no problems.json" in _stopped(out)["questions"][0]


def test_route_stops_when_the_draft_fails_its_key_check(tmp_path, monkeypatch):
    """A draft whose key check failed (draft exit 2, draft.json still written) stops with 6; the questions name the
    key check's lists; no review file."""
    def bad_draft(argv):
        assert draft.main(argv) == 0
        f = Path(argv[0]) / "draft13" / "draft.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        d["key_check"] |= {"ok": False, "twice": ["e4"]}
        f.write_text(json.dumps(d), encoding="utf-8")
        return 2
    code, out, ran = _route(tmp_path, monkeypatch, "T-L3", mains={"extract.draft": bad_draft})
    assert code == route_stops.DRAFT_FAILED == 6
    st = _stopped(out)
    assert st["stage"] == "draft" and st["questions"] == ["The draft's key check: twice ['e4']."]
    assert "extract.review_file" not in ran and not (out / "review").exists()


def test_a_draft_is_current_only_for_its_own_house_with_its_key_check_passed(tmp_path):
    house = tmp_path / "house.json"
    house.write_text('{"a": 1}', encoding="utf-8")
    d = tmp_path / "draft.json"
    good = {"inputs": {"house_sha256": route._sha(house)}, "key_check": {"ok": True}}
    assert not route.draft_is_current(d, house)                                       # no draft
    d.write_text(json.dumps(good), encoding="utf-8")
    assert route.draft_is_current(d, house)
    d.write_text(json.dumps(good | {"key_check": {"ok": False}}), encoding="utf-8")
    assert not route.draft_is_current(d, house)                                       # its key check failed
    d.write_text(json.dumps(good | {"inputs": {"house_sha256": "0" * 64}}), encoding="utf-8")
    assert not route.draft_is_current(d, house)                                       # made from another house


def test_route_redrafts_when_the_house_changed(tmp_path, monkeypatch):
    """A draft made from an older house is drafted again; the review file then is older than the draft, and is
    never overwritten: stop 7."""
    code, out, _ = _route(tmp_path, monkeypatch, "T-L3")
    assert code == 0
    review = out / "review" / "review.v1.json"
    before = review.read_bytes()
    f = out / "draft13" / "draft.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["inputs"]["house_sha256"] = "0" * 64
    f.write_text(json.dumps(d), encoding="utf-8")
    import os
    os.utime(review, (1, 1))
    code2, _, ran2 = _route_again(tmp_path, monkeypatch, out, "T-L3")
    assert ran2 == ["extract.draft"] and code2 == route_stops.REVIEW_FAILED == 7
    st = _stopped(out)
    assert st["stage"] == "review" and "never overwritten" in st["questions"][0]
    assert review.read_bytes() == before


def test_route_stops_when_the_review_file_is_refused(tmp_path, monkeypatch):
    code, out, ran = _route(tmp_path, monkeypatch, "T-L3", mains={"extract.review_file": lambda argv: 2})
    assert code == route_stops.REVIEW_FAILED and ran[-1] == "extract.review_file"
    st = _stopped(out)
    assert st["stage"] == "review" and "failed its check" in st["questions"][0]
