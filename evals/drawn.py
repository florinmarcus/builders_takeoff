"""Line check: the class of every firm line (ADR 0060; classes ADR 0079, Florin 15 Dec 2026). Laptop or cloud: tags
beside the ideal set.

We score only the firm lines the drawings show or plainly point to. Three classes:
DRAWN (a page names or draws it), IMPLIED (a page shows something that plainly needs it, by common sense: an
identical upstairs room's walls, a drawn room's floor finish, making good after a drawn opening), NOT SHOWN (nothing
on any page points to it: an extra garage, a provisional sum). In doubt between implied and not shown: implied.
A model decides, blind to every draft and key set: it reads only the job's scan (page readings in transcripts/, the
page list in scrapbook.json, specification items in specs.json).

```
firm line ─► 1 pick pages   model, pick_pages.v1 (as drawn_check): up to 4 pages per line, remembered
          ─► 2 tag          model, drawn_tag.v2, 3 votes, remembered: drawn / implied (page, what) / not_shown (searched)
          ─► 3 find check   model, drawn_find.v1, only not_shown lines, wider pages, 3 votes: any find ─► implied
          ─► IDEAL/F-0xx/drawn-tags.json {ref: {key, tag, final, page, what, searched, votes, finds}}
scored set = class drawn or implied   (no majority of votes is implied: in doubt, it stays in)
```

Older tag files (drawn_tag.v1) hold not_drawn and unsure: `klass` reads them as not_shown and implied.
Bench on synthetic lines: python -m evals.drawn_bench (architecture/design/golden-set.md).

    python -m evals.drawn --golden IDEAL --extract EXTRACT_ROOT --jobs F-007 F-008 [--model sonnet]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import drawn_check as D
from evals import judge as J
from evals import judge_nrm as N

PROMPTS = Path(__file__).with_name("prompts")
TAG, FIND = PROMPTS / "drawn_tag.v2.md", PROMPTS / "drawn_find.v1.md"
TAGS_FILE, MEMO_FILE = "drawn-tags.json", "drawn-memo.json"
TAGS = ("drawn", "implied", "not_shown")
CLASS = {"drawn": "drawn", "implied": "implied", "not_shown": "not_shown",
         "unsure": "implied", "not_drawn": "not_shown"}         # v1 tags read as their class (ADR 0079)
KEEP = ("drawn", "implied")
BATCH, PAGES, PAGE_CHARS, SPECS, WORKERS = 8, 6, 25000, 12, 4
from evals.run import HOLDOUT                     # F-003 F-006 F-010 B-001 B-003: never tagged


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def line_text(f: dict) -> str:
    return f"{f.get('section') or ''} | {' '.join(str(f.get('description') or '').split())} | {f.get('unit') or ''}"


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower())}


def specs(out: Path) -> dict[str, str]:
    p = out / "specs.json"
    items = json.loads(p.read_text(encoding="utf-8")).get("items") or [] if p.exists() else []
    return {str(it["id"]): " | ".join(str(it.get(k) or "") for k in ("section", "item", "spec", "applies_to"))
            for it in items if it.get("id")}


def lexical(text: str, docs: dict[str, str], n: int) -> list[str]:
    """Top n docs by shared words with the line (plain code; a fallback beside the model's picks)."""
    w = words(text)
    scored = sorted(((len(w & words(t)) / (1 + len(words(t))) ** 0.3, r) for r, t in docs.items()), reverse=True)
    return [r for s, r in scored[:n] if s > 0]


def batches(firm: list[dict], picks: dict[str, list[str]]) -> list[list[dict]]:
    """Lines in order of their first picked page, then ref: lines that share pages share a call."""
    order = sorted(firm, key=lambda f: ((picks.get(f["ref"]) or ["~"])[0], f["ref"]))
    return [order[i:i + BATCH] for i in range(0, len(order), BATCH)]


def batch_pages(part: list[dict], picks: dict[str, list[str]], extra: dict[str, list[str]] | None = None) -> list[str]:
    c = Counter(r for f in part for r in (picks.get(f["ref"]) or []) + ((extra or {}).get(f["ref"]) or []))
    return [r for r, _ in c.most_common(PAGES)]


def render(head: str, part: list[dict], pages: dict[str, str], spec: dict[str, str], index: dict[str, str]) -> str:
    body = "\n".join(f"L{i + 1} | {line_text(f)}" for i, f in enumerate(part))
    pg = "\n\n".join(f"=== PAGE {r}\n{t}" for r, t in pages.items()) or "(none)"
    sp = "\n".join(f"{r} | {t}" for r, t in spec.items()) or "(none)"
    lst = "\n".join(f"{r} | {t}" for r, t in index.items())
    return (f"{head}\n\nPAGE LIST ({len(index)}):\n{lst}\n\nSPECIFICATION ITEMS:\n{sp}\n\nPAGES:\n{pg}\n\n"
            f"PIECES ({len(part)}):\n{body}\n")


def parse(reply: str, n: int) -> dict[int, dict]:
    rows = J._json_in(reply).get("pieces") or []
    out = {}
    for r in rows:
        m = str(r.get("piece") or "")
        if m[:1] == "L" and m[1:].isdigit() and 0 < int(m[1:]) <= n:
            out[int(m[1:]) - 1] = r
    return out


def ask(call, text: str, n: int) -> dict[int, dict]:
    for _ in range(2):
        reply = N._ask(call, text)
        if reply is None:
            continue
        try:
            return parse(reply[0], n)
        except (J.JudgeError, json.JSONDecodeError, AttributeError):
            continue
    return {}


def klass(tag: str | None) -> str | None:
    """The class of a tag: drawn, implied or not_shown (v1's unsure is implied, its not_drawn not_shown)."""
    return CLASS.get(tag or "")


def vote_tag(votes: list[dict]) -> dict:
    """Majority class of the votes; no majority is implied (in doubt, the line stays in). Page and words from the
    first vote that agrees."""
    tags = [klass(v.get("tag")) for v in votes if klass(v.get("tag"))]
    if not tags:
        return {"tag": "implied", "page": None, "what": None, "searched": None}
    top, k = Counter(tags).most_common(1)[0]
    tag = top if k * 2 > len(tags) else "implied"
    votes = [v | {"tag": klass(v.get("tag"))} for v in votes]
    v = next((v for v in votes if v.get("tag") == tag), {})
    return {"tag": tag, "page": v.get("page"), "what": v.get("what"), "searched": v.get("searched")}


def run_votes(head: str, groups: list[tuple[list[dict], list[str], list[str]]], ctx: dict, memo: dict, call,
              votes: int, field: str) -> None:
    """For each (lines, pages, spec ids): votes per line, remembered in memo[field][key] (key covers prompt, line,
    pages shown)."""
    hsha = _sha(head)
    jobs = []
    for part, refs, sids in groups:
        pages = {r: ctx["read"](r) for r in refs}
        spec = {s: ctx["specs"][s] for s in sids}
        psha = _sha(json.dumps([[r, _sha(t)] for r, t in pages.items()] + [[s, _sha(t)] for s, t in spec.items()]))
        keys = [_sha(f"{hsha}|{line_text(f)}|{psha}") for f in part]
        have = [len(memo[field].get(k) or []) for k in keys]
        for v in range(min(have), votes):
            jobs.append((part, keys, pages, spec, v))

    def one(job):
        part, keys, pages, spec, v = job
        return job, ask(call, render(head, part, pages, spec, ctx["index"]), len(part))
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for (part, keys, pages, spec, v), got in ex.map(one, jobs):
            for i, k in enumerate(keys):
                lst = memo[field].setdefault(k, [])
                if len(lst) < votes:
                    lst.append(got.get(i) or {})


def tag_job(golden: Path, out: Path, job: str, call, votes: int = 3) -> dict:
    if job in HOLDOUT:
        raise SystemExit(f"{job} is holdout: never tagged")
    firm = J.firm_lines(golden, job, ideal=True)
    mp = golden / job / MEMO_FILE
    memo = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    for k in ("picks", "tag", "find"):
        memo.setdefault(k, {})
    index = D.page_index(out)
    sp = specs(out)
    ctx = {"index": index, "specs": sp, "read": lambda r: D.reading(out, r)[:PAGE_CHARS]}
    save = lambda: mp.write_text(json.dumps(memo, indent=0) + "\n", encoding="utf-8")

    # 1 picks (remembered by line text and page list)
    isha = _sha(json.dumps(index, sort_keys=True))
    pk = {f["ref"]: _sha(f"{isha}|{line_text(f)}") for f in firm}
    todo = [f for f in firm if pk[f["ref"]] not in memo["picks"]]
    if todo:
        got = D.pick([line_text(f) for f in todo], index, call)
        for i, f in enumerate(todo):
            if i in got:
                memo["picks"][pk[f["ref"]]] = got[i]
        save()
    picks = {f["ref"]: memo["picks"].get(pk[f["ref"]]) or lexical(line_text(f), {r: t for r, t in index.items()}, 3)
             for f in firm}
    sids = {f["ref"]: lexical(line_text(f), sp, 3) for f in firm}

    # 2 tag, 3 votes
    head = TAG.read_text(encoding="utf-8")
    groups = []
    for part in batches(firm, picks):
        s = list(dict.fromkeys(x for f in part for x in sids[f["ref"]]))[:SPECS]
        groups.append((part, batch_pages(part, picks), s))
    run_votes(head, groups, ctx, memo, call, votes, "tag")
    save()
    tags, tkey = {}, {}
    for part, refs, s in groups:
        pages = {r: ctx["read"](r) for r in refs}
        spec = {x: sp[x] for x in s}
        psha = _sha(json.dumps([[r, _sha(t)] for r, t in pages.items()] + [[x, _sha(t)] for x, t in spec.items()]))
        for f in part:
            k = _sha(f"{_sha(head)}|{line_text(f)}|{psha}")
            tags[f["ref"]] = vote_tag(memo["tag"].get(k) or []) | {"votes": [v.get("tag") for v in memo["tag"].get(k) or []]}

    # 3 find check on not_shown: wider pages (the line's picks and its word matches over every reading)
    nd = [f for f in firm if tags[f["ref"]]["tag"] == "not_shown"]
    if nd:
        texts = {r: D.reading(out, r) for r in index}
        wide = {f["ref"]: lexical(line_text(f), texts, 3) for f in nd}
        fhead = FIND.read_text(encoding="utf-8")
        fgroups = []
        for part in batches(nd, {r: wide[r] + (picks[r] or []) for r in wide}):
            s = list(dict.fromkeys(x for f in part for x in sids[f["ref"]]))[:SPECS]
            fgroups.append((part, batch_pages(part, wide, picks), s))
        run_votes(fhead, fgroups, ctx, memo, call, votes, "find")
        save()
        for part, refs, s in fgroups:
            pages = {r: ctx["read"](r) for r in refs}
            spec = {x: sp[x] for x in s}
            psha = _sha(json.dumps([[r, _sha(t)] for r, t in pages.items()] + [[x, _sha(t)] for x, t in spec.items()]))
            for f in part:
                k = _sha(f"{_sha(fhead)}|{line_text(f)}|{psha}")
                fv = memo["find"].get(k) or []
                hit = next((v for v in fv if v.get("found") is True), None)
                tags[f["ref"]]["finds"] = [bool(v.get("found")) for v in fv]
                if hit:
                    tags[f["ref"]]["found"] = {"page": hit.get("page"), "what": hit.get("what")}

    res = {}
    for f in firm:
        t = tags[f["ref"]]
        final = "implied" if t["tag"] == "not_shown" and any(t.get("finds") or []) else t["tag"]
        res[f["ref"]] = {"key": N._key(f)} | t | {"final": final}
    (golden / job / TAGS_FILE).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def load(golden: Path, job: str) -> dict | None:
    p = Path(golden) / job / TAGS_FILE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def drawn_refs(golden: Path, job: str) -> set[str] | None:
    """Firm refs the scored set keeps: final class drawn or implied. None when the job has no tags."""
    t = load(golden, job)
    return None if t is None else {r for r, v in t.items() if klass(v.get("final")) in KEEP}


def counts(res: dict) -> dict:
    c = Counter(klass(v["tag"]) for v in res.values())
    f = Counter(klass(v["final"]) for v in res.values())
    moved = sum(1 for v in res.values() if klass(v["tag"]) == "not_shown" and klass(v["final"]) == "implied")
    return {"lines": len(res), "tag": dict(c), "final": dict(f), "find_moved": moved}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.drawn", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--extract", required=True, type=Path, help="folder holding ks-F-0xx scan outputs")
    ap.add_argument("--jobs", nargs="+", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--votes", type=int, default=3)
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 600)
    print("| Job | Lines | Drawn | Implied | Not shown | Not shown found by the check (to implied) | Final kept |")
    print("|---|---|---|---|---|---|---|")
    for job in a.jobs:
        c = counts(tag_job(a.golden, a.extract / f"ks-{job}", job, call, a.votes))
        t, f = c["tag"], c["final"]
        print(f"| {job} | {c['lines']} | {t.get('drawn', 0)} | {t.get('implied', 0)} | {t.get('not_shown', 0)} | "
              f"{c['find_moved']} | {f.get('drawn', 0) + f.get('implied', 0)} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
