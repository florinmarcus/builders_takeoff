"""Drawings-only tag (ADR 0060): votes, the find check, memo, and the headline set. A made-up job, no model."""
import json
import re

from evals import drawn as T


def make_job(tmp_path):
    g, out = tmp_path / "ideal", tmp_path / "ks-F-900"
    (g / "F-900").mkdir(parents=True)
    (g / "F-900" / "takeoff.csv").write_text(
        "section,description,quantity,unit\nWalls,Facing brick outer leaf,50,m2\nRoof,Lead flashing,10,m\n"
        "Extra,Skip hire,2,nr\n", encoding="utf-8")
    (g / "F-900" / "columns.json").write_text(json.dumps({"columns": {k: k for k in
                                              ("section", "description", "quantity", "unit")}}), encoding="utf-8")
    (out / "transcripts").mkdir(parents=True)
    (out / "transcripts" / "P001.md").write_text("---\nref: P001\n---\nElevation: facing brick outer leaf.\n",
                                                 encoding="utf-8")
    (out / "transcripts" / "P002.md").write_text("---\nref: P002\n---\nRoof plan: lead flashing to abutment.\n",
                                                 encoding="utf-8")
    (out / "scrapbook.json").write_text(json.dumps({"entries": [
        {"ref": "P001", "kind": "elevation", "title": "Elevations"},
        {"ref": "P002", "kind": "roof", "title": "Roof plan"}]}), encoding="utf-8")
    return g, out


def fake(calls):
    def call(text):
        calls.append(text)
        n = len(re.findall(r"^L\d+ \|", text, re.M))
        lines = re.findall(r"^L(\d+) \| (.*)$", text, re.M)
        if "pick which drawing pages" in text:
            ms = re.findall(r"^M(\d+) \|", text, re.M)
            return json.dumps({"picks": [{"piece": f"M{m}", "pages": ["P001", "P002"]} for m in ms]}), 0.0
        if "prove them" in text:
            return json.dumps({"pieces": [{"piece": f"L{i}", "found": "lead" in t.lower(), "page": "P002",
                                           "what": "lead flashing"} for i, t in lines]}), 0.0
        return json.dumps({"pieces": [{"piece": f"L{i}", "tag": "drawn" if "brick" in t.lower() else "not_drawn",
                                       "page": "P001", "what": "facing brick"} for i, t in lines]}), 0.0
    return call


def test_tags_votes_find_and_memo(tmp_path):
    g, out = make_job(tmp_path)
    calls = []
    res = T.tag_job(g, out, "F-900", fake(calls))
    finals = sorted(v["final"] for v in res.values())
    assert finals == ["drawn", "not_drawn", "unsure"]          # brick drawn; lead found by the check; skip not
    assert all(len(v["votes"]) == 3 for v in res.values())
    assert T.drawn_refs(g, "F-900") == {r for r, v in res.items() if v["final"] != "not_drawn"}
    n = len(calls)
    T.tag_job(g, out, "F-900", fake(calls))                    # remembered: no new calls
    assert len(calls) == n


def test_holdout_refused(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        T.tag_job(tmp_path, tmp_path, "F-003", None)
