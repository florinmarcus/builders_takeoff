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


# ---------- the entries calls (W1.62) ----------

NODES = None


def _nodes():
    global NODES
    if NODES is None:
        from extract import keyset as KS
        NODES = KS.dict_nodes(json.loads(Path(KS.DICTIONARY).read_text(encoding="utf-8")))
    return NODES


def perfect_entries(house, call: str) -> dict:
    """The answer a perfect entries call gives: every known quantity (room-level ones on one room), every ask a
    question."""
    node = {e["id"]: e["node"] for e in house.inventory["entries"]}
    res = {}
    for t in house.truth[call]:
        eid, st = t.key
        if t.expect != "figure":
            continue
        n = _nodes()[node[eid]]
        room = "R1" if n.get("measured_at") == "room" else None
        res.setdefault(eid, []).append({"building": "B1", "storey": st, "room": room, "layer": n.get("layer", "whole"),
                                        "expr": f"{t.value:g}", "refs": ["P001"], "basis": "as drawn"})
    asks = {t.key[0] for t in house.truth[call] if t.expect == "ask"}
    return {"results": [{"entry": e, "outcome": "measured", "quantities": q} for e, q in res.items()]
            + [{"entry": e, "outcome": "question", "question": "not drawn"} for e in sorted(asks - set(res))],
            "questions": [{"q": "not drawn", "refs": ["P001"]}] if asks else []}


class Canned:
    """A model that gives one fixed answer (a fix turn returns it again)."""
    model = "canned"

    def __init__(self, text: str):
        self.text = text

    def ask(self, prompt):
        from extract.tasks import Reply
        return Reply(self.text, 0.0, 0.0, None, prompt)

    def fix(self, reply, message):
        return self.ask(reply.prompt)


def test_entry_calls_go_to_the_route_s_own_call():
    """Every entry of a case is one the real route sends to that call (house8.CALLS_V15 by its group)."""
    from extract import house8 as H8
    for h in HOUSES.values():
        node = {e["id"]: e["node"] for e in h.inventory["entries"]}
        for call in PB.ENTRY_CALLS:
            for t in h.truth.get(call) or []:
                assert H8.route_of(_nodes()[node[t.key[0]]]["group"], H8.CALLS_V15) == call, (h.job, t.key)


@pytest.mark.parametrize("call", PB.ENTRY_CALLS)
def test_a_perfect_entries_answer_passes_the_real_checks_and_scores_every_figure_within_10(call):
    for job in PB.houses_of(call, sorted(HOUSES)):
        h = HOUSES[job]
        rec = PB.run_one(call, h, PROMPT, live=Canned(json.dumps(perfect_entries(h, call))))
        assert rec["error"] is None, (job, rec["error"])
        s = PB.summary([PB.score(h, call, rec)])
        assert s["cum"]["le10"] == s["figures"] > 0 and s["invented"] == 0 and s["asks_ok"] == s["asks"], job


def test_c8_partitions_at_the_wall_plate_height_fail_the_case_though_within_10():
    """T-PB09: 12 m x 2.20 (the wall plate, the frame's ff height) = 26.4 against 28.8 to the ceiling: -8.3%, inside
    the 10% band, so the case has its own tolerance (3%) and is reported apart."""
    h = HOUSES["T-PB09"]
    ans = perfect_entries(h, "int")
    frame = {r["id"]: r for r in PB.perfect_frame(h)}
    ff_h = next(i for i, r in frame.items() if r["kind"] == "height" and r["storey"] == "ff")
    assert frame[ff_h]["expr"] == "2.2"
    ans["results"][0]["quantities"][0]["expr"] = "12*{%s}" % ff_h
    s = PB.score(h, "int", rec(ans))
    assert s["items"][0]["ours"] == pytest.approx(26.4) and s["items"][0]["outcome"] == "b10"
    assert PB.summary([s])["cases"] == {"C8": [0, 1]}
    assert PB.summary([PB.score(h, "int", rec(perfect_entries(h, "int")))])["cases"] == {"C8": [1, 1]}


def test_c3_a_basin_number_on_the_wc_with_no_sink_tag_is_invented():
    h = HOUSES["T-PB10"]
    ans = perfect_entries(h, "svc")
    basin = next(r for r in ans["results"] if r["entry"] == "e_basin")
    basin["quantities"].append({"building": "B1", "storey": "gf", "room": "WC", "expr": "1", "refs": ["P001"]})
    s = PB.summary([PB.score(h, "svc", rec(ans))])
    assert (s["asks_ok"], s["invented"]) == (0, 1) and s["cases"] == {"C3": [1, 2]}


def test_c13_a_finish_to_confirm_asked_not_measured_is_not_found():
    h = HOUSES["T-PB11"]
    ans = perfect_entries(h, "int")
    ans["results"] = [r if r["entry"] != "e_tile" else {"entry": "e_tile", "outcome": "question",
                                                        "question": "finish not named"} for r in ans["results"]]
    s = PB.summary([PB.score(h, "int", rec(ans))])
    assert s["counts"]["not_found"] == 1 and s["cum"]["le10"] == 2


# ---------- the symbols unit (W1.62) ----------

def test_symbols_truth_is_the_c2_case():
    from evals import bench_symbols as BS
    assert BS.TRUTH == {"one_way": 6, "two_way": 4, "isolator": 2, "shaver": 2, "fan": 2, "wall_light": 4}
    assert [k for _, k, _ in BS.LEGEND].count("wall_light") == 2


def test_symbols_score_kinds_by_words_and_a_split_pair():
    from evals import bench_symbols as BS
    assert BS.kind_of("Fan isolator switch") == "isolator" and BS.kind_of("extract fan") == "fan"
    assert BS.kind_of("2-way light switch") == "two_way" and BS.kind_of("1 way switch") == "one_way"
    assert BS.kind_of("Internal wall mounted light") == "wall_light" and BS.kind_of("double socket") is None
    real = {"legend": [{"symbol": "1-way switch"}, {"symbol": "shaver socket"}, {"symbol": "internal wall light"},
                       {"symbol": "internal wall mounted light"}, {"symbol": "double socket"}],
            "rooms": [{"room": "LIVING", "counts": {"1-way switch": 13, "internal wall light": 4,
                                                    "internal wall mounted light": 4, "double socket": 2}}]}
    s = BS.score({"answer": json.dumps(real)})
    out = {i["key"][0]: i["outcome"] for i in s["items"]}
    assert out["one_way"] == "over50" and out["wall_light"] == "over50" and out["shaver"] == "not_found"
    assert s["split"] == {"wall_light": ["internal wall light", "internal wall mounted light"]}
    assert s["invented"] == [{"name": "double socket", "count": 2}]


@pytest.mark.extract
def test_symbols_sheet_draws_and_renders():
    from evals import bench_symbols as BS
    from extract import pages as P
    with tempfile.TemporaryDirectory() as t:
        pdf = BS.draw(Path(t) / "s.pdf")
        info = P.render(pdf, 1, Path(t) / "p", dpi=150)
        assert info["tiles"] and (Path(t) / "p" / "overview.png").exists()


# ---------- the recorded live runs ----------

def _recorded() -> bool:
    return BASELINE.exists()


@pytest.mark.skipif(not _recorded(), reason="no live record yet")
@pytest.mark.parametrize("call", list(PB.FRAME_CALLS) + list(PB.ENTRY_CALLS))
def test_replay_reproduces_the_baseline(call):
    """Today's prompt, checks and scorer on the recorded answers give the baseline's band counts."""
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    sc = PB.replay(call, PROMPT, PB.houses_of(call, sorted(HOUSES)))
    assert PB.summary(sc) == base[call]


V16 = PB.ROOT / "extract" / "prompts" / "house.v16.md"
SYMBOLS_BASE = PB.RECORD / "symbols.v1" / "baseline.json"


@pytest.mark.skipif(not (PB.RECORD / "house.v16" / "baseline.json").exists(), reason="no v16 record")
def test_replay_reproduces_the_v16_bench():
    base = json.loads((PB.RECORD / "house.v16" / "baseline.json").read_text(encoding="utf-8"))
    for call, want in base.items():
        assert PB.summary(PB.replay(call, V16, PB.houses_of(call, sorted(HOUSES)))) == want, call


@pytest.mark.skipif(not SYMBOLS_BASE.exists(), reason="no symbols record")
def test_replay_reproduces_the_symbols_baseline():
    base = json.loads(SYMBOLS_BASE.read_text(encoding="utf-8"))
    assert PB.summary(PB.symbols_runs(PB.SYMBOLS_PROMPT)) == base["symbols"]


@pytest.mark.skipif(not SYMBOLS_BASE.exists(), reason="no symbols record")
def test_a_changed_drawing_must_be_recorded_again(monkeypatch):
    from evals import bench_symbols as BS
    monkeypatch.setattr(BS, "SYMBOLS", BS.SYMBOLS[:-1])
    with pytest.raises(PB.PromptChanged, match="record again"):
        PB.symbols_runs(PB.SYMBOLS_PROMPT)


@pytest.mark.skipif(not _recorded(), reason="no live record yet")
def test_a_changed_prompt_must_be_recorded_again():
    h, r = PB.records(PB.RECORD, PROMPT, "frame-roof", ["T-PB01"])[0]
    r = dict(r, prompt_sha256="0" * 64)
    with pytest.raises(PB.PromptChanged, match="record again"):
        PB.run_one("frame-roof", HOUSES[h], PROMPT, r)
