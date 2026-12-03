"""Step 4 of ADR 0028: deterministic checks on the transcriptions. Plain code, no model.

- exactly one transcript per drawing page ref, and no transcript for a page that is not on the list;
- its front matter names the same file, page and sha256 as the page list;
- all headings present, in order; one json block that parses, with the keys we need;
- ids unique; every chain part and overall is a dimension id; every tile named exists for that page;
- each chain with an overall adds up to it (within CHAIN_TOL_MM).

    python -m extract.validate OUT_DIR
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HEADINGS_V1 = ["Title block", "What is drawn where", "Notes", "Dimensions", "Tags and labels", "Unreadable"]
HEADINGS = ["Title block", "What is drawn where", "Notes", "Dimensions", "Tags and labels", "Schedules", "Unreadable"]
KEYS_V1 = ("kind", "dimensions", "chains", "tags", "rooms", "unreadable")
KEYS_V2 = KEYS_V1 + ("tables",)
KEYS = KEYS_V2 + ("specs",)
OLD = {"transcribe.v1.md": (HEADINGS_V1, KEYS_V1), "transcribe.v2.md": (HEADINGS, KEYS_V2)}
CHAIN_TOL_MM = 2
_JSON = re.compile(r"```json\s*\n(.*?)\n```", re.S)


def split(text: str) -> tuple[dict, str]:
    """(front matter, body). Front matter lines are `key: json`."""
    meta, body = {}, text
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end > 0:
            for line in text[4:end].splitlines():
                k, _, v = line.partition(": ")
                try:
                    meta[k] = json.loads(v)
                except json.JSONDecodeError:
                    meta[k] = v
            body = text[end + 5:]
    return meta, body


def facts(body: str) -> dict | None:
    blocks = _JSON.findall(body)
    if len(blocks) != 1:
        return None
    try:
        obj = json.loads(blocks[0])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def printed(mm: float, text: str) -> bool:
    """Is this size in the note, as millimetres ("175") or as metres ("1.8m", "1m")?"""
    text = text.replace(",", "")
    if not float(mm).is_integer():
        return True                                   # 12.5 and the like: left to the reader
    if re.search(rf"(?<![\d.]){int(mm)}(?![\d])", text):
        return True
    return bool(re.search(rf"(?<![\d.]){mm / 1000:g}\s*m(?!m)", text))


def check_transcript(text: str, page: dict) -> list[str]:
    meta, body = split(text)
    probs = []
    headings, keys = OLD.get(meta.get("prompt"), (HEADINGS, KEYS))
    for k in ("file", "page", "sha256"):
        if meta.get(k) != page.get(k):
            probs.append(f"front matter {k} does not match the page list")
    found = [h for h in re.findall(r"^## (.+?)\s*$", body, re.M) if h in headings]
    if found != headings:
        probs.append("headings missing or out of order: " + (", ".join(h for h in headings if h not in found) or
                     "order"))
    f = facts(body)
    if f is None:
        return probs + ["no single json block that parses"]
    probs += [f"json has no {k}" for k in keys if not isinstance(f.get(k), (list, str))]
    dims = {d.get("id"): d for d in f.get("dimensions") or [] if isinstance(d, dict)}
    ids = [x.get("id") for k in ("dimensions", "chains", "views", "tables", "specs") for x in f.get(k) or [] if isinstance(x, dict)]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        probs.append("ids used twice: " + ", ".join(map(str, dup[:5])))
    tiles = {f"r{t['row']}c{t['col']}" for t in page.get("render", {}).get("tiles", [])}
    bad_tiles = sorted({x.get("tile") for k in ("dimensions", "tags", "rooms", "levels", "unreadable", "specs")
                        for x in f.get(k) or [] if isinstance(x, dict) and x.get("tile") and x["tile"] not in tiles})
    bad_tiles = sorted(set(bad_tiles) | {t for x in f.get("tables") or [] if isinstance(x, dict)
                                         for t in x.get("tiles") or [] if t not in tiles})
    if bad_tiles:
        probs.append("tiles that do not exist: " + ", ".join(map(str, bad_tiles[:5])))
    for t in f.get("tables") or []:
        if not isinstance(t, dict):
            continue
        n = len(t.get("columns") or [])
        bad = [i + 1 for i, r in enumerate(t.get("rows") or []) if not isinstance(r, list) or len(r) != n]
        if not n or bad:
            probs.append(f"table {t.get('id')}: " + ("no columns" if not n else
                         f"rows {', '.join(map(str, bad[:5]))} do not have {n} cells"))
    for sp in f.get("specs") or []:
        if not isinstance(sp, dict):
            continue
        sizes = sp.get("sizes_mm") or []
        if not sp.get("text") or not isinstance(sizes, list) or not all(isinstance(v, (int, float)) for v in sizes):
            probs.append(f"spec {sp.get('id')}: needs its printed text and sizes_mm as numbers")
        elif not all(printed(v, str(sp["text"])) for v in sizes):
            probs.append(f"spec {sp.get('id')}: a size in sizes_mm is not in its printed text")
    for c in f.get("chains") or []:
        if not isinstance(c, dict):
            continue
        parts = c.get("parts") or []
        missing = [p for p in parts + ([c["overall"]] if c.get("overall") else []) if p not in dims]
        if missing:
            probs.append(f"chain {c.get('id')} names unknown dimensions: {', '.join(map(str, missing[:3]))}")
            continue
        if c.get("overall"):
            vals = [dims[p].get("mm") for p in parts]
            total = dims[c["overall"]].get("mm")
            if all(isinstance(v, (int, float)) for v in vals + [total]) and abs(sum(vals) - total) > CHAIN_TOL_MM:
                probs.append(f"chain {c.get('id')} adds to {sum(vals):g}, overall says {total:g}")
    return probs


def check_all(out: Path) -> dict:
    """{'pages': n, 'transcripts': n, 'missing': [refs], 'extra': [names], 'problems': {ref: [..]}}"""
    pages = {p["ref"]: p for p in json.loads((out / "pages.json").read_text())["pages"]
             if p.get("drawing") and p.get("render")}
    folder = out / "transcripts"
    have = {p.stem: p for p in folder.glob("*.md")} if folder.exists() else {}
    res = {"pages": len(pages), "transcripts": len(have), "missing": sorted(set(pages) - set(have)),
           "extra": sorted(set(have) - set(pages)), "problems": {}}
    for ref in sorted(set(pages) & set(have)):
        probs = check_transcript(have[ref].read_text(encoding="utf-8"), pages[ref])
        if probs:
            res["problems"][ref] = probs
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.validate", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    r = check_all(a.out)
    print(f"{r['transcripts']} transcripts for {r['pages']} drawing pages; missing {len(r['missing'])}, "
          f"extra {len(r['extra'])}, with problems {len(r['problems'])}")
    for ref, probs in r["problems"].items():
        for p in probs:
            print(f"  {ref}: {p}")
    return 0 if not (r["missing"] or r["extra"] or r["problems"]) else 1


if __name__ == "__main__":
    sys.exit(main())
