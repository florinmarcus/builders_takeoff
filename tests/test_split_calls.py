"""P144: the key set and house frame calls split into small stateless calls run at once, joined by plain code.
Made-up job, dictionary and answers (a fake model answers by mode): no firm's text, no model."""
import copy
import json
import re
import subprocess
import threading
import time

from extract import house8 as H8
from extract import keyset as K
from extract import llm
from tests import test_house8 as TH
from tests.test_keyset import DIC, _good, _page, _scan

# ---------- key set: the split ----------


def test_split_prompts_all_pages_in_four_group_parts_and_buildings_without_the_dictionary(tmp_path):
    out = _scan(tmp_path)
    inp = K.keyset_inputs(out)
    first, rest = K.split_prompts(inp, DIC, "F-900")
    assert "**Mode: buildings**" in first and "## Dictionary\n" not in first and "NOTES (not" not in first
    names = [n for n, _ in rest]
    assert names == ["sheets1a", "sheets1b", "sheets1c", "sheets1d", "rows1", "specs1"]
    sheets = dict(rest)
    assert "**Mode: sheets**" in sheets["sheets1a"] and "BUILDINGS" in sheets["sheets1a"]
    mine = sheets["sheets1a"].split("## Your pages")[1]
    assert '"ref":"P001"' in mine and '"ref":"P002"' in mine                   # every page, whole
    assert "FL-02 tiles in bathrooms" in sheets["sheets1d"]
    part = {k: sheets[f"sheets1{k}"].split("## Dictionary")[1].split("## Buildings")[0] for k in "abcd"}
    assert ['"group":"2.8"' in part[k] for k in "abcd"] == [False, False, True, False]   # each part: its groups
    assert ['"group":"9"' in part[k] for k in "abcd"] == [False, False, False, True]
    assert '"group":"2.8"' in sheets["rows1"]                                   # rows and specs: the whole dictionary
    assert "**Mode: rows**" in sheets["rows1"] and "sch1.r3" in sheets["rows1"]
    assert "**Mode: specs**" in sheets["specs1"] and "S001" in sheets["specs1"]
    assert first == K.split_prompts(inp, DIC, "F-900")[0]                       # same input, same prompts (cache)


def test_sheet_groups_all_pages_in_one_call_unless_they_pass_the_budget():
    pages = [{"ref": f"P{i:03}", "kind": "plan", "title": "t", "what": "x" * (1000 + 500 * (i % 7)), "tags": "",
              "notes": ""} for i in range(40)]
    assert len(K._sheet_groups(pages)) == 1
    groups = K._sheet_groups(pages, budget=20_000)
    assert len(groups) > 1 and all(sum(len(K._j(p)) for p in g) <= 20_000 for g in groups)
    assert [p["ref"] for g in groups for p in g] == [p["ref"] for p in pages]
    assert K._sheet_groups([{"ref": "R1", "what": "", "tags": "", "notes": ""}]) == []   # report page: no call

def _ent(i, node, bs=("B1",), storeys=("gf",), status="confirmed", rung="plan_label", outcome="listed", **kw):
    t = {"status": status, "codes": kw.pop("codes", []), "rung": rung if status == "confirmed" else None,
         "page": "P002", "label": "x"}
    return {"id": i, "node": node, "type": t, "locator": kw.pop("locator", None), "buildings": list(bs),
            "storeys": list(storeys), "rows": kw.pop("rows", []), "outcome": outcome, "flags": [], **kw}


def test_merge_split_joins_one_node_and_building_from_many_calls():
    b = {"buildings": [{"id": "B1"}, {"id": "site"}]}
    a1 = {"entries": [_ent("e1", "floor.finish", storeys=("all",), status="to_confirm", codes=["FL-01"]),
                      _ent("e2", "door.room", outcome="question")],
          "questions": [{"entry": "e1", "kind": "type", "text": "which finish"},
                        {"entry": "e1", "kind": "locator", "text": "where"}]}
    a2 = {"entries": [_ent("e1", "floor.finish", storeys=("ff",), rung="code", codes=["FL-02"],
                           locator={"page": "P002", "what": "label", "label": "FL-02"}),
                      _ent("e2", "door.room", bs=("B1", "B2"), rows=["sch1.r2"]),
                      _ent("e3", "door.room", bs=("B3",))],
          "questions": [{"entry": "e2", "kind": "other", "text": "hinges"},
                        {"entry": "e2", "kind": "other", "text": "hinges again"}]}
    ks, log = K.merge_split([b, a1, a2])
    assert [(e["id"], e["node"], e["buildings"]) for e in ks["entries"]] == [
        ("e1", "floor.finish", ["B1"]), ("e2", "door.room", ["B1", "B2"]), ("e3", "door.room", ["B3"])]
    e1, e2 = ks["entries"][0], ks["entries"][1]
    assert e1["storeys"] == ["ff"]                                          # `all` gives way to a named storey
    assert e1["type"]["status"] == "confirmed" and e1["type"]["rung"] == "code"
    assert e1["type"]["codes"] == ["FL-01", "FL-02"] and e1["locator"]["label"] == "FL-02"
    assert e2["outcome"] == "listed" and e2["rows"] == ["sch1.r2"]           # listed wins over question
    assert [(q["id"], q["entry"], q["kind"]) for q in ks["questions"]] == [("q1", "e2", "other")]
    assert {x["joined"] for x in log} == {"e1", "e2"}


def test_merge_split_keeps_the_better_rung_and_a_not_on_job_apart():
    ks, _ = K.merge_split([{"entries": [_ent("e1", "floor.finish", rung="plan_label"),
                                        _ent("e2", "floor.finish", outcome="not_on_job")]},
                           {"entries": [_ent("e9", "floor.finish", rung="schedule_column")]}])
    assert [e["outcome"] for e in ks["entries"]] == ["listed", "not_on_job"]
    assert ks["entries"][0]["type"]["rung"] == "schedule_column"


GDIC = copy.deepcopy(DIC)
GDIC["groups"][1]["elements"][0]["nodes"] += [
    {"id": "floor.unspecified", "type": {"code": "unspecified"}, "unit": "m2", "what": "floor finish, type not given"}]


def test_a_general_entry_goes_when_another_page_types_its_element():
    ks = {"entries": [_ent("e1", "floor.unspecified", storeys=("ff",), status="to_confirm"),
                      _ent("e2", "floor.finish", storeys=("gf",)),
                      _ent("e3", "floor.unspecified", bs=("B2",), status="to_confirm"),        # no twin in B2
                      _ent("e4", "floor.unspecified", status="to_confirm", rows=["sch1.r1"])],  # holds rows: kept
          "questions": [{"id": "q1", "entry": "e1", "kind": "type"}, {"id": "q2", "entry": "e3", "kind": "type"}]}
    assert K.drop_general_twins(ks, GDIC) == ["e1"]
    ins = {"entries": [_ent("e1", "floor.unspecified", status="to_confirm"), _ent("e2", "floor.finish")]}
    ins_dic = copy.deepcopy(GDIC)
    ins_dic["groups"][1]["elements"][0]["nodes"][-1]["layer"] = "insulation"      # another layer: no twin
    assert K.drop_general_twins(ins, ins_dic) == []
    assert [e["id"] for e in ks["entries"]] == ["e2", "e3", "e4"]
    assert ks["entries"][0]["storeys"] == ["gf", "ff"]
    assert ks["questions"] == [{"id": "q1", "entry": "e3", "kind": "type"}]


def _by_mode(answers: dict, seen: list):
    lock = threading.Lock()

    def call(p):
        mode = re.search(r"\*\*Mode: (\w+)\*\*", p).group(1)
        with lock:
            seen.append((mode, p))
        if mode == "sheets":
            refs = re.findall(r'"ref":"(P\d+)"', p.split("## Your pages")[1])
            return json.dumps(answers[("sheets", tuple(refs))]), 0.1, 1.0
        return json.dumps(answers[mode]), 0.1, 1.0
    return call


def test_build_v2_end_to_end_buildings_first_then_the_rest_at_once(tmp_path):
    out = _scan(tmp_path)
    good = _good()
    e = {x["id"]: x for x in good["entries"]}
    answers = {
        "buildings": {"buildings": good["buildings"]},
        ("sheets", ("P001", "P002")): {"entries": [dict(e["e1"], rows=[]), dict(e["e3"])]},
        "rows": {"schedules": good["schedules"], "entries": [e["e1"], e["e2"]]},
        "specs": {"entries": [e["e4"]]}}
    seen = []
    ks, problems, calls = K.build(out, "F-900", _by_mode(answers, seen), DIC, "opus")
    assert problems == []
    assert sorted(m for m, _ in seen) == ["buildings", "rows"] + ["sheets"] * 4 + ["specs"]
    rest = [p for m, p in seen if m != "buildings"]
    assert all('"id":"B1"' in p and "BUILDINGS" not in p for p in rest)        # one building: the guess stands
    assert sorted(x["node"] for x in ks["entries"]) == sorted(x["node"] for x in good["entries"])
    door = next(x for x in ks["entries"] if x["node"] == "door.entrance_fd30")
    assert door["rows"] == ["sch1.r1"] and door["expect_count"] == 1
    assert {c.get("call") for c in calls} == {"buildings", "sheets1a", "sheets1b", "sheets1c", "sheets1d", "rows1",
                                              "specs1"}
    assert ks["hashes"]["prompt"] == K.sha(K.PROMPT.read_text(encoding="utf-8"))
    again, _, _ = K.build(out, "F-900", _by_mode(answers, []), DIC, "opus")    # same answers, same key set
    assert again == ks


def test_two_buildings_run_the_page_calls_again_told_them(tmp_path):
    out = _scan(tmp_path)
    two = [{"id": "B1", "aliases": ["north"], "uses": []}, {"id": "B2", "aliases": ["south"], "uses": []},
           {"id": "site", "aliases": [], "uses": []}]
    answers = {"buildings": {"buildings": two}, ("sheets", ("P001", "P002")): {"entries": []},
               "rows": {"entries": []}, "specs": {"entries": []}}
    seen = []
    body, _ = K.first_round(K.keyset_inputs(out), DIC, "F-900", _by_mode(answers, seen), "opus", [], K.PROMPT)
    assert body["buildings"] == two
    told = [p for m, p in seen if m != "buildings" and '"aliases":["south"]' in p]
    assert len(told) == 6                                                    # every page, rows and specs call again


def test_v1_prompt_still_makes_one_call(tmp_path):
    out = _scan(tmp_path)
    seen = []
    good = _good()
    body = {k: good[k] for k in ("buildings", "schedules", "entries", "questions")}
    K.build(out, "F-900", lambda p: seen.append(p) or (json.dumps(body), 0.1, 1.0), DIC, "opus",
            prompt=K.PROMPT_V1)
    assert len(seen) == 1 and "**Mode: whole**" in seen[0]


# ---------- house: the frame in three calls ----------


def test_frame_parts_of_v15_and_none_for_v14():
    _, fpart, _ = H8.prompt_parts(H8.PROMPT)
    parts = H8.frame_parts(fpart)
    assert set(parts) == {"plan", "faces", "roof"}
    assert "`outline_gross`" in parts["plan"] and "`face`" not in parts["plan"]
    assert "`face`" in parts["faces"] and "`roof_part`" not in parts["faces"]
    assert "`roof_part`" in parts["roof"] and all("A building drawn in parts" in v for v in parts.values())
    assert H8.frame_parts(H8.prompt_parts(H8.PROMPT.with_name("house.v14.md"))[1]) is None


def test_join_frames_numbers_on_and_rewrites_every_ref():
    plan = {"frame": [{"id": "FR1", "kind": "outline_gross", "building": "B1", "storey": "gf", "expr": "10*8",
                       "refs": ["P001:d1"]},
                      {"id": "FR2", "kind": "girth", "building": "B1", "storey": "gf", "expr": "36",
                       "refs": ["FR1", "a1"], "basis": "from FR1, a1"},
                      {"id": "FR3", "kind": "face", "building": "B1", "storey": "gf", "expr": "10", "refs": []}],
            "assumptions": [{"id": "a1", "what": "wall", "value": 0.3, "refs": []}],
            "questions": [{"q": "check a1", "refs": ["a1"]}]}
    roof = {"frame": [{"id": "FR1", "kind": "roof_part", "building": "B1", "roof": "pitched", "pitch_deg": 30,
                       "pitch_refs": ["a1"], "expr": "80", "refs": ["P002:d1"], "basis": "pitch a1"}],
            "assumptions": [{"id": "a1", "what": "pitch", "value": 30, "refs": []}]}
    j, log = H8.join_frames([("plan", plan), ("faces", {"frame": []}), ("roof", roof)])
    assert [(f["id"], f["kind"]) for f in j["frame"]] == [("FR1", "outline_gross"), ("FR2", "girth"),
                                                          ("FR3", "roof_part")]
    assert j["frame"][1]["refs"] == ["FR1", "a1"] and j["frame"][2]["pitch_refs"] == ["a2"]
    assert j["frame"][2]["basis"] == "pitch a2" and [a["id"] for a in j["assumptions"]] == ["a1", "a2"]
    assert j["questions"][0]["refs"] == ["a1"]
    assert log == ["frame plan: dropped FR3 of kind 'face' (another call gives it)"]
    p = H8.prefix_assumptions(j, "frame")
    assert p["frame"][2]["pitch_refs"] == ["frame_a2"]


def _sub_frame(fr: dict, kinds: tuple) -> dict:
    return {"frame": [f for f in fr["frame"] if f["kind"] in kinds], "questions": [], "assumptions": []}


def test_house_v15_runs_three_frame_calls_and_measures_from_the_joined_frame(tmp_path):
    out, ksp = _house_job(tmp_path)
    frame_calls, lock = [], threading.Lock()
    inner = TH.fake()

    def call(p):
        for k, kinds in H8.FRAME_SPLIT.items():
            if f"THIS PART: the {'plan figures' if k == 'plan' else 'wall faces' if k == 'faces' else 'roof parts'}" in p:
                with lock:
                    frame_calls.append((k, "ENTRIES (external wall facings" in p and '"entry"' in p.split(
                        "ENTRIES (external wall facings")[1].split("SHEETS:")[0]))
                return json.dumps(_sub_frame(TH.FRAME, kinds)), 0.0, 0.0
        return inner(p)
    h = H8.build(out, ksp, TH.DIC, call)
    assert sorted(k for k, _ in frame_calls) == ["faces", "plan", "roof"]
    assert dict(frame_calls) == {"plan": False, "faces": True, "roof": False}    # facings only to the faces call
    assert sorted(f["kind"] for f in h["frame"]) == sorted(f["kind"] for f in TH.FRAME["frame"])
    assert [f["id"] for f in h["frame"]] == [f"FR{i}" for i in range(1, len(h["frame"]) + 1)]
    assert {c["call"] for c in h["_meta"]["calls"]} >= {"frame-plan", "frame-faces", "frame-roof"}
    assert h["_meta"]["frame_join"] == []


def _house_job(tmp_path):
    out = tmp_path / "job"
    TH._sheet(out, "P001", [10000, 8000, 300, 10600, 8600])
    TH._sheet(out, "P002", [10000, 8000, 300, 2400])
    TH._sheet(out, "P003", [10000, 8000], kind="elevation")
    TH._sheet(out, "P004", [2700, 35], kind="section")
    TH._sheet(out, "P005", [1200], kind="schedule")
    folder = out / "keyset" / "keyset.v1-dictionary.v2"
    K.freeze(folder, TH._keyset(), [])
    (folder / "rows.json").write_text(json.dumps({"rows": [{"id": "sch1.r1", "tag": "D01", "storey": "gf",
                                                            "count": 2}]}), encoding="utf-8")
    return out, folder / "keyset.json"


# ---------- one shared limit, backoff, cache ----------


class _P:
    def __init__(self, out, err=""):
        self.stdout, self.stderr = out, err


def _ok(text="{}"):
    return _P(json.dumps({"result": text, "total_cost_usd": 0.01, "is_error": False}))


def test_shared_limit_caps_calls_at_once(monkeypatch):
    monkeypatch.setattr(llm, "LIMIT", threading.BoundedSemaphore(2))
    now, peak, lock = [0], [0], threading.Lock()

    def run(prompt):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return _ok()
    a = llm.claude_call("opus", 1.0, 10, run=run)
    b = llm.claude_call("opus", 1.0, 10, run=run)                     # two stages, one limit
    ts = [threading.Thread(target=(a if i % 2 else b), args=(f"p{i}",)) for i in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert peak[0] == 2


def test_rate_limit_is_tried_again_after_a_wait_and_a_usage_limit_is_not():
    waits, answers = [], iter([_P(json.dumps({"is_error": True, "result": "API Error: 429 rate_limit_error"})),
                               _P("", "overloaded_error 529"), _ok("done")])
    call = llm.claude_call("opus", 1.0, 10, run=lambda p: next(answers), sleep=waits.append)
    assert call("x")[0] == "done" and waits == [5, 10]
    waits2 = []
    usage = llm.claude_call("opus", 1.0, 10, sleep=waits2.append, run=lambda p: _P(json.dumps(
        {"is_error": True, "result": "Claude AI usage limit reached|429"})))
    assert usage("x")[0] == "" and waits2 == []
    assert not llm.rate_limited(json.dumps({"result": "the 429 doors", "is_error": False}))


def test_timeout_gives_an_empty_answer():
    def run(p):
        raise subprocess.TimeoutExpired("claude", 1)
    assert llm.claude_call("opus", 1.0, 1, run=run)("x")[0] == ""


def test_answer_cache_by_prompt_hash(tmp_path, monkeypatch):
    monkeypatch.setenv("BT_LLM_CACHE", str(tmp_path))
    n = []
    call = llm.claude_call("opus", 1.0, 10, run=lambda p: n.append(p) or _ok("A:" + p))
    assert call("x")[0] == "A:x" and call("x")[0] == "A:x" and len(n) == 1
    assert (tmp_path / f"{llm.cache_key('opus', 'x')}.txt").exists()
    assert llm.claude_call("sonnet", 1.0, 10, run=lambda p: n.append(p) or _ok("B"))("x")[0] == "B"


def test_an_entry_citing_no_sheet_takes_the_page_its_call_read(tmp_path):
    out = _scan(tmp_path)
    _page(out, "P002", "plan.pdf", 1, what="- ground floor plan of the flats", tags="- D01, D02, D03")
    inp = K.keyset_inputs(out)
    good = _good()
    e1 = dict(good["entries"][0], rows=[], locator=None, type={"status": "to_confirm", "codes": [], "rung": None})
    answers = {"buildings": {"buildings": good["buildings"]}, ("sheets", ("P001", "P002")): {"entries": [e1]},
               "rows": {"entries": []}, "specs": {"entries": []}}
    body, log = K.first_round(inp, DIC, "F-900", _by_mode(answers, []), "opus", [], K.PROMPT)
    got = next(e for e in body["entries"] if e["node"] == "door.entrance_fd30")
    assert got["page"] == "P001" and "_seen" not in got        # of its call's pages, the first printing its words
    assert {"page_from_call": got["id"]} in log
    assert K.pages_of(inp) == {f"sheets1{k}": ["P001", "P002"] for k in "abcd"}


def test_one_building_figure_on_one_storey_is_the_buildings():
    nodes = {"roof": {"measured_at": "building"}, "slab": {"measured_at": "storey"}}
    qs = [{"entry": "e1", "node": "roof", "building": "B1", "storey": "gf"},
          {"entry": "e2", "node": "roof", "building": "B1", "storey": "gf"},
          {"entry": "e2", "node": "roof", "building": "B1", "storey": "ff"},
          {"entry": "e3", "node": "slab", "building": "B1", "storey": "gf"},
          {"entry": "e4", "node": "roof", "building": "B1", "storey": "gf", "room": "gf.hall"}]
    assert H8.whole_storey(qs, nodes) == 1
    assert [q["storey"] for q in qs] == ["all", "gf", "ff", "gf", "gf"]
