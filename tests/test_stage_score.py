"""The stage score (W1.72, ADR 0084): inventory, house and draft against the drawings-only firm lines.

A synthetic house, no firm data: the inventory is the tech golden L3 key set (tests/fixtures/tech-golden/l3/p142),
the firm lines and the house figures are made up here, in our own words. Planted: an inventory miss, a firm line in
another unit, a house total 30% over.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import stage_score as S
from tests.drawn_mark import mark

KS = Path(__file__).parent / "fixtures" / "tech-golden" / "l3" / "p142" / "keyset.json"
JOB = "F-900"
# section, description, quantity, unit, NRM code (the judge's code cache, nrm-tags.json)
FIRM = [("Windows", "PVCu windows", 12, "m2", "2.6.1"),
        ("Doors", "External doors", 2, "nr", "2.6.2"),
        ("Walls", "External walls", 100, "m2", "2.5.1"),        # house planted 30% over: 25-50% band
        ("Substructure", "Strip foundations", 6, "m3", "1.1.1"),  # planted wrong unit: the inventory lists it in m
        ("Partitions", "Internal walls", 50, "m2", "2.7.1"),      # planted miss: no inventory entry for 2.7.1
        ("Prelims", "Scaffold", 1, "item", "0.1.1")]              # item: not counted
QTY = [("e1", 12.5), ("e2", 2), ("e3", 130), ("e4", 40)]


def golden(tmp_path: Path) -> Path:
    g = tmp_path / "drawn"
    (g / JOB).mkdir(parents=True)
    rows = ["section,description,quantity,unit"] + [f"{s},{d},{q},{u}" for s, d, q, u, _ in FIRM]
    (g / JOB / "takeoff.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (g / JOB / "columns.json").write_text(json.dumps({"columns": {k: k for k in
                                                     ("section", "description", "quantity", "unit")}}))
    (g / "holdout.json").write_text('{"holdout": []}')
    firm = J.firm_lines(g, JOB, ideal=True)
    code = {d: c for _, d, _, _, c in FIRM}
    (g / JOB / "nrm-tags.json").write_text(json.dumps({N._key(f): code[f["description"]] for f in firm}))
    (g / JOB / K.FILE).write_text(json.dumps({N._key(f): "measured" for f in firm}))
    return mark(g)


def run(tmp_path: Path, name: str = "run-a", qty=QTY, ks: dict | None = None, draft: bool = True) -> Path:
    plain = tmp_path / name / JOB / "plain"
    plain.mkdir(parents=True)
    ks = ks or json.loads(KS.read_text(encoding="utf-8"))
    (plain / "keyset.json").write_text(json.dumps(ks))
    qs = [{"id": f"{e}.q1", "entry": e, "value": v} for e, v in qty]
    qs.append({"id": "e3.c1", "entry": "e3", "value": 999.0, "check": True})     # a check figure: never summed
    (plain / "house.json").write_text(json.dumps({"quantities": qs}))
    if draft:
        (plain / "takeoff.csv").write_text("section,description,quantity,unit\n2.6.1 Windows,Windows,12,m2\n"
                                           "2.6.2 Doors,Doors,2,nr\n2.5.1 Walls,Walls,104,m2\n", encoding="utf-8")
        pieces = {"R2": ["R2"], "R3": ["R3"], "R4": ["R4"], "R5": [None], "R6": [None]}
        (plain / F.OUT_FILE).write_text(json.dumps({"pieces": pieces, "score": {"count_mode": "plain"}}))
    return tmp_path / name


def test_inventory_marks_covered_another_unit_and_missing(tmp_path):
    res = S.score(golden(tmp_path), run(tmp_path), [JOB])["jobs"][JOB]
    inv = res["inventory"]
    st = {r: v["status"] for r, v in inv["refs"].items()}
    assert st == {"R2": "covered", "R3": "covered", "R4": "covered", "R5": "another_unit", "R6": "missing"}
    assert inv["refs"]["R2"]["entries"] == ["e1"]
    assert inv["lines"] == 5 and inv["covered_share"] == 0.6           # the item line is not counted


def test_inventory_also_unit_covers_the_line(tmp_path):
    ks = json.loads(KS.read_text(encoding="utf-8"))
    next(e for e in ks["entries"] if e["id"] == "e4")["also"] = [{"unit": "m3"}]
    res = S.score(golden(tmp_path), run(tmp_path, ks=ks), [JOB])["jobs"][JOB]
    assert res["inventory"]["refs"]["R5"]["status"] == "covered"


def test_same_item_needs_x_y_z_or_x_y_when_one_side_has_no_z():
    assert S.same_item("2.6.1", "2.6.1.2") and S.same_item("2.6", "2.6.1")
    assert not S.same_item("2.6.1", "2.6.2") and not S.same_item("2", "2.6.1") and not S.same_item(None, "2.6.1")


def test_house_bands_element_totals(tmp_path):
    h = S.score(golden(tmp_path), run(tmp_path), [JOB])["jobs"][JOB]["house"]
    band = {S.row_key(r): r["band"] for r in h["rows"]}
    assert band == {"2.6|m2|pvcu": "b10",          # 12.5 vs 12; the firm text names the node's item
                    "2.6|nr|external": "b10",      # 2 vs 2
                    "2.5|m2|*": "b50",             # planted 130 vs 100 (the 999 check figure left out)
                    "1.1|m3|*": "unit_mismatch",   # ours in m only
                    "2.7|m2|*": "not_found"}       # planted miss
    walls = next(r for r in h["rows"] if r["element"] == "2.5")
    assert walls["ours"] == 130.0 and walls["firm"] == 100.0 and walls["ours_ids"] == ["e3.q1"]
    assert [S.row_key(r) for r in h["ours_only"]] == ["1.1|m|*"]
    assert h["rows_n"] == 5 and h["cum"]["le10"] == 2 and h["cum"]["le50"] == 3


def test_draft_reuses_the_count_once_bands(tmp_path):
    d = S.score(golden(tmp_path), run(tmp_path), [JOB])["jobs"][JOB]["draft"]
    assert d["refs"] == {"R2": "b10", "R3": "b10", "R4": "b10", "R5": "not_found", "R6": "not_found"}
    assert d["count_mode"].startswith("once") and d["cum"]["le10"] == 3 and d["lines"] == 5


def test_no_judged_draft_scores_the_other_stages(tmp_path):
    res = S.score(golden(tmp_path), run(tmp_path, draft=False), [JOB])["jobs"][JOB]
    assert res["draft"] is None and res["inventory"]["lines"] == 5


def test_refuses_a_golden_folder_that_is_not_a_drawn_set(tmp_path, capsys):
    g = golden(tmp_path)
    (g / "drawn-set.json").unlink()
    with pytest.raises(S.StageError, match="not a drawings-only"):
        S.score(g, run(tmp_path), [JOB])
    assert S.main(["--golden", str(g), "--run", str(tmp_path / "run-a"), "--job", JOB]) == 2
    assert "REFUSED" in capsys.readouterr().err


def test_same_files_give_the_same_bytes(tmp_path):
    g, r = golden(tmp_path), run(tmp_path)
    for out in ("o1", "o2"):
        assert S.main(["--golden", str(g), "--run", str(r), "--job", JOB, "--out", str(tmp_path / out)]) == 0
    for name in (S.OUT_JSON, S.OUT_MD):
        assert (tmp_path / "o1" / name).read_bytes() == (tmp_path / "o2" / name).read_bytes()
    assert "| F-900 | house | 5 element rows | 2/5 = 40%" in (tmp_path / "o1" / S.OUT_MD).read_text()


def test_compare_lists_what_moved_by_stage(tmp_path):
    g = golden(tmp_path)
    ks = json.loads(KS.read_text(encoding="utf-8"))
    e = copy.deepcopy(next(x for x in ks["entries"] if x["id"] == "e3"))
    ks["entries"].append(e | {"id": "e10", "node": "int_wall.unspecified", "element": "2.7.1", "group": "2.7"})
    a = run(tmp_path, "run-a")
    b = run(tmp_path, "run-b", qty=[("e1", 12.5), ("e2", 2), ("e3", 101), ("e4", 40), ("e10", 49)], ks=ks)
    assert S.main(["--golden", str(g), "--a", str(a), "--b", str(b), "--job", JOB, "--out", str(tmp_path / "c")]) == 0
    res = json.loads((tmp_path / "c" / "stage-compare.json").read_text())["jobs"][JOB]
    assert res["inventory"]["moves"] == [{"id": "R6", "a": "missing", "b": "covered", "way": "better"}]
    assert res["inventory"]["a"] == [3, 5] and res["inventory"]["b"] == [4, 5]
    hm = {m["id"]: (m["a"], m["b"], m["way"]) for m in res["house"]["moves"]}
    assert hm == {"2.5|m2|*": ("b50", "b10", "better"), "2.7|m2|*": ("not_found", "b10", "better")}
    assert res["house"]["worse"] == 0 and res["draft"]["moves"] == []
