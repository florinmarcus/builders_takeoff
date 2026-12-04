"""W2.8: the golden builder (ADR 0019) against a fake Dropbox. Every path and file here is made up."""
import csv
import importlib.util
import io
import json
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gb = _load("golden_build")
dm = _load("dropbox_map")
KEY = "sl.FAKE-content-key-0123456789"

FILES = {
    "/Jobs/J-1 Made Up Road/Take Off.xlsx": b"made-up take-off",
    "/Jobs/J-1 Made Up Road/Quickscale/101 Ground floor plan.pdf": b"%PDF made-up plan",
    "/Jobs/J-1 Made Up Road/Quickscale/Walls.pdf": b"%PDF made-up mark-up",
    "/Jobs/J-1 Made Up Road/Quickscale/101 site.dwg": b"made-up CAD",
    "/Jobs/J-1 Made Up Road/Copy/101 Ground floor plan.pdf": b"%PDF made-up plan",
    "/Jobs/J-1 Made Up Road/Other/101 Ground floor plan.pdf": b"%PDF a different plan",
    "/Jobs/J-2 Example Close/Quotation.pdf": b"%PDF made-up quote",
    "/Jobs/J-2 Example Close/Drawings/201 Elevations.pdf": b"%PDF made-up elevations",
    "/Jobs/J-2 Example Close/Invoice 7.pdf": b"%PDF made-up invoice",
}
MANIFEST = [
    ("J-1 Made Up Road", "reference", "/Jobs/J-1 Made Up Road/Take Off.xlsx"),
    ("J-1 Made Up Road", "input", "/Jobs/J-1 Made Up Road/Quickscale/101 Ground floor plan.pdf"),
    ("J-1 Made Up Road", "input", "/Jobs/J-1 Made Up Road/Copy/101 Ground floor plan.pdf"),
    ("J-1 Made Up Road", "input", "/Jobs/J-1 Made Up Road/Other/101 Ground floor plan.pdf"),
    ("J-1 Made Up Road", "input", "/Jobs/J-1 Made Up Road/Quickscale/101 site.dwg"),
    ("J-1 Made Up Road", "markup", "/Jobs/J-1 Made Up Road/Quickscale/Walls.pdf"),
    ("J-2 Example Close", "reference", "/Jobs/J-2 Example Close/Quotation.pdf"),
    ("J-2 Example Close", "input", "/Jobs/J-2 Example Close/Drawings/201 Elevations.pdf"),
]


class FakeDropbox:
    """get_temporary_link, then a GET of the link. Records every path asked for."""

    def __init__(self, files=FILES, fail=None):
        self.files, self.asked, self.fail = dict(files), [], fail or {}

    def open(self, req, timeout=None):
        if req.full_url == gb.LINK_API:
            assert req.get_header("Authorization") == f"Bearer {KEY}"
            path = json.loads(req.data)["path"]
            self.asked.append(path)
            if path in self.fail:
                code, body = self.fail[path]
                raise urllib.error.HTTPError(req.full_url, code, "x", Message(), io.BytesIO(body))
            return io.BytesIO(json.dumps({"link": "https://dl.example.invalid" + path}).encode())
        return io.BytesIO(self.files[req.full_url.replace("https://dl.example.invalid", "")])


@pytest.fixture
def setup(tmp_path):
    db = tmp_path / "registry.sqlite"
    con = dm.connect(db)
    with con:
        for path, data in FILES.items():
            name = path.rsplit("/", 1)[1]
            con.execute("INSERT INTO entries (path_lower, path, name, ext, tag, size, content_hash) "
                        "VALUES (?, ?, ?, ?, 'file', ?, ?)",
                        (path.lower(), path, name, Path(name).suffix.lower(), len(data), gb.dropbox_hash(data)))
        for _, _, path in MANIFEST:
            con.execute("INSERT INTO golden VALUES (?, '2026-12-03')", (path.lower(),))
    con.close()
    manifest = tmp_path / "golden-manifest.csv"
    _write_manifest(manifest, MANIFEST)
    return db, manifest, tmp_path / "golden"


def _write_manifest(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "role", "path"])
        w.writerows(rows)


def _run(setup, fake, *extra, answer="yes"):
    db, manifest, golden = setup
    out = gb.main(["build", "--db", str(db), "--manifest", str(manifest), "--golden", str(golden), *extra],
                  key_prompt=lambda _: KEY, ask=lambda _: answer, opener=fake, sleep=lambda s: None)
    return out, golden


def test_dropbox_hash_matches_the_published_example_shape():
    assert gb.dropbox_hash(b"") == gb.hashlib.sha256(b"").hexdigest()
    two_blocks = b"a" * (gb.BLOCK + 1)
    expected = gb.hashlib.sha256(gb.hashlib.sha256(b"a" * gb.BLOCK).digest()
                                 + gb.hashlib.sha256(b"a").digest()).hexdigest()
    assert gb.dropbox_hash(two_blocks) == expected


def test_layout_keeps_the_answer_away_from_the_drawings(setup, capsys):
    fake = FakeDropbox()
    assert _run(setup, fake)[0] == 0
    golden = setup[2]
    f1, f2 = golden / "F-001", golden / "F-002"
    assert (f1 / "takeoff.xlsx").read_bytes() == b"made-up take-off"
    assert sorted(p.name for p in (f1 / "drawings").iterdir()) == ["101 Ground floor plan (2).pdf",
                                                                    "101 Ground floor plan.pdf"]
    assert (f1 / "answer" / "markup" / "Walls.pdf").exists()
    assert not (f1 / "takeoff.csv").exists() and not list(f2.glob("takeoff.*"))
    assert (f2 / "answer" / "Quotation.pdf").exists()          # a PDF reference never sits with the drawings
    assert [p.name for p in (f2 / "drawings").iterdir()] == ["201 Elevations.pdf"]
    assert "/Jobs/J-1 Made Up Road/Quickscale/101 site.dwg" not in fake.asked         # CAD listed, not copied
    assert "/Jobs/J-1 Made Up Road/Copy/101 Ground floor plan.pdf" not in fake.asked  # same file kept once
    record = json.loads((golden / "golden.v1.json").read_text())
    assert [c["id"] for c in record["cases"]] == ["F-001", "F-002"]
    assert "Made Up Road" not in (golden / "golden.v1.json").read_text()
    idmap = (golden.parent / "golden-id-map.csv").read_text()
    assert "F-001,J-1 Made Up Road" in idmap
    out = capsys.readouterr().out
    assert "sha256" in out and KEY not in out


def test_refuses_a_file_not_marked_golden(setup):
    db, manifest, _ = setup
    _write_manifest(manifest, MANIFEST + [("J-2 Example Close", "input", "/Jobs/J-2 Example Close/Invoice 7.pdf")])
    fake = FakeDropbox()
    assert _run(setup, fake)[0] == 1
    assert fake.asked == []                                    # refused before any request


def test_refuses_an_unknown_role_and_a_case_without_one_reference(setup, tmp_path):
    db, manifest, _ = setup
    _write_manifest(manifest, [("J-1 Made Up Road", "solution", MANIFEST[0][2])])
    with pytest.raises(gb.BuildError, match="role must be"):
        gb.load_plan(db, manifest)
    _write_manifest(manifest, MANIFEST[1:2])
    with pytest.raises(gb.BuildError, match="exactly one reference"):
        gb.load_plan(db, manifest)


def test_answer_role_goes_with_the_answer_never_as_the_takeoff():
    placed = gb.place([{"role": "reference", "path": "/Jobs/J-4/BoQ.xlsx", "hash": "a"},
                       {"role": "answer", "path": "/Jobs/J-4/Collection Sheet.xlsx", "hash": "b"}])
    assert [p["dest"] for p in placed] == ["takeoff.xlsx", "answer/Collection Sheet.xlsx"]


def test_no_consent_no_key_no_read(setup):
    fake = FakeDropbox()
    assert _run(setup, fake, answer="not yet")[0] == 1
    assert fake.asked == [] and not setup[2].exists()


def test_dry_run_reads_nothing(setup, capsys):
    fake = FakeDropbox()
    assert _run(setup, fake, "--dry-run", answer="no")[0] == 0
    assert fake.asked == [] and not setup[2].exists()
    assert "Nothing read" in capsys.readouterr().out


def test_hash_mismatch_is_not_kept(setup):
    bad = dict(FILES)
    bad["/Jobs/J-2 Example Close/Quotation.pdf"] = b"%PDF changed since the scan"
    assert _run(setup, FakeDropbox(bad))[0] == 1
    assert not (setup[2] / "F-002" / "answer" / "Quotation.pdf").exists()


def test_a_second_run_carries_on_without_downloading_again(setup):
    _run(setup, FakeDropbox())
    again = FakeDropbox()
    assert _run(setup, again)[0] == 0
    assert again.asked == []


def test_one_case_at_a_time_keeps_its_id_and_the_other_cases(setup):
    _run(setup, FakeDropbox(), "--case", "J-2 Example Close")
    golden = setup[2]
    assert (golden / "F-002" / "answer" / "Quotation.pdf").exists() and not (golden / "F-001").exists()
    _run(setup, FakeDropbox(), "--case", "J-1 Made Up Road")
    record = json.loads((golden / "golden.v1.json").read_text())
    assert [c["id"] for c in record["cases"]] == ["F-001", "F-002"]


def test_expired_key_and_missing_scope_say_what_to_do(setup, capsys):
    ref = MANIFEST[0][2]
    assert _run(setup, FakeDropbox(fail={ref: (401, b"expired")}))[0] == 1
    assert "expired" in capsys.readouterr().out
    body = json.dumps({"error_summary": "missing_scope/", "error": {"required_scope": "files.content.read"}})
    assert _run(setup, FakeDropbox(fail={ref: (401 + 8, body.encode())}))[0] == 1   # 409 with missing_scope
    assert "files.content.read" in capsys.readouterr().out


def _record(setup, *extra):
    db, manifest, golden = setup
    return gb.main(["record", "--db", str(db), "--manifest", str(manifest), "--golden", str(golden), *extra],
                   key_prompt=lambda _: pytest.fail("record must not ask for a key"),
                   ask=lambda _: pytest.fail("record must not read from Dropbox"))


def test_record_writes_a_new_version_with_left_out_and_never_edits(setup, capsys):
    _run(setup, FakeDropbox())
    golden = setup[2]
    v1 = (golden / "golden.v1.json").read_bytes()
    assert _record(setup, "--version", "2", "--left-out", "J-2 Example Close: no measured reference") == 0
    v2 = json.loads((golden / "golden.v2.json").read_text())
    assert v2["version"] == "golden.v2" and [c["id"] for c in v2["cases"]] == ["F-001", "F-002"]
    assert v2["left_out"] == [{"id": "F-002", "why": "no measured reference"}]
    assert "Example Close" not in (golden / "golden.v2.json").read_text()
    assert (golden / "golden.v1.json").read_bytes() == v1                  # the old version is untouched
    assert "golden.v2.json  sha256" in capsys.readouterr().out
    assert _record(setup, "--version", "2") == 1                            # never edited
    assert "never an edit" in capsys.readouterr().out


def test_record_refuses_missing_or_changed_files_and_bad_left_out(setup, capsys):
    _run(setup, FakeDropbox())
    golden = setup[2]
    (golden / "F-001" / "takeoff.xlsx").write_bytes(b"edited by hand")
    assert _record(setup, "--version", "2") == 1
    assert "missing or changed" in capsys.readouterr().out and not (golden / "golden.v2.json").exists()
    (golden / "F-001" / "takeoff.xlsx").write_bytes(b"made-up take-off")
    assert _record(setup, "--version", "2", "--left-out", "No Such Job: x") == 1
    assert _record(setup, "--version", "2", "--left-out", "J-2 Example Close") == 1      # a reason is needed
    assert _record(setup, "--version", "1") == 1
    assert not (golden / "golden.v2.json").exists()


def test_delete_needs_yes_and_removes_folder_and_id_map(setup):
    _run(setup, FakeDropbox())
    golden = setup[2]
    assert gb.main(["delete", "--golden", str(golden)]) == 1 and golden.exists()
    assert gb.main(["delete", "--golden", str(golden), "--yes"]) == 0
    assert not golden.exists() and not (golden.parent / "golden-id-map.csv").exists()


def test_golden_folder_inside_the_repo_is_refused():
    with pytest.raises(gb.BuildError, match="outside the repo"):
        gb.check_golden_folder(ROOT / "golden")


def test_file_names_are_made_safe_for_windows():
    assert gb.safe_name("Truss layout:Profiles.pdf") == "Truss layout_Profiles.pdf"
    assert gb.safe_name('a<b>c"d|e?f*.pdf') == "a_b_c_d_e_f_.pdf"
    assert gb.safe_name("notes. ") == "notes"
    assert gb.safe_name("CON.pdf") == "_CON.pdf"
    placed = gb.place([{"role": "input", "path": "/Jobs/J-3/Truss layout:Profiles.pdf", "hash": "h"}])
    assert placed[0]["dest"] == "drawings/Truss layout_Profiles.pdf"
