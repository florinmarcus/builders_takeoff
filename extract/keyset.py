"""Stage 2 of the house route: the job key set (ADR 0057). Claude lists WHAT the job has; code checks and freezes.

Contract: architecture/design/dictionary/stages/2-keyset.md, 2-keyset-schema.md, 2-schedules.md, freeze.md.

```
transcripts/ + specs.json ──► keyset_inputs (code: page facts, page texts, schedule rows)
                                   │
dictionary.v2.json ───────────► prompt keyset.v1.md ──► Claude (one call; spec items in batches when long)
                                   │                      kind per schedule, entries, rows per entry, questions
                                   ▼
                              check_keyset (code) ── fail ──► one retry with the problems ──► still failing: no freeze
                                   │ pass
                                   ▼
                OUT/keyset/<prompt>-<dictionary>/keyset.json  FROZEN (hashes: scan, dictionary, prompt, model, output)
```

Claude never writes a row, a count or a hash: code builds the rows (extract/schedules.py), sets each entry's
`expect_count` from its rows, and writes the hashes. A label must be in the cited page's text, never only in its
`## Notes`.

    python -m extract.keyset OUT --job F-0xx [--model opus] [--dictionary PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from extract import schedules as SC
from extract.validate import facts, split

SCHEMA = "keyset.v2"
PROMPT = Path(__file__).with_name("prompts") / "keyset.v1.md"
METHOD = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method"
DICTIONARY = METHOD / "dictionary.v2.json"
MAX_CHARS = 360_000           # one call's prompt; over it, spec items go in batches (the contract's 150,000 predates a
SPEC_BATCH = 60_000           # dictionary of 1,000 nodes, which alone is about 137,000: E44)
SECTIONS = ("What is drawn where", "Tags and labels", "Notes")
SITE_GROUPS = re.compile(r"^(0|8|9|1[0-9])(\.|$)")      # groups 0, 8, 9 and over sit on building `site`


def sha(b: bytes | str) -> str:
    return hashlib.sha256(b.encode("utf-8") if isinstance(b, str) else b).hexdigest()


def _section(body: str, name: str) -> str:
    m = re.search(rf"^## {re.escape(name)}\s*\n(.*?)(?=^## |^```json|\Z)", body, re.S | re.M)
    return m.group(1).strip() if m else ""


def _flat(s: str) -> str:
    """Text for label matching: lower case, markdown stars and quotes dropped, spaces collapsed."""
    return " ".join(re.sub(r"[*`\"“”‘’]", " ", str(s or "")).lower().split())


# ---------- inputs: the scan only (transcripts/, specs.json, code's rows) ----------

def keyset_inputs(out: Path) -> dict:
    """Everything the key set may read, from the scan outputs only. Never the house, a draft or a take-off."""
    out = Path(out)
    pages, texts = [], {}
    for path in sorted((out / SC.FOLDER).glob("*.md")):
        meta, body = split(path.read_text(encoding="utf-8"))
        ref = meta.get("ref") or path.stem
        obj = facts(body) or {}
        title = re.search(r"Drawing title:\s*\**(.+?)\**\s*$", _section(body, "Title block"), re.M)
        pages.append({"ref": ref, "file": meta.get("file"), "kind": obj.get("kind"),
                      "title": title.group(1).strip() if title else obj.get("title"),
                      "what": _section(body, "What is drawn where"), "tags": _section(body, "Tags and labels"),
                      "notes": _section(body, "Notes")})
        notes = _section(body, "Notes")
        visible = body.replace(notes, " ") if notes else body
        visible = re.sub(r"```json.*?```", " ", visible, flags=re.S)
        tables = " ".join(" ".join(t.get("columns") or []) + " " + " ".join(" ".join(map(str, r)) for r in t.get("rows") or [])
                          for t in obj.get("tables") or [] if isinstance(t, dict))
        texts[ref] = {"text": _flat(visible + " " + tables + " " + json.dumps(obj.get("tags") or [])
                                    + " " + json.dumps(obj.get("rooms") or [])),
                      "notes": _flat(notes)}
    specs = []
    sp = out / "specs.json"
    if sp.exists():
        for it in json.loads(sp.read_text(encoding="utf-8")).get("items") or []:
            specs.append({k: it.get(k) for k in ("id", "page", "section", "item", "kind", "spec", "applies_to")})
            texts[it["id"]] = {"text": _flat(" ".join(str(it.get(k) or "") for k in ("item", "spec", "applies_to",
                                                                                      "basis"))), "notes": ""}
    rows = SC.schedule_rows(out)
    return {"pages": pages, "specs": specs, "rows": rows, "texts": texts}


def scan_hash(out: Path) -> str:
    h = hashlib.sha256()
    for p in sorted((Path(out) / SC.FOLDER).glob("*.md")) + [Path(out) / "specs.json"]:
        if p.exists():
            h.update(p.name.encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


# ---------- the dictionary, as Claude sees it ----------

def dict_nodes(dic: dict) -> dict[str, dict]:
    """id -> node with group, element, element axes; plus each group's other."""
    out = {}
    for g in dic["groups"]:
        out[g["other"]] = {"id": g["other"], "group": g["nrm"], "element": None, "axes": [], "type": {},
                           "unit": None, "what": f"work of group {g['nrm']} that no node holds"}
        for e in g["elements"]:
            for n in e["nodes"]:
                out[n["id"]] = n | {"group": g["nrm"], "element": e["nrm"], "axes": e.get("axes") or []}
    return out


def dict_view(dic: dict) -> list[dict]:
    """Compact: per element, its axes and nodes as [id, type, unit, what]. Every group's other id."""
    out = []
    for g in dic["groups"]:
        els = [{"element": e["nrm"], "name": e["name"], "axes": e.get("axes") or [],
                "nodes": [[n["id"], n["type"], n["unit"], n["what"]] for n in e["nodes"]]}
               for e in g["elements"]]
        out.append({"group": g["nrm"], "name": g["name"], "other": g["other"], "elements": els})
    return out


# ---------- the prompt ----------

def _rows_view(rows: dict) -> dict:
    return {"schedules": [{"id": s["id"], "title": s["title"], "pages": s["pages"], "columns": s["columns"]}
                          for s in rows["schedules"]],
            "rows": [{"id": r["id"], "page": r["page"], "tag": r["tag"], "storey": r["storey"], "axes": r["axes"],
                      "count": r["count"]} for r in rows["rows"]]}


def prompts(inp: dict, dic: dict, job: str, problems: list[str] | None = None, prev: dict | None = None) -> list[str]:
    """One prompt, or several when it would pass MAX_CHARS: spec items in batches of about SPEC_BATCH characters
    by work section, each batch with the dictionary and all drawing facts. Rows are assigned in the first batch."""
    head = PROMPT.read_text(encoding="utf-8")
    enums = {k: dic["enums"][k] for k in ("storeys", "units", "keyset_outcomes", "type_status", "schedule_kinds",
                                          "type_sources", "entry_flags", "question_kinds", "door_locations",
                                          "fire_ratings") if k in dic["enums"]}
    pages = [{k: p[k] for k in ("ref", "file", "kind", "title", "what", "tags")} | {"NOTES (not a type source)": p["notes"]}
             for p in inp["pages"]]
    base = (f"{head}\n\n# Job {job}\n\n## Enums\n```json\n{json.dumps(enums)}\n```\n\n## Dictionary\n```json\n"
            f"{json.dumps(dict_view(dic), separators=(',', ':'))}\n```\n\n## Drawing pages\n```json\n"
            f"{json.dumps(pages, ensure_ascii=False, separators=(',', ':'))}\n```\n\n## Schedule rows (built by code)\n"
            f"```json\n{json.dumps(_rows_view(inp['rows']), ensure_ascii=False, separators=(',', ':'))}\n```\n")
    if problems:
        base += ("\n## Your last answer failed these code checks. Answer again, whole, with every one fixed\n"
                 + "\n".join(f"- {p}" for p in problems[:200])
                 + f"\n\nYour last answer:\n```json\n{json.dumps(prev, ensure_ascii=False)}\n```\n")
    specs = inp["specs"]
    whole = len(json.dumps(specs, ensure_ascii=False, separators=(',', ':')))
    budget = whole + 1 if len(base) + whole <= MAX_CHARS else SPEC_BATCH
    batches, cur, size = [], [], 0
    for sec in sorted({s.get("section") or "" for s in specs}):
        part = [s for s in specs if (s.get("section") or "") == sec]
        n = len(json.dumps(part, ensure_ascii=False))
        if cur and size + n > budget:
            batches.append(cur)
            cur, size = [], 0
        cur += part
        size += n
    if cur or not batches:
        batches.append(cur)
    out = []
    for i, b in enumerate(batches):
        note = "" if i == 0 else ("\n## Later batch\nThe schedule rows were assigned in batch 1: give `rows: []` on "
                                  "every entry and `schedules: []`. List only what these spec items add.\n")
        out.append(base + note + f"\n## Spec items (batch {i + 1} of {len(batches)})\n```json\n"
                   f"{json.dumps(b, ensure_ascii=False, separators=(',', ':'))}\n```\n")
    return out


def merge(answers: list[dict]) -> dict:
    """Batches into one key set: entries merged by node and buildings (a later batch adds codes, never a second
    entry); questions renumbered."""
    ks = {"buildings": [], "schedules": [], "entries": [], "questions": []}
    by_key, bmap = {}, {}
    for a in answers:
        for b in a.get("buildings") or []:
            if b.get("id") not in bmap:
                bmap[b["id"]] = b
                ks["buildings"].append(b)
        ks["schedules"] += a.get("schedules") or []
        idmap = {}
        for e in a.get("entries") or []:
            k = (e.get("node"), tuple(sorted(e.get("buildings") or [])))
            if k in by_key and e.get("outcome") == by_key[k].get("outcome"):
                old = by_key[k]
                t = old.setdefault("type", {})
                t["codes"] = sorted(set(t.get("codes") or []) | set((e.get("type") or {}).get("codes") or []))
                old["rows"] = list(dict.fromkeys((old.get("rows") or []) + (e.get("rows") or [])))
                old["storeys"] = sorted(set(old.get("storeys") or []) | set(e.get("storeys") or []))
                idmap[e.get("id")] = old["id"]
                continue
            new = dict(e, id=f"e{len(ks['entries']) + 1}")
            idmap[e.get("id")] = new["id"]
            by_key[k] = new
            ks["entries"].append(new)
        for q in a.get("questions") or []:
            ks["questions"].append(dict(q, id=f"q{len(ks['questions']) + 1}", entry=idmap.get(q.get("entry"), q.get("entry"))))
    return ks


def fill_counts(ks: dict, rows: dict) -> None:
    """Code sets expect_count: the sum of the entry's rows' counts (nr entries with rows only)."""
    by = {r["id"]: r for r in rows["rows"]}
    for e in ks.get("entries") or []:
        rs = [by[r] for r in e.get("rows") or [] if r in by]
        e["expect_count"] = sum(r["count"] for r in rs) if rs and e.get("unit") == "nr" else None


# ---------- checks ----------

def _label_check(where: str, page: str | None, label: str | None, texts: dict) -> str | None:
    if not page or not label:
        return f"{where}: page and exact label needed"
    t = texts.get(page)
    if t is None:
        return f"{where}: page {page!r} is not a scan page or spec item"
    lab = _flat(label)
    if lab in t["text"]:
        return None
    if lab in t["notes"]:
        return f"{where}: label {label!r} is only under ## Notes on {page} (no rung)"
    return f"{where}: label {label!r} is not on {page}"


def check_axes(ks: dict, rows: dict, dic: dict) -> list[str]:
    """Rows that differ on an axis never share an entry (N3, N10). Location is a class Claude gives per entry, so
    its printed text may differ; fire and material must read the same on every row of one entry."""
    nodes, by = dict_nodes(dic), {r["id"]: r for r in rows["rows"]}
    out = []
    for e in ks.get("entries") or []:
        axes = [a for a in (nodes.get(e.get("node")) or {}).get("axes", []) if a in ("fire", "material")]
        for a in axes:
            vals = {_flat(by[r]["axes"].get(a, "")) for r in e.get("rows") or [] if r in by}
            if len(vals) > 1:
                out.append(f"{e.get('id')}: rows differ on {a} ({sorted(vals)}) on one entry")
    return out


def check_keyset(ks: dict, dic: dict, rows: dict, texts: dict) -> list[str]:
    """Every rule of stages/2-keyset.md that code can check. Empty = pass."""
    en, nodes = dic["enums"], dict_nodes(dic)
    out: list[str] = []
    if ks.get("schema") != SCHEMA:
        out.append(f"schema {ks.get('schema')!r}")
    # buildings
    bids = [b.get("id") for b in ks.get("buildings") or []]
    if "site" not in bids or len(bids) < 2:
        out.append("buildings: at least one building and `site` needed")
    if len(set(bids)) != len(bids):
        out.append("buildings: an id used twice")
    alias = {}
    for b in ks.get("buildings") or []:
        for a in b.get("aliases") or []:
            if _flat(a) in alias and alias[_flat(a)] != b.get("id"):
                out.append(f"building alias {a!r} names two buildings")
            alias[_flat(a)] = b.get("id")
        for u in b.get("uses") or []:
            p = _label_check(f"building {b.get('id')} use {u.get('use')!r}", u.get("page"), u.get("label"), texts)
            if p:
                out.append(p)
    # schedules: every code schedule gets a kind; not_takeoff needs a reason
    code_sch = {s["id"] for s in rows["schedules"]}
    kinds = {}
    for s in ks.get("schedules") or []:
        if s.get("id") not in code_sch:
            out.append(f"schedule {s.get('id')!r} is not a schedule code built")
            continue
        if s.get("kind") not in en["schedule_kinds"]:
            out.append(f"schedule {s['id']}: kind {s.get('kind')!r}")
        if s.get("kind") == "not_takeoff" and not s.get("reason"):
            out.append(f"schedule {s['id']}: not_takeoff with no reason")
        kinds[s["id"]] = s.get("kind")
    out += [f"schedule {s}: no kind given" for s in sorted(code_sch - set(kinds), key=lambda x: int(x[3:]))]
    # entries
    eids = [e.get("id") for e in ks.get("entries") or []]
    if len(set(eids)) != len(eids):
        out.append("entries: an id used twice")
    row_by = {r["id"]: r for r in rows["rows"]}
    used: dict[str, str] = {}
    node_b: dict[str, set] = {}
    qs = ks.get("questions") or []
    q_of = {}
    for q in qs:
        q_of.setdefault((q.get("entry"), q.get("kind")), q)
        if q.get("kind") not in en["question_kinds"]:
            out.append(f"question {q.get('id')}: kind {q.get('kind')!r}")
        if q.get("entry") is not None and q.get("entry") not in eids:
            out.append(f"question {q.get('id')}: entry {q.get('entry')!r} is no entry")
        if not q.get("text"):
            out.append(f"question {q.get('id')}: no text")
    for e in ks.get("entries") or []:
        i = e.get("id")
        n = nodes.get(e.get("node"))
        if n is None:
            out.append(f"{i}: node {e.get('node')!r} is not in the dictionary")
            continue
        if e.get("group") != n["group"] or (n["element"] and e.get("element") != n["element"]):
            out.append(f"{i}: group/element {e.get('group')}/{e.get('element')} not the node's {n['group']}/{n['element']}")
        if e.get("outcome") not in en["keyset_outcomes"]:
            out.append(f"{i}: outcome {e.get('outcome')!r}")
        if "quantity" in e or "qty" in e:
            out.append(f"{i}: a key set entry carries no quantity")
        unit = e.get("unit")
        if unit not in en["units"] or (n["unit"] and unit != n["unit"]):
            out.append(f"{i}: unit {unit!r} (node {n['unit']})")
        if n["element"] is None and unit not in ("item", "week"):
            out.append(f"{i}: an other entry has unit item or week")
        t = e.get("type") or {}
        rung = t.get("rung")
        if t.get("status") not in en["type_status"]:
            out.append(f"{i}: type status {t.get('status')!r}")
        if rung == "usual" or e.get("outcome") == "question":
            if not (rung == "usual" and e.get("outcome") == "question"):
                out.append(f"{i}: usual items are outcome question only, and outcome question is for usual items")
        elif e.get("outcome") == "not_on_job":
            if not (e.get("page") or t.get("page")):
                out.append(f"{i}: not_on_job needs the page that says omitted or by others")
        if t.get("status") == "confirmed" and rung != "usual":
            if rung not in en["type_sources"]:
                out.append(f"{i}: rung {rung!r}")
            p = _label_check(i, t.get("page"), t.get("label"), texts)
            if p:
                out.append(p)
            if n["element"] and n["axes"]:
                ax = t.get("axes") or {}
                if {k: v for k, v in ax.items() if k in n["axes"]} != n["type"]:
                    out.append(f"{i}: type axes {ax} are not node {n['id']}'s {n['type']}")
        if t.get("status") == "to_confirm" and (i, "type") not in q_of:
            out.append(f"{i}: to_confirm with no type question")
        if e.get("outcome") == "listed":
            loc = e.get("locator")
            if loc:
                p = _label_check(f"{i} locator", loc.get("page"), loc.get("label"), texts)
                if p:
                    out.append(p)
            elif (i, "locator") not in q_of:
                out.append(f"{i}: no locator and no locator question")
        bs = e.get("buildings") or []
        if not bs or any(b not in bids for b in bs):
            out.append(f"{i}: buildings {bs} unknown")
        if SITE_GROUPS.match(n["group"]) and bs != ["site"]:
            out.append(f"{i}: group {n['group']} sits on building site")
        if not SITE_GROUPS.match(n["group"]) and "site" in bs:
            out.append(f"{i}: group {n['group']} is not a site group")
        if any(s not in en["storeys"] for s in e.get("storeys") or []) or not e.get("storeys"):
            out.append(f"{i}: storeys {e.get('storeys')}")
        if not set(e.get("flags") or []) <= set(en["entry_flags"]):
            out.append(f"{i}: flags {e.get('flags')}")
        if n["element"]:
            for b in bs:
                if b in node_b.setdefault(n["id"], set()):
                    out.append(f"{i}: node {n['id']} twice in building {b}")
                node_b[n["id"]].add(b)
        for r in e.get("rows") or []:
            if r not in row_by:
                out.append(f"{i}: row {r!r} is not a row code built")
            elif r in used:
                out.append(f"{i}: row {r} already used by {used[r]}")
            else:
                used[r] = i
                if kinds.get(row_by[r]["schedule"]) == "not_takeoff":
                    out.append(f"{i}: row {r} is in a not_takeoff schedule")
        rs = [row_by[r] for r in e.get("rows") or [] if r in row_by]
        if rs and unit == "nr" and e.get("expect_count") != sum(r["count"] for r in rs):
            out.append(f"{i}: expect_count {e.get('expect_count')} is not its rows' {sum(r['count'] for r in rs)}")
    for r in rows["rows"]:
        k = kinds.get(r["schedule"])
        if k and k != "not_takeoff" and r["id"] not in used:
            out.append(f"row {r['id']} ({r['tag']}, {kinds[r['schedule']]}) is assigned to no entry")
    out += check_axes(ks, rows, dic)
    return out


# ---------- freeze ----------

def output_hash(ks: dict) -> str:
    k = json.loads(json.dumps(ks))
    k.setdefault("hashes", {})["output"] = None
    return sha(json.dumps(k, sort_keys=True, ensure_ascii=False))


def run_folder(out: Path, dic: dict, prompt: Path = PROMPT) -> Path:
    return Path(out) / "keyset" / f"{prompt.stem}-{dic['schema']}"


def freeze(folder: Path, ks: dict, problems: list[str]) -> Path:
    """Write keyset.json once, only when the checks pass; the output hash catches a hand edit. One rebuild per
    folder (version + 1, with the change log's hash) is the only other write."""
    if problems:
        raise ValueError(f"key set fails {len(problems)} checks: not frozen")
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "keyset.json"
    if f.exists():
        old = json.loads(f.read_text(encoding="utf-8"))
        if not (ks.get("version") == old.get("version", 1) + 1 == 2 and ks["hashes"].get("changelog")):
            raise ValueError(f"{f} is frozen: only one rebuild (version 2, with the change log hash) is allowed")
    ks["hashes"]["output"] = output_hash(ks)
    f.write_text(json.dumps(ks, indent=1, ensure_ascii=False), encoding="utf-8")
    if not (folder / "changelog.json").exists():
        (folder / "changelog.json").write_text("[]", encoding="utf-8")
    return f


def verify(path: Path) -> bool:
    """Is a frozen key set unchanged since freeze?"""
    ks = json.loads(Path(path).read_text(encoding="utf-8"))
    return ks.get("hashes", {}).get("output") == output_hash(ks)


# ---------- the run ----------

def build(out: Path, job: str, call, dic: dict, model: str, dic_path: Path = DICTIONARY,
          retries: int = 1) -> tuple[dict, list[str], list[dict]]:
    """(key set, problems, calls). Claude answers; code fills counts and hashes and checks; one retry."""
    inp = keyset_inputs(out)
    calls, problems, prev, ks = [], None, None, None
    for attempt in range(retries + 1):
        answers = []
        for p in prompts(inp, dic, job, problems, prev):
            text, cost, secs = call(p)
            calls.append({"attempt": attempt, "chars": len(p), "cost_usd": cost, "seconds": round(secs, 1),
                          "model": model, "prompt_sha256": sha(PROMPT.read_text(encoding="utf-8"))})
            if not text.strip():
                raise RuntimeError("the model call returned nothing (an API error or a usage limit): no key set")
            from extract.llm import first_json
            ans = first_json(text)
            if not isinstance(ans, dict):
                raise RuntimeError("the model answer holds no JSON object")
            answers.append(ans)
        prev = answers[0] if len(answers) == 1 else merge(answers)
        ks = {"schema": SCHEMA, "job": job, "version": 1,
              "hashes": {"scan": scan_hash(out), "dictionary": sha(Path(dic_path).read_bytes()),
                         "prompt": sha(PROMPT.read_text(encoding="utf-8")), "model": model, "changelog": None,
                         "output": None}} | merge([prev] if len(answers) == 1 else answers)
        fill_counts(ks, inp["rows"])
        problems = check_keyset(ks, dic, inp["rows"], inp["texts"])
        if not problems:
            break
    return ks, problems, calls


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="scan folder: transcripts/ and specs.json")
    ap.add_argument("--job", required=True)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=25.0)
    ap.add_argument("--dictionary", type=Path, default=DICTIONARY)
    ap.add_argument("--retries", type=int, default=1)
    a = ap.parse_args(argv)
    from extract.llm import claude_call
    dic = json.loads(a.dictionary.read_text(encoding="utf-8"))
    folder = run_folder(a.out, dic)
    if (folder / "keyset.json").exists():
        print(f"{folder / 'keyset.json'} is frozen: a new prompt or dictionary version writes a new folder")
        return 1
    t0 = time.monotonic()
    ks, problems, calls = build(a.out, a.job, claude_call(a.model, a.budget, 3600), dic, a.model, a.dictionary,
                                a.retries)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "rows.json").write_text(json.dumps(keyset_inputs(a.out)["rows"], indent=1, ensure_ascii=False),
                                      encoding="utf-8")
    (folder / "calls.json").write_text(json.dumps(calls, indent=1), encoding="utf-8")
    if problems:
        (folder / "keyset.failed.json").write_text(json.dumps(ks, indent=1, ensure_ascii=False), encoding="utf-8")
        (folder / "problems.json").write_text(json.dumps(problems, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"FAILED {len(problems)} checks after {len(calls)} calls; not frozen. First: {problems[:5]}")
        return 2
    f = freeze(folder, ks, problems)
    n = {o: sum(e["outcome"] == o for e in ks["entries"]) for o in ("listed", "question", "not_on_job")}
    tc = sum((e.get("type") or {}).get("status") == "to_confirm" for e in ks["entries"])
    print(f"frozen {f}: entries {len(ks['entries'])} {n}, to_confirm {tc}, questions {len(ks['questions'])}, "
          f"calls {len(calls)}, {time.monotonic() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
