"""W2.6: the mock firm Dropbox, its fence, the score and the read step (ADR 0016). Everything here is made up."""
import importlib.util
import io
import json
import re
import sqlite3
import urllib.error
import zipfile
import zlib
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mock = _load("mock_dropbox")
dm = _load("dropbox_map")
score = _load("dropbox_score")
read = _load("dropbox_read")


class Recorder:
    """A fake opener: records every request and answers from a small script."""

    def __init__(self, answers=None):
        self.calls, self.answers = [], answers or {}

    def open(self, req, timeout=None):
        self.calls.append((req.full_url, req.data))
        for prefix, answer in self.answers.items():
            if req.full_url.startswith(prefix):
                if isinstance(answer, Exception):
                    raise answer
                return io.BytesIO(answer(req) if callable(answer) else answer)
        return io.BytesIO(b"{}")


def _http(code, body=b"{}"):
    return urllib.error.HTTPError("https://x", code, "error", Message(), io.BytesIO(body))


# ---------------------------------------------------------------- the fence

@pytest.mark.parametrize("path", ["/Discovery-Mock", "/Discovery-Mock/", "/discovery-mock/Jobs/a.pdf",
                                  "/DISCOVERY-MOCK/x"])
def test_fence_allows_the_mock_folder(path):
    assert mock.fenced(path) == path


@pytest.mark.parametrize("path", ["/", "", "/Camera Uploads/IMG_1.jpg", "/Discovery-Mockery/x", "Discovery-Mock/x",
                                  "/Discovery-Mock/../Camera Uploads", "/Discovery-Mock/./x", "//Discovery-Mock/x",
                                  "/Other/Discovery-Mock/x", "/Discovery-Mock\\..\\x"])
def test_fence_refuses_everything_else(path):
    with pytest.raises(mock.FenceError):
        mock.fenced(path)


@pytest.mark.parametrize("action", [lambda d: d.upload("/Camera Uploads/x.jpg", b"x"),
                                    lambda d: d.delete("/Camera Uploads"),
                                    lambda d: d.delete("/"),
                                    lambda d: d.api("files/delete_v2", {"path": "/Photos"}, "/Photos")])
def test_writes_outside_the_fence_never_reach_the_network(action):
    rec = Recorder()
    with pytest.raises(mock.FenceError):
        action(mock.TestDropbox(opener=rec))
    assert rec.calls == []


@pytest.mark.parametrize("body", [
    {"path": "/Camera Uploads/x.jpg"},
    {"commit_info": {"path": "/Camera Uploads/x.jpg", "mode": "overwrite"}},
    {"from_path": "/Discovery-Mock/a.pdf", "to_path": "/Photos/a.pdf"},
    {"entries": [{"path": "/Discovery-Mock/a"}, {"path": "/"}]},
    {"path": ["/Discovery-Mock/a"]},
])
def test_fence_checks_every_path_in_the_body(body):
    rec = Recorder()
    with pytest.raises(mock.FenceError):
        mock.TestDropbox(opener=rec).api("files/delete_v2", body, "/Discovery-Mock/a")
    assert rec.calls == []


def test_fence_lets_a_clean_body_through():
    rec = Recorder()
    body = {"commit_info": {"path": "/Discovery-Mock/a.pdf"}, "from_path": "/Discovery-Mock/b", "duration": 60}
    mock.TestDropbox(opener=rec).api("files/get_temporary_upload_link", body, "/Discovery-Mock/a.pdf")
    assert len(rec.calls) == 1


def test_write_endpoints_are_only_upload_link_and_delete():
    source = (ROOT / "tools" / "mock_dropbox.py").read_text()
    assert set(re.findall(r'"(files/[a-z0-9_/]+)"', source)) == {"files/get_temporary_upload_link", "files/delete_v2"}
    assert "permanently_delete" not in source and "Camera Uploads" not in source


def test_teardown_deletes_only_the_mock_root():
    rec = Recorder()
    assert mock.main(["teardown"], dbx=mock.TestDropbox(opener=rec)) == 0
    assert len(rec.calls) == 1
    url, data = rec.calls[0]
    assert url.endswith("files/delete_v2") and json.loads(data) == {"path": "/Discovery-Mock"}


def test_seed_uploads_each_file_with_a_temporary_link():
    rec = Recorder({mock.API + "files/get_temporary_upload_link":
                    lambda req: json.dumps({"link": "https://upload.example.invalid/" +
                                            str(len(json.loads(req.data)["commit_info"]["path"]))}).encode()})
    n = mock.seed(mock.TestDropbox(opener=rec), say=lambda s: None)
    assert n == len(mock.firm()) and len(rec.calls) == 2 * n
    asks = [json.loads(d) for u, d in rec.calls if u.endswith("get_temporary_upload_link")]
    assert all(a["commit_info"]["path"].startswith("/Discovery-Mock/") for a in asks)
    assert {a["commit_info"]["client_modified"][:4] for a in asks} == {"2021", "2022", "2023", "2024"}
    uploads = [d for u, d in rec.calls if u.startswith("https://upload.example.invalid/")]
    assert sorted(uploads) == sorted(f["data"] for f in mock.firm())


def test_seed_stops_plainly_when_the_dropbox_is_full():
    rec = Recorder({mock.API: _http(409, b'{"error_summary": "path/insufficient_space/"}')})
    with pytest.raises(SystemExit, match="full"):
        mock.seed(mock.TestDropbox(opener=rec), say=lambda s: None)


# ---------------------------------------------------------------- the mock firm and its key

def test_answer_key_in_git_matches_the_mock():
    assert (ROOT / "examples" / "discovery-mock" / "answer-key.json").read_text() == mock.key_json(), \
        "run: python tools/mock_dropbox.py key > examples/discovery-mock/answer-key.json"


def test_mock_firm_shape():
    files, key = mock.firm(), mock.answer_key()
    assert sum(len(f["data"]) for f in files) < 50_000_000
    assert len(key["jobs"]) == 8
    assert {f["type"] for f in files} == set(mock.TYPES)
    assert 3 <= len(key["golden"]) < len(key["jobs"])                    # some golden, some not
    assert key["golden_hidden_in_email"] == ["J2209 - Mockford Avenue kitchen"]
    assert {mock.modified(f)[:4] for f in files if f["job"]} == {"2021", "2022", "2023", "2024"}
    names = [f["path"].rsplit("/", 1)[1] for f in files]
    assert any(n.startswith("Copy of ") for n in names)
    data = [f["data"] for f in files]
    assert len(data) > len(set(data))                                      # exact duplicates
    assert any("Superseded" in f["path"] for f in files)                   # old revisions


def test_generated_files_are_real_formats():
    for f in mock.firm():
        ext, data = Path(f["path"]).suffix.lower(), f["data"]
        if ext == ".pdf":
            assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF"), f["path"]
        elif ext == ".jpg":
            assert data[:2] == b"\xff\xd8" and data[-2:] == b"\xff\xd9", f["path"]
        elif ext in (".xlsx", ".docx", ".zip"):
            assert zipfile.ZipFile(io.BytesIO(data)).testzip() is None, f["path"]


def test_mock_holds_no_real_contact_details():
    blob = b"\n".join(f["data"] for f in mock.firm()) + "\n".join(f["path"] for f in mock.firm()).encode()
    assert set(re.findall(rb"@([a-z.]+)", blob)) <= {b"builder.example.invalid"}
    assert not re.search(rb"\b0\d{4} ?\d{6}\b", blob)                      # no phone numbers


def test_build_writes_the_files(tmp_path):
    assert mock.build(tmp_path) == len(mock.firm())
    assert (tmp_path / "Admin" / "Timesheets.xlsx").is_file()


# ---------------------------------------------------------------- offline run of the stages

class MockListing:
    """Dropbox's listing calls, answered from the mock firm as if seeded under /Discovery-Mock."""

    def __init__(self, page=15):
        files = mock.firm()
        folders = sorted({"/".join(f["path"].split("/")[:i]) for f in files for i in range(1, f["path"].count("/") + 1)})
        entries = [{".tag": "folder", "name": "Discovery-Mock", "path_lower": "/discovery-mock",
                    "path_display": "/Discovery-Mock"}]
        entries += [{".tag": "folder", "name": p.rsplit("/", 1)[-1], "path_lower": f"/discovery-mock/{p}".lower(),
                     "path_display": f"/Discovery-Mock/{p}"} for p in folders]
        entries += [{".tag": "file", "name": f["path"].rsplit("/", 1)[-1], "id": f"id:{n}", "size": len(f["data"]),
                     "path_lower": f"/discovery-mock/{f['path']}".lower(), "path_display": f"/Discovery-Mock/{f['path']}",
                     "client_modified": "2022-01-01T00:00:00Z", "content_hash": f"{n:064d}"}
                    for n, f in enumerate(files)]
        self.entries, self.page = entries, page

    def open(self, req, timeout=None):
        body = json.loads(req.data)
        start = int(body["cursor"]) if "cursor" in body else 0
        chunk = self.entries[start:start + self.page]
        end = start + len(chunk)
        return io.BytesIO(json.dumps({"entries": chunk, "cursor": str(end),
                                      "has_more": end < len(self.entries)}).encode())


@pytest.fixture
def registry(tmp_path):
    con = dm.connect(tmp_path / "registry.sqlite")
    dm.scan(con, dm.Dropbox("proxy-injected", opener=MockListing(), sleep=lambda s: None, say=lambda s: None),
            path="/Discovery-Mock", say=lambda s: None)
    yield con
    con.close()


def test_score_is_perfect_on_the_key_itself(registry):
    with registry:
        for f in mock.answer_key()["files"]:
            registry.execute("UPDATE entries SET job = ?, doc_type = ? WHERE path_lower = ?",
                             (f["job"], f["type"], f"/discovery-mock/{f['path']}".lower()))
    s = score.score(registry, mock.answer_key())
    assert (s["found"], s["type_ok"], s["job_ok"]) == (s["files"],) * 3
    assert s["golden_missed"] == ["J2209 - Mockford Avenue kitchen"]       # its take-off is inside an email
    assert s["golden_extra"] == []


def test_default_rules_score_and_tuned_rules_do_better(registry):
    dm.classify(registry, dm.DEFAULT_RULES)
    base = score.score(registry, mock.answer_key())
    assert base["found"] == base["files"]
    assert base["type_ok"] < base["files"] and base["job_ok"] < base["files"]
    rules = dm.load_rules(str(ROOT / "examples" / "discovery-mock" / "rules.json"))
    dm.classify(registry, rules)
    tuned = score.score(registry, mock.answer_key())
    assert tuned["type_ok"] > base["type_ok"] and tuned["job_ok"] > base["job_ok"]
    assert tuned["golden_hits"] >= base["golden_hits"] and tuned["golden_extra"] == []
    text = score.report(tuned, show_wrong=True)
    assert text.startswith("Files found: 41/41 (100%)")


def test_mark_a_job_then_read_its_golden_files(registry, tmp_path):
    dm.classify(registry, dm.load_rules(str(ROOT / "examples" / "discovery-mock" / "rules.json")))
    out = dm.mark_job(registry, "2101 - 12 Example Road - rear extension")
    assert out.count("Marked") == 5                                        # 4 drawings and the take-off
    assert dm.mark_job(registry, "no such job").startswith("No drawings")
    registry.commit()
    paths = read.golden_paths(str(tmp_path / "registry.sqlite"))
    assert len(paths) == 5 and all(p.startswith("/Discovery-Mock/") for p in paths)


def test_score_counts_golden_after_reading(registry, tmp_path, capsys):
    rules = str(ROOT / "examples" / "discovery-mock" / "rules.json")
    dm.classify(registry, dm.load_rules(rules))
    f = _file("RE quantities J2209.eml")
    text = "== /Discovery-Mock/" + f["path"] + "\n" + "\n".join("   " + ln for ln in read.read_bytes(f["path"], f["data"]))
    text += "\n== /Discovery-Mock/Misc/notes.txt\n   1 | something | 3 | nr\n"          # no job: not counted
    before = score.score(registry, mock.answer_key())
    after = score.after_read(registry, mock.answer_key(), text)
    assert (before["golden_hits"], after["golden_hits"], after["golden_truth"]) == (4, 5, 5)
    assert after["golden_extra"] == [] and after["golden_missed"] == []
    registry.commit()
    out_file = tmp_path / "read.txt"
    out_file.write_text(text)
    assert score.main(["--db", str(tmp_path / "registry.sqlite"), "--read", str(out_file)]) == 0
    assert "After reading: golden recall 5/5 (100%); precision: 5/5 (100%)" in capsys.readouterr().out


# ---------------------------------------------------------------- the read step

def _file(rel_end):
    return next(f for f in mock.firm() if f["path"].endswith(rel_end))


def test_read_eml_with_the_take_off_attached():
    f = _file("RE quantities J2209.eml")
    lines = read.read_bytes(f["path"], f["data"])
    assert "Subject: RE: quantities for J2209" in lines
    assert "Attachment: J2209 takeoff.csv" in lines
    assert any("Cavity wall, 100 block / 100 facing brick | 42.5 | m2" in ln for ln in lines)


def test_read_xlsx_and_csv_take_off_lines():
    for end in ("BoQ J2203.xlsx", "2101 take off.csv"):
        f = _file(end)
        lines = read.read_bytes(f["path"], f["data"])
        assert lines[0] == "Ref | Description | Qty | Unit | Source"
        assert len(lines) == 5


def test_read_pdf_title_block():
    f = _file("2304_P_01_RevD_Plans.pdf")
    lines = read.read_bytes(f["path"], f["data"])
    assert lines[:4] == ["number: 2304-P-01", "revision: D", "scale: 1:50 @ A3", "title: Plans"]


def test_read_compressed_pdf():
    stream = zlib.compress(b"BT (DRAWING NO: X-1) Tj (REV: C) Tj ET")
    data = (b"%PDF-1.4\n4 0 obj\n<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>\nstream\n"
            + stream + b"\nendstream\nendobj\n%%EOF")
    assert read.read_bytes("x.pdf", data)[:2] == ["number: X-1", "revision: C"]


def test_read_says_what_it_cannot_read():
    assert read.read_bytes("a.jpg", b"\xff\xd8")[0].startswith("(not read")
    assert read.read_bytes("b.xlsx", b"not a zip")[0].startswith("(could not read")
    assert read.read_bytes("c.pdf", b"%PDF-1.4\n%%EOF")[0].startswith("(no text found")


def test_read_downloads_with_a_temporary_link():
    f = _file("BoQ J2203.xlsx")
    rec = Recorder({read.API: json.dumps({"link": "https://dl.example.invalid/x"}).encode(),
                    "https://dl.example.invalid/": f["data"]})
    assert read.download("/Discovery-Mock/" + f["path"], opener=rec) == f["data"]
    assert [u for u, _ in rec.calls] == [read.API, "https://dl.example.invalid/x"]


@pytest.mark.parametrize("path", ["/Camera Uploads/IMG_1.jpg", "/Jobs/a.pdf", "/Discovery-Mock/../Photos/x.jpg",
                                  "/Discovery-Mockery/x.pdf"])
def test_read_refuses_outside_the_mock(path):
    rec = Recorder()
    with pytest.raises(read.ReadError, match="outside"):
        read.download(path, opener=rec)
    assert rec.calls == []


def test_read_main_local(tmp_path, capsys):
    mock.build(tmp_path)
    p = tmp_path / "Current" / "Q-2402 ZZ9 9ZZ new build plot" / "Take-Off rev2.csv"
    assert read.main(["--local", str(p)]) == 0
    assert "Ref | Description | Qty | Unit | Source" in capsys.readouterr().out


def test_map_has_still_no_download():
    source = (ROOT / "tools" / "dropbox_map.py").read_text()
    assert "get_temporary_link" not in source and "content.dropboxapi.com" not in source
