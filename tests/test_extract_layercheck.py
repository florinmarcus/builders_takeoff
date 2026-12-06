"""P121 check B: the verdict is read from the answer; an error is said, never hidden as 'unsure'."""
import json
import types

import pytest

pytest.importorskip("pymupdf")

from extract import layercheck as L  # noqa: E402
from tests.test_extract_pages import make_pdf  # noqa: E402


def fake_run(stdout):
    def run(*a, **k):
        return types.SimpleNamespace(stdout=stdout)
    return run


@pytest.fixture
def plan(tmp_path):
    pdf = tmp_path / "plan.pdf"
    make_pdf(pdf, [(841, 594, [], 5)])
    return pdf


def test_verdict_from_the_answer(plan, tmp_path, monkeypatch):
    ans = json.dumps({"verdict": "partial", "red_on": "two rooms", "reason": "only some rooms",
                      "missing": [{"cells": ["A1"], "what": "hall"}]})
    monkeypatch.setattr(L.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(L.subprocess, "run", fake_run(json.dumps({"result": ans})))
    r = L.check(plan, 1, ["-"], [], tmp_path / "o")
    assert r["verdict"] == "partial" and r["missing"][0]["what"] == "hall"
    assert json.loads((tmp_path / "o" / "layercheck.json").read_text())["verdict"] == "partial"


def test_usage_limit_is_said(plan, tmp_path, monkeypatch):
    out = {"is_error": True, "result": "You've hit your weekly limit", "api_error": "usage_limit_reached"}
    monkeypatch.setattr(L.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(L.subprocess, "run", fake_run(json.dumps(out)))
    r = L.check(plan, 1, ["-"], [], tmp_path / "o")
    assert r["verdict"] == "unsure" and "weekly limit" in r["reason"] and r["error"]


def test_odd_verdict_is_unsure(plan, tmp_path, monkeypatch):
    monkeypatch.setattr(L.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(L.subprocess, "run", fake_run(json.dumps({"result": '{"verdict": "mostly"}'})))
    assert L.check(plan, 1, ["-"], [], tmp_path / "o")["verdict"] == "unsure"


def test_missing_space_becomes_a_question_with_its_wall_run(plan, tmp_path, monkeypatch):
    ans = json.dumps({"verdict": "partial", "missing": [{"cells": ["A1"], "what": "hall walls", "maybe": "core"}]})
    monkeypatch.setattr(L.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(L.subprocess, "run", fake_run(json.dumps({"result": ans})))
    r = L.check(plan, 1, ["-"], ["-"], tmp_path / "o")
    q = r["missing"][0]
    assert q["cells"] == ["A1"] and q["maybe"] == "core" and "lined?" in q["question"]
