"""A read-only map of a firm's Dropbox, kept on the firm's machine (W2.5, ADR 0015).
Standard library only, Python 3.9 or newer.

  python dropbox_map.py scan [--out registry.sqlite] [--path /Jobs/2021] [--fresh]
                            [--namespace ID] [--ca-file /etc/ssl/cert.pem]
  python dropbox_map.py classify [--db registry.sqlite] [--rules rules.json]
  python dropbox_map.py rules rules.json            # write the default rules, to edit on the day
  python dropbox_map.py ask jobs|types|largest|files|golden [--type drawing] [--job TEXT] [--depth 2] [--top 20]
  python dropbox_map.py mark /Jobs/123/plan.pdf --golden [--undo]     (or: mark --job NAME --golden)

Metadata only: names, folders, sizes, dates, content hash. It only ever calls Dropbox's two listing endpoints; it
has no call that downloads, uploads, moves, deletes or shares. The key is asked at the prompt, kept in memory, and
never written or printed. The place in the listing (cursor) is saved after every page: run the same command again
to carry on after a stop. How-to: docs/discovery-howto.md. Design: architecture/design/discovery.md.
"""
from __future__ import annotations

import argparse
import getpass
import http.client
import json
import re
import sqlite3
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

LIST = "https://api.dropboxapi.com/2/files/list_folder"
CONTINUE = "https://api.dropboxapi.com/2/files/list_folder/continue"
ALLOWED = {LIST, CONTINUE}            # the only calls this tool can make (a test checks the whole file)
PAGE = 2000                           # entries per page, Dropbox's largest
TRIES = 8                             # retries on 429, 5xx and network errors, per page
MAX_WAIT = 600                        # seconds: the longest wait, even if Dropbox asks for more
CERT_FIX = ("This computer's Python cannot check Dropbox's certificate. Run again with "
            "--ca-file /etc/ssl/cert.pem (on a Mac), or see 'If it stops' in docs/discovery-howto.md.")

DEFAULT_RULES = {
    "doc_types": [                    # first match wins; every condition given must match (name and path: regex)
        # Mac, Office and Windows leftovers, whatever else their name says.
        {"type": "junk", "name": r"^\._|^~\$|^\.ds_store$|^thumbs\.db$|^desktop\.ini$"},
        {"type": "email_export", "ext": [".pst", ".ost", ".mbox", ".eml", ".msg", ".olm"]},
        {"type": "photo", "ext": [".jpg", ".jpeg", ".jfif", ".png", ".heic", ".heif", ".gif", ".webp", ".mov",
                                  ".mp4", ".avi"]},
        {"type": "takeoff", "name": r"take[\s_-]?off|\bboq\b|bill[\s_-]of[\s_-]quant|quantities|\bmeasure"},
        {"type": "quote", "name": r"quot(e|ation)|estimate|tender|\bprice"},
        {"type": "drawing", "ext": [".dwg", ".dxf", ".rvt", ".skp", ".ifc", ".pln"]},
        {"type": "drawing", "ext": [".pdf", ".tif", ".tiff"],
         "name": r"drawing|\bdwg\b|plan|elevation|section|layout|\bGA\b|[A-Z]{1,5}[-_]?\d{2,5}"},
        {"type": "spreadsheet", "ext": [".xlsx", ".xls", ".xlsm", ".csv", ".ods", ".numbers"]},
        # Added after a sample check on a real firm's Dropbox (P48). Only files the rules above leave alone reach these.
        {"type": "junk", "ext": [".~qsbak", ".qs~", ".tmp", ".ds_store", ".icloud", ".lnk", ".download", ".onetoc2",
                                 ".dwl", ".dwl2", ".bak", ".log", ".sdb", ".css", ".htm", ".html", ".shx", ".ctb"]},
        {"type": "photo", "ext": [".tif", ".tiff"]},
        {"type": "invoice", "name": r"invoice|\binv\b|receipt|paypal|\bpaid\b"},
        {"type": "payment", "name": r"payment (notice|cert)|pay ?less|\bvaluation|application for payment"
                                    r"|interim cert|\bint cert|vesting"},
        {"type": "variation", "name": r"\bvar\b|variation"},
        {"type": "contract", "name": r"\bjct\b|collateral warranty|contract|practical completion"},
        {"type": "rams", "name": r"\brams\b|method statement|risk assess|coshh|^MS[\s_-]|^RA[\s_-]"},
        {"type": "programme", "ext": [".mpp"]},
        {"type": "programme", "name": r"programme"},
        {"type": "schedule", "name": r"schedule"},
        {"type": "report", "name": r"report|survey|inspection|calc|structural"},
        {"type": "certificate", "name": r"cert|warrant|guarantee|niceic|fensa|\bepc\b|test sheet"},
        {"type": "spec", "name": r"\bspec\b|specification|datasheet|data sheet|brochure|manual|install|guide"
                                 r"|instruction|product info"},
        {"type": "drawing_register", "name": r"issue sheet|drawing register|transmittal"},
        {"type": "drawing", "ext": [".pdf"],
         "name": r"elev|detail|proposed|floor|existing|3d view|\bsheet\b|\b[GFS]F\b|mark ?up|\bga\d"},
        {"type": "archive", "ext": [".zip", ".rar", ".7z"]},
    ],
    # The job: the deepest folder whose name matches one of these (a job number, a postcode).
    "job_patterns": [r"\b(?:J|JOB|Q)[-_ ]?\d{2,6}\b", r"\b(?!(?:19|20)\d\d\b)\d{3,6}\b", r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b"],
    # Or: the folder at this depth, counted from where the scan started, is the job. null: off.
    # Whole-Dropbox scan of /Jobs/<year>/<job>/: 3. Scan started at --path /Jobs/<year>: 1.
    "job_depth": None,
    # Drawing number and revision, from the file name of a drawing.
    "drawing_number": r"(?P<number>(?:\d{2,6}[-_])?[A-Z]{1,5}[-_]?\d{2,5}(?:[-_]\d{1,5})?)"
                      r"(?:[\s_.-]*(?i:rev(?:ision)?)[\s_.-]*(?P<rev>[A-Za-z]?\d{0,2})"
                      r"|[\s_-](?P<rev2>[PCT]\d{1,2})\b)?",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  path_lower TEXT PRIMARY KEY, path TEXT, name TEXT, ext TEXT, tag TEXT, size INTEGER, modified TEXT,
  content_hash TEXT, dropbox_id TEXT, job TEXT, doc_type TEXT, drawing_no TEXT, revision TEXT);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS golden (path_lower TEXT PRIMARY KEY, marked_at TEXT);
"""


class Stop(Exception):
    """The scan cannot go on. The message says what to do; the saved cursor is kept."""


# ---------------------------------------------------------------- Dropbox (metadata only)

class Dropbox:
    def __init__(self, key: str, namespace: str | None = None, opener=None, sleep=time.sleep, say=print,
                 ca_file: str | None = None):
        self._key = key                                   # memory only: never written, never printed
        self.namespace = namespace
        if opener is None and ca_file:
            opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca_file)))
        self.opener = opener or urllib.request.build_opener()
        self.sleep = sleep
        self.say = say

    def call(self, url: str, body: dict) -> dict:
        if url not in ALLOWED:
            raise ValueError(f"not a listing call: {url}")
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        if self.namespace:
            headers["Dropbox-API-Path-Root"] = json.dumps({".tag": "root", "root": self.namespace})
        wait = 2.0
        for attempt in range(1, TRIES + 1):
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
            try:
                with self.opener.open(req, timeout=120) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as e:
                text = self._clean((e.read() if e.fp else b"").decode("utf-8", "replace"))
                if e.code == 429 or e.code >= 500:
                    delay = _retry_after(e.headers, wait)
                    self.say(f"  Dropbox says slow down (HTTP {e.code}); waiting {delay:g} s (try {attempt}/{TRIES})")
                    self.sleep(delay)
                    wait = min(wait * 2, 300)
                    continue
                if e.code == 401:
                    raise Stop("The key was refused or has expired. Make a new key and run the same command "
                               "again: it carries on from where it stopped.") from None
                if e.code == 409 and "reset" in text:
                    raise Stop("Dropbox reset the listing. Run again with --fresh to start over.") from None
                if e.code == 409 and "not_found" in text:
                    raise Stop("That folder was not found. Check --path (it starts with /).") from None
                raise Stop(f"Dropbox error HTTP {e.code}: {text[:300]}") from None
            except (OSError, http.client.HTTPException, json.JSONDecodeError) as e:
                # OSError covers URLError, socket.timeout and ssl errors; HTTPException covers IncompleteRead.
                if _cert_failure(e):
                    raise Stop(CERT_FIX) from None
                reason = self._clean(str(getattr(e, "reason", e)) or type(e).__name__)
                self.say(f"  network problem ({reason}); waiting {wait:g} s (try {attempt}/{TRIES})")
                self.sleep(wait)
                wait = min(wait * 2, 300)
        raise Stop("Dropbox kept refusing or the network kept failing. Run the same command again later: it "
                   "carries on from where it stopped.")

    def _clean(self, text: str) -> str:
        return text.replace(self._key, "[key]") if self._key else text


def _cert_failure(e: BaseException) -> bool:
    reason = getattr(e, "reason", None)
    return (isinstance(e, ssl.SSLCertVerificationError) or isinstance(reason, ssl.SSLCertVerificationError)
            or "CERTIFICATE_VERIFY_FAILED" in str(e))


def _retry_after(headers, default: float) -> float:
    try:
        return min(MAX_WAIT, max(1.0, float(headers.get("Retry-After"))))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- the registry

def connect(db: str | Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(db))
    con.executescript(SCHEMA)
    return con


def get_state(con, key: str) -> str | None:
    row = con.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def set_state(con, key: str, value: str) -> None:
    con.execute("INSERT OR REPLACE INTO state VALUES (?, ?)", (key, value))


def _row(e: dict) -> tuple:
    is_file = e[".tag"] == "file"
    name = e["name"]
    ext = Path(name).suffix.lower() if is_file else ""
    return (e["path_lower"], e.get("path_display", e["path_lower"]), name, ext, e[".tag"],
            e.get("size", 0) if is_file else 0, e.get("client_modified") or e.get("server_modified"),
            e.get("content_hash"), e.get("id"))


def save_page(con, entries: list[dict], cursor: str, done: bool) -> None:
    """One page and its cursor in one transaction: a crash keeps both or neither."""
    with con:
        for e in entries:
            if e[".tag"] == "deleted":
                prefix = e["path_lower"] + "/"           # exact prefix: no LIKE, as names hold _ and %
                con.execute("DELETE FROM entries WHERE path_lower = ? OR substr(path_lower, 1, ?) = ?",
                            (e["path_lower"], len(prefix), prefix))
            else:
                con.execute("INSERT OR REPLACE INTO entries (path_lower, path, name, ext, tag, size, modified, "
                            "content_hash, dropbox_id) VALUES (?,?,?,?,?,?,?,?,?)", _row(e))
        set_state(con, "cursor", cursor)
        set_state(con, "complete", "yes" if done else "no")


def scan(con, dbx: Dropbox, path: str = "", fresh: bool = False, say=print) -> None:
    root = "" if path in ("", "/") else path.rstrip("/")
    if fresh:
        with con:
            con.execute("DELETE FROM entries")
            con.execute("DELETE FROM state")
    saved_root = get_state(con, "root")
    if saved_root is not None and saved_root != root:
        raise Stop(f"This registry is for {saved_root or '/'}, not {root or '/'}. Use another --out, or --fresh.")
    cursor = get_state(con, "cursor")
    if cursor:
        say(f"Carrying on from the saved place ({count(con)['files']} files already listed).")
        page = dbx.call(CONTINUE, {"cursor": cursor})
    else:
        say(f"Listing {root or 'the whole Dropbox'} (names and sizes only).")
        page = dbx.call(LIST, {"path": root, "recursive": True, "include_deleted": False, "limit": PAGE})
    with con:
        set_state(con, "root", root)                  # only once Dropbox has answered for this folder
    started = time.monotonic()
    c = count(con)                                    # once; then added up page by page (progress only)
    while True:
        save_page(con, page["entries"], page["cursor"], not page["has_more"])
        for e in page["entries"]:
            if e[".tag"] == "file":
                c["files"] += 1
                c["bytes"] += e.get("size", 0)
            elif e[".tag"] == "folder":
                c["folders"] += 1
        say(f"  {c['files']:,} files, {c['folders']:,} folders, {c['bytes'] / 1e9:,.1f} GB listed "
            f"({time.monotonic() - started:,.0f} s)")
        if not page["has_more"]:
            break
        page = dbx.call(CONTINUE, {"cursor": page["cursor"]})


def count(con) -> dict:
    files, size = con.execute("SELECT COUNT(*), COALESCE(SUM(size), 0) FROM entries WHERE tag = 'file'").fetchone()
    folders = con.execute("SELECT COUNT(*) FROM entries WHERE tag = 'folder'").fetchone()[0]
    return {"files": files, "folders": folders, "bytes": size}


# ---------------------------------------------------------------- classify

def load_rules(path: str | None) -> dict:
    if not path:
        return DEFAULT_RULES
    rules = {**DEFAULT_RULES, **json.loads(Path(path).read_text())}
    check_rules(rules)
    return rules


def check_rules(rules: dict) -> None:
    """Every regex compiles, every type rule names its type, job_depth is null or a whole number from 1.

    Raises ValueError with a plain message, so a typo in the rules file is one line, not a traceback."""
    def regex(text, where):
        try:
            re.compile(text)
        except (re.error, TypeError) as e:
            raise ValueError(f"{where}: {text!r} is not a valid pattern ({e})") from None

    if not isinstance(rules.get("doc_types"), list) or not isinstance(rules.get("job_patterns"), list):
        raise ValueError("doc_types and job_patterns must be lists")
    for n, r in enumerate(rules["doc_types"], start=1):
        if not isinstance(r, dict) or not isinstance(r.get("type"), str) or not r["type"].strip():
            raise ValueError(f"doc_types entry {n} needs a \"type\"")
        for k in ("name", "path"):
            if k in r:
                regex(r[k], f"doc_types entry {n} {k}")
        if "ext" in r and not isinstance(r["ext"], list):
            raise ValueError(f"doc_types entry {n}: ext must be a list, for example [\".pdf\"]")
    for n, pattern in enumerate(rules["job_patterns"], start=1):
        regex(pattern, f"job_patterns entry {n}")
    regex(rules.get("drawing_number"), "drawing_number")
    depth = rules.get("job_depth")
    if depth is not None and (isinstance(depth, bool) or not isinstance(depth, int) or depth < 1):
        raise ValueError(f"job_depth must be null or a whole number from 1, not {depth!r}")


def classify_one(path: str, name: str, ext: str, root: str, rules: dict, compiled: dict) -> tuple:
    doc_type = "other"
    for r, name_re, path_re in compiled["types"]:
        if ("ext" in r and ext not in r["ext"]) or (name_re and not name_re.search(name)) \
                or (path_re and not path_re.search(path)):
            continue
        doc_type = r["type"]
        break
    folders = path[len(root):].strip("/").split("/")[:-1]
    job = None
    if rules.get("job_depth"):
        job = folders[rules["job_depth"] - 1] if len(folders) >= rules["job_depth"] else None
    else:
        job = next((f for f in reversed(folders) if any(p.search(f) for p in compiled["jobs"])), None)
    number = rev = None
    if doc_type == "drawing" and (m := compiled["drawing"].search(Path(name).stem)):
        number = m.group("number")
        rev = m.groupdict().get("rev") or m.groupdict().get("rev2") or None
    return job, doc_type, number, rev


def compile_rules(rules: dict) -> dict:
    return {
        "types": [(r, re.compile(r["name"], re.I) if "name" in r else None,
                   re.compile(r["path"], re.I) if "path" in r else None) for r in rules["doc_types"]],
        "jobs": [re.compile(p) for p in rules["job_patterns"]],
        "drawing": re.compile(rules["drawing_number"]),
    }


def classify(con, rules: dict) -> int:
    compiled = compile_rules(rules)
    root = get_state(con, "root") or ""
    rows = con.execute("SELECT path_lower, path, name, ext FROM entries WHERE tag = 'file'").fetchall()
    with con:
        con.executemany("UPDATE entries SET job = ?, doc_type = ?, drawing_no = ?, revision = ? WHERE path_lower = ?",
                        [(*classify_one(p, n, e, root, rules, compiled), pl) for pl, p, n, e in rows])
    return len(rows)


def check(con) -> str:
    c = count(con)
    out = [f"Files: {c['files']:,}. Folders: {c['folders']:,}. Size: {c['bytes'] / 1e9:,.2f} GB.",
           f"Listing complete: {get_state(con, 'complete') or 'no'}.", "By type:"]
    types = con.execute("SELECT COALESCE(doc_type, 'not classified'), COUNT(*) FROM entries WHERE tag = 'file' "
                        "GROUP BY 1 ORDER BY 2 DESC").fetchall()
    out += [f"  {t}: {n:,}" for t, n in types]
    other = sum(n for t, n in types if t in ("other", "not classified"))
    out.append(f"Not classified: {100 * other / c['files']:.0f}% of files." if c["files"] else "No files.")
    return "\n".join(out)


# ---------------------------------------------------------------- questions

def golden_jobs(con) -> list[tuple]:
    """Jobs with at least one drawing and one take-off: (job, drawings, take-offs, quotes, latest year)."""
    return con.execute(
        "SELECT job, SUM(doc_type = 'drawing'), SUM(doc_type = 'takeoff'), SUM(doc_type = 'quote'), "
        "MAX(substr(modified, 1, 4)) FROM entries WHERE tag = 'file' AND job IS NOT NULL GROUP BY job "
        "HAVING SUM(doc_type = 'drawing') > 0 AND SUM(doc_type = 'takeoff') > 0 ORDER BY 5 DESC, 1").fetchall()


def ask(con, question: str, doc_type: str | None = None, job: str | None = None, depth: int = 2,
        top: int = 20) -> str:
    if question == "jobs":
        rows = golden_jobs(con)
        lines = [f"{j}: {d} drawings, {t} take-offs, {q} quotes, latest {y}" for j, d, t, q, y in rows]
        return "\n".join([f"Jobs with drawings and a take-off: {len(rows)}"] + lines)
    if question == "types":
        rows = con.execute("SELECT COALESCE(substr(modified, 1, 4), '?'), doc_type, COUNT(*) FROM entries "
                           "WHERE tag = 'file' GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()
        return "\n".join(f"{y}  {t or 'not classified'}: {n:,}" for y, t, n in rows) or "No files."
    if question == "largest":
        root = get_state(con, "root") or ""
        sums: dict[str, list] = {}
        for path, size in con.execute("SELECT path, size FROM entries WHERE tag = 'file'"):
            parts = path[len(root):].strip("/").split("/")[:-1][:depth]
            key = root + "/" + "/".join(parts) if parts else (root or "/")
            s = sums.setdefault(key, [0, 0])
            s[0] += size
            s[1] += 1
        rows = sorted(sums.items(), key=lambda kv: -kv[1][0])[:top]
        return "\n".join(f"{b / 1e9:8.2f} GB  {n:7,} files  {k}" for k, (b, n) in rows) or "No files."
    if question == "files":
        if not doc_type:
            return "Say which type: --type drawing (or takeoff, quote, spreadsheet, photo, email_export, other)."
        sql = "SELECT path, drawing_no, revision FROM entries WHERE tag = 'file' AND doc_type = ?"
        args: list = [doc_type]
        if job:
            sql += " AND job LIKE ?"
            args.append(f"%{job}%")
        rows = con.execute(sql + " ORDER BY path LIMIT ?", (*args, top)).fetchall()
        return "\n".join(p + (f"  [{d}{' rev ' + r if r else ''}]" if d else "") for p, d, r in rows) or "None."
    if question == "golden":
        rows = con.execute("SELECT g.path_lower, e.job, e.doc_type FROM golden g LEFT JOIN entries e "
                           "USING (path_lower) ORDER BY 1").fetchall()
        return "\n".join(f"{p}  (job {j}, {t})" for p, j, t in rows) or "No golden-set candidates marked."
    return "Questions: jobs, types, largest, files, golden."


def mark(con, path: str, undo: bool = False) -> str:
    key = path.lower().rstrip("/")
    if not con.execute("SELECT 1 FROM entries WHERE path_lower = ? AND tag = 'file'", (key,)).fetchone():
        return f"Not in the registry as a file: {path}"
    with con:
        if undo:
            con.execute("DELETE FROM golden WHERE path_lower = ?", (key,))
        else:
            con.execute("INSERT OR REPLACE INTO golden VALUES (?, ?)", (key, time.strftime("%Y-%m-%d %H:%M")))
    return f"{'Unmarked' if undo else 'Marked as a golden-set candidate'}: {path}"


def mark_job(con, job: str, undo: bool = False) -> str:
    """Mark (or unmark) every drawing and take-off of one job, named exactly as `ask jobs` shows it."""
    paths = [r[0] for r in con.execute("SELECT path FROM entries WHERE tag = 'file' AND job = ? AND doc_type IN "
                                       "('drawing', 'takeoff') ORDER BY path", (job,))]
    if not paths:
        return f"No drawings or take-offs for job {job!r}. Names are exact: see ask jobs."
    return "\n".join(mark(con, p, undo) for p in paths)


# ---------------------------------------------------------------- command line

def main(argv: list[str] | None = None, key_prompt=getpass.getpass, opener=None, sleep=time.sleep) -> int:
    p = argparse.ArgumentParser(prog="dropbox_map.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="list the Dropbox into the registry (resumes)")
    s.add_argument("--out", "--db", dest="db", default="registry.sqlite")
    s.add_argument("--path", default="", help="one folder only, for a trial run (for example /Jobs/2021)")
    s.add_argument("--namespace", help="team space root namespace id, if team folders are missing")
    s.add_argument("--ca-file", help="certificate bundle, if Python cannot check Dropbox's certificate")
    s.add_argument("--fresh", action="store_true", help="forget the saved place and start over")
    s.add_argument("--rules")
    c = sub.add_parser("classify", help="set job, type, drawing number and revision from the rules")
    c.add_argument("--db", default="registry.sqlite")
    c.add_argument("--rules")
    r = sub.add_parser("rules", help="write the default rules to a file, to edit")
    r.add_argument("file")
    a = sub.add_parser("ask", help="ready questions: jobs, types, largest, files, golden")
    a.add_argument("question", choices=["jobs", "types", "largest", "files", "golden"])
    a.add_argument("--db", default="registry.sqlite")
    a.add_argument("--type", dest="doc_type")
    a.add_argument("--job")
    a.add_argument("--depth", type=int, default=2)
    a.add_argument("--top", type=int, default=20)
    m = sub.add_parser("mark", help="flag a file, or a job's drawings and take-offs, as golden-set candidates")
    m.add_argument("path", nargs="?")
    m.add_argument("--job", help="mark every drawing and take-off of this job (exact name from ask jobs)")
    m.add_argument("--golden", action="store_true", required=True)
    m.add_argument("--undo", action="store_true")
    m.add_argument("--db", default="registry.sqlite")
    args = p.parse_args(argv)

    if args.cmd == "rules":
        Path(args.file).write_text(json.dumps(DEFAULT_RULES, indent=2) + "\n")
        print(f"Wrote {args.file}. Edit it, then: classify --rules {args.file}")
        return 0
    try:
        rules = load_rules(getattr(args, "rules", None))
    except (OSError, ValueError, re.error) as e:
        print(f"Rules file problem: {e}", file=sys.stderr)
        return 1
    con = connect(args.db)
    try:
        if args.cmd == "scan":
            if args.ca_file and not Path(args.ca_file).is_file():
                print(f"Certificate file not found: {args.ca_file}", file=sys.stderr)
                return 1
            key = key_prompt("Dropbox key (not shown, not saved): ").strip()
            if not key:
                print("No key given.", file=sys.stderr)
                return 1
            try:
                dbx = Dropbox(key, args.namespace, opener=opener, sleep=sleep, ca_file=args.ca_file)
            except (OSError, ssl.SSLError) as e:
                print(f"Certificate file problem: {args.ca_file}: {getattr(e, 'strerror', None) or e}",
                      file=sys.stderr)
                return 1
            finally:
                del key
            try:
                scan(con, dbx, args.path, args.fresh)
            except Stop as e:
                print(f"Stopped: {e}", file=sys.stderr)
                return 2
            finally:
                dbx._key = ""
            classify(con, rules)
            print(check(con))
        elif args.cmd == "classify":
            print(f"Classified {classify(con, rules):,} files.")
            print(check(con))
        elif args.cmd == "ask":
            print(ask(con, args.question, args.doc_type, args.job, args.depth, args.top))
        elif args.cmd == "mark":
            if bool(args.path) == bool(args.job):
                print("Give a file path or --job, not both.", file=sys.stderr)
                return 1
            print(mark_job(con, args.job, args.undo) if args.job else mark(con, args.path, args.undo))
    except KeyboardInterrupt:
        print("\nStopped by you. Run the same command again to carry on.", file=sys.stderr)
        return 130
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
