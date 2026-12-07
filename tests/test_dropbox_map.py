"""W2.5: the Dropbox map (ADR 0015) against a fake Dropbox. Every path here is made up."""
import importlib.util
import io
import http.client
import json
import re
import shutil
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "dropbox_map.py"
spec = importlib.util.spec_from_file_location("dropbox_map", TOOL)
dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dm)

KEY = "sl.FAKE-key-0123456789abcdef"


def _file(path, size=1000, modified="2021-05-04T10:00:00Z"):
    return {".tag": "file", "name": path.rsplit("/", 1)[1], "path_display": path, "path_lower": path.lower(),
            "id": f"id:{abs(hash(path))}", "size": size, "client_modified": modified,
            "server_modified": modified, "content_hash": "0" * 64}


def _folder(path):
    return {".tag": "folder", "name": path.rsplit("/", 1)[1], "path_display": path, "path_lower": path.lower(),
            "id": f"id:{abs(hash(path))}"}


TREE = [
    _folder("/Jobs"), _folder("/Jobs/J-101 Made Up Road"), _folder("/Jobs/J-101 Made Up Road/Drawings"),
    _file("/Jobs/J-101 Made Up Road/Drawings/EX-101 Rev C ground floor plan.pdf", 2_000_000),
    _file("/Jobs/J-101 Made Up Road/Drawings/A-201_P2 elevations.pdf", 1_500_000),
    _file("/Jobs/J-101 Made Up Road/Drawings/site.dwg", 900_000),
    _file("/Jobs/J-101 Made Up Road/Take-off v2.xlsx", 50_000),
    _file("/Jobs/J-101 Made Up Road/Quotation final.docx", 40_000),
    _folder("/Jobs/J-102 Example Close"),
    _file("/Jobs/J-102 Example Close/plan.pdf", 1_000_000, "2019-02-01T09:00:00Z"),
    _file("/Jobs/J-102 Example Close/photo 1.JPG", 3_000_000, "2019-02-02T09:00:00Z"),
    _folder("/Admin"), _file("/Admin/notes.txt", 100), _file("/Admin/mail.pst", 9_000_000),
    _file("/Admin/costs.csv", 2_000),
]


class FakeDropbox:
    """Answers the two listing calls from TREE, `page` entries at a time. The cursor is the offset.

    `faults` maps a call number (1-based) to an exception to raise instead of answering."""

    def __init__(self, tree=TREE, page=4, faults=None):
        self.tree, self.page, self.faults = tree, page, faults or {}
        self.calls = []

    def open(self, req, timeout=None):
        body = json.loads(req.data)
        self.calls.append((req.full_url, body, dict(req.header_items())))
        fault = self.faults.get(len(self.calls))
        if fault is not None:
            raise fault
        if req.full_url == dm.LIST:
            root = body["path"].lower()
            if root and not any(e["path_lower"] == root for e in self.tree):
                raise _http(409, b'{"error_summary": "path/not_found/"}')
            start = 0
        elif req.full_url == dm.CONTINUE:
            root, start = body["cursor"].split("|")
            start = int(start)
        else:
            raise AssertionError(f"unexpected call {req.full_url}")
        rows = [e for e in self.tree if e["path_lower"].startswith(root + "/")] if root else self.tree
        chunk = rows[start:start + self.page]
        end = start + len(chunk)
        return io.BytesIO(json.dumps({"entries": chunk, "cursor": f"{root}|{end}",
                                      "has_more": end < len(rows)}).encode())


def _http(code, body=b"{}", retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError(dm.LIST, code, "error", headers, io.BytesIO(body))


def _dbx(fake, sleeps=None, said=None):
    return dm.Dropbox(KEY, opener=fake, sleep=(sleeps.append if sleeps is not None else lambda s: None),
                      say=(said.append if said is not None else lambda s: None))


def _paths(con):
    return sorted(r[0] for r in con.execute("SELECT path_lower FROM entries"))


@pytest.fixture
def con(tmp_path):
    c = dm.connect(tmp_path / "registry.sqlite")
    yield c
    c.close()


# ---------------------------------------------------------------- scan

def test_scan_lists_everything_and_saves_the_cursor(con):
    fake = FakeDropbox()
    dm.scan(con, _dbx(fake), say=lambda s: None)
    assert _paths(con) == sorted(e["path_lower"] for e in TREE)
    assert dm.get_state(con, "complete") == "yes"
    assert fake.calls[0][0] == dm.LIST and fake.calls[0][1]["recursive"] is True
    assert all(url == dm.CONTINUE for url, _, _ in fake.calls[1:])
    row = con.execute("SELECT name, ext, size, modified, content_hash FROM entries WHERE path_lower = ?",
                      ("/admin/mail.pst",)).fetchone()
    assert row == ("mail.pst", ".pst", 9_000_000, "2021-05-04T10:00:00Z", "0" * 64)


def test_scan_resumes_after_a_crash_mid_listing(con):
    crashed = FakeDropbox(faults={3: RuntimeError("power cut")})
    with pytest.raises(RuntimeError):
        dm.scan(con, _dbx(crashed), say=lambda s: None)
    assert len(_paths(con)) == 8                       # two pages saved, with their cursor
    assert dm.get_state(con, "cursor") == "|8" and dm.get_state(con, "complete") == "no"
    again = FakeDropbox()
    said = []
    dm.scan(con, _dbx(again), say=said.append)
    assert again.calls[0][0] == dm.CONTINUE and again.calls[0][1] == {"cursor": "|8"}   # no relisting
    assert _paths(con) == sorted(e["path_lower"] for e in TREE)
    assert "Carrying on" in said[0]


def test_trial_run_on_one_folder(con):
    dm.scan(con, _dbx(FakeDropbox()), path="/Jobs/J-102 Example Close", say=lambda s: None)
    assert _paths(con) == ["/jobs/j-102 example close/photo 1.jpg", "/jobs/j-102 example close/plan.pdf"]
    with pytest.raises(dm.Stop, match="This registry is for"):
        dm.scan(con, _dbx(FakeDropbox()), path="/Admin", say=lambda s: None)
    dm.scan(con, _dbx(FakeDropbox()), path="/Admin", fresh=True, say=lambda s: None)
    assert all(p.startswith("/admin") for p in _paths(con))


def test_backs_off_on_429_using_retry_after(con):
    sleeps, said = [], []
    fake = FakeDropbox(faults={2: _http(429, retry_after=7), 3: _http(503)})
    dm.scan(con, _dbx(fake, sleeps, said), say=lambda s: None)
    assert sleeps == [7.0, 4.0]                      # Retry-After, then doubling
    assert _paths(con) == sorted(e["path_lower"] for e in TREE)
    assert any("HTTP 429" in s for s in said)


def test_retries_timeouts_cut_off_answers_and_bad_json(con):
    sleeps, said = [], []
    fake = FakeDropbox(faults={2: socket.timeout("timed out"), 3: http.client.IncompleteRead(b"{"),
                               4: json.JSONDecodeError("Expecting value", "", 0), 5: ConnectionResetError()})
    dm.scan(con, _dbx(fake, sleeps, said), say=lambda s: None)
    assert sleeps == [2.0, 4.0, 8.0, 16.0]
    assert _paths(con) == sorted(e["path_lower"] for e in TREE)
    assert any("timed out" in s for s in said)


@pytest.mark.parametrize("fault", [
    urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] unable to get issuer")),
    ssl.SSLCertVerificationError(1, "certificate verify failed"),
    urllib.error.URLError("<urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed>"),
], ids=["wrapped", "bare", "text"])
def test_certificate_failure_stops_at_once(con, fault):
    sleeps = []
    with pytest.raises(dm.Stop, match="--ca-file"):
        dm.scan(con, _dbx(FakeDropbox(faults={1: fault}), sleeps), say=lambda s: None)
    assert sleeps == []                                # no retry


def _ca_bundle(tmp_path):
    """A PEM file of trusted roots: the OpenSSL file if there is one, else Windows' own root store."""
    paths = ssl.get_default_verify_paths()
    bundle = paths.cafile or paths.openssl_cafile
    if bundle and Path(bundle).is_file():
        return bundle
    if sys.platform == "win32":                      # Windows keeps its roots in the system store, not in a file
        pems = [ssl.DER_cert_to_PEM_cert(der) for der, enc, _ in ssl.enum_certificates("ROOT") if enc == "x509_asn"]
        if pems:
            out = tmp_path / "roots.pem"
            out.write_text("".join(pems), encoding="utf-8")
            return str(out)
    return None


def test_ca_file_is_used_for_https(tmp_path):
    bundle = _ca_bundle(tmp_path)
    if not bundle:
        pytest.skip("no trusted roots found on this machine")
    dbx = dm.Dropbox(KEY, ca_file=bundle)
    https = [h for h in dbx.opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
    assert https and https[0]._context.verify_mode == ssl.CERT_REQUIRED
    with pytest.raises(FileNotFoundError):
        dm.Dropbox(KEY, ca_file=str(tmp_path / "missing.pem"))


def test_missing_ca_file_is_one_line(tmp_path, capsys):
    asked = []
    code = dm.main(["scan", "--out", str(tmp_path / "r.sqlite"), "--ca-file", str(tmp_path / "nope.pem")],
                   key_prompt=lambda p: asked.append(p) or KEY, sleep=lambda s: None)
    err = capsys.readouterr().err
    assert code == 1 and asked == []                   # stops before asking for the key
    assert err.strip() == f"Certificate file not found: {tmp_path / 'nope.pem'}"


def test_unreadable_ca_file_is_one_line(tmp_path, capsys):
    bad = tmp_path / "bad.pem"
    bad.write_text("not a certificate")
    code = dm.main(["scan", "--out", str(tmp_path / "r.sqlite"), "--ca-file", str(bad)],
                   key_prompt=lambda p: KEY, sleep=lambda s: None)
    err = capsys.readouterr().err
    assert code == 1 and err.startswith("Certificate file problem:") and "Traceback" not in err
    assert KEY not in err


def test_retry_after_is_capped(con):
    sleeps = []
    dm.scan(con, _dbx(FakeDropbox(faults={2: _http(429, retry_after=86400)}), sleeps), say=lambda s: None)
    assert sleeps == [dm.MAX_WAIT]


def test_gives_up_after_many_429s_and_keeps_the_place(con):
    fake = FakeDropbox(faults={n: _http(429, retry_after=1) for n in range(2, 2 + dm.TRIES)})
    with pytest.raises(dm.Stop, match="carries on"):
        dm.scan(con, _dbx(fake), say=lambda s: None)
    assert dm.get_state(con, "cursor") == "|4"


def test_expired_key_and_missing_folder_stop_with_a_plain_message(con):
    with pytest.raises(dm.Stop, match="new key"):
        dm.scan(con, _dbx(FakeDropbox(faults={1: _http(401)})), say=lambda s: None)
    with pytest.raises(dm.Stop, match="not found"):
        dm.scan(con, _dbx(FakeDropbox()), path="/Nope", say=lambda s: None)


def test_deleted_entries_are_removed(con):
    dm.save_page(con, [_folder("/A"), _file("/A/x.pdf"), _file("/B.txt")], "c1", False)
    dm.save_page(con, [{".tag": "deleted", "name": "A", "path_lower": "/a"}], "c2", True)
    assert _paths(con) == ["/b.txt"]


def test_deleting_a_folder_keeps_lookalike_names(con):
    """_ and % are wildcards in SQL LIKE: a deleted /a_b must not take /axb or /a%b with it."""
    live = [_folder("/axb"), _file("/axb/plan.pdf"), _file("/a%b/x.pdf"), _file("/a_bc/y.pdf")]
    dm.save_page(con, [_folder("/a_b"), _file("/a_b/z.pdf")] + live, "c1", False)
    dm.save_page(con, [{".tag": "deleted", "name": "a_b", "path_lower": "/a_b"}], "c2", True)
    assert _paths(con) == sorted(e["path_lower"] for e in live)


def test_namespace_header_for_team_space(con):
    fake = FakeDropbox()
    dm.Dropbox(KEY, namespace="12345", opener=fake, sleep=lambda s: None).call(dm.LIST, {"path": ""})
    headers = {k.lower(): v for k, v in fake.calls[0][2].items()}
    assert json.loads(headers["dropbox-api-path-root"]) == {".tag": "root", "root": "12345"}


# ---------------------------------------------------------------- the key

def test_key_is_never_written_or_printed(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    fake = FakeDropbox(faults={2: _http(500, b'{"echo": "' + KEY.encode() + b'"}')})
    assert dm.main(["scan", "--out", str(db)], key_prompt=lambda prompt: KEY, opener=fake,
                   sleep=lambda s: None) == 0
    out = capsys.readouterr()
    assert KEY not in out.out + out.err
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert KEY.encode() not in f.read_bytes(), f
    # The key went only into the Authorization header.
    assert all(h.get("Authorization") == f"Bearer {KEY}" for _, _, h in fake.calls)


def test_key_comes_from_the_prompt_only():
    source = TOOL.read_text()
    assert "getpass" in source
    assert "environ" not in source and "argv" not in source.split("def main")[0]


# ---------------------------------------------------------------- no download, no write

def test_only_the_two_listing_endpoints_are_in_the_code():
    source = TOOL.read_text()
    assert set(re.findall(r"https?://[^\s\"']+", source)) == {dm.LIST, dm.CONTINUE}
    assert "content.dropboxapi.com" not in source
    forbidden = re.compile(r"/2/(?:files/(?!list_folder)|sharing|file_requests|paper|team|users)")
    assert not forbidden.search(source.replace(dm.LIST, "").replace(dm.CONTINUE, ""))
    assert re.findall(r"/2/[a-z_/]+", source) == ["/2/files/list_folder", "/2/files/list_folder/continue"]


def test_refuses_any_other_call():
    with pytest.raises(ValueError):
        dm.Dropbox(KEY, opener=FakeDropbox()).call("https://api.dropboxapi.com/2/files/download", {})


# ---------------------------------------------------------------- classify, check, ask, mark

@pytest.fixture
def mapped(con):
    dm.scan(con, _dbx(FakeDropbox()), say=lambda s: None)
    dm.classify(con, dm.DEFAULT_RULES)
    return con


def _cls(con, path):
    return con.execute("SELECT job, doc_type, drawing_no, revision FROM entries WHERE path_lower = ?",
                       (path.lower(),)).fetchone()


def test_classification_rules(mapped):
    j = "J-101 Made Up Road"
    assert _cls(mapped, f"/Jobs/{j}/Drawings/EX-101 Rev C ground floor plan.pdf") == (j, "drawing", "EX-101", "C")
    assert _cls(mapped, f"/Jobs/{j}/Drawings/A-201_P2 elevations.pdf") == (j, "drawing", "A-201", "P2")
    assert _cls(mapped, f"/Jobs/{j}/Drawings/site.dwg")[:2] == (j, "drawing")
    assert _cls(mapped, f"/Jobs/{j}/Take-off v2.xlsx") == (j, "takeoff", None, None)
    assert _cls(mapped, f"/Jobs/{j}/Quotation final.docx")[1] == "quote"
    assert _cls(mapped, "/Jobs/J-102 Example Close/photo 1.JPG")[1] == "photo"
    assert _cls(mapped, "/Admin/mail.pst") == (None, "email_export", None, None)
    assert _cls(mapped, "/Admin/costs.csv")[1] == "spreadsheet"
    assert _cls(mapped, "/Admin/notes.txt")[1] == "other"



@pytest.mark.parametrize("name, expected", [
    # P48: rules added after a sample check on a real Dropbox. Every name here is made up.
    ("IMG 2041.jfif", "photo"),
    ("site walk.avi", "photo"),
    ("plan.pdf.~qsbak", "junk"),
    ("._Kitchen drawings", "junk"),
    ("~$Quote final.docx", "junk"),
    (".DS_Store", "junk"),
    ("Invoice 1001 paid.pdf", "invoice"),
    ("Payment Notice 3.pdf", "payment"),
    ("Interim Valuation No.2.pdf", "payment"),
    ("Evaluation of options.pdf", "other"),
    ("VAR.12 - Floor finishes.pdf", "variation"),
    ("JCT MWD Schedule B.docx", "contract"),
    ("MS Drylining.pdf", "rams"),
    ("RA Windows.pdf", "rams"),
    ("Programme of works.mpp", "programme"),
    ("Door Schedule.pdf", "schedule"),
    ("Site Inspection 230505.pdf", "report"),
    ("Gas safety certificate flat 2.pdf", "certificate"),
    ("Part F Test Sheet.pdf", "certificate"),
    ("Boiler installation manual.pdf", "spec"),
    ("Doc issue sheet Rev 02.pdf", "drawing_register"),
    ("FRONT AND SIDE ELEV.pdf", "drawing"),
    ("Existing GF.pdf", "drawing"),
    ("Design and Access Statement.pdf", "other"),
    ("drawings set 2.zip", "archive"),
    ("Quotation final.docx", "quote"),
    ("Take-off v2.xlsx", "takeoff"),
])
def test_added_type_rules(name, expected):
    ext = Path(name).suffix.lower()
    got = dm.classify_one(f"/Jobs/J-101/{name}", name, ext, "", dm.DEFAULT_RULES, dm.compile_rules(dm.DEFAULT_RULES))
    assert got[1] == expected

def test_rules_file_is_editable(mapped, tmp_path):
    rules = tmp_path / "rules.json"
    assert dm.main(["rules", str(rules)]) == 0
    data = json.loads(rules.read_text())
    data["doc_types"].insert(0, {"type": "notes", "ext": [".txt"]})
    data["job_depth"] = 1
    rules.write_text(json.dumps(data))
    dm.classify(mapped, dm.load_rules(str(rules)))
    assert _cls(mapped, "/Admin/notes.txt")[:2] == ("Admin", "notes")


def test_job_depth_counts_from_where_the_scan_started(con):
    tree = [_folder("/Jobs"), _folder("/Jobs/2021"), _folder("/Jobs/2021/J-101"), _file("/Jobs/2021/J-101/plan.pdf")]
    rules = {**dm.DEFAULT_RULES, "job_depth": 3}
    dm.scan(con, _dbx(FakeDropbox(tree)), say=lambda s: None)          # whole Dropbox
    dm.classify(con, rules)
    assert _cls(con, "/Jobs/2021/J-101/plan.pdf")[0] == "J-101"
    dm.scan(con, _dbx(FakeDropbox(tree)), path="/Jobs/2021", fresh=True, say=lambda s: None)
    dm.classify(con, {**rules, "job_depth": 1})
    assert _cls(con, "/Jobs/2021/J-101/plan.pdf")[0] == "J-101"


@pytest.mark.parametrize("change,message", [
    ({"job_patterns": ["("]}, "job_patterns entry 1"),
    ({"drawing_number": "[A-"}, "drawing_number"),
    ({"doc_types": [{"ext": [".pdf"]}]}, 'needs a "type"'),
    ({"doc_types": [{"type": "x", "name": "("}]}, "doc_types entry 1 name"),
    ({"job_depth": 0}, "job_depth"),
    ({"job_depth": "3"}, "job_depth"),
    ({"job_depth": True}, "job_depth"),
])
def test_bad_rules_file_is_one_line_not_a_traceback(tmp_path, capsys, change, message):
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(change))
    with pytest.raises(ValueError, match=re.escape(message)):
        dm.load_rules(str(rules))
    assert dm.main(["classify", "--db", str(tmp_path / "r.sqlite"), "--rules", str(rules)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Rules file problem:") and message in err and "Traceback" not in err


def test_good_rules_pass_the_check():
    dm.check_rules(dm.DEFAULT_RULES)
    dm.check_rules({**dm.DEFAULT_RULES, "job_depth": 3})


def test_check_summary(mapped):
    text = dm.check(mapped)
    assert "Files: 10. Folders: 5." in text
    assert "drawing: 4" in text
    assert "Not classified: 10% of files." in text      # notes.txt only


def test_ask_jobs_with_drawings_and_a_takeoff(mapped):
    out = dm.ask(mapped, "jobs")
    assert out.splitlines()[0] == "Jobs with drawings and a take-off: 1"
    assert "J-101 Made Up Road: 3 drawings, 1 take-offs, 1 quotes, latest 2021" in out
    assert "J-102" not in out


def test_ask_types_largest_files(mapped):
    assert "2019  photo: 1" in dm.ask(mapped, "types")
    largest = dm.ask(mapped, "largest", depth=1).splitlines()
    assert largest[0].endswith("/Admin")
    files = dm.ask(mapped, "files", doc_type="drawing", job="J-101")
    assert "EX-101 Rev C ground floor plan.pdf  [EX-101 rev C]" in files
    assert "plan.pdf" in files and "J-102" not in files
    assert "Say which type" in dm.ask(mapped, "files")


def test_mark_golden(mapped):
    path = "/Jobs/J-101 Made Up Road/Take-off v2.xlsx"
    assert dm.mark(mapped, path).startswith("Marked")
    assert "take-off v2.xlsx  (job J-101 Made Up Road, takeoff)" in dm.ask(mapped, "golden")
    assert dm.mark(mapped, "/Jobs/none.pdf").startswith("Not in the registry")
    dm.mark(mapped, path, undo=True)
    assert dm.ask(mapped, "golden") == "No golden-set candidates marked."


def test_main_runs_end_to_end(tmp_path, capsys):
    db = str(tmp_path / "r.sqlite")
    assert dm.main(["scan", "--out", db], key_prompt=lambda p: KEY, opener=FakeDropbox(), sleep=lambda s: None) == 0
    assert "Files: 10." in capsys.readouterr().out
    assert dm.main(["ask", "jobs", "--db", db]) == 0
    assert dm.main(["mark", "/Admin/costs.csv", "--golden", "--db", db]) == 0
    assert dm.main(["scan", "--out", db], key_prompt=lambda p: KEY, opener=FakeDropbox(faults={1: _http(401)}),
                   sleep=lambda s: None) == 2
    assert "new key" in capsys.readouterr().err


def _python39():
    """A command that really starts Python 3.9: python3.9 on PATH, the py launcher, or uv's install."""
    candidates = []
    if shutil.which("python3.9"):
        candidates.append(["python3.9"])
    if shutil.which("py"):
        candidates.append(["py", "-3.9"])
    if shutil.which("uv"):
        found = subprocess.run(["uv", "python", "find", "3.9"], capture_output=True, text=True)
        if found.returncode == 0 and found.stdout.strip():
            candidates.append([found.stdout.strip()])
    for cmd in candidates:
        try:
            if subprocess.run([*cmd, "-c", "import sys; assert sys.version_info[:2] == (3, 9)"],
                              capture_output=True).returncode == 0:
                return cmd
        except OSError:          # a name on PATH that will not start (for example a Store alias)
            continue
    return None


@pytest.mark.skipif(_python39() is None, reason="no Python 3.9 found (install one with: uv python install 3.9)")
def test_runs_on_python_3_9(tmp_path):
    """The stock Mac python3 is 3.9: the tool must import and answer there."""
    code = ("import importlib.util, sys; s = importlib.util.spec_from_file_location('m', sys.argv[1]); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "c = m.connect(sys.argv[2]); m.classify(c, m.DEFAULT_RULES); print(m.check(c))")
    out = subprocess.run([*_python39(), "-I", "-c", code, str(TOOL), str(tmp_path / "r.sqlite")],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "Files: 0." in out.stdout


def test_help_runs_with_no_installs():
    out = subprocess.run([sys.executable, "-I", str(TOOL), "--help"], capture_output=True, text=True, cwd="/")
    assert out.returncode == 0 and "scan" in out.stdout


# ---------------------------------------------------------------- W2.8: run log, status, refuse an empty map

def _scan(db, fake, *extra):
    return dm.main(["scan", "--out", str(db), *extra], key_prompt=lambda p: KEY, opener=fake, sleep=lambda s: None)


def _log(db):
    return (Path(db).parent / dm.LOG_NAME).read_text(encoding="utf-8")


def test_run_log_holds_pages_retries_errors_and_finish_never_the_key(tmp_path, capsys):
    db = tmp_path / "map" / "registry.sqlite"
    fake = FakeDropbox(faults={2: _http(429, b'{"echo": "' + KEY.encode() + b'"}', retry_after=3),
                               3: socket.timeout("timed out")})
    assert _scan(db, fake, "--path", "/Jobs") == 0
    log = _log(db)
    assert "run: scan of /Jobs into" in log and "start: listing from the beginning" in log
    assert re.search(r"page 1: \d+ files, \d+ folders, [\d.]+ GB in [\d.]+ s", log)
    assert "page 3:" in log
    assert "HTTP 429" in log and "waiting 3 s" in log and "timed out" in log
    assert "finish: listing complete. 7 files" in log
    assert re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  run:", log)
    assert KEY not in log and "Bearer" not in log and "Authorization" not in log
    assert "Run log:" in capsys.readouterr().out


def test_run_log_records_a_stop_with_its_reason_and_appends(tmp_path):
    db = tmp_path / "registry.sqlite"
    assert _scan(db, FakeDropbox(faults={2: _http(401)})) == 2
    assert "stop: The key was refused" in _log(db)
    assert _scan(db, FakeDropbox()) == 0
    log = _log(db)
    assert log.index("stop: The key was refused") < log.index("start: carrying on from the saved place")
    assert log.count("run: scan") == 2 and "finish: listing complete" in log
    assert KEY not in log


def test_run_log_records_an_unexpected_error_without_the_key(tmp_path):
    db = tmp_path / "registry.sqlite"
    with pytest.raises(RuntimeError):
        _scan(db, FakeDropbox(faults={2: RuntimeError(f"boom {KEY}")}))
    log = _log(db)
    assert "error: RuntimeError: boom [key]" in log and "stop: unexpected error" in log
    assert KEY not in log


def test_scan_makes_a_missing_out_folder(tmp_path):
    db = tmp_path / "not" / "there" / "yet" / "registry.sqlite"
    assert _scan(db, FakeDropbox()) == 0
    assert db.is_file() and (db.parent / dm.LOG_NAME).is_file()


def test_status_on_a_finished_map(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    _scan(db, FakeDropbox())
    capsys.readouterr()
    assert dm.main(["status", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "Finished: yes." in out and "Files: 10. Folders: 5." in out and "GB" in out
    assert "Started: 20" in out and "Last run: 20" in out and "Finished at: 20" in out
    assert "Folder: / (the whole Dropbox)" in out and "Ready" in out and "carry on" not in out


def test_status_on_a_stopped_map_says_how_to_carry_on(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    _scan(db, FakeDropbox(faults={3: _http(401)}), "--path", "/Jobs", "--namespace", "777")
    capsys.readouterr()
    assert dm.main(["status", "--db", str(db)]) == 2
    out = capsys.readouterr().out
    assert "Finished: no. It stopped early" in out and "Files: " in out
    assert "Started: 20" in out and "Last run: 20" in out and "Finished at" not in out
    cmd = out.splitlines()[-1].strip()
    assert f'scan --out "{db.resolve()}" --path "/Jobs" --namespace "777"' in cmd
    assert sys.executable in cmd and KEY not in out


@pytest.mark.parametrize("make", ["missing", "zero bytes"])
def test_status_on_a_missing_map_makes_no_file(tmp_path, capsys, make):
    db = tmp_path / "registry.sqlite"
    if make == "zero bytes":
        db.write_bytes(b"")
    assert dm.main(["status", "--db", str(db)]) == 1
    assert "No map yet: run scan first" in capsys.readouterr().out
    assert db.exists() == (make == "zero bytes") and (make == "missing" or db.stat().st_size == 0)


def _empty_registry(db):
    """What the old `ask` left behind: a registry with tables and nothing in it."""
    dm.connect(db).close()


@pytest.mark.parametrize("cmd", [["ask", "jobs"], ["classify"], ["ask", "types"]])
@pytest.mark.parametrize("make", ["missing", "zero bytes", "empty registry", "unfinished"])
def test_ask_and_classify_refuse_a_missing_empty_or_unfinished_map(tmp_path, capsys, cmd, make):
    db = tmp_path / "registry.sqlite"
    if make == "zero bytes":
        db.write_bytes(b"")
    elif make == "empty registry":
        _empty_registry(db)
    elif make == "unfinished":
        _scan(db, FakeDropbox(faults={3: _http(401)}))
    before = sorted(p.name for p in tmp_path.iterdir())
    size = db.stat().st_size if db.exists() else None
    capsys.readouterr()
    assert dm.main([*cmd, "--db", str(db)]) == 1
    err = capsys.readouterr().err
    expected = "Scan not finished: run the same scan command again" if make == "unfinished" \
        else "No map yet: run scan first"
    assert expected in err and "status --db" in err and "Traceback" not in err
    assert sorted(p.name for p in tmp_path.iterdir()) == before          # no new file, no new database
    assert (db.stat().st_size if db.exists() else None) == size


def test_mark_refuses_a_missing_map_and_makes_no_file(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    assert dm.main(["mark", "/a.pdf", "--golden", "--db", str(db)]) == 1
    assert "No map yet" in capsys.readouterr().err and not db.exists()


def test_ask_refuses_a_finished_map_with_no_files(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    assert _scan(db, FakeDropbox(tree=[_folder("/Empty")])) == 0
    assert dm.main(["ask", "jobs", "--db", str(db)]) == 1
    assert "The map is empty" in capsys.readouterr().err


def test_ask_refuses_a_file_that_is_not_a_map(tmp_path, capsys):
    db = tmp_path / "notes.sqlite"
    db.write_text("this is not a database, just some words to fill the header" * 20)
    assert dm.main(["ask", "jobs", "--db", str(db)]) == 1
    assert "not a map made by scan" in capsys.readouterr().err


def test_ask_and_classify_work_on_a_finished_map(tmp_path, capsys):
    db = tmp_path / "registry.sqlite"
    _scan(db, FakeDropbox())
    assert dm.main(["classify", "--db", str(db)]) == 0
    assert dm.main(["ask", "jobs", "--db", str(db)]) == 0
    assert "Jobs with drawings and a take-off: 1" in capsys.readouterr().out
