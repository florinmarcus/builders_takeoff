"""The short circuit before measuring (ADR 0057, architecture/design/dictionary/stages/6-score.md). Plain code.

Per job: the share of the firm's lines whose placed node is a `listed` entry of the job's frozen key set. Firm lines
are placed once, against all dictionary nodes, by the dictionary build (its `placements.json`, laptop). Evals only:
the firm's take-off tests a list, never builds one.

```
union.json + items.json + placements.json ──► firm line -> node
keyset.json (frozen) ─────────────────────────► node -> listed / usual question / not_on_job
                                                   │
           on the list (its node; or its element has a listed entry of type to confirm) | usual question (apart,
           never counted) | other | off the list
           three shares: all firm lines; counted (allowances, running items, groups 9-13, options and provisional
           sums apart); lines with a document source (element marked from the scan)
```

    python -m evals.short_circuit --keyset KS.json --job F-0xx --build DICT_RUN [--rows ROWS.json] [--out FILE]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BAR = 0.90                                       # rules register: a guess until the first key sets are measured
EXCLUDED_KINDS = {"allowance", "running"}        # as the dictionary build's coverage (build.md)
NO_NODES = re.compile(r"^(9|10|11|12|13)(\.|$)")
OPTION = re.compile(r"\b(option|optional|alternative|provisional|prov\.? ?sum|p\.?c\.? sum|contingenc\w*)\b", re.I)


def firm_placements(build: Path, job: str) -> list[dict]:
    """The job's firm lines, each with its placed node (one placement per line, from the dictionary build)."""
    build = Path(build)
    union = json.loads((build.parent / "union.json").read_text(encoding="utf-8")) \
        if not (build / "union.json").exists() else json.loads((build / "union.json").read_text(encoding="utf-8"))
    items = json.loads((build / "items.json").read_text(encoding="utf-8"))
    placed = json.loads((build / "placements.json").read_text(encoding="utf-8"))
    by_uid = {u: iid for iid, it in items.items() for u in it["uids"]}
    return [ln | {"node": placed.get(by_uid.get(ln["uid"]), "other")}
            for ln in union if ln["job"] == job and ln["side"] == "firm"]


def counted(ln: dict) -> bool:
    return (ln.get("kind") not in EXCLUDED_KINDS and not NO_NODES.match(str(ln.get("code") or ""))
            and not OPTION.search(ln.get("text") or ""))


SOURCES_MAP = Path(__file__).with_name("sources_map.v1.json")
CAWS = re.compile(r"^\s*([A-Z])(\d{2})\b")
CAWS_LOOSE = re.compile(r"^\s*([A-Z])\d")


def source_marks(dic: dict, ks: dict, rows: dict | None, scan: Path | None = None,
                 smap: dict | None = None) -> set[str]:
    """Elements with a document source, by code: a take-off schedule with rows, of a kind the dictionary's
    `sources_map` maps to the element; and, given the scan folder, spec items and drawing sheets
    (`scan_marks`)."""
    return set(marks_by_source(dic, ks, rows, scan, smap))


def marks_by_source(dic: dict, ks: dict, rows: dict | None, scan: Path | None = None,
                    smap: dict | None = None) -> dict[str, list[str]]:
    """element -> the kinds of scan item that show it (schedule, spec, sheet), for the log."""
    sk = (dic.get("sources_map") or {}).get("schedule_kinds") or {}
    with_rows = {r["schedule"] for r in (rows or {}).get("rows") or []}
    out: dict[str, set[str]] = {}
    for s in ks.get("schedules") or []:
        if s.get("kind") != "not_takeoff" and (rows is None or s.get("id") in with_rows):
            for el in sk.get(s.get("kind")) or []:
                out.setdefault(el, set()).add("schedule")
    if scan:
        for el, src in scan_marks(Path(scan), smap).items():
            out.setdefault(el, set()).update(src)
    return {k: sorted(v) for k, v in sorted(out.items())}


def spec_elements(item: dict, smap: dict) -> set[str]:
    """A spec item's elements: its CAWS work section (code, or its letter when the number is short), else the
    words of the item (a firm's own numbering says nothing)."""
    codes = smap["caws_codes"]
    sec = str(item.get("section") or "")
    m = CAWS.match(sec)
    if m and m.group(0).strip() in codes:
        return set(codes[m.group(0).strip()])
    m = m or CAWS_LOOSE.match(sec)
    if m:
        return {x for c, v in codes.items() if c[0] == m.group(1) for x in v}
    text = f"{item.get('item') or ''} {item.get('spec') or ''}"
    return {x for rx, v in smap["item_words"] if re.search(rx, text, re.I) for x in v}


def scan_marks(scan: Path, smap: dict | None = None) -> dict[str, set[str]]:
    """element -> {'spec', 'sheet'} from the scan: spec items of a counted kind (specs.json) and drawing sheets
    marked take-off yes or maybe (scrapbook.json), by kind and by title."""
    smap = smap or json.loads(SOURCES_MAP.read_text(encoding="utf-8"))
    out: dict[str, set[str]] = {}
    f = scan / "specs.json"
    for it in (json.loads(f.read_text(encoding="utf-8")).get("items") or []) if f.exists() else []:
        if it.get("kind") in smap["spec_kinds_counted"]:
            for el in spec_elements(it, smap):
                out.setdefault(el, set()).add("spec")
    f = scan / "scrapbook.json"
    for e in (json.loads(f.read_text(encoding="utf-8")).get("entries") or []) if f.exists() else []:
        if not e.get("drawing") or str(e.get("takeoff")).lower() not in ("yes", "maybe"):
            continue
        els = set(smap["sheet_kinds"].get(e.get("kind")) or [])
        if e.get("kind") in smap["sheet_kinds"] or e.get("kind") in ("schedule", "other"):
            els |= {x for rx, v in smap["sheet_titles"] if re.search(rx, e.get("title") or "", re.I) for x in v}
        for el in els:
            out.setdefault(el, set()).add("sheet")
    return out


def element_of(dic: dict) -> dict[str, str]:
    return {n["id"]: e["nrm"] for g in dic["groups"] for e in g["elements"] for n in e["nodes"]}


def bucket(node: str, ks: dict, element: dict[str, str] | None = None) -> str:
    """on_list, on_list_tc, usual, other or off for one placed node. `on_list_tc`: no entry on the node, but its
    element has a listed entry of type to confirm (contract, N1: the type is a question, the thing is on the list)."""
    if node == "other" or node.endswith(".other"):
        return "other"
    outs = {e.get("outcome") for e in ks.get("entries") or [] if e.get("node") == node}
    if "listed" in outs:
        return "on_list"
    el = (element or {}).get(node)
    if el and any(e.get("outcome") == "listed" and (e.get("type") or {}).get("status") == "to_confirm"
                  and e.get("element") == el for e in ks.get("entries") or []):
        return "on_list_tc"
    if any(e.get("node") == node and e.get("outcome") == "question" and (e.get("type") or {}).get("rung") == "usual"
           for e in ks.get("entries") or []):
        return "usual"
    return "off"


def short_circuit(lines: list[dict], ks: dict, dic: dict, rows: dict | None = None, scan: Path | None = None) -> dict:
    """Counts and shares per set of lines: all, counted, with a document source."""
    by_src = marks_by_source(dic, ks, rows, scan)
    marks, el = set(by_src), element_of(dic)
    tagged = [ln | {"bucket": bucket(ln["node"], ks, el), "counted": counted(ln),
                    "doc_source": el.get(ln["node"]) in marks} for ln in lines]
    out = {"job": ks.get("job"), "bar": BAR, "marked_elements": sorted(marks)}
    for name, sel in (("all", lambda x: True), ("counted", lambda x: x["counted"]),
                      ("doc_source", lambda x: x["doc_source"])):
        part = [x for x in tagged if sel(x)]
        n = {b: sum(x["bucket"] == b for x in part) for b in ("on_list", "on_list_tc", "usual", "other", "off")}
        on = n["on_list"] + n["on_list_tc"]
        out[name] = {"lines": len(part), **n, "share": round(on / len(part), 3) if part else None,
                     "share_exact": round(n["on_list"] / len(part), 3) if part else None}
    # the gate headline is the exact node (strict); the element rule is the upper bound (13 Dec)
    out["passes"] = out["counted"]["share_exact"] is not None and out["counted"]["share_exact"] >= BAR
    out["off_nodes"] = sorted({x["node"] for x in tagged if x["bucket"] == "off" and x["counted"]})
    out["marks"] = by_src                       # logged: which scan items gave each element its mark
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keyset", type=Path, required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--build", type=Path, required=True, help="dictionary build run: items.json, placements.json")
    ap.add_argument("--dictionary", type=Path)
    ap.add_argument("--rows", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--scan", type=Path, help="scan folder (specs.json, scrapbook.json); default: the key set's")
    ap.add_argument("--schedules-only", action="store_true", help="document source from schedule rows only (as E45)")
    a = ap.parse_args(argv)
    ks = json.loads(a.keyset.read_text(encoding="utf-8"))
    from extract.keyset import DICTIONARY
    dic = json.loads((a.dictionary or DICTIONARY).read_text(encoding="utf-8"))
    rows = json.loads(a.rows.read_text(encoding="utf-8")) if a.rows else None
    scan = None if a.schedules_only else (a.scan or a.keyset.resolve().parents[2])
    res = short_circuit(firm_placements(a.build, a.job), ks, dic, rows, scan)
    print("| Job | Set | Lines | On node | On element (to confirm) | Usual q | Other | Off | Share | Share exact |\n"
          "|---|---|---|---|---|---|---|---|---|---|")
    for s in ("all", "counted", "doc_source"):
        r = res[s]
        print(f"| {a.job} | {s} | {r['lines']} | {r['on_list']} | {r['on_list_tc']} | {r['usual']} | {r['other']} | "
              f"{r['off']} | {r['share']} | {r['share_exact']} |")
    print("passes the bar" if res["passes"] else f"below the bar {BAR}: fix the list (one change, all jobs)")
    if a.out:
        a.out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
