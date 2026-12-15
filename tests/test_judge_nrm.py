import json

from evals import judge_nrm as N
from extract import draft


def test_group():
    assert N.group("2.3.2") == "2.3"
    assert N.group("9") == "9"
    assert N.group("13") == "13"
    assert N.group("other") is None and N.group(None) is None


def test_tag_uses_cache_and_asks_only_new_lines():
    lines = [{"description": "concrete roof tiles", "unit": "m2"}, {"description": "site welfare", "unit": "week"}]
    cache = {N._key(lines[0]): "2.3.2"}
    seen = []

    def call(text):
        seen.append(text)
        return json.dumps({"codes": [{"line": "L1", "code": "9"}]}), 0.01
    got, cost = N.tag(lines, call, cache)
    assert got[N._key(lines[0])] == "2.3.2" and got[N._key(lines[1])] == "9"
    assert len(seen) == 1 and "site welfare" in seen[0] and "roof tiles" not in seen[0].split("LINES")[1]


def test_covers_across_groups_is_dropped():
    firm = [{"ref": "R1", "description": "battens", "code": "2.3.2"},
            {"ref": "R2", "description": "asbestos removal sum", "code": "7.1.1"}]
    ours = [{"ref": "R1", "description": "pitched roof covering: tiles on battens", "code": "2.3.2"},
            {"ref": "R2", "description": "contingency", "code": "13"}]

    def call(text):
        return json.dumps({"verdicts": [{"firm": "F1", "ours": "O1", "kind": "covers"},
                                        {"firm": "F2", "ours": "O2", "kind": "covers"}]}), 0.0
    res = N.judge(firm, ours, call)
    assert res["verdicts"][0] == {"ours": 0, "kind": "covers"}
    assert res["verdicts"][1] == {"ours": None, "kind": "none"}
    s = N.summary(res, 2)
    assert s["covered"] == 1 and s["dropped_covers"] == 1


def test_our_codes_from_section(tmp_path):
    p = tmp_path / "takeoff.csv"
    p.write_text("section,description,quantity,unit\n2.3.2 Roof coverings,Tiles  on battens,10,m2\n,no code,1,item\n",
                 encoding="utf-8")
    assert N.our_codes(p) == {"Tiles on battens": "2.3.2"}


def test_draft_writers_share_every_card_once():
    codes = [c["code"] for _, p in draft.GROUPS for c in draft.cards_for(p)]
    allc = [c["code"] for c in json.loads(draft.CARDS.read_text(encoding="utf-8"))["cards"]]
    assert sorted(codes) == sorted(allc)


def test_summary_quantities_and_unpaired():
    firm = [{"ref": "R1", "description": "tiles", "quantity": 100.0, "unit": "m2"},
            {"ref": "R2", "description": "doors", "quantity": 5.0, "unit": "nr"},
            {"ref": "R3", "description": "battens", "quantity": 90.0, "unit": "m2"}]
    ours = [{"ref": "O1", "quantity": 104.0, "unit": "m2"}, {"ref": "O2", "quantity": 6.0, "unit": "nr"},
            {"ref": "O3", "quantity": 1.0, "unit": "item"}]
    res = {"verdicts": {0: {"ours": 0, "kind": "same"}, 1: {"ours": 1, "kind": "same"},
                        2: {"ours": 0, "kind": "covers"}}, "unjudged": 0, "dropped_covers": 0, "cost_usd": 0.0}
    s = N.summary(res, 3, firm, ours)
    assert (s["covered"], s["same"], s["qty_comparable"], s["qty_ok"]) == (3, 2, 2, 1)   # 4% ok on m2, nr exact
    assert s["unpaired_ours"] == 1


def test_ledger_roundtrip_and_means(tmp_path):
    from evals import ledger
    p = tmp_path / "scores.csv"
    base = {"label": "b1", "set": "work", "firm_lines": 100, "ours_lines": 200, "qty_comparable": 10,
            "judge_usd": 0.1, "draft_usd": 5, "when": "2026-12-04T10:00Z"}
    ledger.append([base | {"job": "F-012", "run": 1, "covered": 80, "same": 60, "qty_ok": 5, "unpaired_ours": 40},
                   base | {"job": "F-012", "run": 2, "covered": 90, "same": 60, "qty_ok": 5, "unpaired_ours": 40},
                   base | {"job": "F-013", "run": 1, "covered": 50, "same": 40, "qty_ok": 5, "unpaired_ours": 100}], p)
    rows = ledger.read(p)
    assert len(rows) == 3 and rows[0]["job"] == "F-012"
    t = {r["job"]: r for r in ledger.table(rows)}
    assert abs(t["F-012"]["coverage"] - 0.85) < 1e-9 and abs(t["F-012"]["spread"] - 0.10) < 1e-9
    md = ledger.to_markdown(rows)
    assert "| b1 | work | 2 | 68% |" in md          # mean across jobs: (85 + 50) / 2


# ---------- remembered verdicts (ADR 0032) ----------

FIRM = [{"ref": "R1", "description": "roof tiles", "unit": "m2", "code": "2.3.2"},
        {"ref": "R2", "description": "front door", "unit": "nr", "code": "2.6.2"},
        {"ref": "R3", "description": "skirting", "unit": "m", "code": "3.1.1"}]
OURS = [{"ref": "O1", "description": "concrete roof tiles on battens", "unit": "m2", "code": "2.3.2"},
        {"ref": "O2", "description": "external door, composite", "unit": "nr", "code": "2.6.2"}]


def _caller(answers):
    """A fake judge call: answers[n] for the n-th call, each a list of (firm tag, ours tag or None, kind)."""
    seen = []

    def call(text):
        rows = answers[len(seen)]
        seen.append(text)
        tags = [ln.split(" | ")[0] for ln in text.split("FIRM (")[1].split("OURS (")[0].splitlines()[1:] if ln]
        return json.dumps({"verdicts": [{"firm": t, "ours": o, "kind": k} for t, (o, k) in zip(tags, rows)]}), 0.01
    return call, seen


def test_vote_majority_and_split():
    a, b = {"ours": 0, "kind": "same"}, {"ours": 1, "kind": "covers"}
    assert N.vote([a, a, b]) == (a, False)
    assert N.vote([a, b, {"ours": None, "kind": "none"}]) == (a, True)      # no majority: first most common kind
    assert N.vote([None, None]) == (None, False)
    assert N.vote([None, b]) == (b, False)


def test_memo_first_run_votes_then_reuses_everything():
    # firm lines come to the judge sorted by code: R1 2.3.2, R2 2.6.2, R3 3.1.1
    run = [("O1", "same"), ("O2", "same"), (None, "none")]
    call, seen = _caller([run, run, [("O1", "same"), ("O1", "covers"), (None, "none")]])
    res = N.judge_memo(FIRM, OURS, call, None, votes=3)
    assert len(seen) == 3 and res["reused"] == 0 and res["split"] == 0
    assert res["verdicts"] == {0: {"ours": 0, "kind": "same"}, 1: {"ours": 1, "kind": "same"},
                               2: {"ours": None, "kind": "none"}}
    call2, seen2 = _caller([])
    again = N.judge_memo(FIRM, OURS, call2, res["memo"], votes=3)
    assert seen2 == [] and again["reused"] == 3 and again["verdicts"] == res["verdicts"]


def test_memo_rejudges_only_what_the_draft_change_touched():
    run = [("O1", "same"), ("O2", "same"), (None, "none")]
    call, _ = _caller([run] * 3)
    memo = N.judge_memo(FIRM, OURS, call, None, votes=3)["memo"]
    # the door line is reworded; a skirting line appears in group 3.1
    ours = [OURS[0], {**OURS[1], "description": "front door, composite, multipoint lock"},
            {"ref": "O3", "description": "softwood skirting", "unit": "m", "code": "3.1.1"}]
    call2, seen2 = _caller([[("O2", "same"), ("O3", "same")]])
    res = N.judge_memo(FIRM, ours, call2, memo, votes=1)
    assert len(seen2) == 1 and res["reused"] == 1                       # roof tiles kept, door and skirting asked
    assert "roof tiles" not in seen2[0].split("FIRM (")[1].split("OURS (")[0]
    assert res["verdicts"][2] == {"ours": 2, "kind": "same"}


def test_memo_none_kept_while_its_group_is_unchanged():
    run = [("O1", "same"), ("O2", "same"), (None, "none")]
    call, _ = _caller([run])
    memo = N.judge_memo(FIRM, OURS, call, None, votes=1)["memo"]
    ours = [{**OURS[0], "description": "clay roof tiles on battens"}, OURS[1]]   # change in group 2.3 only
    call2, seen2 = _caller([[("O1", "same")]])
    res = N.judge_memo(FIRM, ours, call2, memo, votes=1)
    assert len(seen2) == 1 and res["reused"] == 2 and res["verdicts"][2] == {"ours": None, "kind": "none"}


def test_memo_forgotten_when_the_judge_prompt_changes():
    run = [("O1", "same"), ("O2", "same"), (None, "none")]
    call, _ = _caller([run])
    memo = N.judge_memo(FIRM, OURS, call, None, votes=1)["memo"] | {"prompt": "older prompt"}
    call2, seen2 = _caller([run])
    assert N.judge_memo(FIRM, OURS, call2, memo, votes=1)["reused"] == 0 and len(seen2) == 1


def test_memo_duplicate_lines_score_the_same_now_and_next_time():
    firm = [FIRM[0], dict(FIRM[0], ref="R9")]               # the same wording twice
    call, _ = _caller([[("O1", "same"), (None, "none")]])    # the judge split them
    res = N.judge_memo(firm, OURS, call, None, votes=1)
    assert res["verdicts"][0] == res["verdicts"][1] == {"ours": 0, "kind": "same"}
    again = N.judge_memo(firm, OURS, _caller([])[0], res["memo"], votes=1)
    assert again["verdicts"] == res["verdicts"]


def test_ledger_upgrades_old_header_and_keeps_qty_rows_apart(tmp_path):
    from evals import ledger
    p = tmp_path / "scores.csv"
    p.write_text("when,label,job,firm_lines,covered\n2026-12-01,old,F-002,10,8\n", encoding="utf-8")
    ledger.append([{"when": "2026-12-12", "label": "ts", "set": "work", "job": "F-002", "run": "sm-r1",
                    "qty_lines": 22, "qty_right": 5, "money_right": 0.18, "count_mode": "once"}], p)
    rows = ledger.read(p)
    assert list(rows[0])[:3] == ["when", "label", "commit"] and rows[0]["covered"] == "8"
    assert [ledger.is_qty(r) for r in rows] == [False, True]
    t = ledger.qty_table([rows[1]])
    # an old row keeps its one number, shown as within 25%; the other bands are "-" (ADR 0074)
    assert "| ts | once | work | F-002 | 1 | 22 | - | 23% | - | - | - | - | - | - | - | - | 18% | - |" in t
