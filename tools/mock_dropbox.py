"""A made-up small building firm's Dropbox, for rehearsing discovery (W2.6, ADR 0016). Standard library only.

  python tools/mock_dropbox.py build DIR        # write the mock firm's files to a local folder (no network)
  python tools/mock_dropbox.py key              # print the answer key (also in examples/discovery-mock/)
  python tools/mock_dropbox.py seed             # upload the mock firm to our test Dropbox, under /Discovery-Mock/
  python tools/mock_dropbox.py teardown         # delete /Discovery-Mock/ from our test Dropbox

Writes and deletes ONLY under /Discovery-Mock/ (the fence refuses any other path). For our own test Dropbox only,
never a firm's (a firm's key is read-only, ADR 0015). The proxy adds the token: we send "Bearer proxy-injected".
Every job, street, postcode and number here is invented. Generated PDFs and pictures are built at run time and
never stored in git (AGENTS.md rule 1).
"""
from __future__ import annotations

import argparse
import csv
import email.message
import io
import json
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = "/Discovery-Mock"
API = "https://api.dropboxapi.com/2/"
AUTH = "Bearer proxy-injected"          # the proxy swaps in the test Dropbox token; we never see or store it
KEY_FILE = Path(__file__).resolve().parents[1] / "examples" / "discovery-mock" / "answer-key.json"
TYPES = ("drawing", "takeoff", "quote", "spreadsheet", "photo", "email_export", "other")


class FenceError(ValueError):
    """A write or delete outside /Discovery-Mock/."""


def fenced(path: str) -> str:
    """The path, if it is /Discovery-Mock or inside it. Anything else raises FenceError."""
    parts = path.split("/")
    if not path.startswith("/") or any(p in (".", "..") for p in parts) or "//" in path or "\\" in path:
        raise FenceError(f"refused: {path!r} is not a clean absolute path")
    low = path.lower().rstrip("/")
    if low != ROOT.lower() and not low.startswith(ROOT.lower() + "/"):
        raise FenceError(f"refused: {path!r} is outside {ROOT}/")
    return path


# ---------------------------------------------------------------- tiny file makers (all content made up)

def pdf(lines: list[str]) -> bytes:
    """A one-page PDF with the lines as plain text (an uncompressed stream, so the read step can find them)."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    ops = ["BT", "/F1 10 Tf", "14 TL", "40 800 Td"] + [f"({esc(t)}) Tj T*" for t in lines] + ["ET"]
    stream = "\n".join(ops).encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % n + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % o for o in offsets))
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))
    return out.getvalue()


def drawing(job: str, number: str, rev: str, title: str, scale: str = "1:50 @ A3") -> bytes:
    return pdf([f"PROJECT: {job}", f"TITLE: {title}", f"DRAWING NO: {number}", f"REV: {rev}",
                f"SCALE: {scale}", "DO NOT SCALE. Made-up drawing for rehearsal only."])


def xlsx(rows: list[list]) -> bytes:
    """A minimal workbook with one sheet, cells as inline strings and numbers."""
    def col(i: int) -> str:
        return chr(ord("A") + i)
    def cell(r: int, c: int, v) -> str:
        ref = f"{col(c)}{r}"
        if isinstance(v, (int, float)):
            return f'<c r="{ref}"><v>{v}</v></c>'
        text = str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>'
    sheet = "".join(f'<row r="{r}">' + "".join(cell(r, c, v) for c, v in enumerate(row)) + "</row>"
                    for r, row in enumerate(rows, start=1))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    files = {
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/'
            'content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
            'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/'
            'workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels":
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/'
            f'2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        "xl/workbook.xml":
            f'<?xml version="1.0" encoding="UTF-8"?><workbook {ns} xmlns:r="{rel}"><sheets><sheet name="Take-off" '
            'sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels":
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/'
            f'2006/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8"?><worksheet {ns}><sheetData>{sheet}'
                                    '</sheetData></worksheet>',
    }
    return _zip(files)


def docx(paragraphs: list[str]) -> bytes:
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    return _zip({
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/'
            'content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
            'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/'
            'document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.'
            'main+xml"/></Types>',
        "_rels/.rels":
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/'
            '2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
            '2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w}"><w:body>{body}'
                             '</w:body></w:document>',
    })


def _zip(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            info = zipfile.ZipInfo(name, date_time=(2022, 1, 1, 0, 0, 0))   # fixed date: same bytes every build
            z.writestr(info, text)
    return buf.getvalue()


def csv_text(rows: list[list]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    return buf.getvalue().encode()


def jpeg(note: str, size: int = 16) -> bytes:
    """A real, tiny, plain grey JPEG (size x size). The note goes in a comment, so each photo differs."""
    def seg(marker: int, data: bytes) -> bytes:
        return struct.pack(">HH", marker, len(data) + 2) + data
    out = b"\xff\xd8"
    out += seg(0xFFE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    out += seg(0xFFFE, note.encode()[:200])
    out += seg(0xFFDB, b"\x00" + bytes([1] * 64))                        # one quantisation table
    out += seg(0xFFC0, struct.pack(">BHHB", 8, size, size, 1) + b"\x01\x11\x00")
    huff = bytes([1] + [0] * 15) + b"\x00"                               # one code, length 1, symbol 0
    out += seg(0xFFC4, b"\x00" + huff) + seg(0xFFC4, b"\x10" + huff)     # DC table 0, AC table 0
    out += seg(0xFFDA, b"\x01\x01\x00\x00\x3f\x00")
    blocks = (size // 8) ** 2                                            # each block: DC diff 0, then EOB: '00'
    bits = "00" * blocks
    bits += "1" * (-len(bits) % 8)
    data = bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)).replace(b"\xff", b"\xff\x00")
    return out + data + b"\xff\xd9"


def eml(subject: str, body: str, date: str, attachments: list[tuple[str, bytes]] = ()) -> bytes:
    msg = email.message.EmailMessage()
    msg["From"] = "estimating@builder.example.invalid"
    msg["To"] = "office@builder.example.invalid"
    msg["Subject"] = subject
    msg["Date"] = date
    msg.set_content(body)
    for name, data in attachments:
        main, sub = ("text", "csv") if name.endswith(".csv") else ("application", "octet-stream")
        msg.add_attachment(data, maintype=main, subtype=sub, filename=name)
    if msg.is_multipart():
        msg.set_boundary("mock-boundary-0001")                          # fixed: same bytes every build
    return bytes(msg)


def takeoff_rows(job: str) -> list[list]:
    return [["Ref", "Description", "Qty", "Unit", "Source"],
            ["1.1", f"Strip foundations, {job}", 9.6, "m3", "drawing PL-01, dimensioned"],
            ["2.1", "Cavity wall, 100 block / 100 facing brick", 42.5, "m2", "drawing PL-02, dimensioned"],
            ["3.1", "Pitched roof, concrete tiles", 18.2, "m2", "drawing PL-02, scaled"],
            ["4.1", "Window, 1200 x 1050", 3, "nr", "drawing PL-02, counted"]]


# ---------------------------------------------------------------- the firm (everything made up)

def firm() -> list[dict]:
    """Every file of the mock firm: relative path, bytes, and the answer (job folder, type)."""
    files: list[dict] = []

    def add(rel: str, data: bytes, job: str | None, kind: str, note: str = "") -> None:
        assert kind in TYPES, kind
        files.append({"path": rel, "data": data, "job": job, "type": kind, **({"note": note} if note else {})})

    # Job 1: rear extension, 2021. Drawings with an old revision, a take-off, a quote, photos. Golden.
    j = "2101 - 12 Example Road - rear extension"
    d = f"Jobs/2021/{j}"
    add(f"{d}/Drawings/2101-PL-01 Rev B ground floor plan.pdf", drawing(j, "2101-PL-01", "B", "Ground floor plan"),
        j, "drawing")
    add(f"{d}/Drawings/2101-PL-02 elevations.pdf", drawing(j, "2101-PL-02", "-", "Elevations", "1:100 @ A3"),
        j, "drawing")
    add(f"{d}/Drawings/2101-PL-02 elevations (1).pdf", drawing(j, "2101-PL-02", "-", "Elevations", "1:100 @ A3"),
        j, "drawing", "duplicate")
    add(f"{d}/Drawings/Superseded/2101-PL-01 Rev A ground floor plan.pdf",
        drawing(j, "2101-PL-01", "A", "Ground floor plan"), j, "drawing", "old revision")
    add(f"{d}/2101 take off.csv", csv_text(takeoff_rows(j)), j, "takeoff")
    add(f"{d}/Quote 2101 v2.docx", docx(["Quotation (made up)", "Rear extension", "Total: see schedule"]),
        j, "quote")
    add(f"{d}/site photos 14.03.21/IMG_0412.jpg", jpeg("2101 a"), j, "photo")
    add(f"{d}/site photos 14.03.21/IMG_0413.jpg", jpeg("2101 b"), j, "photo")

    # Job 2: loft, 2021. Drawings and a quote, no take-off. Not golden.
    j = "2107 Placeholder Close loft"
    d = f"Jobs/2021/{j}"
    add(f"{d}/2107-01 existing loft plan.pdf", drawing(j, "2107-01", "-", "Existing loft plan"), j, "drawing")
    add(f"{d}/2107-02 proposed loft plan rev C.pdf", drawing(j, "2107-02", "C", "Proposed loft plan"), j, "drawing")
    add(f"{d}/quotation loft.pdf", pdf(["QUOTATION (made up)", "Loft conversion"]), j, "quote")
    add(f"{d}/Planning decision notice.pdf", pdf(["Decision notice (made up)", "Approved with conditions"]),
        j, "other", "named like a plan, is not a drawing")

    # Job 3: garage conversion, 2022. CAD files, a bill of quantities in xlsx and a "Copy of" it. Golden.
    j = "J2203 Sample Lane - garage conversion"
    d = f"Jobs/2022/{j}"
    add(f"{d}/CAD/J2203-GA-100.dwg", b"AC1032 made-up CAD file J2203-GA-100", j, "drawing")
    add(f"{d}/CAD/J2203-GA-101.dxf", b"0\nSECTION\n2\nHEADER\n0\nENDSEC\n0\nEOF\n", j, "drawing")
    add(f"{d}/BoQ J2203.xlsx", xlsx(takeoff_rows(j)), j, "takeoff")
    add(f"{d}/Copy of BoQ J2203.xlsx", xlsx(takeoff_rows(j)), j, "takeoff", "duplicate")
    add(f"{d}/Drawings 101-110/J2203-GA-102 section.pdf", drawing(j, "J2203-GA-102", "P1", "Section A-A"),
        j, "drawing", "subfolder name has a number")

    # Job 4: kitchen, 2022. Drawings; the take-off came only as an email attachment. Golden, but hidden.
    j = "J2209 - Mockford Avenue kitchen"
    d = f"Jobs/2022/{j}"
    add(f"{d}/J2209-K-01 kitchen layout.pdf", drawing(j, "J2209-K-01", "A", "Kitchen layout"), j, "drawing")
    add(f"{d}/emails/RE quantities J2209.eml",
        eml("RE: quantities for J2209", "Take-off attached, as discussed. (Made-up email.)",
            "Tue, 15 Mar 2022 09:30:00 +0000", [("J2209 takeoff.csv", csv_text(takeoff_rows(j)))]),
        j, "email_export", "take-off only as an attachment")
    add(f"{d}/Kitchen estimate.pdf", pdf(["ESTIMATE (made up)", "Kitchen refit"]), j, "quote")
    add(f"{d}/photos/20220301_101500.jpg", jpeg("2209 a"), j, "photo")

    # Job 5: two-storey side extension, 2023. Measured quantities workbook. Golden.
    j = "2304 Test Street two storey side ext"
    d = f"JOBS 2023/{j}"
    add(f"{d}/Arch dwgs/2304_P_01_RevD_Plans.pdf", drawing(j, "2304-P-01", "D", "Plans"), j, "drawing")
    add(f"{d}/Arch dwgs/2304_P_02_Elevations.pdf", drawing(j, "2304-P-02", "-", "Elevations"), j, "drawing")
    add(f"{d}/measured quantities.xlsx", xlsx(takeoff_rows(j)), j, "takeoff")
    add(f"{d}/Drawings from architect.zip", _zip({"readme.txt": "made-up bundle"}), j, "other")

    # Job 6: bathroom, 2023. Photos and a quote only. Not golden.
    j = "2311 Fictional Terrace bathroom"
    d = f"JOBS 2023/{j}"
    add(f"{d}/before 1.jpg", jpeg("2311 a"), j, "photo")
    add(f"{d}/before 2.JPG", jpeg("2311 b"), j, "photo")
    add(f"{d}/Bathroom quote.pdf", pdf(["QUOTE (made up)", "Bathroom"]), j, "quote")

    # Job 7: new build plot, 2024. Plain drawing names, take-off csv. Golden.
    j = "Q-2402 ZZ9 9ZZ new build plot"
    d = f"Current/{j}"
    add(f"{d}/GA plan.pdf", drawing(j, "Q2402-01", "-", "General arrangement plan"), j, "drawing")
    add(f"{d}/Section AA.pdf", drawing(j, "Q2402-02", "-", "Section A-A"), j, "drawing")
    add(f"{d}/Take-Off rev2.csv", csv_text(takeoff_rows(j)), j, "takeoff")
    add(f"{d}/Spec notes.txt", b"Made-up specification notes.\n", j, "other")

    # Job 8: refurb, 2024. An estimate only. Not golden.
    j = "Q-2405 Nowhere Mews refurb"
    d = f"Current/{j}"
    add(f"{d}/estimate v1.docx", docx(["Estimate (made up)", "Refurbishment"]), j, "quote")
    add(f"{d}/site visit.jpg", jpeg("2405 a"), j, "photo")

    # Admin and junk: no job.
    add("Admin/Insurance 2023.pdf", pdf(["Insurance schedule (made up)"]), None, "other")
    add("Admin/Price list 2022.xlsx", xlsx([["Item", "Price"], ["Skip hire", 250]]), None, "spreadsheet",
        "named like a quote, is a supplier price list")
    add("Admin/Timesheets.xlsx", xlsx([["Week", "Hours"], ["1", 40]]), None, "spreadsheet")
    add("Admin/Van MOT.jpg", jpeg("van"), None, "photo")
    add("Misc/scan0001.pdf", pdf(["Scanned page (made up)"]), None, "other", "unclassifiable scan")
    add("Misc/notes.txt", b"Made-up notes.\n", None, "other")
    add("Email archive/2022 backup.mbox",
        b"From estimating@builder.example.invalid Tue Mar 15 09:30:00 2022\n"
        + eml("Made-up archived email", "Nothing here.", "Tue, 15 Mar 2022 09:30:00 +0000") + b"\n",
        None, "email_export")
    return files


def modified(f: dict) -> str:
    """A file date in the job's year (21xx is 2021 ...), so questions by year mean something. Admin: 2023."""
    m = re.search(r"(?<!\d)(2[1-4])\d\d(?!\d)", f["job"] or "")
    return f"20{m.group(1) if m else '23'}-03-15T10:00:00Z"


def answer_key() -> dict:
    files = firm()
    jobs = sorted({f["job"] for f in files if f["job"]})
    golden = sorted({f["job"] for f in files if f["type"] == "drawing"} & {f["job"] for f in files if f["type"] == "takeoff"})
    hidden = sorted(f["job"] for f in files if f.get("note") == "take-off only as an attachment")
    return {
        "root": ROOT,
        "about": "Answer key for the made-up mock firm (W2.6, ADR 0016). Built by tools/mock_dropbox.py key.",
        "jobs": jobs,
        "golden": sorted(set(golden) | set(hidden)),
        "golden_hidden_in_email": hidden,
        "files": [{"path": f["path"], "job": f["job"], "type": f["type"], **({"note": f["note"]} if "note" in f else {})}
                  for f in files],
    }


def key_json() -> str:
    return json.dumps(answer_key(), indent=1) + "\n"


# ---------------------------------------------------------------- our test Dropbox (write, fenced)

PATH_KEYS = {"path", "to_path", "from_path"}


def _body_paths(body) -> list[str]:
    """Every path, to_path and from_path in a request body, at any depth (for example commit_info.path)."""
    if isinstance(body, dict):
        found = [v for k, v in body.items() if k in PATH_KEYS and isinstance(v, str)]
        bad = [k for k, v in body.items() if k in PATH_KEYS and not isinstance(v, str)]
        if bad:
            raise FenceError(f"refused: {bad[0]} must be a path")
        return found + [p for v in body.values() for p in _body_paths(v)]
    if isinstance(body, list):
        return [p for v in body for p in _body_paths(v)]
    return []


class TestDropbox:
    def __init__(self, opener=None, sleep=time.sleep, say=print):
        self.opener = opener or urllib.request.build_opener()
        self.sleep, self.say = sleep, say

    def _send(self, url: str, data: bytes, headers: dict) -> bytes:
        for attempt in range(6):
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            try:
                with self.opener.open(req, timeout=120) as resp:
                    return resp.read()
            except urllib.error.HTTPError as e:
                text = (e.read() if e.fp else b"").decode("utf-8", "replace")
                if e.code == 429 or e.code >= 500:
                    delay = min(600.0, float(e.headers.get("Retry-After") or 2 ** attempt))
                    self.say(f"  slow down (HTTP {e.code}); waiting {delay:g} s")
                    self.sleep(delay)
                    continue
                if "insufficient_space" in text:
                    raise SystemExit("Stopped: the test Dropbox is full (insufficient_space). Free space, then run "
                                     "seed again; it overwrites what is there.") from None
                raise SystemExit(f"Stopped: Dropbox HTTP {e.code}: {text[:300]}") from None
        raise SystemExit("Stopped: Dropbox kept asking to slow down. Run again later.")

    def api(self, endpoint: str, body: dict, path: str) -> dict:
        fenced(path)
        for where in _body_paths(body):                     # every path in the request, not only the argument
            fenced(where)
        out = self._send(API + endpoint, json.dumps(body).encode(),
                         {"Authorization": AUTH, "Content-Type": "application/json"})
        return json.loads(out or b"{}")

    def upload(self, path: str, data: bytes, client_modified: str | None = None) -> None:
        fenced(path)
        link = self.api("files/get_temporary_upload_link",
                        {"commit_info": {"path": path, "mode": "overwrite", "autorename": False, "mute": True,
                                         **({"client_modified": client_modified} if client_modified else {})},
                         "duration": 3600}, path)["link"]
        self._send(link, data, {"Content-Type": "application/octet-stream"})    # the link carries the right

    def delete(self, path: str) -> None:
        self.api("files/delete_v2", {"path": fenced(path)}, path)


def seed(dbx: TestDropbox, say=print) -> int:
    files = firm()
    total = sum(len(f["data"]) for f in files)
    say(f"Seeding {len(files)} made-up files ({total / 1e6:.2f} MB) under {ROOT}/")
    for n, f in enumerate(files, start=1):
        dbx.upload(f"{ROOT}/{f['path']}", f["data"], modified(f))
        if n % 10 == 0 or n == len(files):
            say(f"  {n}/{len(files)} uploaded")
    return len(files)


def build(folder: str | Path) -> int:
    out = Path(folder)
    for f in firm():
        p = out / f["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f["data"])
    return len(firm())


def main(argv: list[str] | None = None, dbx: TestDropbox | None = None) -> int:
    p = argparse.ArgumentParser(prog="mock_dropbox.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write the files to a local folder")
    b.add_argument("folder")
    sub.add_parser("key", help="print the answer key")
    sub.add_parser("seed", help=f"upload to our test Dropbox under {ROOT}/")
    sub.add_parser("teardown", help=f"delete {ROOT}/ from our test Dropbox")
    args = p.parse_args(argv)
    if args.cmd == "build":
        print(f"Wrote {build(args.folder)} files to {args.folder}")
    elif args.cmd == "key":
        sys.stdout.write(key_json())
    elif args.cmd == "seed":
        seed(dbx or TestDropbox())
    elif args.cmd == "teardown":
        (dbx or TestDropbox()).delete(ROOT)
        print(f"Deleted {ROOT}/ (recoverable in Dropbox for 30 days).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
