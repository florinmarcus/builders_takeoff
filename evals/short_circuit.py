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


def source_marks(dic: dict, ks: dict, rows: dict | None) -> set[str]:
    """Elements with a document source, by code: a take-off schedule with rows, of a kind the dictionary's
    `sources_map` maps to the element. (Work sections and sheet kinds have no map yet: parking lot.)"""
    smap = (dic.get("sources_map") or {}).get("schedule_kinds") or {}
    with_rows = {r["schedule"] for r in (rows or {}).get("rows") or []}
    out = set()
    for s in ks.get("schedules") or []:
        if s.get("kind") != "not_takeoff" and (rows is None or s.get("id") in with_rows):
            out |= set(smap.get(s.get("kind")) or [])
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


def short_circuit(lines: list[dict], ks: dict, dic: dict, rows: dict | None = None) -> dict:
    """Counts and shares per set of lines: all, counted, with a document source."""
    marks, el = source_marks(dic, ks, rows), element_of(dic)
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
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keyset", type=Path, required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--build", type=Path, required=True, help="dictionary build run: items.json, placements.json")
    ap.add_argument("--dictionary", type=Path)
    ap.add_argument("--rows", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    ks = json.loads(a.keyset.read_text(encoding="utf-8"))
    from extract.keyset import DICTIONARY
    dic = json.loads((a.dictionary or DICTIONARY).read_text(encoding="utf-8"))
    rows = json.loads(a.rows.read_text(encoding="utf-8")) if a.rows else None
    res = short_circuit(firm_placements(a.build, a.job), ks, dic, rows)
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
