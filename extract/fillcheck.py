"""Test 1: is the key set complete against the drawings? Plain code, no firm lines, any job (W1.34, E54).

```
pages.json ─┐                      ┌─► sheets: every page read, or skipped with a reason
transcripts ├─► sheetmap kinds ────┼─► rows: every schedule row an entry, or "not ours" with a reason
specs.json  │                      ├─► legend items: each an entry, or "not ours" (a line type, no node)
rows.json   │                      ├─► storeys: floor, wall and ceiling finish entries on each
key set ────┘                      ├─► elevations: each facing named has an entry
                                   ├─► sheets that must yield: each the source of an entry; its groups listed
                                   └─► entries with no source sheet
   = named misses + a fill report per job
```

    python -m extract.fillcheck OUT --job F-0xx [--json REPORT]

Key set before house (W1.44, ADR 0067 fail early): the house stage runs `gate` before any model call and refuses a
key set whose test 1 has a miss, or whose test 1 cannot run, with exit REFUSED (4), unless an accept file names
every miss with a reason (a research run goes on, logged in the house's `_meta.test1`).
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import hashlib

from extract import keyset as K
from extract import keyset_rules as R
from extract import sheetmap as M

FACINGS = {  # word on an elevation -> words one of the 2.5 entries must carry
    "brick": r"brick", "render": r"render", "cladding": r"cladding|boarding|board", "weatherboard": r"board",
    "stone": r"stone", "flint": r"flint", "tile hanging": r"tile", "timber": r"timber|board|cladding",
}
CATCH = re.compile(r"\.other$|\.general_")


def _catch_all(node: str) -> bool:
    return bool(CATCH.search(node or ""))


def _sources(e: dict, row_page: dict | None = None) -> set[str]:
    """The sheets an entry cites: its type and locator pages, its schedule rows' pages, its legend rows' pages."""
    row_page = row_page or {}
    out = {(e.get("type") or {}).get("page"), (e.get("locator") or {}).get("page"), e.get("page")}
    out |= {row_page.get(r) for r in e.get("rows") or []}
    out |= {x.get("page") or row_page.get(x.get("row")) for x in e.get("legend") or [] if isinstance(x, dict)}
    return {p for p in out if p}


def digested(out: Path) -> list[str]:
    """Pages the spec digest read: the scrapbook's text pages marked yes or maybe (or planning), and the pages added
    later (specs.json `added`, E58)."""
    out, res = Path(out), []
    if (out / "scrapbook.json").exists():
        for e in json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]:
            if not e.get("drawing") and e.get("page") and (e.get("takeoff") in ("yes", "maybe")
                                                            or e.get("kind") == "planning"):
                res.append(e["ref"])
    if (out / "specs.json").exists():
        for a in json.loads((out / "specs.json").read_text(encoding="utf-8")).get("added") or []:
            res += a.get("pages") or []
    return res


def load(out: Path, folder: Path | None = None) -> dict:
    out = Path(out)
    if folder is None:                         # the v1 key set, else the one frozen key set (v2 writes its own folder)
        have = sorted((out / "keyset").glob("*/keyset.json"))
        folder = out / "keyset" / "keyset.v1-dictionary.v2"
        if not (folder / "keyset.json").exists() and len(have) == 1:
            folder = have[0].parent
    pg = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    return {"all_pages": pg["pages"] if isinstance(pg, dict) else pg, "inp": K.keyset_inputs(out) | {"digested": digested(out)},
            "ks": json.loads((folder / "keyset.json").read_text(encoding="utf-8")),
            "dic": json.loads(K.DICTIONARY.read_text(encoding="utf-8"))}


def fill_check(all_pages: list[dict], inp: dict, ks: dict, dic: dict) -> dict:
    nodes = K.dict_nodes(dic)
    misses: list[str] = []
    report: dict = {}
    listed = [e for e in ks["entries"] if e.get("outcome") == "listed"]
    read = {p["ref"]: p for p in inp["pages"]}
    spec_pages = {str(s.get("page")) for s in inp["specs"]}
    kinds = {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    reasons = {s["id"]: s.get("reason") for s in ks.get("schedules") or []}
    by_row = {}
    for e in ks["entries"]:
        for r in e.get("rows") or []:
            by_row[r] = e
    row_page = {r["id"]: r.get("page") for r in inp["rows"]["rows"]}
    legend_used = {(x["row"], x.get("item")) for e in ks["entries"] for x in e.get("legend") or []}

    # 1. sheets: read, or skipped with a reason
    sheets = Counter()
    for p in all_pages:
        ref = p["ref"]
        if ref in read:
            sheets[f"read: {M.sheet_kind(read[ref] | {'file': p.get('file')})}"] += 1
        elif ref in spec_pages:
            sheets["read: spec"] += 1
        elif ref in set(inp.get("digested") or ()):        # the digest read it and found no work item on it
            sheets["read: spec, no work items"] += 1
        elif M.skip_reason(p.get("file")):
            sheets[f"skipped: {M.skip_reason(p.get('file'))} (no quantities, judged by title)"] += 1
        else:
            sheets["not read"] += 1
            misses.append(f"sheet {ref} ({p.get('file')}) not read")
    report["sheets"] = dict(sheets)

    # 2. schedule rows: an entry, or not ours with the schedule's reason; a catch-all only is a miss
    rows = Counter()
    not_ours = {x["row"]: x.get("reason") for x in ks.get("rows_not_ours") or []}
    for r in inp["rows"]["rows"]:
        k = kinds.get(r["schedule"])
        e = by_row.get(r["id"])
        if k == "me_legend":
            continue                                        # by item, below
        if k == "not_takeoff":
            rows[f"not ours: {reasons.get(r['schedule']) or 'not a take-off schedule'}"[:90]] += 1
        elif r["id"] in not_ours:
            rows[f"not ours: {not_ours[r['id']]}"[:90]] += 1
        elif e is None:
            rows["no entry"] += 1
            misses.append(f"{k} row {r['id']} ({r.get('tag')}) on {r.get('page')} not used")
        elif _catch_all(e["node"]):
            rows["catch-all only"] += 1
            misses.append(f"{k} row {r['id']} ({r.get('tag')}) on {r.get('page')} held only by catch-all "
                          f"{e['id']} ({e['node']})")
        else:
            rows[f"entry ({k})"] += 1
    report["rows"] = dict(rows)

    # 3. legend items: an entry, or not ours (a line type or route); no node is a named dictionary gap
    leg = Counter()
    for it in R.legend_items(inp["rows"], kinds):
        e = by_row.get(it["row"])
        if (it["row"], it["item"]) in legend_used:
            leg["entry (legend)"] += 1
        elif R.NOT_ITEM.search(it["text"]):
            leg["not ours: a line, route or note"] += 1
        else:
            nid, _ = R.pick_legend(it["text"], dic)
            held = {x["node"] for x in ks["entries"] if x.get("outcome") in ("listed", "question")}
            if nid and nid in held:
                leg["entry (node already listed)"] += 1
            elif e is not None and not _catch_all(e["node"]):
                leg[f"entry ({e['node']})"[:60]] += 1
            elif nid is None:
                leg["no node"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) matches no node")
            elif e is None:
                leg["not used"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) not used ({nid})")
            else:
                leg["catch-all only"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) held only by "
                              f"catch-all {e['id']} ({e['node']})")
    report["legend_items"] = dict(leg)

    # 4. storeys: floor (3.2), wall (3.1) and ceiling (3.3) finish entries on each storey a building has
    st = {}
    for b in [b["id"] for b in ks.get("buildings") or [] if b["id"] != "site"]:
        mine = [e for e in listed if b in (e.get("buildings") or [])]
        storeys = sorted({s for e in mine for s in e.get("storeys") or []} - {"all", "site", "roof"})
        for s in storeys:
            have = {g for e in mine if s in (e.get("storeys") or []) or "all" in (e.get("storeys") or [])
                    for g in ("3.1", "3.2", "3.3") if str(e.get("group")) == g}
            for g, what in (("3.2", "floor"), ("3.1", "wall"), ("3.3", "ceiling")):
                if g not in have:
                    misses.append(f"{b} {s}: no {what} finish entry ({g})")
            st[f"{b} {s}"] = sorted(have)
    report["storeys"] = st

    # 5. elevations: each facing word named has a 2.5 entry that carries it
    walls = [e for e in listed if str(e.get("group")) == "2.5"]
    wall_text = " ".join(K._flat(f"{e['node']} {(e.get('type') or {}).get('label') or ''} "
                                 f"{(nodes.get(e['node']) or {}).get('what', '')}") for e in walls)
    face = {}
    for p in inp["pages"]:
        if M.sheet_kind(p) != "elevation":
            continue
        t = inp["texts"].get(p["ref"], {})
        text = f"{t.get('text', '')} {t.get('notes', '')}"
        for word, carry in FACINGS.items():
            if re.search(rf"\b{word}", text):
                ok = bool(re.search(carry, wall_text))
                face[f"{p['ref']} {word}"] = ok
                if not ok:
                    misses.append(f"elevation {p['ref']} names {word}: no external wall entry (2.5) for it")
    report["elevations"] = face

    # 6. sheets that must yield: each the source of an entry, and its groups have a listed entry
    # every sheet (E71, Florin: no sheet is ignored): a source, a check, a duplicate dropped with its reason, or
    # not ours by its file's reason; a drawn sheet that is none of these is a miss
    src = Counter(p for e in listed for p in _sources(e, row_page))
    chk = Counter(c["page"] for e in listed for c in e.get("checks") or [])
    dropped = {d["page"]: d.get("reason") for d in ks.get("sheets_dropped") or []}
    groups = {str(e.get("group")) for e in listed}
    kinds_seen = Counter()
    roles = Counter()
    for p in all_pages:
        if p["ref"] not in read and p["ref"] not in spec_pages and p["ref"] not in set(inp.get("digested") or ()) \
                and M.skip_reason(p.get("file")):
            roles["not ours"] += 1
    REPORTS = ("drainage_survey", "asbestos_survey", "ground_report")
    served_docs = {p.get("file") for p in inp["pages"] if M.sheet_kind(p) in REPORTS and (src[p["ref"]] or chk[p["ref"]])}
    for p in inp["pages"]:
        kind = M.sheet_kind(p)
        kinds_seen[kind] += 1
        ref = p["ref"]
        if kind in REPORTS and not src[ref] and not chk[ref] and p.get("file") in served_docs:
            roles["check (same report)"] += 1      # a report serves as one document: its other pages check too
        elif src[ref]:
            roles["source"] += 1
        elif chk[ref]:
            roles["check"] += 1
        elif ref in dropped:
            roles["duplicate"] += 1
        elif kind in ("floor_plan", "services_plan", "section", "elevation", "detail", "roof_plan", "foundation_plan",
                      "drainage_plan", "schedule", "drainage_survey", "existing", "planning_image",
                      "asbestos_survey", "ground_report"):
            roles["none"] += 1
            misses.append(f"{kind.replace('_', ' ')} {ref} ({(p.get('title') or '')[:40]}) is no entry's source or "
                          f"check")
        else:
            roles[f"other: {kind}"] += 1
    report["sheet_roles"] = dict(roles)
    for kind in kinds_seen:
        for g in M.yields(kind):
            if not any(x.startswith(g) or x == g.rstrip(".") for x in groups):
                misses.append(f"{kind.replace('_', ' ')} present: no listed entry in group {g}")
    report["sheet_kinds"] = dict(kinds_seen)

    # 7. entries with no source sheet
    none = [e["id"] for e in listed if not _sources(e, row_page)
            and (e.get("type") or {}).get("rung") != "usual"]
    report["no_source"] = none
    for i in none:
        misses.append(f"entry {i} has no source sheet")
    report["entries"] = {"listed": len(listed), "question": sum(e.get("outcome") == "question" for e in ks["entries"]),
                         "not_on_job": sum(e.get("outcome") == "not_on_job" for e in ks["entries"])}
    report["misses"] = misses
    report["passes"] = not misses
    return report


def by_check(misses: list[str]) -> Counter:
    def kind(m: str) -> str:
        for k, rx in (("sheet not read", r"^sheet "), ("legend no node", r"matches no node"),
                      ("legend catch-all", r"^legend .*catch-all"), ("legend unused", r"^legend .*not used"), ("row catch-all", r"row .*catch-all"),
                      ("row unused", r"row .*not used"), ("storey finish", r"finish entry"),
                      ("elevation facing", r"^elevation .* names"), ("sheet no source", r"no entry's source"),
                      ("group missing", r"present: no listed"), ("entry no source", r"no source sheet")):
            if re.search(rx, m):
                return k
        return "other"
    return Counter(kind(m) for m in misses)


REFUSED = 4                # house exit code: the key set fails test 1 (house refused is 2, a model answer error 3)
REFUSED_FILE = "test1.refused.json"


def run_test1(out: Path, ks_path: Path, dic: dict) -> dict:
    """Test 1 on one frozen key set (its own folder, not the folder `load` guesses)."""
    d = load(out, Path(ks_path).parent)
    return fill_check(d["all_pages"], d["inp"], d["ks"], dic)


def load_accept(path: Path) -> dict:
    """An accept file: {"reason": "why these misses may go on to the house", "misses": ["<miss as test 1 names
    it>", ...]}. A fill report from `--json` has the misses; the reason must be written by the person who accepts."""
    raw = Path(path).read_bytes()
    a = json.loads(raw)
    if not isinstance(a, dict) or not str(a.get("reason") or "").strip():
        raise ValueError(f"{path}: an accept file needs a 'reason'")
    if not isinstance(a.get("misses"), list) or not all(isinstance(m, str) for m in a["misses"]):
        raise ValueError(f"{path}: 'misses' must be a list of test 1 misses, word for word")
    return {"file": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "reason": a["reason"].strip(),
            "misses": a["misses"]}


def gate(out: Path, ks_path: Path, dic: dict, accept: dict | None = None) -> dict:
    """Key set before house (W1.44). `passes` when test 1 has no miss, or every miss is named in `accept`
    (`load_accept`). Test 1 that cannot run (no pages.json, a broken input) never passes: no result, no house.
    `record` is what the house keeps in `_meta.test1`: None for a clean key set (the house file is unchanged)."""
    try:
        rep = run_test1(out, ks_path, dic)
    except (OSError, ValueError, KeyError, TypeError) as x:
        return {"passes": False, "error": f"test 1 could not run on {ks_path}: {type(x).__name__}: {x}",
                "misses": [], "unaccepted": [], "record": None}
    misses = rep["misses"]
    named = set((accept or {}).get("misses") or ())
    unaccepted = [m for m in misses if m not in named]
    record = None
    if misses and not unaccepted:
        record = {"accepted": misses, "reason": accept["reason"], "file": accept["file"], "sha256": accept["sha256"],
                  "by_check": dict(by_check(misses))}
    return {"passes": not unaccepted, "error": None, "misses": misses, "unaccepted": unaccepted, "record": record}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="scan folder: pages.json, transcripts/, specs.json, keyset/")
    ap.add_argument("--job", required=True)
    ap.add_argument("--json", type=Path, help="write the fill report here (laptop only: it names sheets)")
    ap.add_argument("--show", type=int, default=20, help="misses to print")
    a = ap.parse_args(argv)
    d = load(a.out)
    rep = fill_check(d["all_pages"], d["inp"], d["ks"], d["dic"])
    rep["job"], rep["version"] = a.job, d["ks"].get("version")
    if a.json:
        a.json.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    c = by_check(rep["misses"])
    print(f"{a.job} v{rep['version']}: test 1 {'PASS' if rep['passes'] else 'FAIL'}, {len(rep['misses'])} misses "
          f"{dict(c)}")
    for m in rep["misses"][:a.show]:
        print("  -", m)
    return 0 if rep["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
