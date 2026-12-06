"""P121 step 5: layer facts, the answer read safely, and the cache."""
import json
import types

import pytest

pytest.importorskip("pymupdf")

from extract import layermeaning as M  # noqa: E402
from tests.test_extract_pages import make_pdf  # noqa: E402


def test_facts_list_layers_longest_first_and_skip_tiny():
    segs = {"A": [(0, 0, 10, 0)] * 3, "B": [(0, 0, 100, 0), (0, 0.25, 100, 0.25), (0, 5, 100, 5)], "C": [(0, 0, 1, 0)]}
    rows = M.facts(segs, 50)
    assert [r["layer"] for r in rows] == ["B", "A"] and [r["n"] for r in rows] == [1, 2]
    assert rows[0]["paired_share"] == pytest.approx(0.67, abs=0.01)


def test_answer_read_safely():
    data = {"layers": [{"n": 1, "layer": "P Plasterboard"}, {"n": 2, "layer": "0"}, {"n": 3, "layer": "X"}]}
    ans = {"layers": [{"n": 1, "kind": "board", "why": "pairs on wall faces"}, {"n": 2, "kind": "magic"},
                      {"n": 9, "kind": "board"}, "junk"]}
    got = M.read(ans, data)
    assert got["P Plasterboard"]["kind"] == "board"
    assert got["0"]["kind"] == "other" and got["X"] == {"kind": "other", "why": "not answered"}


def test_only_a_real_answer_is_cached(tmp_path, monkeypatch):
    pdf = tmp_path / "plan.pdf"
    make_pdf(pdf, [(841, 594, [(700, 550, "Scale 1:50")], 5)])
    monkeypatch.setattr(M.shutil, "which", lambda _: "claude")
    err = json.dumps({"is_error": True, "result": "You've hit your weekly limit"})
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=err))
    r = M.meaning(pdf, 1, tmp_path / "o")
    assert "weekly limit" in r["error"] and not list((tmp_path / "o").glob("layers.*.json"))
    ok = json.dumps({"result": json.dumps({"layers": [{"n": 1, "kind": "wall_internal", "why": "faces"}]})})
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=ok))
    r = M.meaning(pdf, 1, tmp_path / "o")
    assert r["layers"]["-"]["kind"] == "wall_internal" and len(list((tmp_path / "o").glob("layers.*.json"))) == 1
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: pytest.fail("cache not used"))
    assert M.meaning(pdf, 1, tmp_path / "o")["layers"]["-"]["kind"] == "wall_internal"
