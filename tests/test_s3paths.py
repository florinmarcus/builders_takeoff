"""The S3 data map in code (evals/s3paths.py) matches its design page, and the calibrated take-offs are the default
(W1.208; architecture/design/data-map.md). No network: the copy step is replaced."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from evals import expected_set as E
from evals import s3paths as S

DOC = Path(__file__).resolve().parents[1] / "architecture" / "design" / "data-map.md"


def _table_prefixes() -> set[str]:
    rows = [r for r in DOC.read_text().splitlines() if r.startswith("| `")]
    return {re.match(r"\| `([^`]+)`", r).group(1) for r in rows}


def test_every_prefix_in_code_is_a_row_of_the_data_map():
    rows = _table_prefixes()
    for name, prefix in S.PREFIXES.items():
        under = prefix[len(S.ROOT):]
        want = under + "*" if not under.endswith("/") else under
        assert any(r == want or r.startswith(want) for r in rows), (name, want)


def test_the_marker_and_pointer_are_rows_and_match_the_code():
    rows = _table_prefixes()
    assert S.PREFIXES["calibrated"][len(S.ROOT):] + S.MARKER in rows
    assert S.POINTER[len(S.ROOT):] in rows
    assert S.MARKER == E.MARKER


def test_bucket_and_region_are_the_data_maps():
    text = DOC.read_text()
    assert f"Bucket `{S.BUCKET}`, region `{S.REGION}`" in text
    assert S.CALIBRATED == f"s3://{S.BUCKET}/takeoff/bt-cloud/calibrated/"


def test_no_other_code_holds_the_bucket_name():
    root = Path(__file__).resolve().parents[1]
    hits = [p for d in ("evals", "bim", "tools", "takeoff", "ai") for p in (root / d).rglob("*.py")
            if S.BUCKET in p.read_text(encoding="utf-8") and p.name != "s3paths.py"]
    assert hits == []


def test_require_reads_the_calibrated_take_offs_by_default(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(S, "_sync", lambda address, into: seen.append(address))
    with pytest.raises(E.NotExpectedSet, match="no expected-set.json"):
        E.require(None, tmp_path, "F-002")
    assert seen == [S.CALIBRATED]


def test_a_local_folder_is_used_as_it_is_with_no_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "_sync", lambda *a: pytest.fail("copied a local folder"))
    assert S.local_dir(tmp_path) == tmp_path
    with pytest.raises(E.NotExpectedSet):
        E.require(tmp_path, tmp_path, "F-002")


def test_an_address_outside_takeoff_is_refused(monkeypatch):
    monkeypatch.setattr(S, "_sync", lambda *a: pytest.fail("copied"))
    with pytest.raises(ValueError, match="refused"):
        S.local_dir(f"s3://{S.BUCKET}/private/")
    with pytest.raises(ValueError, match="refused"):
        S.local_dir("s3://another-bucket/takeoff/")


def test_the_copy_goes_outside_the_repo(monkeypatch):
    monkeypatch.setattr(S, "_sync", lambda *a: None)
    root = Path(__file__).resolve().parents[1]
    got = S.local_dir(S.uri("calibrated", "F-002"))
    assert root not in got.resolve().parents and got.name == "F-002"


def test_each_copy_is_fresh_so_a_withdrawn_file_is_not_read(monkeypatch):
    calls = []

    def fake(address, into):
        calls.append(into)
        if len(calls) == 1:
            (into / "expected-set.json").write_text("{}")
    monkeypatch.setattr(S, "_sync", fake)
    first = S.local_dir(None)
    second = S.local_dir(None)
    assert (first / "expected-set.json").exists()
    assert first != second and not (second / "expected-set.json").exists()
    assert second.name == "calibrated"


def test_real_run_refuses_an_address_outside_takeoff(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    pytest.importorskip("pymupdf")
    from real_run import _local
    with pytest.raises(SystemExit, match="refused"):
        _local(f"s3://{S.BUCKET}/private/jobs.json", tmp_path)


def test_the_plain_judge_without_expected_reads_the_calibrated_take_offs(monkeypatch, tmp_path):
    from evals import expected_judge as J
    seen = []
    monkeypatch.setattr(S, "_sync", lambda address, into: seen.append(address))
    code = J.main(["--golden", str(tmp_path), "--run", str(tmp_path), "--job", "F-002"])
    assert seen == [S.CALIBRATED]
    assert J.main(["--run", str(tmp_path), "--job", "F-002"]) == 2 and seen == [S.CALIBRATED] * 2   # W1.196: no --golden
    assert code == 2                          # the empty copy has no approved set: refused
