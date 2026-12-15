"""Fill loop fix 3 (W1.34, E58): spec documents read whole, and the key set's specs stage on the new items only.

The sheet map says a spec document (spec, work sections, scope of works, employer's requirements) must be read.
The scrapbook had marked some of its pages "no take-off", so the digest never saw them (F-012's scope of works).

```
scrapbook: pages of spec documents never sent ──► extract.specs digest (same prompt) ──► specs.json, new S ids
  (W1.45: the route runs this digest in its scan, right after extract.specs, so a key set built later reads them)
new spec items ──► key set prompt, mode specs (same prompt) ──► OUT/keyset/<folder>/pass-specs.json (cached)
pass-specs.json ──► rebuild rule `specs`: entries on nodes the building has none of, each passing the checks
```

    python -m extract.keyset_specs OUT JOB_DIR --job F-0xx --digest-only         # the scan step (route.py, W1.45)
    python -m extract.keyset_specs OUT JOB_DIR --job F-0xx [--model sonnet]     # digest + pass (model calls)
    python -m extract.keyset OUT --job F-0xx --rebuild specs                     # merge, freeze (plain code)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import keyset as K
from extract import sheetmap as M
from extract import specs as SP

PASS_FILE = "pass-specs.json"


def unsent_pages(out: Path) -> list[dict]:
    """Scrapbook pages of spec documents the digest never saw: not drawings, marked neither yes nor maybe, and not
    added by an earlier digest (specs.json `added`). No scrapbook (a scan with none): none."""
    out = Path(out)
    if not (out / "scrapbook.json").exists():
        return []
    scrap = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    sp = out / "specs.json"
    done = {r for a in (json.loads(sp.read_text(encoding="utf-8")).get("added") or [] if sp.exists() else [])
            for r in a.get("pages") or []}
    return [e for e in scrap if not e.get("drawing") and e.get("page") and re.search(M.SPEC_DOC, e["file"].lower())
            and e.get("takeoff") not in ("yes", "maybe") and e.get("kind") != "planning" and e["ref"] not in done]


def page_text(job: Path, file: str, page: int, docs: dict) -> str:
    """The text layer of one page (1-based) of a job file; `docs` keeps each file open once."""
    import pymupdf
    d = docs.setdefault(file, pymupdf.open(str(Path(job) / file)))
    return d[page - 1].get_text()


def digest(out: Path, job: Path, call, jobs: int = 4) -> list[str]:
    """Digest the unsent spec pages; append their items to specs.json (ids after the last); return the new ids.
    No unsent page with text: no model call and specs.json is left as it was."""
    out, job = Path(out), Path(job)
    unsent = unsent_pages(out)
    if not unsent:
        return []
    sp = json.loads((out / "specs.json").read_text(encoding="utf-8"))
    pages, docs = [], {}
    for e in unsent:
        t = " ".join(page_text(job, e["file"], e["page"], docs).split())
        if t:
            pages.append((e["ref"], f"[{e['ref']} | {e['file']} p{e['page']}]\n{t}"))
    if not pages:
        return []
    head = SP.PROMPT.read_text(encoding="utf-8")
    bs = SP.batches(pages)

    def one(b):
        text, cost, _ = call(head + "\n\nPAGES:\n\n" + "\n\n".join(t for _, t in b))
        from extract.llm import first_json
        obj = first_json(text) or {}
        return SP.check(obj.get("items") or [], {r for r, _ in b}), cost

    items, cost = [], 0.0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for got, c in ex.map(one, bs):
            items += got
            cost += c
    n = max([int(i["id"][1:]) for i in sp["items"]] or [0])
    for k, it in enumerate(items, 1):
        it["id"] = f"S{n + k:03d}"
    sp["items"] += items
    sp.setdefault("added", []).append({"why": "E58: spec document pages the scrapbook had not sent",
                                       "pages": [r for r, _ in pages], "batches": len(bs), "items": len(items),
                                       "prompt_sha256": hashlib.sha256(SP.PROMPT.read_bytes()).hexdigest(),
                                       "cost_usd": round(cost, 4)})
    (out / "specs.json").write_text(json.dumps(sp, indent=1) + "\n", encoding="utf-8")
    return [it["id"] for it in items]


def spec_pass(out: Path, folder: Path, job: str, call, dic: dict, ids: list[str], model: str) -> dict:
    """The key set's specs stage on the given spec items; answers cached in the key set folder."""
    inp = K.keyset_inputs(out)
    ks = json.loads((folder / "keyset.json").read_text(encoding="utf-8"))
    chosen = [s for s in inp["specs"] if s["id"] in set(ids)]
    blist = K._j(ks.get("buildings") or [])
    answers, calls = [], []
    for chunk in K._chunks(chosen, lambda s: s.get("section") or "", K.SPEC_BATCH):
        p = (K._head(dic, job, "specs") + "\n## Buildings (fixed)\n```json\n" + blist + "\n```\n\n"
             f"## Spec items\n```json\n{K._j(chunk)}\n```\n")
        answers.append(K._ask(call, p, calls, 0, model))
    res = {"why": "E58", "items": ids, "answers": answers, "calls": calls,
           "prompt_sha256": K.sha(K.PROMPT.read_text(encoding="utf-8"))}
    (folder / PASS_FILE).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


def merge_pass(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `specs`: the cached pass's entries join the key set when the building holds no entry on their
    node; an entry the checks fail is left out (logged in the pass file's `dropped`)."""
    folder = Path(inp["folder"])
    res = json.loads((folder / PASS_FILE).read_text(encoding="utf-8"))
    body = K.merge(res["answers"])
    nodes = K.dict_nodes(dic)
    held = {(e["node"], b) for e in ks["entries"] if e.get("outcome") in ("listed", "question", "not_on_job")
            for b in e.get("buildings") or []}
    n = max([int(e["id"][1:]) for e in ks["entries"] if re.fullmatch(r"e\d+", str(e["id"]))] or [0])
    idmap, added = {}, []
    for e in body["entries"]:
        if e.get("node") not in nodes or any((e["node"], b) in held for b in e.get("buildings") or []):
            continue
        n += 1
        new = dict(e, id=f"e{n}", rows=[])
        idmap[e["id"]] = new["id"]
        ks["entries"].append(new)
        added.append(new["id"])
        held |= {(e["node"], b) for b in e.get("buildings") or []}
    q0 = len(ks.get("questions") or [])
    for q in body["questions"]:
        if q.get("entry") in idmap:
            q0 += 1
            ks.setdefault("questions", []).append(dict(q, id=f"q{q0}", entry=idmap[q["entry"]]))
    dropped = []
    K.resolve_conflicts(ks, dic)                           # a new twin is counted in, not left out (W1.69)
    for _ in range(5):                                     # leave out the new entries the checks name
        probs = K.check_keyset(ks, dic, inp["rows"], inp["texts"])
        bad = {i for p in probs for i in re.findall(r"\b(e\d+)\b", p) if i in added} if probs else set()
        if not bad:
            break
        ks["entries"] = [e for e in ks["entries"] if e["id"] not in bad]
        ks["questions"] = [q for q in ks["questions"] if q.get("entry") not in bad]
        added = [i for i in added if i not in bad]
        dropped += [p for p in probs if set(re.findall(r"\b(e\d+)\b", p)) & bad]
    res["dropped"] = dropped
    (folder / PASS_FILE).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    ks["hashes"]["scan"] = K.scan_hash(inp["out"])         # specs.json grew: the scan the key set read
    return added


def main(argv: list[str] | None = None) -> int:
    from extract.llm import claude_call
    ap = argparse.ArgumentParser(prog="python -m extract.keyset_specs", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("job_dir", type=Path)
    ap.add_argument("--job", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=4.0)
    ap.add_argument("--pass-only", action="store_true", help="skip the digest: pass the items added last time")
    ap.add_argument("--digest-only", action="store_true",
                    help="the scan step (route.py, W1.45): digest the unsent spec pages, no key set pass")
    a = ap.parse_args(argv)
    if a.digest_only:
        ids = digest(a.out, a.job_dir, claude_call(a.model, a.budget, 1200)) if unsent_pages(a.out) else []
        print(f"{a.job}: {len(ids)} new spec items from spec document pages the scrapbook had not sent")
        return 0
    folder = a.out / "keyset" / "keyset.v1-dictionary.v2"
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    if a.pass_only:
        ids = [f"S{i:03d}" for i in range(1, 10000)]
        sp = json.loads((a.out / "specs.json").read_text(encoding="utf-8"))
        added = sp.get("added") or []
        ids = [it["id"] for it in sp["items"]][-added[-1]["items"]:] if added and added[-1]["items"] else []
    else:
        ids = digest(a.out, a.job_dir, claude_call(a.model, a.budget, 1200))
    print(f"{a.job}: {len(ids)} new spec items")
    if ids:
        ks_model = json.loads((folder / "keyset.json").read_text(encoding="utf-8"))["hashes"].get("model") or a.model
        res = spec_pass(a.out, folder, a.job, claude_call(ks_model, a.budget * 3, 2400), dic, ids, ks_model)
        print(f"{a.job}: pass {len(res['answers'])} calls, "
              f"{sum(len(x.get('entries') or []) for x in res['answers'])} entries proposed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
