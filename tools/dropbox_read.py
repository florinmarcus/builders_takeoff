"""The read step: open picked files and pull out their text (W2.6, ADR 0016 decision 5). Standard library only.

  python tools/dropbox_read.py "/Discovery-Mock/Jobs/2021/.../2101 take off.csv" [...]
  python tools/dropbox_read.py --db registry.sqlite --golden       # every file marked as a golden-set candidate
  python tools/dropbox_read.py --local FILE [...]                  # a file already on this computer

Reads: .eml (headers, body, and each attachment), .csv and .xlsx take-off lines, PDF title blocks (drawing number,
revision, scale, title). Downloads with a temporary link (files/get_temporary_link on the api host, then a plain GET).
Kept apart from dropbox_map.py, which never downloads. For now it reads only under /Discovery-Mock/ (the mock firm on
our own test Dropbox). Reading a firm's files needs the firm's written consent and a new ADR (ADR 0015 decision 5).
"""
from __future__ import annotations

import argparse
import csv
import email
import email.policy
import io
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

API = "https://api.dropboxapi.com/2/files/get_temporary_link"
AUTH = "Bearer proxy-injected"          # the proxy adds the test Dropbox token; we never see or store it
READ_ROOT = "/discovery-mock/"          # the only place this tool reads from, for now
FIELDS = {"number": r"DRAWING\s*(?:NO|NUMBER)\.?\s*[:\-]?\s*(.+)", "revision": r"\bREV(?:ISION)?\.?\s*[:\-]?\s*(.+)",
          "scale": r"\bSCALE\s*[:\-]?\s*(.+)", "title": r"\bTITLE\s*[:\-]?\s*(.+)", "project": r"\bPROJECT\s*[:\-]?\s*(.+)"}


class ReadError(Exception):
    pass


# ---------------------------------------------------------------- download (temporary link)

def allowed(path: str) -> str:
    low = path.lower()
    if not low.startswith(READ_ROOT) or "/../" in low or low.endswith("/.."):
        raise ReadError(f"refused: {path} is outside /Discovery-Mock/ (reading a firm's files needs consent and an ADR)")
    return path


def download(path: str, opener=None, sleep=time.sleep) -> bytes:
    opener = opener or urllib.request.build_opener()
    allowed(path)
    for attempt in range(6):
        try:
            req = urllib.request.Request(API, data=json.dumps({"path": path}).encode(), method="POST",
                                         headers={"Authorization": AUTH, "Content-Type": "application/json"})
            with opener.open(req, timeout=60) as resp:
                link = json.loads(resp.read())["link"]
            with opener.open(urllib.request.Request(link), timeout=120) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                sleep(min(600.0, float(e.headers.get("Retry-After") or 2 ** attempt)))
                continue
            text = (e.read() if e.fp else b"").decode("utf-8", "replace")
            raise ReadError(f"{path}: Dropbox HTTP {e.code}: {text[:200]}") from None
    raise ReadError(f"{path}: Dropbox kept asking to slow down")


# ---------------------------------------------------------------- pull text out

def read_bytes(name: str, data: bytes) -> list[str]:
    ext = Path(name).suffix.lower()
    try:
        if ext == ".eml":
            return read_eml(data)
        if ext == ".csv":
            return [" | ".join(row) for row in csv.reader(io.StringIO(data.decode("utf-8-sig", "replace"))) if row]
        if ext in (".xlsx", ".xlsm"):
            return [" | ".join(row) for row in xlsx_rows(data)]
        if ext == ".pdf":
            return pdf_title_block(data)
        if ext in (".txt", ".md"):
            return data.decode("utf-8", "replace").splitlines()
    except (zipfile.BadZipFile, ET.ParseError, ValueError, KeyError) as e:
        return [f"(could not read {name}: {e})"]
    return [f"(not read: {ext or 'no extension'} files are not read by this step)"]


def read_eml(data: bytes) -> list[str]:
    msg = email.message_from_bytes(data, policy=email.policy.default)
    out = [f"Subject: {msg['subject']}", f"Date: {msg['date']}"]
    body = msg.get_body(preferencelist=("plain",))
    if body is not None:
        out += [ln for ln in body.get_content().splitlines() if ln.strip()]
    for part in msg.iter_attachments():
        name = part.get_filename() or "attachment"
        out.append(f"Attachment: {name}")
        out += ["  " + ln for ln in read_bytes(name, part.get_payload(decode=True) or b"")]
    return out


def xlsx_rows(data: bytes) -> list[list[str]]:
    """The first sheet's rows: shared strings, inline strings and numbers."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        sheet = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]
        rows = []
        for row in ET.fromstring(z.read(sheet)).iter(f"{{{ns['m']}}}row"):
            cells = []
            for c in row.findall("m:c", ns):
                kind, v = c.get("t"), c.find("m:v", ns)
                if kind == "inlineStr":
                    cells.append("".join(t.text or "" for t in c.iter(f"{{{ns['m']}}}t")))
                elif kind == "s" and v is not None:
                    cells.append(shared[int(v.text)])
                else:
                    cells.append(v.text if v is not None and v.text else "")
            rows.append(cells)
    return rows


def pdf_strings(data: bytes) -> list[str]:
    """Text shown with Tj/TJ in the PDF's content streams (plain or Flate-compressed)."""
    texts = []
    for m in re.finditer(rb"<<(.*?)>>\s*stream\r?\n(.*?)\r?\nendstream", data, re.S):
        head, body = m.group(1), m.group(2)
        if b"/FlateDecode" in head:
            try:
                body = zlib.decompress(body)
            except zlib.error:
                continue
        for s in re.finditer(rb"\(((?:\\.|[^\\)])*)\)\s*Tj|\[((?:\\.|[^\]])*)\]\s*TJ", body, re.S):
            raw = s.group(1) if s.group(1) is not None else b"".join(re.findall(rb"\(((?:\\.|[^\\)])*)\)", s.group(2)))
            text = re.sub(rb"\\([nrtbf()\\])", lambda x: {b"n": b"\n", b"r": b"", b"t": b"\t"}.get(x.group(1), x.group(1)),
                          raw)
            texts.append(text.decode("latin-1").strip())
    return [t for t in texts if t]


def pdf_title_block(data: bytes) -> list[str]:
    lines = pdf_strings(data)
    found = {}
    for line in lines:
        for field, rx in FIELDS.items():
            if field not in found and (m := re.search(rx, line, re.I)):
                found[field] = m.group(1).strip()
    if not lines:
        return ["(no text found: a scanned or image-only PDF)"]
    head = [f"{k}: {found[k]}" for k in ("number", "revision", "scale", "title", "project") if k in found]
    return (head or ["(no title block found)"]) + ["text: " + " / ".join(lines[:12])]


# ---------------------------------------------------------------- command line

def golden_paths(db: str) -> list[str]:
    con = sqlite3.connect(db)
    try:
        return [r[0] for r in con.execute("SELECT e.path FROM golden g JOIN entries e USING (path_lower) ORDER BY 1")]
    finally:
        con.close()


def main(argv: list[str] | None = None, opener=None, sleep=time.sleep) -> int:
    p = argparse.ArgumentParser(prog="dropbox_read.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*")
    p.add_argument("--db", help="registry made by dropbox_map.py")
    p.add_argument("--golden", action="store_true", help="read every file marked as a golden-set candidate")
    p.add_argument("--local", action="store_true", help="the paths are files on this computer")
    args = p.parse_args(argv)
    paths = list(args.paths)
    if args.golden:
        if not args.db:
            p.error("--golden needs --db")
        paths += golden_paths(args.db)
    if not paths:
        p.error("give paths, or --db and --golden")
    problems = 0
    for path in paths:
        print(f"== {path}")
        try:
            data = Path(path).read_bytes() if args.local else download(path, opener, sleep)
        except (ReadError, OSError) as e:
            print(f"   {e}")
            problems += 1
            continue
        for line in read_bytes(path, data):
            print(f"   {line}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
