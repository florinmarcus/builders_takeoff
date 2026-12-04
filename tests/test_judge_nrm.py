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
