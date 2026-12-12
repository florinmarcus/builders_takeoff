"""ADR 0028 steps 3-4: transcription runner (fake claude), validator and text-layer recall."""
import json

import pytest

from extract import recall as RC
from extract import transcribe as T
from extract import validate as V

PAGE = {"ref": "P001", "file": "GF.pdf", "page": 1, "sha256": "a" * 64, "drawing": True,
        "render": {"tiles": [{"name": "t_r0c0.png", "row": 0, "col": 0}, {"name": "t_r0c1.png", "row": 0, "col": 1}]}}
FACTS = {"kind": "plan", "title": "Ground floor", "dimensions": [
    {"id": "d1", "text": "6309", "mm": 6309, "tile": "r0c0"}, {"id": "d2", "text": "5840", "mm": 5840, "tile": "r0c1"},
    {"id": "d3", "text": "12149", "mm": 12149, "tile": "r0c1"}],
    "chains": [{"id": "c1", "parts": ["d1", "d2"], "overall": "d3"}],
    "tags": [{"tag": "W-09", "tile": "r0c1"}, {"tag": "D-11", "tile": "r0c1"}], "rooms": [], "unreadable": [],
    "tables": [{"id": "s1", "title": "Door schedule", "tiles": ["r0c0"], "columns": ["No.", "Size"],
                "rows": [["D 01", "926 x 2070"]]}],
    "specs": [{"id": "p1", "element": "floor joists", "grade": "C24", "sizes_mm": [47, 175], "spacing_mm": 400,
               "text": "47x175 C24 joists at 400 c/c", "tile": "r0c1"}]}


def body(f=FACTS, headings=V.HEADINGS):
    return "".join(f"## {h}\ntext\n\n" for h in headings) + "```json\n" + json.dumps(f) + "\n```\n"


def doc(f=FACTS, page=PAGE, **meta):
    m = {"file": page["file"], "page": page["page"], "sha256": page["sha256"], **meta}
    return T.front_matter(m) + body(f)


def test_good_transcript_has_no_problems():
    assert V.check_transcript(doc(), PAGE) == []


def test_chain_that_does_not_add_up_is_reported():
    f = json.loads(json.dumps(FACTS)); f["dimensions"][2]["mm"] = 12000
    assert any("adds to 12149" in p for p in V.check_transcript(doc(f), PAGE))


def test_unknown_ids_tiles_and_duplicates():
    f = json.loads(json.dumps(FACTS))
    f["chains"][0]["parts"] = ["d1", "d9"]; f["tags"][0]["tile"] = "r5c5"; f["dimensions"][1]["id"] = "d1"
    probs = " | ".join(V.check_transcript(doc(f), PAGE))
    assert "unknown dimensions" in probs and "r5c5" in probs and "ids used twice" in probs


def test_front_matter_headings_and_json():
    assert any("sha256" in p for p in V.check_transcript(doc(sha256="b" * 64), PAGE))
    no_notes = T.front_matter({"file": "GF.pdf", "page": 1, "sha256": "a" * 64}) + body(
        headings=[h for h in V.HEADINGS if h != "Notes"])
    assert any("Notes" in p for p in V.check_transcript(no_notes, PAGE))
    broken = T.front_matter({"file": "GF.pdf", "page": 1, "sha256": "a" * 64}) + "## Title block\n```json\n{bad\n```"
    assert "no single json block that parses" in V.check_transcript(broken, PAGE)


def write_out(tmp_path, pages, transcripts):
    out = tmp_path / "out"
    (out / "transcripts").mkdir(parents=True)
    (out / "pages.json").write_text(json.dumps({"pages": pages}))
    for ref, text in transcripts.items():
        (out / "transcripts" / f"{ref}.md").write_text(text, encoding="utf-8")
    return out


def test_exactly_one_transcript_per_drawing_page(tmp_path):
    p2 = dict(PAGE, ref="P002", file="FF.pdf")
    text_page = {"ref": "P003", "file": "spec.pdf", "page": 1, "drawing": False}
    out = write_out(tmp_path, [PAGE, p2, text_page], {"P001": doc(), "P009": doc()})
    r = V.check_all(out)
    assert r["missing"] == ["P002"] and r["extra"] == ["P009"] and r["problems"] == {}


def test_recall_counts_hits_and_misreads(tmp_path):
    out = write_out(tmp_path, [PAGE], {"P001": doc()})
    words = [{"text": t} for t in ["6309", "5840", "12149", "900", "926", "2070", "400", "W-09", "W-09", "D-11", "OVERALL"]]
    (out / "pages" / "P001").mkdir(parents=True)
    (out / "pages" / "P001" / "words.json").write_text(json.dumps(words))
    r = RC.page_recall(out, "P001")
    assert r["figures"] == {"key": 7, "got": 7, "hit": 6, "recall": 0.857, "not_in_key": 1, "precision": 0.857}  # "01" of "D 01"
    assert r["tags"]["key"] == 3 and r["tags"]["hit"] == 2


def test_transcribe_page_writes_front_matter_and_answer(tmp_path):
    out = tmp_path / "out"
    (out / "pages" / "P001").mkdir(parents=True)
    seen = {}

    def run(cwd, prompt):
        seen["cwd"], seen["prompt"] = cwd, prompt
        return json.dumps({"result": body(), "total_cost_usd": 0.42}), 12.3
    m = T.transcribe_page(out, PAGE, run, "opus")
    assert seen["cwd"] == out / "pages" / "P001" and "## Unreadable" in seen["prompt"]
    assert m["cost_usd"] == 0.42 and m["tiles"] == 2 and not m["error"]
    text = (out / "transcripts" / "P001.md").read_text(encoding="utf-8")
    assert V.check_transcript(text, PAGE) == []


def test_prompt_flag_sends_that_version_and_records_it(tmp_path, monkeypatch):
    out = tmp_path / "out"
    (out / "pages" / "P001").mkdir(parents=True)
    (out / "pages.json").write_text(json.dumps({"pages": [PAGE]}), encoding="utf-8")
    seen = {}
    monkeypatch.setattr(T, "PROMPT", T.PROMPT)                  # restored after the test
    monkeypatch.setattr(T, "claude_runner", lambda *a: lambda cwd, prompt: (
        seen.setdefault("prompt", prompt), (json.dumps({"result": body()}), 1.0))[1])
    T.main([str(out), "--prompt", "transcribe.v4.md", "--jobs", "1"])
    assert "## Walls" in seen["prompt"]
    assert 'prompt: "transcribe.v4.md"' in (out / "transcripts" / "P001.md").read_text(encoding="utf-8")


def test_command_reads_only():
    cmd = T.command("claude", "opus", 3)
    assert cmd[cmd.index("--tools") + 1] == "Read" and "--strict-mcp-config" in cmd and "Write" not in " ".join(cmd)


# ---- scrapbook (ADR 0028 step 2)
from extract import scrapbook as S  # noqa: E402

PAGES = [{"ref": f"P{i:03d}", "file": "a.pdf", "page": i, "drawing": i == 3} for i in range(1, 6)]


def answer(refs, drop=()):
    return json.dumps({"entries": [{"ref": r, "kind": "plan" if r == "P003" else "specification", "title": "t",
                                    "shows": "x", "takeoff": "yes"} for r in refs if r not in drop]})


def test_scrapbook_one_entry_per_page_in_order():
    calls = []

    def call(prompt):
        calls.append(prompt)
        refs = [ln.split(" | ")[0] for ln in prompt.split("PAGES:\n")[1].splitlines() if ln]
        return answer(refs), 0.01
    s = S.build(PAGES, {"P001": "Specification of works"}, call, batch=2)
    assert [e["ref"] for e in s["entries"]] == [p["ref"] for p in PAGES] and len(calls) == 3
    first = next(c for c in calls if "\nP001 |" in c)   # batches run in parallel (W1.28): order of calls varies
    assert "Specification of works" in first and "(no text layer)" in first
    assert S.check(s, PAGES) == [] and s["entries"][2]["kind"] == "plan"


def test_scrapbook_retries_then_fills_left_out_pages():
    def call(prompt):
        refs = [ln.split(" | ")[0] for ln in prompt.split("PAGES:\n")[1].splitlines() if ln]
        return answer(refs, drop=("P002",)), 0.01
    s = S.build(PAGES, {}, call, batch=5)
    e2 = next(e for e in s["entries"] if e["ref"] == "P002")
    assert e2["kind"] == "unknown" and s["left_out"] == 1
    assert any("left out" in p for p in S.check(s, PAGES))


def test_scrapbook_unknown_kind_becomes_other():
    got = S.parse('{"entries": [{"ref": "P001", "kind": "banana"}]}', ["P001"])
    assert got["P001"]["kind"] == "other"


def test_figure_is_taken_from_text_with_words():
    assert RC.figure_of({"text": "floor to floor 2688", "mm": 2688}) == "2688"
    assert RC.figure_of({"text": "min 200", "mm": None}) == "200"
    assert RC.figure_of({"text": "2.7m", "mm": 2700}) is None
    assert RC.figure_of({"text": "39\u00b0", "mm": None}) is None


def test_table_rows_must_match_columns_and_v1_still_validates():
    f = json.loads(json.dumps(FACTS)); f["tables"][0]["rows"].append(["D 02"])
    assert any("rows 2 do not have 2 cells" in p for p in V.check_transcript(doc(f), PAGE))
    old = T.front_matter({"file": "GF.pdf", "page": 1, "sha256": "a" * 64, "prompt": "transcribe.v1.md"}) + body(
        {k: v for k, v in FACTS.items() if k != "tables"}, V.HEADINGS_V1)
    assert V.check_transcript(old, PAGE) == []


def test_recall_counts_table_cells():
    gf, gt = RC.from_transcript(FACTS)
    assert gf["926"] == 1 and gf["2070"] == 1 and gt["D01"] == 0     # "D 01" is two words, as in the text layer


def test_tags_with_floor_prefix_and_title_block_left_out(tmp_path):
    assert RC.tags_in("1 W-01") == ["W01"] and RC.tags_in("1W_12") == ["W12"] and RC.tags_in("RWP") == []
    out = tmp_path / "out"
    tb = {"text": "PRO122", "x0": 800.0, "y0": 550.0}
    for i in range(4):
        (out / "pages" / f"P00{i}").mkdir(parents=True)
        (out / "pages" / f"P00{i}" / "words.json").write_text(json.dumps([tb, {"text": "W-0" + str(i), "x0": 10.0 * i,
                                                                              "y0": 5.0}]))
    skip = RC.boilerplate(out)
    assert RC.place(tb) in skip and RC.key_from_words([tb], skip)[1] == {}


def test_spec_sizes_must_be_in_its_text_and_v2_still_validates():
    f = json.loads(json.dumps(FACTS)); f["specs"][0]["sizes_mm"] = [47, 200]
    assert any("not in its printed text" in p for p in V.check_transcript(doc(f), PAGE))
    v2 = T.front_matter({"file": "GF.pdf", "page": 1, "sha256": "a" * 64, "prompt": "transcribe.v2.md"}) + body(
        {k: v for k, v in FACTS.items() if k != "specs"})
    assert V.check_transcript(v2, PAGE) == []
    gf, _ = RC.from_transcript(FACTS)
    assert gf["400"] == 1                                    # "47x175" is one word, as in the text layer


def test_spec_size_may_be_printed_in_metres():
    assert V.printed(1800, "1.8m high fence") and V.printed(1000, "min 1m deep") and V.printed(175, "47x175")
    assert not V.printed(1800, "18mm ply") and not V.printed(200, "2000 long")


def test_timeout_is_an_error_not_a_crash(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setattr(T.shutil, "which", lambda _: "claude")

    def slow(*a, **k):
        raise subprocess.TimeoutExpired("claude", 1)
    monkeypatch.setattr(T.subprocess, "run", slow)
    out, seconds = T.claude_runner(None, 1.0, 1)(tmp_path, "prompt")
    assert out == ""
