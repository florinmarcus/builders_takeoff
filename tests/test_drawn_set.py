"""The drawings-only golden set (ADR 0073): the builder keeps drawn and unsure, drops not drawn with a log, refuses a
job with no tags; every scorer refuses a folder that is not an approved drawings-only set; the ledger has one score.
Made-up jobs, no firm data, no model."""
import json

import pytest

from evals import drawn_set as DS
from evals import judge as J
from evals import judge_nrm as N
from evals import ledger as LG
from evals import qty_compare as QC
from evals import run as R
from tests.test_evals import MAP, write_xlsx

CSV = ("section,description,quantity,unit\nWalls,Facing brick outer leaf,50,m2\nRoof,Lead flashing,10,m\n"
       "Extra,Skip hire,2,nr\nWalls,Wall ties,120,nr\n")


def ideal(tmp_path, finals=("drawn", "not_drawn", "unsure", "drawn"), tags=True):
    g = tmp_path / "ideal"
    (g / "F-900").mkdir(parents=True)
    (g / "F-900" / "takeoff.csv").write_text(CSV, encoding="utf-8")
    (g / "F-900" / "columns.json").write_text(json.dumps({"columns": {k: k for k in
                                              ("section", "description", "quantity", "unit")}}), encoding="utf-8")
    (g / "holdout.json").write_text('{"holdout": []}')
    if tags:
        firm = J.firm_lines(g, "F-900", ideal=True)
        (g / "F-900" / "drawn-tags.json").write_text(json.dumps({
            f["ref"]: {"key": N._key(f), "tag": t, "final": t, "searched": ["P001", "P002"] if t == "not_drawn" else None}
            for f, t in zip(firm, finals)}))
    return g


def test_keeps_drawn_and_unsure_drops_not_drawn_with_a_log(tmp_path):
    g = ideal(tmp_path)
    before = (g / "F-900" / "takeoff.csv").read_bytes()
    out = tmp_path / "drawn"
    assert DS.main(["--golden", str(g), "--out", str(out), "--jobs", "F-900"]) == 0
    assert (g / "F-900" / "takeoff.csv").read_bytes() == before                 # the ideal set is never changed
    assert not (g / DS.MARKER).exists()
    log = json.loads((out / "F-900" / DS.LOG_FILE).read_text())
    assert [(r["ref"], r["unit"], r["qty"], r["tag"], r["searched"]) for r in log] == [
        ("R3", "m", 10.0, "not_drawn", ["P001", "P002"])]
    assert "Lead" not in json.dumps(log)                                         # no firm text in the log
    with pytest.raises(R.RunError, match="not approved"):                        # not counted until Florin reads it
        J.firm_lines(out, "F-900")
    DS.approve(out, "test")
    firm = J.firm_lines(out, "F-900")
    assert [(f["ref"], f["description"]) for f in firm] == [                    # refs stay the same (memos fit)
        ("R2", "Facing brick outer leaf"), ("R4", "Skip hire"), ("R5", "Wall ties")]
    m = json.loads((out / DS.MARKER).read_text())["jobs"]["F-900"]
    assert (m["lines"], m["kept"], m["removed"]) == (4, 3, 1)
    assert (out / "holdout.json").exists() and (out / "F-900" / "drawn-tags.json").exists()


def test_a_job_with_no_tags_is_refused_and_nothing_is_written(tmp_path, capsys):
    g = ideal(tmp_path, tags=False)
    out = tmp_path / "drawn"
    assert DS.main(["--golden", str(g), "--out", str(out), "--jobs", "F-900"]) != 0
    assert "F-900: no drawn-tags.json" in capsys.readouterr().err
    assert not out.exists()                                                      # never silently keeps all lines


def test_tags_that_do_not_fit_the_take_off_are_refused(tmp_path):
    g = ideal(tmp_path)
    t = json.loads((g / "F-900" / "drawn-tags.json").read_text())
    t.pop("R5")
    (g / "F-900" / "drawn-tags.json").write_text(json.dumps(t))
    with pytest.raises(DS.NotDrawnSet, match="untagged 1"):
        DS.build(g, tmp_path / "drawn", ["F-900"])


def test_out_inside_the_ideal_set_is_refused(tmp_path):
    g = ideal(tmp_path)
    with pytest.raises(DS.NotDrawnSet, match="beside the ideal set"):
        DS.build(g, g / "drawn", ["F-900"])


def test_xlsx_rows_are_dropped_and_refs_kept(tmp_path):
    g = tmp_path / "ideal"
    (g / "F-901").mkdir(parents=True)
    write_xlsx(g / "F-901" / "takeoff.xlsx")
    (g / "F-901" / "columns.json").write_text(json.dumps(MAP | {"sheet": "Take-off"}))
    firm = J.firm_lines(g, "F-901", ideal=True)
    drop = {firm[1]["ref"]}
    (g / "F-901" / "drawn-tags.json").write_text(json.dumps({
        f["ref"]: {"key": N._key(f), "tag": "not_drawn" if f["ref"] in drop else "drawn",
                   "final": "not_drawn" if f["ref"] in drop else "drawn"} for f in firm}))
    DS.build(g, tmp_path / "drawn", ["F-901"])
    assert DS.approve(tmp_path / "drawn", "test")["jobs"]["F-901"]["removed"] == 1
    left = J.firm_lines(tmp_path / "drawn", "F-901")
    assert [f["ref"] for f in left] == [f["ref"] for f in firm if f["ref"] not in drop]
    assert len(left) == len(firm) - 1 and len(firm) > 2


def test_scorers_refuse_a_folder_that_is_not_a_drawings_only_set(tmp_path):
    g = ideal(tmp_path)
    with pytest.raises(R.RunError, match="not a drawings-only golden set"):
        J.firm_lines(g, "F-900")                                                 # every scorer reads through this
    out = tmp_path / "drawn"
    DS.build(g, out, ["F-900"])
    DS.approve(out, "test")
    with pytest.raises(R.RunError, match="not in the drawings-only set"):
        J.firm_lines(out, "F-999")
    (out / "F-900" / "takeoff.csv").write_text(CSV, encoding="utf-8")           # a full take-off put back by hand
    with pytest.raises(R.RunError, match="changed since"):
        J.firm_lines(out, "F-900")


def test_no_full_score_path_is_left(tmp_path, capsys):
    with pytest.raises(SystemExit):
        QC.main(["compare", "--golden", "g", "--a", "a", "--b", "b", "--drawn"])
    with pytest.raises(SystemExit):
        LG.main(["add-qty", "--golden", "g", "--weights", "w", "--runs", "r", "--label", "x", "--drawn"])
    led = tmp_path / "scores.csv"
    old = {"when": "t", "label": "old", "set": "work", "job": "F-002", "qty_lines": "10", "qty_right": "5",
           "money_right": "0.5", "count_mode": "once", "drawn": ""}
    LG.append([old, old | {"label": "new"}], led)
    rows = LG.read(led)
    assert {r["drawn"] for r in rows} == {LG.SET}                                # every new row: the drawings-only set
    rows[0]["drawn"] = ""                                                        # an old full-set row in the history
    assert [r["label"] for r in rows if LG.headline(r)] == ["new"]
    assert "old: full firm set" in LG.qty_table(rows)                            # only with --history, labelled


def test_implied_is_kept_old_unsure_counts_as_implied_and_the_log_shows_the_class(tmp_path):
    g = ideal(tmp_path, finals=("implied", "not_shown", "unsure", "drawn"))
    out = tmp_path / "drawn"
    DS.build(g, out, ["F-900"])
    log = json.loads((out / "F-900" / DS.LOG_FILE).read_text())
    assert [(r["ref"], r["class"]) for r in log] == [("R3", "not_shown")]
    assert "| R3 |" in DS.log_table(out, "F-900") and "| not_shown |" in DS.log_table(out, "F-900")
    DS.approve(out, "test")
    assert [f["ref"] for f in J.firm_lines(out, "F-900")] == ["R2", "R4", "R5"]
