"""W1.199 (ADR 0105, 0106): the answer key v4. Firm lines and our measured lines, each marked by source, with confidence
and evidence; lines not on the drawings removed with a reason; the job's expected gaps. Invented lines, no firm text."""
import pytest

from evals import answer_key as AK

EV = {"pages": ["P003"], "how": "room perimeters less door openings, scaled at 1:100"}


def _base():
    return {"job": "T-AK01", "schema": "expected.v3", "adr": "0088",
            "lines": [{"id": "X1", "node": "int_wall.unspecified", "building": "B1", "storey": "all", "unit": "m2",
                       "quantity": 700.0, "from": ["R1"], "how": "agreed", "flags": []},
                      {"id": "X2", "node": "floor_finish.unspecified_skirting_m", "building": "B1", "storey": "all",
                       "unit": "m", "quantity": 628.0, "from": ["R2", "R3"], "how": "verified", "flags": []}],
            "not_scored": [{"ref": "R4", "why": "unit_differs", "node": "low_floor.beam_block"},
                           {"ref": "R5", "why": "no_node"}],
            "counts": {"firm_lines": 5}}


def _ours(**kw):
    return {"id": "O1", "node": "low_floor.beam_block", "building": "B1", "storey": "gf", "unit": "m2",
            "quantity": 440.0, "confidence": "high", "evidence": EV, "replaces": ["R4"]} | kw


def _gap(**kw):
    return {"id": "G1", "question": "What are the partitions made of?", "why": "no material on any sheet",
            "evidence": EV, "lines": ["X1"], "default": "stud partition"} | kw


def _edits(**kw):
    return {"removed": [{"ref": "R5", "why": "not_on_drawings", "evidence": EV}], "ours": [_ours()],
            "gaps": [_gap()]} | kw


def test_build_marks_sources_and_keeps_every_firm_line_accounted():
    key = AK.build(_base(), _edits())
    by = {ln["id"]: ln for ln in key["lines"]}
    assert by["X1"]["source"] == "firm" and by["X1"]["confidence"] == "high"
    assert by["X2"]["confidence"] == "medium"                   # verified, not agreed by both runs
    assert by["O1"]["source"] == "ours" and by["O1"]["quantity"] == 440.0
    assert [n["ref"] for n in key["not_scored"]] == []          # R4 replaced by ours, R5 removed
    assert key["schema"] == "expected.v4" and key["counts"]["removed"] == 1 and AK.check(key) == []


def test_a_gap_without_a_question_or_evidence_is_refused():
    with pytest.raises(AK.NotAnswerKey, match="no question"):
        AK.build(_base(), _edits(gaps=[_gap(question="")]))
    with pytest.raises(AK.NotAnswerKey, match="gap G1: needs evidence"):
        AK.build(_base(), _edits(gaps=[_gap(evidence={"pages": [], "how": ""})]))


def test_our_line_without_evidence_is_refused():
    with pytest.raises(AK.NotAnswerKey, match="our line needs evidence"):
        AK.build(_base(), _edits(ours=[_ours(evidence={"how": "looked"})]))


def test_a_default_needs_its_gap_and_is_never_high():
    with pytest.raises(AK.NotAnswerKey, match="needs a gap that names it"):
        AK.build(_base(), _edits(ours=[_ours(default=True, confidence="low")]))
    with pytest.raises(AK.NotAnswerKey, match="never high"):
        AK.build(_base(), _edits(ours=[_ours(default=True)], gaps=[_gap(lines=["O1"])]))


def test_a_removal_needs_its_reason_and_a_half_removed_line_is_refused():
    with pytest.raises(AK.NotAnswerKey, match="removed R5: needs why"):
        AK.build(_base(), _edits(removed=[{"ref": "R5", "why": ""}]))
    with pytest.raises(AK.NotAnswerKey, match="only some of its firm refs"):
        AK.build(_base(), _edits(removed=[{"ref": "R2", "why": "not_on_drawings", "evidence": EV}]))


def test_a_gap_naming_an_unknown_line_is_refused():
    with pytest.raises(AK.NotAnswerKey, match="names line X9"):
        AK.build(_base(), _edits(gaps=[_gap(lines=["X9"])]))


def test_require_refuses_a_broken_v4_key_even_when_approved(tmp_path, monkeypatch):
    from evals import expected_set as E
    monkeypatch.setattr(E.DS, "require", lambda golden, job: None)
    monkeypatch.setattr(E, "drawn_sha", lambda golden, job: "d")
    key = AK.build(_base(), _edits())
    AK.save(tmp_path, tmp_path, "T-AK01", key, {"base": "b", "edits": "e"})
    E.approve(tmp_path, "T-AK01", "test")
    assert E.require(tmp_path, tmp_path, "T-AK01")["schema"] == "expected.v4"
    p = tmp_path / "T-AK01" / E.EXPECTED                         # broken after approval and re-approved: still refused
    E._write(p, key | {"gaps": [_gap(question="")]})
    m = E._read(tmp_path / E.MARKER)
    m["jobs"]["T-AK01"]["expected_sha256"] = E._sha(p)
    E._write(tmp_path / E.MARKER, m)
    E.approve(tmp_path, "T-AK01", "test")
    with pytest.raises(E.NotExpectedSet, match="answer key refused"):
        E.require(tmp_path, tmp_path, "T-AK01")


def test_unknown_refs_and_an_unknown_how_are_refused():
    with pytest.raises(AK.NotAnswerKey, match="not in the expected set"):
        AK.build(_base(), _edits(removed=[{"ref": "R99", "why": "not_on_drawings", "evidence": EV}]))
    with pytest.raises(AK.NotAnswerKey, match="not in the expected set"):
        AK.build(_base(), _edits(ours=[_ours(replaces=["R98"])]))
    base = _base()
    base["lines"][0]["how"] = "agred"
    with pytest.raises(AK.NotAnswerKey, match="X1: how 'agred'"):
        AK.build(base, _edits())


def test_a_ref_both_removed_and_replaced_and_repeated_ids_are_refused():
    with pytest.raises(AK.NotAnswerKey, match="both removed and replaced"):
        AK.build(_base(), _edits(removed=[{"ref": "R4", "why": "not_on_drawings", "evidence": EV}]))
    with pytest.raises(AK.NotAnswerKey, match="id already used by a firm line"):
        AK.build(_base(), _edits(ours=[_ours(id="X1")]))
    with pytest.raises(AK.NotAnswerKey, match="gap ids repeat"):
        AK.build(_base(), _edits(gaps=[_gap(), _gap()]))
    key = AK.build(_base(), _edits())
    assert "line ids repeat" in AK.check(key | {"lines": key["lines"] + key["lines"][:1]})
