"""Coverage of a frozen dictionary on new jobs (W1.34, build.md "Overfit guards"): place each firm line on a node or
`other`, with the build's placement rules and no new nodes. Run once on the holdout; nothing in the dictionary changes.

```
IDEAL/F-0xx/takeoff.csv + nrm-tags.json (laptop)
   │ code: dedupe, bucket by NRM 1 element (3 levels), else group, else no code; groups 9 to 13 -> other, no model
   ▼
Claude per bucket (prompts/dict_build.v1.md, header: NO new nodes): a node of the bucket, or other
   │ code: node in the line's element (group for group-only lines, any for no code) and same unit; else other
   ▼
OUT (laptop): placements.json, coverage.json (counted share per job and pooled), other.json (NRM codes, counts)
```

    python -m extract.dictcover --golden IDEAL --jobs F-003 F-006 F-010 --out OUT [--model opus]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import dictbuild as B
from extract import dictionary as DI
from extract import llm

HEADER = ("Element {el}. The dictionary is FROZEN: add NO new nodes and answer with \"nodes\": [] and the \"assign\" "
          "map only. Place each line on one of the nodes below (its own unit only), or on 'other'.")


def lines(golden: Path, jobs: list[str]) -> list[dict]:
    out = []
    for j in jobs:
        d = golden / j
        tags = json.loads((d / "nrm-tags.json").read_text(encoding="utf-8")) if (d / "nrm-tags.json").exists() else {}
        kinds = json.loads((d / "kind-tags.json").read_text(encoding="utf-8")) if (d / "kind-tags.json").exists() else {}
        with open(d / "takeoff.csv", encoding="utf-8") as fh:
            for i, ln in enumerate(csv.DictReader(fh)):
                k = hashlib.sha256(f"{ln.get('unit') or ''}|{' '.join(str(ln.get('description') or '').split())}"
                                   .encode("utf-8")).hexdigest()[:16]
                unit = B.unit(ln.get("unit"))
                kind = kinds.get(k) or ("running" if unit == "week" else None)   # no kind file: rules only
                out.append({"uid": f"{j}:f{i}", "job": j, "side": "firm", "code": tags.get(k), "kind": kind,
                            "unit": unit, "text": " ".join(str(ln.get("description") or "").split())})
    return out


def place(dic: dict, union: list[dict], out: Path, call, chunk: int, workers: int) -> dict[str, str]:
    its = B.items(union)
    b = B.Builder(out, call, chunk)
    allnodes = [n for n in DI.nodes(dic)]
    placed: dict[str, str] = {}
    buckets: dict[str, list[dict]] = defaultdict(list)
    for it in its.values():
        buckets[it["element"]].append(it)

    def scope_nodes(el: str) -> list[dict]:
        if el == "other":
            return allnodes
        if el.count(".") == 2:
            return [n for n in allnodes if n["element"] == el]
        return [n for n in allnodes if n["group"] == el]

    def run(el: str) -> None:
        lst = buckets[el]
        if el != "other" and B.NO_NODES.match(el):
            for it in lst:
                placed[it["id"]] = f"{DI.group_of(el)}.other"
            return
        ns = scope_nodes(el)
        other = f"{DI.group_of(el)}.other" if el != "other" else "other"
        if not ns:
            for it in lst:
                placed[it["id"]] = other
            return
        brief = [{k: n[k] for k in ("id", "type", "layer", "unit", "what")} for n in ns]
        by_id = {n["id"]: n for n in ns}
        for s in range(0, len(lst), chunk):
            batch = lst[s:s + chunk]
            ans = b.ask(b._text(HEADER.format(el=el), brief, batch)) or {}
            for k, it in enumerate(batch):
                nid = str((ans.get("assign") or {}).get(str(k)) or "other")
                n = by_id.get(nid)
                placed[it["id"]] = nid if n and n["unit"] == it["unit"] else other

    with ThreadPoolExecutor(workers) as ex:
        for f in [ex.submit(run, el) for el in sorted(buckets)]:
            f.result()
    return {u: placed[iid] for iid, it in its.items() for u in it["uids"]}


def report(union: list[dict], by_uid: dict[str, str]) -> tuple[dict, dict]:
    cov, others = {}, defaultdict(Counter)
    tot = [0, 0]
    for job in sorted({ln["job"] for ln in union}):
        firm = [ln for ln in union if ln["job"] == job]
        cnt = [ln for ln in firm if B.counted(ln)]
        on = [ln for ln in cnt if not by_uid[ln["uid"]].endswith("other")]
        for ln in cnt:
            if by_uid[ln["uid"]].endswith("other"):
                others[job][ln.get("code") or "none"] += 1
        tot[0] += len(on)
        tot[1] += len(cnt)
        cov[job] = {"firm_lines": len(firm), "counted": len(cnt), "on_a_node": len(on),
                    "share": round(len(on) / len(cnt), 3) if cnt else None,
                    "all_on_a_node": sum(1 for ln in firm if not by_uid[ln["uid"]].endswith("other"))}
    cov["pooled"] = {"counted": tot[1], "on_a_node": tot[0], "share": round(tot[0] / tot[1], 3) if tot[1] else None}
    return cov, {j: dict(c.most_common()) for j, c in others.items()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--golden", type=Path, required=True)
    ap.add_argument("--jobs", nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--chunk", type=int, default=150)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    if (a.out / "coverage.json").exists():
        raise SystemExit(f"{a.out} already holds a coverage result: the holdout check runs once")
    dic = DI.load()
    union = lines(a.golden, a.jobs)
    by_uid = place(dic, union, a.out, llm.claude_call(a.model, 3.0, 900), a.chunk, a.workers)
    cov, others = report(union, by_uid)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "placements.json").write_text(json.dumps(by_uid, indent=0), encoding="utf-8")
    (a.out / "coverage.json").write_text(json.dumps(cov, indent=1), encoding="utf-8")
    (a.out / "other.json").write_text(json.dumps(others, indent=1), encoding="utf-8")
    print(json.dumps(cov, indent=1))
    print(json.dumps(others, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
