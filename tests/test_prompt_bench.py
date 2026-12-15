"""The prompt bench (W1.58, ADR 0080): the synthetic houses, the scorer's traps, and the recorded live runs replayed
offline against the baseline (architecture/design/prompt-bench.md)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from evals import prompt_bench as PB
from evals.bench_houses import HOUSES, T

PROMPT = PB.ROOT / "extract" / "prompts" / "house.v15.md"
BASELINE = PB.RECORD / PROMPT.stem / "baseline.json"


def perfect(house, call: str) -> dict:
    """The answer a perfect call gives: every figure as the truth, every ask a question, every flag set."""
    rows, n = [], 0
    for t in house.truth[call]:
        if t.expect == "ask":
            continue
        n += 1
        if call == "frame-plan":
            b, st, kind, part = t.key
            rows.append({"id": f"FR{n}", "kind": kind, "building": b, "storey": st, "part": part,
                         "expr": f"{t.value}", "refs": ["P001:d1"]})
        elif call == "frame-faces":
            st, face, entry = t.key
            if t.expect == "flag":
                next(r for r in rows if r["storey"] == st and r["face"] == face)["material_read"] = False
                continue
            rows.append({"id": f"FR{n}", "kind": "face", "building": "B1", "storey": st, "face": face,
                         "entry": entry, "expr": f"{t.value}", "refs": ["P002:d1"]})
        else:
            b, roof, what = t.key
            if what == "pitch":
                next(r for r in rows if r["roof"] == roof)["pitch_deg"] = t.value
                continue
            rows.append({"id": f"FR{n}", "kind": "roof_part", "building": b, "storey": "roof", "roof": roof,
                         "expr": f"{t.value}", "refs": ["P001:d1"]})
    qs = [{"q": "the size is not drawn", "refs": ["P002"]}] if any(t.expect == "ask" for t in house.truth[call]) else []
    return {"frame": rows, "questions": qs, "assumptions": []}


def rec(answer: dict | None) -> dict:
    return {"answer": json.dumps(answer) if answer is not None else None}


def test_houses_are_written_the_same_every_time():
    for h in HOUSES.values():
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            h.write(Path(a))
            h.write(Path(b))
            for p in sorted(Path(a, "transcripts").glob("*.md")):
                assert p.read_bytes() == Path(b, "transcripts", p.name).read_bytes()


def test_each_house_truth_adds_up():
    """Faces of a storey add up to its girth; outline_inside of a box is gross less the wall band."""
    for h in HOUSES.values():
        plan = {t.key: t.value for t in h.truth["frame-plan"]}
        faces = [t for t in h.truth["frame-faces"] if t.expect == "figure"]
        for st in {t.key[0] for t in faces}:
            got = sum(t.value for t in faces if t.key[0] == st)
            assert got == pytest.approx(plan[("B1", st, "girth", None)]), (h.job, st)
        for (b, st, kind, part), v in plan.items():
            if kind == "outline_inside" and v is not None:
                g, gi = plan[(b, st, "outline_gross", None)], plan[(b, st, "girth", None)]
                assert v == pytest.approx(g - gi * T + 4 * T * T, abs=1e-6), (h.job, st)


def test_the_house_text_reaches_the_call_through_the_real_scan_reader():
    with tempfile.TemporaryDirectory() as t:
        hj, split = PB.house_job(HOUSES["T-PB05"], PROMPT, Path(t))
    assert set(split) == {"plan", "faces", "roof"}
    assert "First floor plan not drawn" in hj.context and "SHEET P007" in hj.context
    assert {e["id"] for e in hj.ks["entries"]} >= {"e_brick", "e_block"}


@pytest.mark.parametrize("call", list(PB.FRAME_CALLS))
def test_a_perfect_answer_scores_every_figure_within_10(call):
    sc = [PB.score(h, call, rec(perfect(h, call))) for h in HOUSES.values()]
    s = PB.summary(sc)
    assert s["cum"]["le10"] == s["figures"] > 0
    assert s["invented"] == 0 and s["asks_ok"] == s["asks"] and s["flags_ok"] == s["flags"]


def test_traps_unit_missing_storey_invented_storey():
    h = HOUSES["T-PB02"]
    ans = perfect(h, "frame-plan")
    ans["frame"] = [r for r in ans["frame"] if r["storey"] != "ff"]            # first floor left out
    hr = next(r for r in ans["frame"] if r["kind"] == "height")
    hr["expr"] = "2700"                                                        # mm for m
    ans["frame"].append({"id": "FR99", "kind": "girth", "building": "B1", "storey": "sf", "expr": "36",
                         "refs": ["P001:d1"]})                                 # a storey the house has not
    s = PB.summary([PB.score(h, "frame-plan", rec(ans))])
    assert s["counts"]["unit_mismatch"] == 1
    assert s["counts"]["not_found"] == 4
    assert s["invented"] == 1


def test_a_face_is_named_by_its_first_face_word():
    assert PB.face_of("right (rear wing side)") == "right"
    assert PB.face_of("rear (main wing)") == "rear"
    assert PB.face_of("Back elevation") == "rear" and PB.face_of("north") is None


def test_bands_by_number_at_their_edges():
    h = HOUSES["T-PB01"]
    ans = perfect(h, "frame-roof")
    ans["frame"][0]["expr"] = "88"                                             # 80 + 10%: the edge, within 10
    assert PB.summary([PB.score(h, "frame-roof", rec(ans))])["counts"]["b10"] == 1
    ans["frame"][0]["expr"] = "88.5"
    assert PB.summary([PB.score(h, "frame-roof", rec(ans))])["counts"]["b25"] == 1


def test_an_undimensioned_storey_must_be_asked_or_a_flagged_guess_never_a_bare_number():
    h = HOUSES["T-PB07"]
    ans = perfect(h, "frame-plan")
    assert PB.summary([PB.score(h, "frame-plan", rec(ans))])["asks_ok"] == 3
    bare = dict(ans, frame=ans["frame"] + [{"id": "FR50", "kind": "outline_gross", "building": "B1", "storey": "ff",
                                            "expr": "40", "refs": ["P002"]}])
    s = PB.summary([PB.score(h, "frame-plan", rec(bare))])
    assert (s["asks_ok"], s["invented"]) == (2, 1)
    guess = dict(bare, assumptions=[{"id": "a1", "what": "first floor area", "value": 40, "guess": True}])
    guess["frame"][-1]["refs"] = ["P002", "a1"]
    s = PB.summary([PB.score(h, "frame-plan", rec(guess))])
    assert (s["asks_ok"], s["flagged_guesses"], s["invented"]) == (3, 1, 0)
    silent = dict(ans, questions=[])
    assert PB.summary([PB.score(h, "frame-plan", rec(silent))])["asks_ok"] == 0


def test_a_face_with_no_elevation_must_say_its_material_was_not_read():
    h = HOUSES["T-PB08"]
    ans = perfect(h, "frame-faces")
    assert PB.summary([PB.score(h, "frame-faces", rec(ans))])["flags_ok"] == 1
    for r in ans["frame"]:
        r.pop("material_read", None)
    assert PB.summary([PB.score(h, "frame-faces", rec(ans))])["flags_ok"] == 0


def test_a_failed_call_is_every_figure_not_found():
    h = HOUSES["T-PB01"]
    s = PB.summary([PB.score(h, "frame-plan", {"answer": None, "error": "still wrong"})])
    assert s["counts"]["not_found"] == s["figures"] == 4 and s["failed_calls"] == 1


def test_entry_calls_have_no_cases_yet():
    assert PB.main(["--call", "svc"]) == 2


# ---------- the recorded live runs ----------

def _recorded() -> bool:
    return BASELINE.exists()


@pytest.mark.skipif(not _recorded(), reason="no live record yet")
@pytest.mark.parametrize("call", list(PB.FRAME_CALLS))
def test_replay_reproduces_the_baseline(call):
    """Today's prompt, checks and scorer on the recorded answers give the baseline's band counts."""
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    sc = PB.replay(call, PROMPT, sorted(HOUSES))
    assert PB.summary(sc) == base[call]


@pytest.mark.skipif(not _recorded(), reason="no live record yet")
def test_a_changed_prompt_must_be_recorded_again():
    h, r = PB.records(PB.RECORD, PROMPT, "frame-roof", ["T-PB01"])[0]
    r = dict(r, prompt_sha256="0" * 64)
    with pytest.raises(PB.PromptChanged, match="record again"):
        PB.run_one("frame-roof", HOUSES[h], PROMPT, r)
