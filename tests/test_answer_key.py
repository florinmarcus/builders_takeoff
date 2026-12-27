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


EV2 = {"pages": ["P003"], "how": "area table printed on the plan"}
AGREE = [{"method": "scaled", "quantity": 438.0, "evidence": EV}, {"method": "printed", "quantity": 440.0, "evidence": EV2}]


def _ours(**kw):
    return {"id": "O1", "node": "low_floor.beam_block", "building": "B1", "storey": "gf", "unit": "m2",
            "quantity": 440.0, "confidence": "high", "evidence": EV, "replaces": ["R4"], "methods": AGREE} | kw


def _gap(**kw):
    return {"id": "G1", "question": "What are the partitions made of?", "why": "no material on any sheet",
            "evidence": EV, "lines": ["X1"], "default": "stud partition"} | kw


def _edits(**kw):
    e = {"removed": [{"ref": "R5", "why": "not_on_drawings", "evidence": EV}], "ours": [_ours()], "gaps": [_gap()]} | kw
    return {"gaps_frozen": {"date": "2026-12-21", "sha256": AK.gaps_sha(e["gaps"])}} | e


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


def test_our_line_counts_only_when_two_independent_methods_agree():
    key = AK.build(_base(), _edits())
    assert [ln["id"] for ln in AK.scored(key)["lines"]] == ["X1", "X2", "O1"]
    one = [AGREE[0], AGREE[0] | {"quantity": 440.0}]                            # two runs of ONE method
    far = [AGREE[0], AGREE[1] | {"quantity": 480.0}]                            # two methods, 9% apart
    for methods in (one, far):
        with pytest.raises(AK.NotAnswerKey, match="is a gap, not a number"):
            AK.build(_base(), _edits(ours=[_ours(methods=methods)]))
        key = AK.build(_base(), _edits(ours=[_ours(methods=methods, confidence="low")], gaps=[_gap(lines=["O1"])]))
        assert [ln["id"] for ln in AK.scored(key)["lines"]] == ["X1", "X2", "O1"]     # ADR 0110: scored, a default
        assert key["lines"][-1]["headline"] is False                                   # the tag still says so


def test_ours_far_from_the_firm_needs_agreeing_methods_and_a_gap():
    with pytest.raises(AK.NotAnswerKey, match="by over 10%: name it in a gap"):
        AK.build(_base(), _edits(ours=[_ours(firm_quantity=300.0)]))
    key = AK.build(_base(), _edits(ours=[_ours(firm_quantity=300.0)], gaps=[_gap(lines=["X1", "O1"])]))
    assert key["lines"][-1]["firm_quantity"] == 300.0 and key["lines"][-1]["headline"]


def test_gaps_are_frozen_capped_and_changed_only_by_a_dated_record():
    with pytest.raises(AK.NotAnswerKey, match="not frozen"):
        AK.build(_base(), _edits(gaps_frozen={}))
    old = [_gap()]
    new = [_gap(question="What are the partitions made of, and how thick?")]
    with pytest.raises(AK.NotAnswerKey, match="no dated change record"):
        AK.build(_base(), _edits(gaps=new, gaps_frozen={"date": "2026-12-21", "sha256": AK.gaps_sha(old)}))
    change = {"date": "2026-12-22", "why": "sharper question", "runs_unseen": True,
              "sha256_before": AK.gaps_sha(old), "sha256_after": AK.gaps_sha(new)}
    AK.build(_base(), _edits(gaps=new, gaps_frozen={"date": "2026-12-21", "sha256": AK.gaps_sha(old)},
                             gap_changes=[change]))
    with pytest.raises(AK.NotAnswerKey, match="runs_unseen"):
        AK.build(_base(), _edits(gaps=new, gaps_frozen={"date": "2026-12-21", "sha256": AK.gaps_sha(old)},
                                 gap_changes=[change | {"runs_unseen": False}]))
    many = [_gap(id=f"G{i}") for i in range(AK.GAP_CAP + 1)]
    with pytest.raises(AK.NotAnswerKey, match="more than the cap"):
        AK.build(_base(), _edits(gaps=many))


def _frozen_change(**kw):
    """A gap change made after scores were seen (golden-set.md step 4): the old gap, the new gaps, and the change record."""
    old = [_gap()]
    new = [_gap(question="Is the partition figure net of door openings?")]
    change = {"date": "2026-12-22", "why": "the firm's figure failed the check against the drawings",
              "runs_unseen": False, "sha256_before": AK.gaps_sha(old), "sha256_after": AK.gaps_sha(new),
              "red_team": {"verdict": "pass", "report": "red-team report 2026-12-22, T-AK01", "lines": ["X1"]}} | kw
    return _edits(gaps=new, gaps_frozen={"date": "2026-12-21", "sha256": AK.gaps_sha(old)}, gap_changes=[change])


def test_a_gap_changes_after_scores_were_seen_only_with_a_red_team_pass():
    key = AK.build(_base(), _frozen_change())                                    # the second honest route
    assert key["gap_changes"][0]["runs_unseen"] is False and AK.check(key) == []
    AK.build(_base(), _frozen_change(red_team={"verdict": "pass", "report": "sha256:ab12", "lines": ["R4"]}))  # a firm ref
    for bad in ({"red_team": None}, {"red_team": {}}, {"red_team": "pass"}):
        with pytest.raises(AK.NotAnswerKey, match="runs_unseen: false with a red-team pass"):
            AK.build(_base(), _frozen_change(**bad))
    for verdict in ("fail", "not proven", "PASS, with conditions", "", None):
        with pytest.raises(AK.NotAnswerKey, match="only a pass changes a gap"):
            AK.build(_base(), _frozen_change(red_team={"verdict": verdict, "report": "r1", "lines": ["X1"]}))
    for report in ("", "  ", None):
        with pytest.raises(AK.NotAnswerKey, match="needs the report it rests on"):
            AK.build(_base(), _frozen_change(red_team={"verdict": "pass", "report": report, "lines": ["X1"]}))
    for lines in ([], None, "X1", [""]):
        with pytest.raises(AK.NotAnswerKey, match="needs the lines it covers"):
            AK.build(_base(), _frozen_change(red_team={"verdict": "pass", "report": "r1", "lines": lines}))
    with pytest.raises(AK.NotAnswerKey, match="names X99, not a line or firm ref of this key"):
        AK.build(_base(), _frozen_change(red_team={"verdict": "pass", "report": "r1", "lines": ["X1", "X99"]}))


def test_a_gap_change_must_say_truthfully_whether_scores_were_seen():
    for unseen in (None, "False", "true", 0, 1):                                 # only the two booleans are an answer
        with pytest.raises(AK.NotAnswerKey, match="runs_unseen"):
            AK.build(_base(), _frozen_change(runs_unseen=unseen))
    with pytest.raises(AK.NotAnswerKey, match="needs date, why"):
        AK.build(_base(), _frozen_change(why=" "))
    with pytest.raises(AK.NotAnswerKey, match="needs date, why"):
        AK.build(_base(), _frozen_change(date=""))
    with pytest.raises(AK.NotAnswerKey, match="does not follow the frozen gaps"):  # the hash chain still holds
        AK.build(_base(), _frozen_change(sha256_before="0" * 64))
    AK.build(_base(), _frozen_change(runs_unseen=True, red_team=None))           # the first route needs no red team


def test_a_red_team_pass_does_not_lift_the_gap_cap():
    old = [_gap()]
    many = [_gap(id=f"G{i}") for i in range(AK.GAP_CAP + 1)]
    change = {"date": "2026-12-22", "why": "one more question", "runs_unseen": False,
              "sha256_before": AK.gaps_sha(old), "sha256_after": AK.gaps_sha(many),
              "red_team": {"verdict": "pass", "report": "r1", "lines": ["X1"]}}
    with pytest.raises(AK.NotAnswerKey, match="more than the cap"):
        AK.build(_base(), _edits(gaps=many, gaps_frozen={"date": "2026-12-21", "sha256": AK.gaps_sha(old)},
                                 gap_changes=[change]))


def test_freeze_cli_records_the_hash_once_and_build_cli_refuses_with_exit_2(tmp_path, capsys):
    import json
    p = tmp_path / "edits.json"
    e = _edits()
    del e["gaps_frozen"]
    p.write_text(json.dumps(e))
    assert AK.main(["freeze", "--edits", str(p), "--date", "2026-12-21"]) == 0
    fr = json.loads(p.read_text())["gaps_frozen"]
    assert fr == {"date": "2026-12-21", "sha256": AK.gaps_sha(e["gaps"])}
    assert AK.main(["freeze", "--edits", str(p), "--date", "2026-12-22"]) == 2
    assert AK.main(["freeze", "--edits", str(tmp_path / "missing.json"), "--date", "2026-12-22"]) == 2
    assert AK.main(["build", "--base", str(tmp_path), "--edits", str(p), "--golden", str(tmp_path),
                    "--out", str(tmp_path / "out"), "--job", "T-AK01"]) == 2       # no base expected set
    assert "refused:" in capsys.readouterr().err


def test_edits_without_ref_or_id_are_refused():
    with pytest.raises(AK.NotAnswerKey, match="removed entry has no ref"):
        AK.build(_base(), _edits(removed=[{"why": "x", "evidence": EV}]))
    with pytest.raises(AK.NotAnswerKey, match="our line has no id"):
        AK.build(_base(), _edits(ours=[_ours(id=None)]))


def test_deleting_every_frozen_gap_without_a_record_is_refused():
    key = AK.build(_base(), _edits())
    assert any("no dated change record" in p for p in AK.check(key | {"gaps": []}))


def test_firm_quantity_comes_from_the_replaced_lines_and_far_off_needs_a_gap():
    far = _ours(id="O2", node="int_wall.unspecified", unit="m2", quantity=440.0, replaces=["R1"])
    with pytest.raises(AK.NotAnswerKey, match="by over 10%: name it in a gap"):
        AK.build(_base(), _edits(ours=[_ours(), far]))
    key = AK.build(_base(), _edits(ours=[_ours(), far], gaps=[_gap(lines=["X2", "O2"])]))
    assert key["lines"][-1]["firm_quantity"] == 700.0
    with pytest.raises(AK.NotAnswerKey, match="differs from the replaced lines"):
        AK.build(_base(), _edits(ours=[_ours(), far | {"firm_quantity": 650.0}]))
    with pytest.raises(AK.NotAnswerKey, match="must be a number"):
        AK.build(_base(), _edits(ours=[_ours(firm_quantity="700")]))


def test_save_never_overwrites_an_approved_or_older_key(tmp_path, monkeypatch):
    from evals import expected_set as E
    monkeypatch.setattr(E, "drawn_sha", lambda golden, job: "d")
    key = AK.build(_base(), _edits())
    AK.save(tmp_path, tmp_path, "T-AK01", key, {})
    E.approve(tmp_path, "T-AK01", "test")
    before = (tmp_path / "T-AK01" / E.EXPECTED).read_bytes()
    with pytest.raises(AK.NotAnswerKey, match="approved key"):
        AK.save(tmp_path, tmp_path, "T-AK01", key, {})
    assert (tmp_path / "T-AK01" / E.EXPECTED).read_bytes() == before
    v3 = tmp_path / "v3"
    E._write(v3 / "T-AK01" / E.EXPECTED, _base())
    with pytest.raises(AK.NotAnswerKey, match="holds a expected.v3 key"):
        AK.save(v3, tmp_path, "T-AK01", key, {})


def test_the_plain_judge_leaves_out_our_unagreed_lines(tmp_path, monkeypatch):
    from evals import expected_judge as EJ
    from evals import expected_set as E
    monkeypatch.setattr(E.DS, "require", lambda golden, job: None)
    monkeypatch.setattr(E, "drawn_sha", lambda golden, job: "d")
    loose = [AGREE[0], AGREE[0] | {"quantity": 440.0}]
    key = AK.build(_base(), _edits(ours=[_ours(methods=loose, confidence="low")], gaps=[_gap(lines=["O1"])]))
    AK.save(tmp_path, tmp_path, "T-AK01", key, {})
    E.approve(tmp_path, "T-AK01", "test")
    monkeypatch.setattr(EJ, "check_buildings", lambda exp, ks, job: None)
    out = EJ.score_job(tmp_path, tmp_path, tmp_path / "run", "T-AK01")
    assert out["expected_lines"] == 3                            # ADR 0110: O1's default is scored too


def test_the_plain_judge_scores_our_agreed_line_against_a_keyset_and_a_draft(tmp_path, monkeypatch):
    from evals import expected_judge as EJ
    from evals import expected_set as E
    monkeypatch.setattr(E.DS, "require", lambda golden, job: None)
    monkeypatch.setattr(E, "drawn_sha", lambda golden, job: "d")
    key = AK.build(_base(), _edits())
    assert key["lines"][-1]["from"] == ["R4"]
    AK.save(tmp_path, tmp_path, "T-AK01", key, {})
    E.approve(tmp_path, "T-AK01", "test")
    plain = tmp_path / "run" / "T-AK01" / "plain"
    E._write(plain / "keyset.json", {"entries": [{"id": "K1", "node": "low_floor.beam_block", "buildings": ["B1"]}]})
    E._write(plain / "draft.json", {"lines": [{"line_id": 1, "node": "low_floor.beam_block", "unit": "m2",
                                               "quantity": 441.0, "key": {"building": "B1", "storey": "gf"}}]})
    out = EJ.score_job(tmp_path, tmp_path, tmp_path / "run", "T-AK01")
    assert out["expected_lines"] == 3
    found = {r["id"]: r["status"] for r in out["keyset"]["rows"]}
    assert found["O1"] == "found" and out["draft"] is not None
    assert out["firm_only"]["expected_lines"] == 2                # W1.200: the firm's lines alone, shown beside
    md = EJ.to_markdown({"run": "r", "jobs": {"T-AK01": out}})
    assert "| T-AK01 | keyset | 3 |" in md and "| T-AK01 firm only | keyset | 2 |" in md
    assert "| T-AK01 firm only | draft |" in md


def test_an_unnamed_method_never_counts_as_a_second_method():
    unnamed = [AGREE[0], AGREE[1] | {"method": ""}]
    with pytest.raises(AK.NotAnswerKey, match="every method needs a name"):
        AK.build(_base(), _edits(ours=[_ours(methods=unnamed)]))
    assert not AK.methods_agree(_ours(methods=[AGREE[0], {k: v for k, v in AGREE[1].items() if k != "method"}]))


def test_a_firm_line_split_into_parts_is_compared_once_on_the_sum():
    def m(q):
        return [AGREE[0] | {"quantity": q}, AGREE[1] | {"quantity": q}]
    gf = _ours(id="O2", node="int_wall.unspecified", unit="m2", storey="gf", quantity=400.0, replaces=["R1"],
               methods=m(400.0))
    ff = gf | {"id": "O3", "storey": "ff", "quantity": 300.0, "methods": m(300.0)}
    g = [_gap(lines=["O2"])]
    key = AK.build(_base(), _edits(ours=[_ours(), gf, ff], gaps=g))     # 700 against the firm's 700: no gap needed
    assert {ln["id"]: ln["firm_group"] for ln in key["lines"] if ln["id"] in ("O2", "O3")} == {"O2": ["R1"], "O3": ["R1"]}
    with pytest.raises(AK.NotAnswerKey, match="by over 10%: name it in a gap"):
        AK.build(_base(), _edits(ours=[_ours(), gf, ff | {"quantity": 100.0, "methods": m(100.0)}], gaps=[_gap(lines=["X2"])]))


def test_an_item_line_of_ours_with_a_number_is_scored_and_needs_no_gap():
    item = _ours(id="O2", node="soffit.unspecified_item", unit="item", quantity=1, replaces=["R5"],
                 methods=[AGREE[0] | {"quantity": 1}, AGREE[1] | {"quantity": 1}], confidence="low")
    key = AK.build(_base(), _edits(ours=[_ours(), item], removed=[]))
    by = {ln["id"]: ln for ln in key["lines"]}
    assert by["O2"]["headline"] is False and "O2" in [ln["id"] for ln in AK.scored(key)["lines"]]   # ADR 0110


def test_an_item_line_replacing_firm_item_lines_is_kept_without_the_10_percent_check():
    base = _base()
    base["lines"].append({"id": "X3", "node": "soffit.unspecified_item", "building": "B1", "storey": "all",
                          "unit": "item", "quantity": 3.0, "from": ["R6", "R7"], "how": "agreed", "flags": []})
    item = _ours(id="O2", node="soffit.unspecified_item", unit="item", quantity=1, replaces=["R6", "R7"],
                 methods=[AGREE[0] | {"quantity": 1}, AGREE[1] | {"quantity": 1}], confidence="low")
    key = AK.build(base, _edits(ours=[_ours(), item]))
    o2 = [ln for ln in key["lines"] if ln["id"] == "O2"][0]
    assert o2["firm_quantity"] == 3.0 and o2["headline"] is False and not any("O2" in g["lines"] for g in key["gaps"])


def test_the_everyday_read_still_refuses_a_v4_key_with_problems(tmp_path):
    """W1.196: without the drawings-only set only the staleness check is left out, never the key's own checks."""
    from evals import expected_set as E
    key = AK.build(_base(), _edits())
    for bad in (False, True):
        k = key | ({"gaps_frozen": None} if bad else {})
        E._write(tmp_path / "T-AK01" / E.EXPECTED, k)
        sha = E._sha(tmp_path / "T-AK01" / E.EXPECTED)
        E._write(tmp_path / E.MARKER, {"jobs": {"T-AK01": {"expected_sha256": sha, "approved": {"expected_sha256": sha}}}})
        if bad:
            with pytest.raises(E.NotExpectedSet, match="answer key refused"):
                E.require(tmp_path, None, "T-AK01")
        else:
            assert E.require(tmp_path, None, "T-AK01")["schema"] == "expected.v4"


SCOPE = {"package": "dry lining", "outside_walls": "inside face only", "by_others": ["outer walls", "structure"],
         "buildings": ["B1", "site"]}


def _scope_edits(**kw):
    o = _ours(replaces=[])
    e = {"ours": [o], "gaps": [_gap(lines=["O1"])]} | kw
    return {"gaps_frozen": {"date": "2026-12-21", "sha256": AK.gaps_sha(e["gaps"])}} | e


def test_a_job_with_no_firm_quantities_is_scored_on_our_take_off_and_its_scope(tmp_path):
    """ADR 0108 (B-004): no drawn set; the key holds our lines only and the job card's scope, approved together."""
    from evals import expected_set as E
    key = AK.build_scope(_scope_edits(), SCOPE, "T-AK02")
    assert key["basis"] == "scope" and [ln["source"] for ln in key["lines"]] == ["ours"]
    AK.save(tmp_path, None, "T-AK02", key, {})
    E.approve(tmp_path, "T-AK02", "test")
    with pytest.raises(E.NotExpectedSet, match="give the drawings-only set"):      # no drawn set: refused
        E.require(tmp_path, tmp_path / "no-drawn-set", "T-AK02")
    with pytest.raises(E.NotExpectedSet, match="give the drawings-only set"):      # W1.196: everyday, refused too
        E.require(tmp_path, None, "T-AK02")
    E._write(tmp_path / "drawn" / E.DS.MARKER, {"jobs": {"F-001": {"log_sha256": "x"}}})
    with pytest.raises(E.NotExpectedSet, match="not an approved drawings-only set"):   # unapproved set: refused
        E.require(tmp_path, tmp_path / "drawn", "T-AK02")
    dm = {"jobs": {"F-001": {"log_sha256": "x"}}}
    E._write(tmp_path / "drawn" / E.DS.MARKER, dm | {"approved": {"logs_sha256": E.DS._logs_sha(tmp_path / "drawn", dm)}})
    assert E.require(tmp_path, tmp_path / "drawn", "T-AK02")["scope"] == SCOPE
    p = tmp_path / "T-AK02" / E.EXPECTED                       # the scope changed after approval: refused
    E._write(p, key | {"scope": SCOPE | {"package": "painting"}})
    m = E._read(tmp_path / E.MARKER)
    m["jobs"]["T-AK02"]["expected_sha256"] = E._sha(p)
    E._write(tmp_path / E.MARKER, m)
    E.approve(tmp_path, "T-AK02", "test")
    with pytest.raises(E.NotExpectedSet, match="the scope changed"):
        E.require(tmp_path, tmp_path / "drawn", "T-AK02")


def test_a_scope_key_needs_its_scope_and_has_nothing_to_remove():
    with pytest.raises(AK.NotAnswerKey, match="needs its job card scope"):
        AK.build_scope(_scope_edits(), {}, "T-AK02")
    with pytest.raises(AK.NotAnswerKey, match="nothing to remove"):
        AK.build_scope(_scope_edits(removed=[{"ref": "R1", "why": "x", "evidence": EV}]), SCOPE, "T-AK02")
    key = AK.build_scope(_scope_edits(), SCOPE, "T-AK02")
    firm = {"id": "X1", "source": "firm"}
    assert "our lines only" in AK.check_scope(key | {"lines": key["lines"] + [firm]}, {"scope_sha256": ""})[0]


def test_a_scope_key_names_its_buildings_has_lines_and_shows_its_scope():
    with pytest.raises(AK.NotAnswerKey, match="must name the job's buildings"):
        AK.build_scope(_scope_edits(), {"package": "dry lining"}, "T-AK02")
    with pytest.raises(AK.NotAnswerKey, match="no lines of ours"):
        AK.build_scope(_scope_edits(ours=[], gaps=[]), SCOPE, "T-AK02")
    with pytest.raises(AK.NotAnswerKey, match="replace nothing"):
        AK.build_scope(_scope_edits(ours=[_ours(replaces=["R4"])]), SCOPE, "T-AK02")
    key = AK.build_scope(_scope_edits(), SCOPE, "T-AK02")
    assert key["buildings"] == ["B1", "site"] and "- package: dry lining" in AK.table(key)


def test_a_job_with_a_drawn_set_never_takes_the_scope_basis(tmp_path):
    from evals import expected_set as E
    key = AK.build_scope(_scope_edits(), SCOPE, "T-AK02")
    AK.save(tmp_path, None, "T-AK02", key, {})
    E.approve(tmp_path, "T-AK02", "test")
    golden = tmp_path / "drawn"
    dm = {"jobs": {"T-AK02": {"log_sha256": "x"}}}
    E._write(golden / E.DS.MARKER, dm | {"approved": {"logs_sha256": E.DS._logs_sha(golden, dm)}})
    with pytest.raises(E.NotExpectedSet, match="has firm quantities"):
        E.require(tmp_path, golden, "T-AK02")


def test_a_basis_note_is_kept_shown_to_the_approver_and_never_empty():
    """W1.200: a trade package's key says which standard it follows (NRM 2, ADR 0107); empty words are refused."""
    note = "trade package: measured and reported by NRM 2 work sections; NRM 1 tags feed only the sub-element check"
    key = AK.build(_base(), _edits(basis_note=note))
    assert key["basis_note"] == note and AK.check(key) == []
    assert f"Basis note: {note}" in AK.table(key)
    assert "basis_note" not in AK.build(_base(), _edits()) and "Basis note" not in AK.table(AK.build(_base(), _edits()))
    with pytest.raises(AK.NotAnswerKey, match="basis_note must be plain words"):
        AK.build(_base(), _edits(basis_note="  "))


def test_no_holes_every_line_with_a_number_is_scored_and_holes_are_listed():
    """ADR 0110 (Florin, 22 Dec): every line with a number is scored; a line with none, and every firm line the key
    could not place, is a hole listed per job. The headline tag stays for a high-confidence view."""
    key = AK.build(_base(), _edits())
    assert key["score_rule"] == AK.SCORE_ALL and all(ln["scored"] for ln in key["lines"])
    assert key["holes"] == [] and AK.check(key) == []
    bare = AK.score_all(_base() | {"schema": AK.SCHEMA, "lines": _base()["lines"] + [
        {"id": "X9", "node": "soffit.unspecified_item", "building": "B1", "storey": "all", "unit": "item",
         "quantity": None, "from": ["R9"], "how": "agreed", "flags": []}]})
    assert [h.get("id") or h.get("ref") for h in bare["holes"]] == ["X9", "R4", "R5"]
    assert "X9" not in [ln["id"] for ln in AK.scored(bare)["lines"]]


def test_a_scored_flag_that_disagrees_with_the_line_is_refused():
    key = AK.build(_base(), _edits())
    key["lines"][0]["scored"] = False
    assert any("scored must be true exactly" in p for p in AK.check(key))
    assert any("unknown score_rule" in p for p in AK.check(key | {"score_rule": "some"}))


def test_a_key_from_before_adr_0110_keeps_its_old_scoring():
    key = AK.build(_base(), _edits(ours=[_ours(methods=[AGREE[0]], confidence="low")], gaps=[_gap(lines=["O1"])]))
    old = {k: v for k, v in key.items() if k not in ("score_rule", "holes")}
    old["lines"] = [{k: v for k, v in ln.items() if k != "scored"} for ln in key["lines"]]
    assert [ln["id"] for ln in AK.scored(old)["lines"]] == ["X1", "X2"]


def test_the_judge_compares_an_item_line_as_a_count():
    from evals import expected_judge as EJ
    assert EJ._count_unit("item") == EJ._count_unit("nr") == "nr" and EJ._count_unit("m2") == "m2"


def test_an_approved_key_converts_to_no_holes_and_only_the_flags_change(tmp_path, monkeypatch):
    """ADR 0110 rule 6: an approved key goes to a new folder; only scored, score_rule and holes may differ."""
    from evals import expected_set as E
    monkeypatch.setattr(E.DS, "require", lambda golden, job: None)
    monkeypatch.setattr(E, "drawn_sha", lambda golden, job: "d")
    key = AK.build(_base(), _edits(ours=[_ours(methods=[AGREE[0]], confidence="low")], gaps=[_gap(lines=["O1"])]))
    old = {k: v for k, v in key.items() if k not in ("score_rule", "holes")}
    old["lines"] = [{k: v for k, v in ln.items() if k != "scored"} for ln in key["lines"]]
    v6, v7 = tmp_path / "v6", tmp_path / "v7"
    AK.save(v6, tmp_path, "T-AK01", old, {"base": "b"})
    E.approve(v6, "T-AK01", "test")
    before, after = AK.convert(v6, v7, tmp_path, "T-AK01")
    assert len(AK.scored(before)["lines"]) == 2 and len(AK.scored(after)["lines"]) == 3
    saved = E._read(v7 / "T-AK01" / E.EXPECTED)
    assert AK.flags_only(before, saved) == [] and saved["inputs"]["base"] == "b"
    assert AK.flags_only(before, after | {"gaps": []}) == ["gaps"]
    with pytest.raises(E.NotExpectedSet, match="not approved"):
        AK.convert(v7, tmp_path / "v8", tmp_path, "T-AK01")           # v7 is not approved yet


def test_only_an_answer_key_is_converted_and_nothing_is_written_otherwise(tmp_path, monkeypatch):
    from evals import expected_set as E
    monkeypatch.setattr(E, "require", lambda exp, golden, job: None)
    (tmp_path / "v3" / "T-AK01").mkdir(parents=True)
    E._write(tmp_path / "v3" / "T-AK01" / E.EXPECTED, _base())                    # an expected.v3 set
    with pytest.raises(AK.NotAnswerKey, match="only a expected.v4 key is converted"):
        AK.convert(tmp_path / "v3", tmp_path / "v7", tmp_path, "T-AK01")
    assert not (tmp_path / "v7").exists()


def test_the_judge_scores_an_item_line_against_a_count_and_keeps_other_units_apart():
    from evals import expected_judge as EJ
    x = {"id": "X1", "node": "door.ironmongery", "building": "B1", "storey": "all", "unit": "item", "quantity": 8.0,
         "from": ["R1"]}
    q = {"id": "Q1", "node": "door.ironmongery", "building": "B1", "storey": None, "unit": "nr", "value": 8.0}
    for xu, qu in (("item", "nr"), ("nr", "item")):
        row = EJ.join({"lines": [x | {"unit": xu}]}, [q | {"unit": qu}])["rows"][0]
        assert row["band"] != "unit_mismatch" and row["ours"] == 8.0
    row = EJ.join({"lines": [x | {"unit": "m2"}]}, [q])["rows"][0]
    assert row["band"] == "unit_mismatch"
