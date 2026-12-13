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
shown   = counted line AND its node's NRM group is one the job's sheets must yield (extract/sheetmap.py), read
          from the scan only, never the key set (E54)
named   = shown AND the node's own words (from the dictionary, never the firm's text) are on a sheet whose kind
          yields its group, or the node is the element's unspecified one (E54): the key-set target uses this one
        ─► IDEAL/F-0xx/drawing-tags.json {key: {drawing, shown, bucket, source, uid}}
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


def groups_shown(pages: list[dict], ks: dict) -> set[str]:
    """NRM 1 groups the job's sheets must yield: by sheet kind (transcribed pages) and by schedule kind."""
    from extract import sheetmap as M
    out = {g for p in pages for g in M.yields(M.sheet_kind(p))}
    out |= {g for s in ks.get("schedules") or [] for g in M.SCHEDULE_GROUPS.get(s.get("kind"), ())}
    return out


GENERIC = set("finish finishes board item items unspecified unstated not stated general other system extra over "
              "type types work works nr m2 lm".split())


def node_words(node: dict) -> set[str]:
    """A node's own words: its id and type values, less the words every node has. Plural s dropped."""
    import re
    text = f"{str(node.get('id', '')).split('.', 1)[-1]} {' '.join(map(str, (node.get('type') or {}).values()))}"
    out = set()
    for w in re.findall(r"[a-z]+", text.replace("_", " ").lower()):
        w = w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
        if len(w) >= 4 and w not in GENERIC:
            out.add(w)
    return out


def sheet_words(pages: list[dict], texts: dict, ks: dict | None = None, rows: dict | None = None) -> dict[str, set[str]]:
    """Group prefix -> the words on the sheets of the kinds that yield it, and (P140) the words on each schedule's
    pages under the groups its kind shows (sheetmap.SCHEDULE_GROUPS): the same groups `groups_shown` counts, so a
    finish named only on its finish schedule is named. The key set gives a schedule's kind, code's rows its pages."""
    import re
    from extract import sheetmap as M

    def words_of(ref: str) -> set[str]:
        t = texts.get(ref, {})
        return {w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
                for w in re.findall(r"[a-z]+", f"{t.get('text', '')} {t.get('notes', '')}")}
    out: dict[str, set[str]] = {}
    for p in pages:
        for g in M.yields(M.sheet_kind(p)):
            out.setdefault(g, set()).update(words_of(p["ref"]))
    sch_pages = {s.get("id"): s.get("pages") or [] for s in (rows or {}).get("schedules") or []}
    for s in (ks or {}).get("schedules") or []:
        for g in M.SCHEDULE_GROUPS.get(s.get("kind"), ()):
            for ref in sch_pages.get(s.get("id"), []):
                out.setdefault(g, set()).update(words_of(ref))
    return out


def is_named(node: dict, group: str | None, words: dict[str, set[str]]) -> bool:
    own = node_words(node)
    if not own:                                        # the element's unspecified node: shown is enough
        return True
    g = f"{group or ''}."
    return any(g.startswith(y if y.endswith(".") else y + ".") and own & ws for y, ws in words.items())


def is_shown(group: str | None, shown: set[str]) -> bool:
    g = f"{group or ''}."
    return any(g.startswith(y if y.endswith(".") else y + ".") for y in shown)


def unit_ok(ln: dict, node: dict, also: set[str] | None = None) -> bool:
    """The firm line's unit is its node's (dictionary 2.4: NRM 1's), or one the key set's entry also measures it in
    (E62). A node with no unit (other) passes."""
    u = str(ln.get("unit") or "").lower()
    return not node.get("unit") or u == node["unit"] or u in (also or set())


def tag_lines(lines: list[dict], ks: dict, dic: dict, shown: set[str] | None = None,
              words: dict[str, set[str]] | None = None) -> list[dict]:
    """One tag per firm line (lines from short_circuit.firm_placements: uid, key, node, ...)."""
    from extract.keyset import dict_nodes
    nodes = dict_nodes(dic)
    shown = shown or set()
    el = SC.element_of(dic)
    src: dict[str, str | None] = {}
    for e in ks.get("entries") or []:
        if e.get("outcome") == "listed":
            s = entry_source(e)
            if s and (src.get(e["node"]) != "drawing"):
                src[e["node"]] = s
    also: dict[str, set[str]] = {}
    for e in ks.get("entries") or []:
        if e.get("outcome") == "listed":
            also.setdefault(e["node"], set()).update(x["unit"] for x in e.get("also") or [])
    out = []
    for ln in lines:
        b = SC.bucket(ln["node"], ks, el)
        s = src.get(ln["node"]) if b == "on_list" else None
        grp = (nodes.get(ln["node"]) or {}).get("group") or str(ln["node"]).split(".other")[0]
        sh = bool(SC.counted(ln) and is_shown(grp, shown))
        out.append({"key": ln["key"], "drawing": bool(SC.counted(ln) and b == "on_list" and s), "shown": sh,
                    "named": bool(sh and words is not None and is_named(nodes.get(ln["node"]) or {}, grp, words)),
                    "bucket": b, "unit_ok": unit_ok(ln, nodes.get(ln["node"]) or {}, also.get(ln["node"])),
                    "counted": SC.counted(ln), "source": s, "uid": ln["uid"]})
    return out


def by_key(tags: list[dict]) -> dict[str, dict]:
    """The file's shape, keyed as nrm-tags.json. Word-for-word duplicates share a key: drawing if any is."""
    out: dict[str, dict] = {}
    for t in tags:
        k = t["key"]
        if k not in out or (t["drawing"] and not out[k]["drawing"]):
            out[k] = {x: t[x] for x in ("drawing", "shown", "named", "bucket", "counted", "source", "uid")}
    return out


def counts(tags: list[dict]) -> dict:
    c = Counter()
    for t in tags:
        c["lines"] += 1
        c["drawing"] += t["drawing"]
        c["drawing_sheet"] += t["drawing"] and t["source"] == "drawing"
        c["spec_only"] += t["drawing"] and t["source"] == "spec"
        c["upper"] += t["counted"] and t["bucket"] in ("on_list", "on_list_tc")
        c["shown"] += t["shown"]
        c["shown_exact"] += t["shown"] and t["bucket"] == "on_list"
        c["shown_element"] += t["shown"] and t["bucket"] in ("on_list", "on_list_tc")
        c["named"] += t.get("named", False)
        c["named_exact"] += t.get("named", False) and t["bucket"] == "on_list"
        c["named_same_unit"] += t.get("named", False) and t["bucket"] == "on_list" and t.get("unit_ok", True)
        c["unit_gap"] += t["counted"] and not t.get("unit_ok", True)
        c["counted"] += t["counted"]
        c["counted_exact"] += t["counted"] and t["bucket"] == "on_list"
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
    from extract.keyset import keyset_inputs
    print("| Job | Key set | Firm lines | Drawing | of them spec only | Not | Upper (element rule) | Shown | "
          "Shown exact | Shown element | Named | Named exact | Named, same unit | All counted exact | Firm unit not NRM |\n"
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for job in a.jobs:
        ks_p = next((a.keysets / f"ks-{job}" / "keyset").glob("*/keyset.json"))
        ks = json.loads(ks_p.read_text(encoding="utf-8"))
        inp = keyset_inputs(a.keysets / f"ks-{job}")
        shown = groups_shown(inp["pages"], ks)
        words = sheet_words(inp["pages"], inp["texts"], ks, inp["rows"])
        tags = tag_lines(SC.firm_placements(a.build, job), ks, dic, shown, words)
        (a.golden / job / TAGS_FILE).write_text(json.dumps(by_key(tags), indent=0) + "\n", encoding="utf-8")
        c = counts(tags)
        print(f"| {job} | v{ks.get('version')} | {c['lines']} | {c['drawing']} | {c['spec_only']} | {c['not']} | "
              f"{c['upper']} | {c['shown']} | {c['shown_exact']} ({100 * c['shown_exact'] / max(c['shown'], 1):.1f}%) | "
              f"{c['shown_element']} ({100 * c['shown_element'] / max(c['shown'], 1):.1f}%) | {c['named']} | "
              f"{c['named_exact']} ({100 * c['named_exact'] / max(c['named'], 1):.1f}%) | "
              f"{c['named_same_unit']} ({100 * c['named_same_unit'] / max(c['named'], 1):.1f}%) | "
              f"{c['counted_exact']} of {c['counted']} ({100 * c['counted_exact'] / max(c['counted'], 1):.1f}%) | "
              f"{c['unit_gap']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
