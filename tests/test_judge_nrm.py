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
