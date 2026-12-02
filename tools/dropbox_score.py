"""Score a Dropbox map registry against an answer key (W2.6, ADR 0016). Standard library only.

  python tools/dropbox_score.py --db registry.sqlite [--key examples/discovery-mock/answer-key.json] [--wrong]

Prints: files found, type accuracy, job accuracy, and golden-candidate recall and precision (jobs the map finds with
drawings and a take-off, against the key's golden jobs). --wrong lists each file the map got wrong.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE.parent / "examples" / "discovery-mock" / "answer-key.json"


def _map_module():
    spec = importlib.util.spec_from_file_location("dropbox_map", HERE / "dropbox_map.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def score(con: sqlite3.Connection, key: dict) -> dict:
    root = key["root"].lower().rstrip("/")
    rows = {r[0]: (r[1], r[2]) for r in con.execute(
        "SELECT path_lower, job, doc_type FROM entries WHERE tag = 'file'")}
    found = type_ok = job_ok = 0
    wrong = []
    for f in key["files"]:
        got = rows.get(f"{root}/{f['path']}".lower())
        if got is None:
            wrong.append((f["path"], "missing from the registry", "", ""))
            continue
        found += 1
        job, kind = got
        type_ok += kind == f["type"]
        job_ok += job == f["job"]
        if kind != f["type"]:
            wrong.append((f["path"], "type", f["type"], kind))
        if job != f["job"]:
            wrong.append((f["path"], "job", f["job"], job))
    golden = {r[0] for r in _map_module().golden_jobs(con)}
    truth = set(key["golden"])
    hits = golden & truth
    n = len(key["files"])
    return {"files": n, "found": found, "type_ok": type_ok, "job_ok": job_ok,
            "golden_truth": len(truth), "golden_found": len(golden), "golden_hits": len(hits),
            "golden_missed": sorted(truth - golden), "golden_extra": sorted(golden - truth), "wrong": wrong}


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "0/0"


def report(s: dict, show_wrong: bool = False) -> str:
    out = [f"Files found: {pct(s['found'], s['files'])}",
           f"Type right: {pct(s['type_ok'], s['files'])}",
           f"Job right: {pct(s['job_ok'], s['files'])}",
           f"Golden recall: {pct(s['golden_hits'], s['golden_truth'])}; "
           f"precision: {pct(s['golden_hits'], s['golden_found'])}"]
    if s["golden_missed"]:
        out.append("Golden missed: " + "; ".join(s["golden_missed"]))
    if s["golden_extra"]:
        out.append("Golden extra: " + "; ".join(str(j) for j in s["golden_extra"]))
    if show_wrong:
        out += [f"  {p}: {what} should be {want!r}, map says {got!r}" if want or got else f"  {p}: {what}"
                for p, what, want, got in s["wrong"]]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dropbox_score.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default="registry.sqlite")
    p.add_argument("--key", default=str(KEY))
    p.add_argument("--wrong", action="store_true", help="list each file the map got wrong")
    args = p.parse_args(argv)
    if not Path(args.db).is_file():
        print(f"No registry at {args.db}", file=sys.stderr)
        return 1
    con = sqlite3.connect(args.db)
    try:
        print(report(score(con, json.loads(Path(args.key).read_text())), args.wrong))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
