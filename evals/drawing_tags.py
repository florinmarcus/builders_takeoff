"""Drawing-only tags for the ideal sets (W1.34, E51). Plain code, no model. Laptop only: the tags sit beside the
ideal set, never in git.

Florin (13 Dec 2026): only what the documents show is drafted; usual items are the estimator's, at review. So the
scorer also reports coverage on the firm lines a draft could have found from the documents. The ideal set and the
headline do not change.

```
ideal set F-0xx (takeoff.csv) ─► firm lines, keyed as nrm-tags.json (unit|description hash)
short circuit (frozen key set, placements) ─► bucket per line: on_list / on_list_tc / other / off
key set entry on the line's node ─► document source: drawing sheet (P page), spec item (S page), schedule rows
        │
drawing = counted line AND its node is a listed entry AND that entry has a document source
        ─► IDEAL/F-0xx/drawing-tags.json {key: {drawing, bucket, source, uid}}
```

    python -m evals.drawing_tags --golden IDEAL --build DICT_RUN --keysets KS_ROOT --jobs F-008 F-012 ...
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from evals import short_circuit as SC

TAGS_FILE = "drawing-tags.json"


def entry_source(e: dict) -> str | None:
    """drawing, spec or None: where a listed entry was found in the documents."""
    pages = [(e.get("locator") or {}).get("page"), e.get("page"), (e.get("type") or {}).get("page")]
    pages = [str(p) for p in pages if p]
    if any(p.startswith("P") for p in pages) or e.get("rows"):
        return "drawing"
    if pages:
        return "spec"
    return None


def tag_lines(lines: list[dict], ks: dict, dic: dict) -> list[dict]:
    """One tag per firm line (lines from short_circuit.firm_placements: uid, key, node, ...)."""
    el = SC.element_of(dic)
    src: dict[str, str | None] = {}
    for e in ks.get("entries") or []:
        if e.get("outcome") == "listed":
            s = entry_source(e)
            if s and (src.get(e["node"]) != "drawing"):
                src[e["node"]] = s
    out = []
    for ln in lines:
        b = SC.bucket(ln["node"], ks, el)
        s = src.get(ln["node"]) if b == "on_list" else None
        out.append({"key": ln["key"], "drawing": bool(SC.counted(ln) and b == "on_list" and s), "bucket": b,
                    "counted": SC.counted(ln), "source": s, "uid": ln["uid"]})
    return out


def by_key(tags: list[dict]) -> dict[str, dict]:
    """The file's shape, keyed as nrm-tags.json. Word-for-word duplicates share a key: drawing if any is."""
    out: dict[str, dict] = {}
    for t in tags:
        k = t["key"]
        if k not in out or (t["drawing"] and not out[k]["drawing"]):
            out[k] = {x: t[x] for x in ("drawing", "bucket", "counted", "source", "uid")}
    return out


def counts(tags: list[dict]) -> dict:
    c = Counter()
    for t in tags:
        c["lines"] += 1
        c["drawing"] += t["drawing"]
        c["drawing_sheet"] += t["drawing"] and t["source"] == "drawing"
        c["spec_only"] += t["drawing"] and t["source"] == "spec"
        c["upper"] += t["counted"] and t["bucket"] in ("on_list", "on_list_tc")
    c["not"] = c["lines"] - c["drawing"]
    return dict(c)


def load(golden: Path, job: str) -> dict[str, dict] | None:
    p = Path(golden) / job / TAGS_FILE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.drawing_tags", description=__doc__.splitlines()[0])
    ap.add_argument("--golden", type=Path, required=True, help="ideal sets, one folder per job (laptop)")
    ap.add_argument("--build", type=Path, required=True, help="dictionary build run: items.json, placements.json")
    ap.add_argument("--keysets", type=Path, required=True, help="folder holding ks-F-0xx/keyset/*/keyset.json")
    ap.add_argument("--jobs", nargs="+", required=True)
    a = ap.parse_args(argv)
    from extract.keyset import DICTIONARY
    dic = json.loads(DICTIONARY.read_text(encoding="utf-8"))
    print("| Job | Key set | Firm lines | Drawing | of them spec only | Not | Upper (element rule) |\n|---|---|---|---|---|---|---|")
    for job in a.jobs:
        ks_p = next((a.keysets / f"ks-{job}" / "keyset").glob("*/keyset.json"))
        ks = json.loads(ks_p.read_text(encoding="utf-8"))
        tags = tag_lines(SC.firm_placements(a.build, job), ks, dic)
        (a.golden / job / TAGS_FILE).write_text(json.dumps(by_key(tags), indent=0) + "\n", encoding="utf-8")
        c = counts(tags)
        print(f"| {job} | v{ks.get('version')} | {c['lines']} | {c['drawing']} | {c['spec_only']} | {c['not']} | "
              f"{c['upper']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
