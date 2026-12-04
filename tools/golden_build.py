"""The golden builder: copy the firm's golden files into the golden folder on Florin's laptop (W2.8, ADR 0019).

  python tools/golden_build.py build --db registry.sqlite --manifest golden-manifest.csv --golden ~/golden [--case X]
  python tools/golden_build.py build ... --dry-run          # what would be copied, no key, no download
  python tools/golden_build.py record ... --version 2 [--left-out "CASE: why"]   # no key: files already in place
  python tools/golden_build.py delete --golden ~/golden --yes

Reads only files that are both in the manifest (case, role, path) and marked golden in the registry. Layout:

  GOLDEN/F-001/drawings/        input PDFs (the only files the eval runner gives the drafter)
  GOLDEN/F-001/takeoff.xlsx     the reference, when it is a .xlsx or .csv (what the importer reads)
  GOLDEN/F-001/answer/          the reference in any other format, files with role "answer" (for example a
                                replaced reference, ADR 0020), and the estimator's mark-ups (answer/markup/)
  GOLDEN/golden.vN.json         every file: case id, role, where it went, content hash; and "left_out" cases
                                (ADR 0020). build writes v1; a new version is written by record, never an edit
  GOLDEN-id-map.csv             F-001 to the real case, next to the golden folder (never in git)

Each download is checked against the Dropbox content hash in the registry before it is kept. A run that stops carries
on: files already in place with the right hash are not downloaded again. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import getpass
import hashlib
import json
import re
import shutil
import sqlite3
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

LINK_API = "https://api.dropboxapi.com/2/files/get_temporary_link"
ROLES = ("reference", "input", "markup", "answer")
TAKEOFF_EXT = (".xlsx", ".csv")
VERSION = "golden.v1"
BLOCK = 4 * 1024 * 1024
UNSAFE = re.compile("[" + re.escape('<>:"/\\|?*') + "".join(map(chr, range(32))) + "]")  # not allowed in Windows names
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class BuildError(Exception):
    """The build cannot go on. The message says what to do."""


def dropbox_hash(data: bytes) -> str:
    """Dropbox's content hash: SHA-256 of each 4 MB block, then SHA-256 of those digests joined."""
    blocks = b"".join(hashlib.sha256(data[i:i + BLOCK]).digest() for i in range(0, len(data), BLOCK))
    return hashlib.sha256(blocks).hexdigest()


# ---------------------------------------------------------------- plan: what goes where

def load_plan(db: str | Path, manifest: str | Path, case: str | None = None) -> list[dict]:
    """One entry per case: its id and files. Refuses any file not marked golden (ADR 0019 decision 2)."""
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        golden = {r[0] for r in con.execute("SELECT path_lower FROM golden")}
        meta = {r[0]: (r[1], r[2]) for r in con.execute(
            "SELECT path_lower, content_hash, size FROM entries WHERE tag = 'file'")}
    finally:
        con.close()
    cases: dict[str, list[dict]] = {}
    with open(manifest, newline="", encoding="utf-8") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):
            path, role = row.get("path", ""), row.get("role", "")
            key = path.lower()
            if role not in ROLES:
                raise BuildError(f"manifest line {n}: role must be one of {', '.join(ROLES)}, not {role!r}")
            if "/../" in key or key.endswith("/..") or key not in golden:
                raise BuildError(f"manifest line {n}: refused, not marked golden in the registry: {path}")
            h, size = meta.get(key, (None, None))
            cases.setdefault(row["case"], []).append({"role": role, "path": path, "hash": h, "size": size})
    plan = []
    for i, (name, files) in enumerate(cases.items(), start=1):
        refs = [f for f in files if f["role"] == "reference"]
        if len(refs) != 1:
            raise BuildError(f"case {name!r}: needs exactly one reference, has {len(refs)}")
        if case is None or case == name:
            plan.append({"id": f"F-{i:03d}", "case": name, "files": place(files)})
    if case is not None and not plan:
        raise BuildError(f"no case named {case!r} in the manifest")
    return plan


def safe_name(name: str) -> str:
    """A file name every laptop can hold: Windows refuses : ? * and the rest, trailing dots and spaces, and CON."""
    name = UNSAFE.sub("_", name).rstrip(" .") or "_"
    return "_" + name if name.split(".")[0].upper() in RESERVED else name


def place(files: list[dict]) -> list[dict]:
    """Where each file goes inside its F-nnn folder. Same name and same hash: kept once. Same name, other content:
    numbered. Non-PDF input (CAD) is listed but not copied (ADR 0019 decision 5)."""
    used: dict[str, str | None] = {}
    out = []
    for f in files:
        name = safe_name(f["path"].rsplit("/", 1)[-1])
        ext = Path(name).suffix.lower()
        if f["role"] == "reference":
            dest = f"takeoff{ext}" if ext in TAKEOFF_EXT else f"answer/{name}"
        elif f["role"] == "markup":
            dest = f"answer/markup/{name}"
        elif f["role"] == "answer":                      # kept with the answer, never scored (ADR 0020)
            dest = f"answer/{name}"
        elif ext == ".pdf":
            dest = f"drawings/{name}"
        else:
            out.append({**f, "dest": None, "skip": "not a PDF, not used yet"})
            continue
        if dest in used and used[dest] == f["hash"]:
            out.append({**f, "dest": dest, "skip": "same file already placed"})
            continue
        base, n = dest, 2
        while dest in used:
            dest = f"{Path(base).with_suffix('').as_posix()} ({n}){Path(base).suffix}"
            n += 1
        used[dest] = f["hash"]
        out.append({**f, "dest": dest, "skip": None})
    return out


# ---------------------------------------------------------------- download (temporary link, content read)

class Reader:
    def __init__(self, key: str, namespace: str | None = None, opener=None, sleep=time.sleep,
                 ca_file: str | None = None):
        self._key = key                                   # memory only: never written, never printed
        self.namespace = namespace
        if opener is None and ca_file:
            opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca_file)))
        self.opener = opener or urllib.request.build_opener()
        self.sleep = sleep

    def get(self, path: str) -> bytes:
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        if self.namespace:
            headers["Dropbox-API-Path-Root"] = json.dumps({".tag": "root", "root": self.namespace})
        for attempt in range(6):
            try:
                req = urllib.request.Request(LINK_API, data=json.dumps({"path": path}).encode(), method="POST",
                                             headers=headers)
                with self.opener.open(req, timeout=60) as resp:
                    link = json.loads(resp.read())["link"]
                with self.opener.open(urllib.request.Request(link), timeout=300) as resp:
                    return resp.read()
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    self.sleep(min(300.0, float(e.headers.get("Retry-After") or 2 ** attempt)))
                    continue
                if e.code == 401:
                    raise BuildError("The key was refused or has expired. Make a new key (same app, with "
                                     "files.content.read) and run the same command again: it carries on.") from None
                text = (e.read() if e.fp else b"").decode("utf-8", "replace").replace(self._key, "[key]")
                if "missing_scope" in text:
                    raise BuildError("This key cannot read file contents. In the Dropbox app, tick "
                                     "files.content.read, generate a new key, and run again.") from None
                raise BuildError(f"{path}: Dropbox HTTP {e.code}: {text[:200]}") from None
        raise BuildError(f"{path}: Dropbox kept asking to slow down; run the same command again later")


# ---------------------------------------------------------------- build and delete

def id_map_path(golden: Path) -> Path:
    return golden.parent / f"{golden.name}-id-map.csv"


def check_golden_folder(golden: Path) -> None:
    repo = Path(__file__).resolve().parents[1]
    g = golden.resolve()
    if g == repo or repo in g.parents:
        raise BuildError("the golden folder must be outside the repo folder (ADR 0017 decision 1)")


def build(plan: list[dict], golden: Path, reader: Reader | None, dry_run: bool = False, say=print) -> dict:
    check_golden_folder(golden)
    counts = {"copied": 0, "already": 0, "skipped": 0, "files": 0}
    for c in plan:
        todo = [f for f in c["files"] if not f["skip"]]
        say(f"{c['id']} {c['case']}: {len(todo)} files"
            + (f", {len(c['files']) - len(todo)} skipped" if len(todo) < len(c["files"]) else ""))
        counts["skipped"] += len(c["files"]) - len(todo)
        counts["files"] += len(todo)
        if dry_run:
            continue
        for f in todo:
            target = golden / c["id"] / f["dest"]
            if target.exists() and dropbox_hash(target.read_bytes()) == f["hash"]:
                counts["already"] += 1
                continue
            data = reader.get(f["path"])
            if f["hash"] and dropbox_hash(data) != f["hash"]:
                raise BuildError(f"{c['id']}: a file did not match its Dropbox content hash ({f['dest']}); "
                                 "it was not kept. Run again; if it repeats, rescan the map.")
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(data)
            part.replace(target)
            counts["copied"] += 1
    if not dry_run:
        write_records(plan, golden)
    return counts


def write_records(plan: list[dict], golden: Path, version: str = VERSION, left_out: list[dict] | None = None,
                  merge: bool = True) -> None:
    record = {"version": version, "cases": [
        {"id": c["id"], "files": [{"role": f["role"], "dest": f["dest"], "content_hash": f["hash"]}
                                  for f in c["files"] if not f["skip"]]} for c in plan]}
    if left_out:
        record["left_out"] = left_out
    path = golden / f"{version}.json"
    if merge and path.exists():                        # a --case run adds to the record, never drops other cases
        old = json.loads(path.read_text(encoding="utf-8"))
        mine = {c["id"] for c in record["cases"]}
        record["cases"] = sorted([c for c in old["cases"] if c["id"] not in mine] + record["cases"],
                                 key=lambda c: c["id"])
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    rows = {}
    if id_map_path(golden).exists():
        with open(id_map_path(golden), newline="", encoding="utf-8") as fh:
            rows = {r["id"]: r["case"] for r in csv.DictReader(fh)}
    rows.update({c["id"]: c["case"] for c in plan})
    with open(id_map_path(golden), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "case"])
        w.writerows(sorted(rows.items()))


def record_hash(golden: Path, version: str = VERSION) -> str:
    """The hash of golden.vN.json: the only thing about the golden set that goes in git (ADR 0019 decision 6)."""
    return hashlib.sha256((golden / f"{version}.json").read_bytes()).hexdigest()


def new_version(plan: list[dict], golden: Path, n: int, left_out: list[str]) -> str:
    """Write golden.vN.json from files already in the golden folder: no key, nothing read from Dropbox (ADR 0020).
    Every file must be in place with its hash. An existing golden.vN.json is never edited. left_out: "CASE: why"."""
    check_golden_folder(golden)
    version = f"golden.v{n}"
    if n < 2:
        raise BuildError("record writes a new version: 2 or more (build writes v1)")
    if (golden / f"{version}.json").exists():
        raise BuildError(f"{version}.json already exists; a change is a new version, never an edit")
    ids = {c["case"]: c["id"] for c in plan}
    out = []
    for item in left_out:
        case, _, why = item.partition(":")
        if case.strip() not in ids or not why.strip():
            raise BuildError(f'--left-out must be "CASE: why" with a case from the manifest, not {item!r}')
        out.append({"id": ids[case.strip()], "why": why.strip()})
    bad = []
    for c in plan:
        for f in c["files"]:
            target = golden / c["id"] / (f["dest"] or "")
            if not f["skip"] and not (target.is_file() and dropbox_hash(target.read_bytes()) == f["hash"]):
                bad.append(f"{c['id']}/{f['dest']}")
    if bad:
        raise BuildError(f"{len(bad)} file(s) missing or changed, run build first: {', '.join(bad[:5])}")
    write_records(plan, golden, version, sorted(out, key=lambda e: e["id"]), merge=False)
    return version


def delete(golden: Path) -> str:
    check_golden_folder(golden)
    gone = []
    if golden.is_dir():
        shutil.rmtree(golden)
        gone.append(str(golden))
    if id_map_path(golden).exists():
        id_map_path(golden).unlink()
        gone.append(str(id_map_path(golden)))
    return "Deleted: " + ", ".join(gone) if gone else "Nothing to delete."


# ---------------------------------------------------------------- command line

def main(argv: list[str] | None = None, key_prompt=getpass.getpass, ask=input, opener=None,
         sleep=time.sleep) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--db", required=True)
    b.add_argument("--manifest", required=True)
    b.add_argument("--golden", required=True)
    b.add_argument("--case")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--namespace")
    b.add_argument("--ca-file")
    r = sub.add_parser("record")
    r.add_argument("--db", required=True)
    r.add_argument("--manifest", required=True)
    r.add_argument("--golden", required=True)
    r.add_argument("--version", type=int, required=True)
    r.add_argument("--left-out", action="append", default=[], metavar="CASE: why")
    d = sub.add_parser("delete")
    d.add_argument("--golden", required=True)
    d.add_argument("--yes", action="store_true")
    args = p.parse_args(argv)
    golden = Path(args.golden).expanduser()
    try:
        if args.cmd == "delete":
            if not args.yes:
                print("Add --yes to delete the golden folder and its id map. This cannot be undone.")
                return 1
            print(delete(golden))
            return 0
        if args.cmd == "record":
            version = new_version(load_plan(args.db, args.manifest), golden, args.version, args.left_out)
            print(f"Record: {golden / (version + '.json')}  sha256 {record_hash(golden, version)}")
            print(f"Id map (keep on this laptop): {id_map_path(golden)}")
            return 0
        plan = load_plan(args.db, args.manifest, args.case)
        reader = None
        if not args.dry_run:
            if ask("Has the firm signed the consent note for these files? Type yes: ").strip().lower() != "yes":
                print("Stopped: no file is read without the firm's signed consent (ADR 0019 decision 1).")
                return 1
            key = key_prompt("Dropbox key with files.content.read (typing is hidden): ").strip()
            if not key:
                print("No key given.")
                return 1
            reader = Reader(key, args.namespace, opener=opener, sleep=sleep, ca_file=args.ca_file)
        counts = build(plan, golden, reader, dry_run=args.dry_run)
        if args.dry_run:
            print(f"Dry run: {counts['files']} files would be copied, {counts['skipped']} skipped. Nothing read.")
        else:
            print(f"Copied {counts['copied']}, already in place {counts['already']}, skipped {counts['skipped']}.")
            print(f"Record: {golden / (VERSION + '.json')}  sha256 {record_hash(golden)}")
            print(f"Id map (keep on this laptop): {id_map_path(golden)}")
        return 0
    except BuildError as e:
        print(f"Stopped: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
