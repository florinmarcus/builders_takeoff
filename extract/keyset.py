"""Stage 2 of the house route: the job key set (ADR 0057). Claude lists WHAT the job has; code checks and freezes.

Contract: architecture/design/dictionary/stages/2-keyset.md, 2-keyset-schema.md, 2-schedules.md, freeze.md.

```
transcripts/ + specs.json ──► keyset_inputs (code: page facts, page texts, schedule rows)
                                   │
dictionary.v2.json ───────────► prompt keyset.v2.md ──► Claude, split (P144): 1 buildings call (no dictionary),
                                   │                      then at once: sheets (a few pages each), rows, specs calls
                                   │                      code merges (merge_split, drop_general_twins)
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
PROMPT_V1 = Path(__file__).with_name("prompts") / "keyset.v1.md"      # one call (or stages in turn)
PROMPT = Path(__file__).with_name("prompts") / "keyset.v2.md"         # split: buildings, then sheets/rows/specs at once
PROMPT_V3 = PROMPT.with_name("keyset.v3.md")    # v2 + every storey's finishes, internal walls by hatch (W1.47): --prompt
PROMPT_V4 = PROMPT.with_name("keyset.v4.md")    # v3 + finishes by type and layer, services by type (W1.49): --prompt
METHOD = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method"
DICTIONARY = METHOD / "dictionary.v2.json"
MAX_CHARS = 360_000           # one call's prompt; over it, the job goes in stages (the contract's 150,000 predates a
SPEC_BATCH = 60_000           # dictionary of 1,000 nodes, which alone is about 137,000: E48)
ROW_BATCH = 60_000
PAGE_BUDGET = 250_000         # v2 (P144): every drawing page, whole, in one call where they fit; a bigger job in the
                              # fewest groups of pages that fit (E90: one page alone types less than the job's pages)
GROUP_PARTS = (re.compile(r"^(0|1)(\.|$)"), re.compile(r"^2\.[1-6](\.|$)"), re.compile(r"^(2\.[7-9]|3|4)(\.|$)"), None)
                              # v2: each page group in four calls by NRM group (substructure and works to existing,
                              # envelope, interiors, services and the rest), each told only its groups of the dictionary
GUESS = [{"id": "B1", "aliases": [], "uses": []}, {"id": "site", "aliases": [], "uses": []}]
                              # v2: the sheets calls start at once with one building; kept when the buildings call
                              # finds one, else they run again with its buildings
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

def is_item_entry(e: dict) -> bool:
    """An `other` entry or one flagged provisional or option: an item line, never measured by the house."""
    return str(e.get("node") or "").endswith(".other") or bool(set(e.get("flags") or []) & {"provisional", "option"})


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
    rep = out / "reports.json"                            # E72: survey and ground report pages, text layer
    if rep.exists():
        for p in json.loads(rep.read_text(encoding="utf-8")).get("pages") or []:
            pages.append({"ref": p["ref"], "file": p.get("file"), "kind": p["kind"], "title": p["title"],
                          "what": "", "tags": "", "notes": ""})
            texts[p["ref"]] = {"text": _flat(p.get("text") or ""), "notes": ""}
    rows = SC.schedule_rows(out)
    return {"pages": pages, "specs": specs, "rows": rows, "texts": texts}


def dict_hash(dic: dict) -> str:
    """The dictionary's hash by content (sorted keys), so line endings or spacing of the file never change it."""
    return sha(json.dumps(dic, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def scan_hash(out: Path) -> str:
    h = hashlib.sha256()
    for p in sorted((Path(out) / SC.FOLDER).glob("*.md")) + [Path(out) / "specs.json", Path(out) / "reports.json"]:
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


def _enums(dic: dict) -> dict:
    return {k: dic["enums"][k] for k in ("storeys", "units", "keyset_outcomes", "type_status", "schedule_kinds",
                                         "type_sources", "entry_flags", "question_kinds", "door_locations",
                                         "fire_ratings") if k in dic["enums"]}


def _j(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _pages(inp: dict, notes_cap: int | None = None, refs: set | None = None, notes: bool = True) -> list[dict]:
    out = []
    for p in inp["pages"]:
        if refs is not None and p["ref"] not in refs:
            continue
        d = {k: p[k] for k in ("ref", "file", "kind", "title", "what", "tags")}
        if notes:
            n = p["notes"] if notes_cap is None else p["notes"][:notes_cap]
            d["NOTES (not a type source)"] = n + (" [cut]" if notes_cap is not None and len(p["notes"]) > notes_cap else "")
        out.append(d)
    return out


def _head(dic: dict, job: str, mode: str, prompt: Path | None = None) -> str:
    return (f"{(prompt or PROMPT_V1).read_text(encoding='utf-8')}\n\n# Job {job}\n\n**Mode: {mode}**\n\n## Enums\n```json\n"
            f"{json.dumps(_enums(dic))}\n```\n\n## Dictionary\n```json\n{_j(dict_view(dic))}\n```\n")


def _chunks(items: list, key, size: int) -> list[list]:
    """Items in order, grouped by key, cut into chunks of about `size` characters (a group is never split)."""
    groups: dict = {}
    for it in items:
        groups.setdefault(key(it), []).append(it)
    out, cur, n = [], [], 0
    for g in groups.values():
        m = len(_j(g))
        if cur and n + m > size:
            out.append(cur)
            cur, n = [], 0
        cur += g
        n += m
    if cur:
        out.append(cur)
    return out


def prompts(inp: dict, dic: dict, job: str) -> list[str]:
    """The first round. One `whole` call when it fits MAX_CHARS. Else stages: `drawings` (all pages, notes cut to
    fit; buildings and what the drawings show), then `rows` batches by schedule and `specs` batches by work section,
    each told the buildings with the placeholder BUILDINGS (filled from the drawings answer)."""
    rows = _rows_view(inp["rows"])
    whole = (_head(dic, job, "whole") + f"\n## Drawing pages\n```json\n{_j(_pages(inp))}\n```\n\n"
             f"## Schedule rows (built by code)\n```json\n{_j(rows)}\n```\n\n## Spec items\n```json\n"
             f"{_j(inp['specs'])}\n```\n")
    if len(whole) <= MAX_CHARS:
        return [whole]
    head = _head(dic, job, "drawings")
    bare = len(head) + len(_j(_pages(inp, notes=False))) + 200
    cap = max(200, (MAX_CHARS - bare) // max(1, len(inp["pages"])))
    out = [head + f"\n## Drawing pages\n```json\n{_j(_pages(inp, notes_cap=cap))}\n```\n"]
    sch_rows = [(s, [r for r in rows["rows"] if r["id"].split(".")[0] == s["id"]]) for s in rows["schedules"]]
    for chunk in _chunks(sch_rows, lambda x: x[0]["id"], ROW_BATCH):
        refs = {p for s, _ in chunk for p in s["pages"]}
        view = {"schedules": [s for s, _ in chunk], "rows": [r for _, rs in chunk for r in rs]}
        out.append(_head(dic, job, "rows") + "\n## Buildings (fixed)\n```json\nBUILDINGS\n```\n\n"
                   f"## The schedules' pages\n```json\n{_j(_pages(inp, refs=refs, notes=False))}\n```\n\n"
                   f"## Schedule rows (built by code)\n```json\n{_j(view)}\n```\n")
    for chunk in _chunks(inp["specs"], lambda s: s.get("section") or "", SPEC_BATCH):
        out.append(_head(dic, job, "specs") + "\n## Buildings (fixed)\n```json\nBUILDINGS\n```\n\n"
                   f"## Spec items\n```json\n{_j(chunk)}\n```\n")
    return out


def _sheet_groups(pages: list[dict], budget: int = PAGE_BUDGET) -> list[list[dict]]:
    """Drawing pages in order, whole: one group when they fit `budget` characters, else the fewest groups about
    equal in characters that each fit (a page over the budget alone). Report pages with no text go in no group."""
    pages = [p for p in pages if p.get("what") or p.get("tags") or p.get("notes")]
    if not pages:
        return []
    size = [len(_j(p)) for p in pages]
    want = min(len(pages), max(1, -(-sum(size) // budget)))
    while True:
        out, i, left = [], 0, want
        while i < len(pages):
            if left == 1:
                out.append(pages[i:])
                break
            target, j, n = sum(size[i:]) / left, i, size[i]
            while j + 1 < len(pages) and n + size[j + 1] / 2 <= target and len(pages) - (j + 2) >= left - 1:
                j += 1
                n += size[j]
            out.append(pages[i:j + 1])
            i, left = j + 1, left - 1
        if want >= len(pages) or all(sum(len(_j(p)) for p in g) <= budget or len(g) == 1 for g in out):
            return out
        want += 1

def split_prompts(inp: dict, dic: dict, job: str, prompt: Path = PROMPT) -> tuple[str, list[tuple[str, str]]]:
    """v2 (P144): (the buildings prompt, [(name, prompt)] run at once after it). Buildings: the pages without notes
    and no dictionary. Then each group of drawing pages whole (`sheets`), each batch of schedules (`rows`), each
    batch of spec items (`specs`), every one told the fixed buildings (placeholder BUILDINGS)."""
    body = prompt.read_text(encoding="utf-8")
    bare = _pages(inp, notes=False)
    first = (f"{body}\n\n# Job {job}\n\n**Mode: buildings**\n\n## Drawing pages (no notes)\n```json\n{_j(bare)}"
             f"\n```\n")
    index = [{k: p[k] for k in ("ref", "kind", "title")} for p in inp["pages"]]
    fixed = "\n## Buildings (fixed)\n```json\nBUILDINGS\n```\n\n"
    rest = []
    halves = [_half(dic, rx, i == len(GROUP_PARTS) - 1) for i, rx in enumerate(GROUP_PARTS)]
    for i, grp in enumerate(_sheet_groups(inp["pages"]), 1):
        for h, part in enumerate(halves):
            rest.append((f"sheets{i}{'abcd'[h]}", _head(part, job, "sheets", prompt) + fixed
                         + f"## Every page of the job (ref, kind, title)\n```json\n{_j(index)}\n```\n\n"
                         f"## Your pages\n```json\n{_j(_pages(inp, refs={p['ref'] for p in grp}))}\n```\n"))
    rows = _rows_view(inp["rows"])
    sch_rows = [(s, [r for r in rows["rows"] if r["id"].split(".")[0] == s["id"]]) for s in rows["schedules"]]
    for i, chunk in enumerate(_chunks(sch_rows, lambda x: x[0]["id"], ROW_BATCH), 1):
        view = {"schedules": [s for s, _ in chunk], "rows": [r for _, rs in chunk for r in rs]}
        # every page, no notes: a row's type may be printed on another sheet (an elevation shows an outside door),
        # not the schedule's own (E90, F-007)
        rest.append((f"rows{i}", _head(dic, job, "rows", prompt) + fixed
                     + f"## Every drawing page (no notes)\n```json\n{_j(bare)}\n```\n\n"
                     f"## Schedule rows (built by code)\n```json\n{_j(view)}\n```\n"))
    for i, chunk in enumerate(_chunks(inp["specs"], lambda s: s.get("section") or "", SPEC_BATCH), 1):
        rest.append((f"specs{i}", _head(dic, job, "specs", prompt) + fixed
                     + f"## Spec items\n```json\n{_j(chunk)}\n```\n"))
    return first, rest


def pages_of(inp: dict) -> dict[str, list[str]]:
    """Sheets call name -> the pages it reads (the names split_prompts gives)."""
    return {f"sheets{i}{'abcd'[h]}": [p["ref"] for p in grp] for i, grp in enumerate(_sheet_groups(inp["pages"]), 1)
            for h in range(len(GROUP_PARTS))}


def _half(dic: dict, rx, last: bool) -> dict:
    """The dictionary with the groups one sheets call answers for: those `rx` matches, or (the last half) those no
    earlier half takes."""
    earlier = [r for r in GROUP_PARTS if r is not None]
    keep = (lambda g: not any(r.match(g) for r in earlier)) if last else rx.match
    return dic | {"groups": [g for g in dic["groups"] if keep(g["nrm"])]}


RUNG_ORDER = ("code", "schedule_column", "spec_item", "buildup_title", "legend", "detail_title", "plan_label")


def _better_type(old: dict, new: dict) -> bool:
    """Does the new answer's type beat the kept one: confirmed over not, then the higher rung of the ladder."""
    oc, nc = old.get("status") == "confirmed", new.get("status") == "confirmed"
    if oc != nc:
        return nc
    rank = lambda t: RUNG_ORDER.index(t.get("rung")) if t.get("rung") in RUNG_ORDER else len(RUNG_ORDER)
    return nc and rank(new) < rank(old)


def merge_split(answers: list[dict]) -> tuple[dict, list[dict]]:
    """v2: the answers of many calls (buildings first) into one key set, and a log of what code joined. An entry
    joins the kept entry of its node when their buildings meet (or both name none): buildings, storeys, rows,
    rooms, flags and codes add up; the better type wins (confirmed, then the higher rung); the first locator stays;
    listed wins over question. `all` storeys give way to named ones. Questions follow their entry: a type question
    goes once the type is confirmed, a locator question once there is a locator, a repeat goes."""
    ks = {"buildings": [], "schedules": [], "entries": [], "questions": []}
    log: list[dict] = []
    bmap, smap, by_node = {}, {}, {}
    for a in answers:
        for b in a.get("buildings") or []:
            if isinstance(b, dict) and b.get("id") and b["id"] not in bmap:
                bmap[b["id"]] = b
                ks["buildings"].append(b)
        for s in a.get("schedules") or []:
            if isinstance(s, dict) and s.get("id") not in smap:
                smap[s.get("id")] = s
                ks["schedules"].append(s)
        idmap = {}
        for e in a.get("entries") or []:
            if not isinstance(e, dict):
                continue
            e = dict(e, _seen=list(a.get("_pages") or []))
            bs = set(e.get("buildings") or [])
            old = next((o for o in by_node.get(e.get("node"), [])
                        if (bs & set(o.get("buildings") or []) or (not bs and not o.get("buildings")))
                        and {o.get("outcome"), e.get("outcome")} <= {"listed", "question"}
                        | ({o.get("outcome")} & {e.get("outcome")})), None)
            if old is None:
                new = dict(e, id=f"e{len(ks['entries']) + 1}")
                idmap[e.get("id")] = new["id"]
                by_node.setdefault(e.get("node"), []).append(new)
                ks["entries"].append(new)
                continue
            idmap[e.get("id")] = old["id"]
            log.append({"joined": old["id"], "node": old.get("node")})
            t, nt = dict(old.get("type") or {}), dict(e.get("type") or {})
            codes = sorted(set(t.get("codes") or []) | set(nt.get("codes") or []))
            if _better_type(t, nt):
                t = nt
            t["codes"] = codes
            old["type"] = t
            if e.get("outcome") == "listed" and old.get("outcome") != "listed":
                old["outcome"] = "listed"
            if not old.get("locator") and e.get("locator"):
                old["locator"] = e["locator"]
            for k in ("buildings", "rows", "rooms", "flags", "_seen"):
                old[k] = list(dict.fromkeys((old.get(k) or []) + (e.get(k) or [])))
            st = list(dict.fromkeys((old.get("storeys") or []) + (e.get("storeys") or [])))
            old["storeys"] = [s for s in st if s != "all"] or st
        for q in a.get("questions") or []:
            if isinstance(q, dict):
                ks["questions"].append(dict(q, entry=idmap.get(q.get("entry"), q.get("entry"))))
    by = {e["id"]: e for e in ks["entries"]}
    seen, qs = set(), []
    for q in ks["questions"]:
        e = by.get(q.get("entry"))
        if e and q.get("kind") == "type" and (e.get("type") or {}).get("status") == "confirmed":
            continue
        if e and q.get("kind") == "locator" and e.get("locator"):
            continue
        k = (q.get("entry"), q.get("kind"), q.get("entry") is None and q.get("text"))
        if k in seen:
            continue
        seen.add(k)
        qs.append(q)
    for n, q in enumerate(qs, 1):
        q["id"] = f"q{n}"
    ks["questions"] = qs
    return ks, log


def drop_general_twins(ks: dict, dic: dict) -> list[str]:
    """v2: a page that shows a thing without its type gives an entry on the element's general node, where another
    page prints the type: the general entry goes when a listed typed entry of its element shares a building, and it
    holds no rows (its storeys go to the typed entries). A twin has the same element, unit, faces and layer (a roof
    insulation layer is no twin of the covering). Runs after `typewords`, which first moves a general entry
    to a typed node a printed line names (a second layer). The ids dropped."""
    nodes = dict_nodes(dic)
    typed = [e for e in ks.get("entries") or [] if e.get("outcome") == "listed"
             and (nodes.get(e.get("node")) or {}).get("element") and not is_general(nodes[e["node"]])]
    gone = []
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node")) or {}
        if e.get("outcome") != "listed" or not n.get("element") or not is_general(n) or e.get("rows"):
            continue
        twins = [t for t in typed if nodes[t["node"]]["element"] == n["element"]
                 and all(nodes[t["node"]].get(k) == n.get(k) for k in ("unit", "faces", "layer"))
                 and set(t.get("buildings") or []) & set(e.get("buildings") or [])]
        if not twins:
            continue
        for t in twins:
            if "all" not in (t.get("storeys") or []):
                t["storeys"] = list(dict.fromkeys((t.get("storeys") or []) + [s for s in e.get("storeys") or []
                                                                              if s != "all"]))
        gone.append(e["id"])
    ks["entries"] = [e for e in ks.get("entries") or [] if e["id"] not in gone]
    ks["questions"] = [q for q in ks.get("questions") or [] if q.get("entry") not in gone]
    for n, q in enumerate(ks["questions"], 1):
        q["id"] = f"q{n}"
    return gone


def patch_prompt(ks: dict, problems: list[str], inp: dict, dic: dict, job: str, prompt: Path | None = None) -> str:
    """The retry: the failing entries whole, the rest as [id, node, buildings, outcome], the rows and pages the
    problems name. The answer is a patch, never the whole key set."""
    named = set(re.findall(r"\b(e\d+)\b", " ".join(problems)))
    rows_named = set(re.findall(r"\b(sch\d+\.r\d+)\b", " ".join(problems)))
    sch_named = set(re.findall(r"\bschedule (sch\d+)\b", " ".join(problems)))
    ents = [e for e in ks["entries"] if e.get("id") in named]
    for e in ents:
        rows_named |= set(e.get("rows") or [])
    rest = [[e.get("id"), e.get("node"), e.get("buildings"), e.get("outcome")] for e in ks["entries"]
            if e.get("id") not in named]
    rv = _rows_view(inp["rows"])
    rows = [r for r in rv["rows"] if r["id"] in rows_named or r["id"].split(".")[0] in sch_named]
    refs = {r["page"] for r in rows} | {(e.get("type") or {}).get("page") for e in ents} | \
        {(e.get("locator") or {}).get("page") for e in ents}
    specs = [s for s in inp["specs"] if s["id"] in refs]
    return (_head(dic, job, "patch", prompt) + "\n## Your key set failed these code checks\n"
            + "\n".join(f"- {p}" for p in problems[:300])
            + f"\n\n## Buildings\n```json\n{_j(ks.get('buildings'))}\n```\n\n## Schedules and kinds\n```json\n"
            f"{_j([{'id': s['id'], 'title': s['title'], 'kind': next((k.get('kind') for k in ks.get('schedules') or [] if k.get('id') == s['id']), None)} for s in rv['schedules']])}"
            f"\n```\n\n## The failing entries\n```json\n{_j(ents)}\n```\n\n## Every other entry [id, node, "
            f"buildings, outcome]\n```json\n{_j(rest)}\n```\n\n## Questions\n```json\n{_j(ks.get('questions'))}"
            f"\n```\n\n## Rows the problems name\n```json\n{_j(rows)}\n```\n\n## Pages the problems name\n```json"
            f"\n{_j(_pages(inp, refs=refs, notes=True))}\n```\n\n## Spec items cited\n```json\n{_j(specs)}\n```\n")


def apply_patch(ks: dict, patch: dict) -> dict:
    """Entries with an existing id are replaced, new ids added, `remove` ids dropped (with their questions);
    schedules replaced by id; buildings replaced by id; questions added."""
    ks = json.loads(json.dumps(ks))
    gone = set(patch.get("remove") or [])
    by = {e["id"]: i for i, e in enumerate(ks["entries"])}
    for e in patch.get("entries") or []:
        if e.get("id") in by:
            ks["entries"][by[e["id"]]] = e
        else:
            if not e.get("id") or any(x["id"] == e["id"] for x in ks["entries"]):
                e = dict(e, id=f"e{len(ks['entries']) + 1}")
            ks["entries"].append(e)
            by[e["id"]] = len(ks["entries"]) - 1
    ks["entries"] = [e for e in ks["entries"] if e["id"] not in gone]
    ks["questions"] = [q for q in ks.get("questions") or [] if q.get("entry") not in gone]
    sch = {s["id"]: s for s in ks.get("schedules") or []}
    for s in patch.get("schedules") or []:
        sch[s.get("id")] = s
    ks["schedules"] = list(sch.values())
    bl = {b["id"]: b for b in ks.get("buildings") or []}
    for b in patch.get("buildings") or []:
        bl[b.get("id")] = b
    ks["buildings"] = list(bl.values())
    have = {q.get("id") for q in ks["questions"]}
    for q in patch.get("questions") or []:
        n = len(ks["questions"]) + 1
        while f"q{n}" in have:
            n += 1
        ks["questions"].append(dict(q, id=f"q{n}"))
        have.add(f"q{n}")
    return ks


def merge(answers: list[dict]) -> dict:
    """Batches into one key set: entries merged by node and buildings (a later batch adds codes, never a second
    entry); questions renumbered."""
    ks = {"buildings": [], "schedules": [], "entries": [], "questions": []}
    by_key, bmap, drop = {}, {}, set()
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
                t, nt = old.setdefault("type", {}), e.get("type") or {}
                codes = sorted(set(t.get("codes") or []) | set(nt.get("codes") or []))
                if t.get("status") != "confirmed" and nt.get("status") == "confirmed":
                    old["type"] = t = dict(nt)                   # a later batch found the rung
                    drop.add(old["id"])
                t["codes"] = codes
                if not old.get("locator") and e.get("locator"):
                    old["locator"] = e["locator"]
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
    ks["questions"] = [q for q in ks["questions"] if not (q.get("entry") in drop and q.get("kind") == "type")]
    has_loc = {e["id"] for e in ks["entries"] if e.get("locator")}
    ks["questions"] = [q for q in ks["questions"] if not (q.get("entry") in has_loc and q.get("kind") == "locator")]
    for n, q in enumerate(ks["questions"], 1):
        q["id"] = f"q{n}"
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


NAME_UNITS = {"nr", "m", "m2", "m3", "item", "week"}
NAME_SPLIT = re.compile(r"\n|\|")


def _sing(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def named_on(n: dict, texts: dict, rows: dict | None = None) -> str | None:
    """A page where one line (a transcript or notes line, a key or legend row) names the node's item: its head noun
    (the last word of its id) and one of its qualifiers (the other words of its id, or the words before the head
    noun in its `what`). None for catch-all nodes (E80: a usual item is one nothing on the sheets names)."""
    if not n or is_general(n) or str(n.get("id", "")).endswith(".other"):
        return None
    ws = [_sing(w) for w in re.findall(r"[a-z]+", str(n["id"]).split(".", 1)[-1].replace("_", " "))
          if w not in NAME_UNITS]
    if not ws:
        return None
    head = ws[-1]
    what = [_sing(w) for w in re.findall(r"[a-z]+", str(n.get("what") or "").lower())]
    more = {w for w in ws[:-1] + (what[:what.index(head)] if head in what else []) if len(w) >= 4} - {head}
    if not more:
        return None
    lines = [(p, ln) for p, t in sorted((texts or {}).items())
             for ln in NAME_SPLIT.split(f"{t.get('text', '')}\n{t.get('notes', '')}")]
    lines += [(r.get("page"), " ".join(map(str, (r.get("cells") or {}).values()))) for r in (rows or {}).get("rows", [])]
    for p, ln in lines:
        lw = {_sing(w) for w in re.findall(r"[a-z]+", ln.lower())}
        if p and head in lw and lw & more:
            return p
    return None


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
    by_id = {e.get("id"): e for e in ks.get("entries") or []}
    out += [f"{c['drop']}: one {c['material'][0]} on two nodes, listed in {c['keep']} too: counted twice "
            "(conflicts keeps one)" for c in twins(ks, dic)]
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
        if e.get("counted_in"):                          # a double count found by code (conflicts)
            k = by_id.get(e["counted_in"])
            if e.get("outcome") != "question" or not k or k.get("outcome") != "listed":
                out.append(f"{i}: counted_in {e['counted_in']!r} needs outcome question and a listed entry kept")
            if (i, "other") not in q_of:
                out.append(f"{i}: counted_in with no question")
        elif rung == "usual" or e.get("outcome") == "question":
            if not (rung == "usual" and e.get("outcome") == "question"):
                out.append(f"{i}: usual items are outcome question only, and outcome question is for usual items "
                           "or a double count (counted_in)")
            p = named_on(n, texts, rows)
            if p:                                          # E80: a sheet names it, so it is no usual item
                out.append(f"{i}: usual, but a line on {p} names {n['id']}: listed, citing that page")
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
        if n["element"]:                                 # E80: one node twice only as distinct opening types
            mk = t.get("mark") or None
            for b in bs:
                had = node_b.setdefault(n["id"], set())
                if (b, mk) in had or (mk is None and any(x[0] == b for x in had)) or (b, None) in had:
                    out.append(f"{i}: node {n['id']} twice in building {b}")
                had.add((b, mk))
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
    for x in ks.get("rows_not_ours") or []:             # a row that is no work: a key, a setting-out mark (E64)
        if x.get("row") in used:
            out.append(f"row {x.get('row')} is not ours and used by {used[x['row']]}")
        elif not x.get("reason"):
            out.append(f"row {x.get('row')} is not ours with no reason")
        used.setdefault(x.get("row"), "not ours")
    for r in rows["rows"]:
        k = kinds.get(r["schedule"])
        if k and k != "not_takeoff" and r["id"] not in used:
            out.append(f"row {r['id']} ({r['tag']}, {kinds[r['schedule']]}) is assigned to no entry")
    out += check_axes(ks, rows, dic)
    from extract.keyset_rules import door_marks_twice
    out += door_marks_twice(ks, rows, kinds)
    return out


# ---------- general nodes: a type the documents do not give is a type to confirm (N1; coordinator, 13 Dec) ----------

GENERAL = re.compile(r"(^|_)(unspecified|unstated|not_stated)$")


def is_general(node: dict) -> bool:
    """A node that says the type is not given (`unspecified`, `unstated`, `not_stated`), or flagged general."""
    return bool(node.get("general")) or any(GENERAL.search(str(v)) for v in (node.get("type") or {}).values())


def general_to_confirm(ks: dict, dic: dict) -> list[str]:
    """Code, after the model: every listed entry on a general node is written `to_confirm` on its element, with a
    type question if it has none. Returns the entry ids changed."""
    nodes, changed = dict_nodes(dic), []
    asked = {q.get("entry") for q in ks.get("questions") or [] if q.get("kind") == "type"}
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node"))
        if not n or not n["element"] or e.get("outcome") != "listed" or not is_general(n):
            continue
        t = e.get("type") or {}
        if t.get("status") != "to_confirm":
            e["type"] = {"status": "to_confirm", "codes": t.get("codes") or [], "rung": None,
                         "seen": {k: t.get(k) for k in ("rung", "page", "label") if t.get(k)}}
            changed.append(e["id"])
        if e["id"] not in asked:
            ks.setdefault("questions", []).append({
                "id": f"q{len(ks['questions']) + 1}", "entry": e["id"], "node": e["node"], "kind": "type",
                "page": t.get("page"), "text": f"which type of {n['what']}? The documents do not say."})
            asked.add(e["id"])
            if e["id"] not in changed:
                changed.append(e["id"])
    return changed


# ---------- double counts: one material at one place in two entries (coordinator, 13 Dec, rung-2 deep dive) ----------

STACKED = {"ext_wall", "int_wall", "wall_lining", "ceiling", "floor", "roof"}   # faces where layers stack;
# foundations and openings hold items side by side (a sleeper wall is not in the foundation wall)
BESIDE = ("2.4.",)   # stairs: their soffits and finishes sit beside the rooms' ceilings and floors (two-layer rule, E52)
FAMILIES = {"frame": r"frame|stud|softwood|joist|noggin",
            "board": r"board|plasterboard|sheathing|osb|plywood",
            "insulation": r"insulat|mineral wool|quilt",
            "membrane": r"breath|wrap|^membrane|[^r]_membrane",
            "vapour control": r"vapour|vcl",
            "render": r"render", "brick": r"brick", "block": r"block", "screed": r"screed",
            "plaster": r"plaster(?!board)|skim"}


def _families(text: str) -> set[str]:
    return {f for f, rx in FAMILIES.items() if re.search(rx, text, re.I)}


def _place_faces(n: dict, nodes: dict) -> set[str]:
    """Where a node's work sits: its faces; a node with none takes its element's (a frame member sits where the
    frame's boards do)."""
    f = {x for x in (n.get("faces") if isinstance(n.get("faces"), list) else [n.get("faces")]) if x and x != "none"}
    if f or not n["element"]:
        return f
    return {x for m in nodes.values() if m["element"] == n["element"]
            for x in (m.get("faces") if isinstance(m.get("faces"), list) else [m.get("faces")]) if x and x != "none"}


def _overlap(a: list, b: list) -> bool:
    return "all" in a or "all" in b or bool(set(a) & set(b))


def _grp(element: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", element or "")[:2])


UNIT_TAIL = re.compile(r"_(nr|m|m2|m3|item|t|kg)$")
# One drawn item held by two nodes of the dictionary (W1.63): (kept, dropped). The kept node is the element NRM 1
# places the item in (a consumer unit: 5.8.1 mains and sub-mains distribution). Never nodes that only share a stem
# (power and lighting cable, heating and hot water pumps are two items); a new pair needs a tech golden case.
TWIN_NODES = (("mains_dist.consumer_unit_nr", "power.consumer_unit_nr"),)


def twin_pairs(dic: dict | None = None) -> list[tuple[str, str]]:
    """(kept, dropped) node pairs: TWIN_NODES, then every node the dictionary marks `twin_of` a kept node (W1.108,
    ADR 0088: roof_struct.fascia_soffit_m is a twin of roof_cover.fascia_soffit_m), each pair once."""
    out = list(TWIN_NODES)
    if dic is not None:
        out += sorted((n["twin_of"], i) for i, n in dict_nodes(dic).items() if n.get("twin_of"))
    return list(dict.fromkeys(out))


def twins(ks: dict, dic: dict | None = None) -> list[dict]:
    """Two listed entries on twin nodes (`twin_pairs`: TWIN_NODES and the dictionary's twin_of) in one building,
    storeys overlapping: one drawn item counted twice (F-007: a consumer unit on 5.8.1 and 5.8.2, ours 2, drawn 1;
    F-012, W1.108: a fascia on 2.3.1 and 2.3.2, the house measured it on one or both). The kept node's entry is
    kept."""
    ents = [e for e in ks.get("entries") or [] if e.get("outcome") == "listed"]
    out = []
    for keep_n, drop_n in twin_pairs(dic):
        item = UNIT_TAIL.sub("", keep_n.rsplit(".", 1)[-1]).replace("_", " ")
        for k in (e for e in ents if e.get("node") == keep_n):
            for d in (e for e in ents if e.get("node") == drop_n):
                if set(k.get("buildings") or []) & set(d.get("buildings") or []) \
                        and _overlap(k.get("storeys") or [], d.get("storeys") or []):
                    out.append({"keep": k["id"], "drop": d["id"], "material": [item], "face": ["same building"]})
    return out


WALL_FACES = {"int_wall", "ext_wall", "wall_lining"}
MASONRY = re.compile(r"brick|block|masonry|concrete|dry.?lin|dot.and.dab", re.I)
STUDS = re.compile(r"stud|partition", re.I)


def _words(e: dict, n: dict) -> str:
    """An entry's own words: its node's type and id, its type's codes and label (never its description)."""
    t = e.get("type") or {}
    return " ".join([*(str(v) for v in (n.get("type") or {}).values()), n["id"].split(".", 1)[1],
                     *(t.get("codes") or []), str(t.get("label") or "")])


def _places(e: dict) -> set[tuple]:
    """The drawn places an entry cites: its type's and its locator's (page, label)."""
    return {(x.get("page"), x.get("label")) for x in (e.get("type") or {}, e.get("locator") or {})
            if x.get("page") and x.get("label")}


def _masonry_walls(ks: dict, nodes: dict) -> list[dict]:
    """Listed entries on whole wall nodes of brick, block or masonry (a block wall, a cavity wall's leaves)."""
    out = []
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node"))
        if e.get("outcome") == "listed" and n and n.get("layer") == "whole" and set(_place_faces(n, nodes)) & \
                {"int_wall", "ext_wall"} and MASONRY.search(" ".join(str(v) for v in (n.get("type") or {}).values())
                                                           + " " + n["id"]):
            out.append(e)
    return out


def on_other_walls(keep: dict, drop: dict, nodes: dict, masonry: list[dict]) -> bool:
    """W1.98 (E52 narrowed): a wall layer kept apart from the partition's board, both listed, when it may line other
    walls (a dry-lining on block walls). In turn: its own words name masonry: apart; it shares a type code with
    the kept entry: joined; it cites the drawn place (page, label) of a masonry wall of its building: apart; it cites
    the kept entry's place, or its words name studs or a partition: joined; its building has internal masonry walls
    on its storeys: apart; else (every internal wall there is a frame) joined."""
    words = _words(drop, nodes[drop["node"]])
    if MASONRY.search(words):
        return True
    if set((drop.get("type") or {}).get("codes") or []) & set((keep.get("type") or {}).get("codes") or []):
        return False
    mine = [m for m in masonry if set(m.get("buildings") or []) & set(drop.get("buildings") or [])]
    if any(_places(drop) & _places(m) for m in mine):
        return True
    if _places(drop) & _places(keep) or STUDS.search(words):
        return False
    return any("int_wall" in _place_faces(nodes[m["node"]], nodes)
               and _overlap(m.get("storeys") or [], drop.get("storeys") or []) for m in mine)


def conflicts(ks: dict, dic: dict) -> list[dict]:
    """Two listed area entries (m2) in different elements that name the same material at the same place (face,
    building, storey) count it twice. The whole build-up entry is kept (it holds the layer); the part entry is the
    double count. Two whole entries conflict only when one is a composite naming all the other's materials and more
    (a rendered frame holds the frame); it is kept. Two layer entries (E52) conflict when one names only materials the
    other names (a wall finish's plasterboard is the partition's board); the build-up's layer, the lower NRM group,
    is kept, unless the wall layer may line other walls (on_other_walls, W1.98: a dry-lining on block walls). Only faces where layers stack (walls, linings, ceilings, floors,
    roofs). An entry names its materials by its node's type and id, never by its description (which
    names its neighbours: "over sheathing"). Then one drawn item on twin nodes (twins, W1.63, W1.108), any unit."""
    nodes, out = dict_nodes(dic), []
    ents = [e for e in ks.get("entries") or [] if e.get("outcome") == "listed" and nodes.get(e.get("node"))
            and nodes[e["node"]]["element"] and e.get("unit") == "m2"]
    info, masonry = {}, _masonry_walls(ks, nodes)
    for e in ents:
        n = nodes[e["node"]]
        words = " ".join(str(v) for v in (n.get("type") or {}).values()) + " " + n["id"].split(".", 1)[1]
        info[e["id"]] = (n, n.get("layer") == "whole", _families(words), _place_faces(n, nodes))
    for x, a in enumerate(ents):
        na, wa, fa, pa = info[a["id"]]
        for b in ents[x + 1:]:
            nb, wb, fb, pb = info[b["id"]]
            if na["element"] == nb["element"]:
                continue
            if wa and wb:                                 # two whole build-ups: only a composite holds another
                small, big = (fa, fb) if len(fa) <= len(fb) else (fb, fa)
                same = small if small and small < big else set()
            elif wa or wb:
                same = fa & fb
            elif any(x["element"].startswith(BESIDE) for x in (na, nb)):
                same = set()                              # a stair's soffit is not the room's ceiling
            else:                                         # two layers (E52): one names only the other's materials
                small, big = (fa, fb) if len(fa) <= len(fb) else (fb, fa)
                same = small if small and small <= big else set()
            face = pa & pb & STACKED
            if not same or not face or not _overlap(a.get("storeys") or [], b.get("storeys") or []) \
                    or not set(a.get("buildings") or []) & set(b.get("buildings") or []):
                continue
            if wa and wb:                                 # keep the composite (it names more)
                keep, drop = (a, b) if len(fa) > len(fb) else (b, a)
            elif wa or wb:
                keep, drop = (a, b) if wa else (b, a)
            else:                                         # keep the build-up's layer: the lower NRM group (a
                ga, gb = _grp(na["element"]), _grp(nb["element"])   # partition's board over a wall finish), else
                keep, drop = (a, b) if (ga, -len(fa)) <= (gb, -len(fb)) else (b, a)   # the one naming more
                if face & WALL_FACES and on_other_walls(keep, drop, nodes, masonry):    # W1.98: a lining on other
                    continue                                                            # walls is listed too
            out.append({"keep": keep["id"], "drop": drop["id"], "material": sorted(same), "face": sorted(face)})
    return out + twins(ks, dic)


def shared_quantities(house: dict, dic: dict, min_share: float = 0.5) -> list[dict]:
    """After a house run (E52): two entries of different elements, naming the same material family, whose m2
    quantities are the same measurements (storey, room, value) for at least min_share of the smaller one, counted
    one area twice. Layers of one build-up (board, skim, paint) share areas by right: same element, never flagged.
    Plain code; reports, changes nothing."""
    nodes = dict_nodes(dic)
    by: dict[str, set] = {}
    node_of: dict[str, str] = {}
    for q in house.get("quantities") or []:
        if q.get("unit") == "m2" and q.get("value") and nodes.get(q.get("node")):
            by.setdefault(q["entry"], set()).add((q.get("storey"), q.get("room"), round(float(q["value"]), 1)))
            node_of[q["entry"]] = q["node"]

    def fam(e):
        n = nodes[node_of[e]]
        return _families(" ".join(str(v) for v in (n.get("type") or {}).values()) + " " + n["id"].split(".", 1)[1])
    ids, out = sorted(by), []
    for x, a in enumerate(ids):
        for b in ids[x + 1:]:
            if nodes[node_of[a]]["element"] == nodes[node_of[b]]["element"] or not fam(a) & fam(b):
                continue
            same = by[a] & by[b]
            if same and len(same) >= min_share * min(len(by[a]), len(by[b])):
                out.append({"entries": [a, b], "shared": len(same), "m2": round(sum(v for *_, v in same), 1),
                            "material": sorted(fam(a) & fam(b))})
    return out


def resolve_conflicts(ks: dict, dic: dict) -> list[dict]:
    """Code, after the model: each double count keeps one entry; the other becomes outcome question, counted_in the
    kept one, with the question 'counted in X?'. An entry already dropped is not dropped again."""
    found, done = conflicts(ks, dic), []
    by = {e["id"]: e for e in ks.get("entries") or []}
    for c in found:
        k, d = by[c["keep"]], by[c["drop"]]
        if d.get("outcome") != "listed" or k.get("outcome") != "listed":
            continue
        d["outcome"], d["counted_in"] = "question", k["id"]
        ks.setdefault("questions", []).append({
            "id": f"q{len(ks['questions']) + 1}", "entry": d["id"], "node": d["node"], "kind": "other",
            "page": (d.get("type") or {}).get("page"),
            "text": f"counted in {k['id']} ({k['node']})? Both name {', '.join(c['material'])} at the "
                    f"{', '.join(c['face'])}, storeys {d.get('storeys')}; kept {k['id']}, this one is not measured "
                    "unless you say it is apart"})
        done.append(c)
    return done


def release_conflicts(ks: dict, dic: dict) -> list[str]:
    """W1.98: an entry a double count made a question ('counted in X?', resolve_conflicts) that the rule no longer
    pairs with X is listed again, its question dropped and the questions numbered anew. An inventory frozen under
    the old two-layer rule (E52: a dry-lining counted in the partition board) is put right by the conflicts rebuild."""
    by = {e["id"]: e for e in ks.get("entries") or []}
    asked = {q["entry"]: q for q in ks.get("questions") or [] if q.get("kind") == "other" and q.get("entry") in by
             and str(q.get("text", "")).startswith(f"counted in {by[q['entry']].get('counted_in')} (")}
    out = []
    for i, q in asked.items():
        d, k = by[i], by.get(by[i].get("counted_in"))
        if d.get("outcome") != "question" or not k or k.get("outcome") != "listed":
            continue
        d["outcome"] = "listed"
        if any(c["drop"] == i and c["keep"] == k["id"] for c in conflicts(ks, dic)):
            d["outcome"] = "question"
            continue
        d.pop("counted_in", None)
        ks["questions"].remove(q)
        if not d.get("locator") and not any(x.get("entry") == i and x.get("kind") == "locator"
                                            for x in ks["questions"]):
            ks["questions"].append({"id": "", "entry": i, "node": d["node"], "kind": "locator",
                                    "page": (d.get("type") or {}).get("page"),
                                    "text": f"No plan label shows which walls take the {d['node']} layer. Mark "
                                            "them; it is listed apart from the partition board."})
        out.append(i)
    if out:
        for n, q in enumerate(ks["questions"], 1):
            q["id"] = f"q{n}"
    return out


def _conflicts_rule(ks: dict, dic: dict) -> list[str]:
    freed = release_conflicts(ks, dic)
    return freed + [c["drop"] for c in resolve_conflicts(ks, dic) if c["drop"] not in freed]


# ---------- freeze ----------

def output_hash(ks: dict) -> str:
    k = json.loads(json.dumps(ks))
    k.setdefault("hashes", {})["output"] = None
    return sha(json.dumps(k, sort_keys=True, ensure_ascii=False))


def run_folder(out: Path, dic: dict, prompt: Path = PROMPT) -> Path:
    return Path(out) / "keyset" / f"{prompt.stem}-{dic['schema']}"


def freeze(folder: Path, ks: dict, problems: list[str]) -> Path:
    """Write keyset.json once, only when the checks pass; the output hash catches a hand edit. A logged rebuild
    (version + 1, with the change log's hash; a rule by code ordered for every job) is the only other write."""
    if problems:
        raise ValueError(f"key set fails {len(problems)} checks: not frozen")
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "keyset.json"
    if f.exists():
        old = json.loads(f.read_text(encoding="utf-8"))
        if not (ks.get("version") == old.get("version", 1) + 1 and ks["hashes"].get("changelog")):
            raise ValueError(f"{f} is frozen: a rebuild is the next version, with the change log hash")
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

def is_split(prompt: Path) -> bool:
    return "**sheets**" in prompt.read_text(encoding="utf-8")


def first_round(inp: dict, dic: dict, job: str, call, model: str, calls: list, prompt: Path) -> tuple[dict, list[dict]]:
    """(merged body, merge log). v2: the buildings task, then every sheets, rows and specs task at once (each a typed
    function, extract.keyset_calls; slots.py caps the calls); code merges. v1: one call, or the stages in turn.
    `call`: a Model (extract.tasks) or a plain call(prompt) stand-in."""
    from concurrent.futures import ThreadPoolExecutor

    from extract import keyset_calls as KC
    kj = KC.KeySetJob(inp, dic, job, prompt, model, calls)
    if not is_split(prompt):
        return merge(KC.whole_key_set(call, kj)), []
    seen = pages_of(inp)
    rest = kj.parts()

    def ask_one(n, blds):
        return dict(KC.answer_part(call, kj, n, blds)) | {"_pages": seen.get(n, [])}

    def ask_all(ex, blds):
        return [ex.submit(ask_one, n, blds) for n in rest]
    with ThreadPoolExecutor(max_workers=len(rest) + 1) as ex:      # slots.py caps the calls of the whole run
        fb = ex.submit(KC.find_buildings, call, kj)
        guess = ask_all(ex, GUESS)                           # at once with the buildings task (one building)
        blds = fb.result()
        if sorted(b.get("id") for b in blds if isinstance(b, dict)) in (["B1", "site"], ["B1"]):
            answers = [f.result() for f in guess]
        else:                                                # more buildings: again, told them
            for f in guess:
                f.cancel()
            answers = [f.result() for f in ask_all(ex, blds)]
    body, log = merge_split([{"buildings": blds}] + answers)
    filled = seen_pages(body, dic, inp)
    return body, log + [{"page_from_call": i} for i in filled]


def seen_pages(ks: dict, dic: dict, inp: dict) -> list[str]:
    """v2: a listed entry that cites no sheet (no type page, locator, row or page) takes a page of the sheets call(s)
    that listed it: the only one, or the one printing all its node's own words. Otherwise it stays without (rule
    `sources` asks). The `_seen` working field goes. Rule 4: the page is one the model read the thing on."""
    from evals.drawing_tags import node_words
    from extract.keyset_rules import _page_words
    nodes, done = dict_nodes(dic), []
    for e in ks.get("entries") or []:
        seen = e.pop("_seen", None) or []
        t = e.get("type") or {}
        if e.get("outcome") != "listed" or t.get("page") or (e.get("locator") or {}).get("page") or e.get("page") \
                or e.get("rows") or not seen:
            continue
        own = node_words(nodes.get(e.get("node")) or {})
        hit = seen[0] if len(seen) == 1 else next(
            (r for r in seen if own and own <= _page_words(" ".join((inp["texts"].get(r) or {}).get(k, "")
                                                                    for k in ("text", "notes")))), None)
        if hit:
            e["page"] = hit
            done.append(e["id"])
    return done


def build(out: Path, job: str, call, dic: dict, model: str, dic_path: Path = DICTIONARY, retries: int = 2,
          start: dict | None = None, prompt: Path = PROMPT) -> tuple[dict, list[str], list[dict]]:
    """(key set, problems, calls). Claude answers (v2: many small calls at once; v1: one call, or stages); code
    merges, fills counts and hashes, checks; up to `retries` patch calls. `start`: a failed key set to resume from
    (no first round)."""
    inp = keyset_inputs(out)
    calls: list[dict] = []
    if start is None:
        body, _ = first_round(inp, dic, job, call, model, calls, prompt)
    else:
        body = {k: start.get(k) or [] for k in ("buildings", "schedules", "entries", "questions")}
    hashes = {"scan": scan_hash(out), "dictionary": dict_hash(dic), "prompt": sha(prompt.read_text(encoding="utf-8")),
              "model": model, "changelog": None, "output": None}
    ks = {"schema": SCHEMA, "job": job, "version": 1, "hashes": hashes} | body
    _typed(ks, dic, inp)
    if start is None and is_split(prompt):     # after typewords: a general entry a printed line types is kept
        drop_general_twins(ks, dic)
    general_to_confirm(ks, dic)
    resolve_conflicts(ks, dic)
    fill_counts(ks, inp["rows"])
    problems = check_keyset(ks, dic, inp["rows"], inp["texts"])
    for attempt in range(1, retries + 1):
        if not problems:
            break
        from extract import keyset_calls as KC
        patch = KC.patch_key_set(call, KC.KeySetJob(inp, dic, job, prompt, model, calls), ks, problems, attempt)
        ks = apply_patch(ks, patch)
        _typed(ks, dic, inp)
        general_to_confirm(ks, dic)
        resolve_conflicts(ks, dic)
        fill_counts(ks, inp["rows"])
        problems = check_keyset(ks, dic, inp["rows"], inp["texts"])
    return ks, problems, calls


def _typed(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import typed_from_sheets
    return typed_from_sheets(ks, dic, inp)


def _rung5(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import rung5
    done = rung5(ks, dic, inp)
    print("rung 5:", {k: len(v) for k, v in done.items()})
    return sorted({i for v in done.values() for i in v}, key=lambda x: int(x[1:]))


def _layers(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_layers import rung_layers
    return rung_layers(ks, dic, inp)


def _lumps(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import legend_lumps
    return legend_lumps(ks, dic, inp)


def _specs(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_specs import merge_pass
    return merge_pass(ks, dic, inp)


def _sources(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import entry_sources
    return entry_sources(ks, dic, inp)


def _parts(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_layers import rung_parts
    return rung_parts(ks, dic, inp)


def _merge(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.dictmerge import remap_keyset
    return remap_keyset(ks, dic, inp)


def _also(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import also_measured
    return also_measured(ks, dic, inp)


def _items(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_layers import rung_items
    return rung_items(ks, dic, inp)


def _finishrows(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import finish_rows
    return finish_rows(ks, dic, inp)


def _openings(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import openings
    return openings(ks, dic, inp)


def _floorsplit(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import floor_split
    return floor_split(ks, dic, inp)


def _roomfinish(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import room_finishes
    return room_finishes(ks, dic, inp)


def _roomtype(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import room_types
    return room_types(ks, dic, inp)


def _implies(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_implies import implied_companions
    return implied_companions(ks, dic, inp)


def _legend25(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import legend_again
    return legend_again(ks, dic, inp)


def _finishplans(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import finish_plans
    return finish_plans(ks, dic, inp)


def _openingsheets(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import opening_sheets
    return opening_sheets(ks, dic, inp)


def _views(which: str):
    def run(ks: dict, dic: dict, inp: dict) -> list[str]:
        from extract.keyset_rules import VIEW_KINDS, cite_views
        return cite_views(ks, dic, inp, VIEW_KINDS[which])
    return run


def _sheetroles(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import sheet_roles
    return sheet_roles(ks, dic, inp)


def _reports(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import report_pages
    return report_pages(ks, dic, inp)


def _named(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import named_again
    return named_again(ks, dic, inp)


def _legendnr(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import legend_nr
    return legend_nr(ks, dic, inp)


def _pertype(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import per_type
    return per_type(ks, dic, inp)


def _existing(ks: dict, dic: dict, inp: dict) -> list[str]:
    from extract.keyset_rules import existing_works
    return existing_works(ks, dic, inp)


REBUILDS = {
    "typewords": (lambda ks, dic, inp: _typed(ks, dic, inp),
                  "a general entry takes the typed node a short printed line names with its element, layers as "
                  "entries of their own (P142, tech golden L3, coordinator, 13 Dec 2026)"),
    "general": (lambda ks, dic: general_to_confirm(ks, dic),
                "general nodes written to_confirm on their element, with a type question (N1; coordinator for "
                "Florin, 13 Dec 2026, E48)"),
    "conflicts": (_conflicts_rule,
                  "double counts: one material at one place in two entries; the part kept as a question 'counted "
                  "in X?' (coordinator for Florin, 13 Dec 2026, E50); two layers of different elements naming "
                  "the same material, the build-up's kept (rung-3 deep dive, E52), unless the wall layer may line other "
                  "walls; a drop the rule no longer makes is listed again (W1.98)"),
    "rung5": (_rung5, "drawn items the first key sets lumped: an entry per services legend item, sanitary counts by "
              "kind, each door mark in the entry of its fire rating and type (dictionary 2.3, FD20), an entry per "
              "floor finish (coordinator for Florin, 13 Dec 2026, E53)"),
    "layers": (_layers, "fill loop fix 1: a finish layer a sheet names beside its surface (wall, floor, ceiling) is "
               "an entry (sheet kinds floor plan, section, detail, notes, schedule; E55)"),
    "lumps": (_lumps, "fill loop: services legend symbols counted once; a lump entry beside the item entries is "
              "counted in them or lists them as except; a word-matched item entry defers to the key set's (E56)"),
    "specs": (_specs, "fill loop fix 3: spec documents read whole; the key set's specs stage on the new spec items "
              "(cached pass-specs.json) adds entries on nodes the building has none of (E58)"),
    "sources": (_sources, "fill loop, rule 4: a listed entry citing no sheet gets the page printing its node's words, "
                "else it is a usual-item question (E59)"),
    "parts": (_parts, "fill fix 4: wall parts (2.5) and ceiling systems (3.3) a section, elevation, detail or notes "
              "line names are entries; a line naming two surfaces gives a layer for each (E60)"),
    "merge": (_merge, "dictionary 2.4: entries on a merged unit twin move to the kept node; a second entry of one "
              "building on it is counted in the first (E61)"),
    "also": (_also, "dictionary 2.4 guard: where the drawings give an item in a merged twin's unit too, the entry "
             "carries a second quantity, also measured as, same source (E62)"),
    "items": (_items, "fill fix 5: items a plan, section, detail or notes sheet or a spec item names (duct panels, "
              "wall-hung WCs, shower screens, stud partitions, boxing, loft quilt, timber balustrades, access "
              "panels) are entries (E63)"),
    "finishrows": (_finishrows, "fill: a finish schedule row on a catch-all goes to the node its words name, else "
                   "the element's unspecified finish to confirm; a key or setting-out row is not ours (E64)"),
    "openings": (_openings, "windows and doors: count from the schedule rows or the drawn tags, area from the "
                 "schedule sizes; a typed entry takes the rows of an unstated one of its element (E65)"),
    "finishplans": (_finishplans, "finish plans (wall, floor, reflected ceiling): each code or sure note line names "
                    "a node; the plan is cited, a node the building lacks is a new entry (E68)"),
    "openingsheets": (_openingsheets, "window and door schedule, elevation and height sheets cited on the window and "
                      "door entries they show; traceability only (E69)"),
    "citeservices": (_views("services"), "services and drainage plans cited on the entries they show (E70)"),
    "citesections": (_views("sections"), "sections and details cited on the entries whose build-up they print (E70)"),
    "citeviews": (_views("views"), "plans and elevations cited on every entry they show, traceability (E70)"),
    "sheetroles": (_sheetroles, "every sheet a source or a check: cited sheets become checks, duplicate views "
                   "dropped with a reason, survey, existing and planning sheets serve their entries (E71)"),
    "reports": (_reports, "survey and ground report pages, read by their text layer, source or check the "
                "entries they show (E72)"),
    "existing": (_existing, "existing sheets source strip-out and alteration: note lines name 0.2 or 7.1 nodes; with "
                 "none, rooms changed old against new give one strip-out entry to confirm (E73)"),
    "named": (_named, "a usual item is one no transcript, key or legend line names; a named one is listed again, "
              "citing that page, its type to confirm (E80)"),
    "legendnr": (_legendnr, "a legend row is a count of symbols: its entry sits on an nr node; an outlet row on the "
                 "outlet node, not the equipment it serves (E80)"),
    "pertype": (_pertype, "windows and doors: one entry per type, the schedule's type column or else its mark (the "
                "printed tag), each with its own rows, count and area (E80)"),
    "floorsplit": (_floorsplit, "no floor finish named: the floor of each "
                   "storey split by room kind, wet rooms and the rest, each type to confirm (W1.59 C13)"),
    "roomfinish": (_roomfinish, "every storey drawn with rooms: floor, wall and ceiling finish and skirting, wet "
                   "rooms and the rest, measured from the rooms, type to confirm; a painted skirting's "
                   "decoration (W1.73); then each room's type where a page names it (`roomtype`, W1.95)"),
    "roomtype": (_roomtype, "a room's floor, wall, ceiling or skirting type a schedule row, tag, note or spec line "
                 "names: the room moves from the unnamed entry to the typed node's; an unnamed upper floor takes the "
                 "joist or deck a line names; no type printed, the unnamed entry and its question stay (W1.95)"),
    "implies": (_implies, "implied companions: a listed item plainly needs another no page names (a site wall its "
                "footing, a buried pipe its trench); the companion listed, type to confirm, a question naming the "
                "parent, only where nothing holds it (implies.v1.json; ADR 0079 IMPLIED; W1.97)"),
    "legend25": (_legend25, "dictionary 2.5: services legend items matched again (aka words, a head noun that names "
                 "the item), then symbols counted once (E66)"),
}


def rebuild(out: Path, folder: Path, dic: dict, rule: str) -> int:
    """The next version of a frozen key set: one rule by code, through the change log (freeze.md)."""
    f = folder / "keyset.json"
    ks = json.loads(f.read_text(encoding="utf-8"))
    v = ks.get("version", 1)
    if not verify(f):
        print(f"{f}: changed since freeze")
        return 1
    (folder / f"keyset.v{v}.json").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    new = json.loads(json.dumps(ks))
    fn, what = REBUILDS[rule]
    inp = keyset_inputs(out) | {"out": Path(out), "folder": Path(folder)}
    changed = fn(new, dic, inp) if fn.__code__.co_argcount == 3 else fn(new, dic)
    # as build does: a rule can add a twin of a listed entry (rung5, legend25: a power consumer unit beside the
    # mains_dist one, W1.69); the double count becomes a question before the check, or nothing is frozen
    changed = list(changed) + [c["drop"] for c in resolve_conflicts(new, dic) if c["drop"] not in changed]
    log = json.loads((folder / "changelog.json").read_text(encoding="utf-8")) + [
        {"stage": "keyset", "version": v + 1, "what": what, "entries": changed}]
    (folder / "changelog.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    new["version"] = v + 1
    if new["hashes"].get("dictionary") != dict_hash(dic):          # a rebuild on a new dictionary version says so
        log[-1]["dictionary"] = {"from": new["hashes"].get("dictionary"), "to": dict_hash(dic),
                                 "version": dic.get("version")}
        (folder / "changelog.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
        new["hashes"]["dictionary"] = dict_hash(dic)
    new["hashes"]["changelog"] = sha(json.dumps(log, sort_keys=True))
    probs = check_keyset(new, dic, inp["rows"], inp["texts"])
    if probs:
        print(f"rebuild fails {len(probs)} checks: {probs[:5]}")
        return 2
    freeze(folder, new, probs)
    print(f"version {v + 1} frozen {f}: {len(changed)} entries changed ({rule})")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="scan folder: transcripts/ and specs.json")
    ap.add_argument("--job", required=True)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=25.0)
    ap.add_argument("--dictionary", type=Path, default=DICTIONARY)
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--prompt", type=Path, default=PROMPT, help="key set prompt file (v2, the default: split calls; v1: one call; v3: v2 + storey finishes, W1.47; v4: v3 + finishes by type and layer, services by type, W1.49)")
    ap.add_argument("--cache", type=Path, help="answer cache folder (opt-in; never across a rung's two runs, ADR 0036)")
    ap.add_argument("--resume", action="store_true", help="start from keyset.failed.json in the run folder")
    ap.add_argument("--general-rebuild", action="store_true",
                    help="rebuild: the general-node rule on the frozen key set, next version, logged")
    ap.add_argument("--conflict-rebuild", action="store_true",
                    help="rebuild: double counts to questions on the frozen key set, next version, logged")
    ap.add_argument("--conflicts", action="store_true", help="list the double counts of the frozen key set")
    ap.add_argument("--house", type=Path, help="with --conflicts: also list entries a house run measured twice")
    ap.add_argument("--rebuild", choices=sorted(REBUILDS), help="rebuild by a named rule (the fill loop, E54)")
    ap.add_argument("--rung5-rebuild", action="store_true",
                    help="rebuild: legend items, sanitary by kind, doors by mark, finishes per finish (E53)")
    a = ap.parse_args(argv)
    from extract import llm
    dic = json.loads(a.dictionary.read_text(encoding="utf-8"))
    folder = run_folder(a.out, dic, a.prompt)
    if not (folder / "keyset.json").exists() and (a.rebuild or a.conflicts or a.general_rebuild or a.conflict_rebuild
                                                  or a.rung5_rebuild):
        have = sorted((Path(a.out) / "keyset").glob("*/keyset.json"))       # a rule works on the frozen key set
        folder = have[0].parent if len(have) == 1 else folder
    if a.conflicts:
        ks = json.loads((folder / "keyset.json").read_text(encoding="utf-8"))
        by = {e["id"]: e for e in ks["entries"]}
        for c in conflicts(ks, dic):
            print(f"{a.job} keep {c['keep']} {by[c['keep']]['node']} | drop {c['drop']} {by[c['drop']]['node']} | "
                  f"{c['material']} at {c['face']}")
        if a.house:
            for c in shared_quantities(json.loads(a.house.read_text(encoding="utf-8")), dic):
                x, y = c["entries"]
                print(f"{a.job} house {a.house.parent.name}: {x} and {y} share {c['shared']} quantities, {c['m2']} m2 "
                      f"({', '.join(c['material'])})")
        return 0
    if a.rebuild:
        return rebuild(a.out, folder, dic, a.rebuild)
    if a.general_rebuild or a.conflict_rebuild or a.rung5_rebuild:
        return rebuild(a.out, folder, dic, "general" if a.general_rebuild else
                       "conflicts" if a.conflict_rebuild else "rung5")
    if (folder / "keyset.json").exists():
        print(f"{folder / 'keyset.json'} is frozen: a new prompt or dictionary version writes a new folder")
        return 1
    t0 = time.monotonic()
    start = json.loads((folder / "keyset.failed.json").read_text(encoding="utf-8")) if a.resume else None
    old_calls = json.loads((folder / "calls.json").read_text(encoding="utf-8")) if a.resume else []
    call = llm.claude_model(a.model, a.budget, 3600, a.cache)      # typed tasks: a session each, fixes resume it
    ks, problems, calls = build(a.out, a.job, call, dic, a.model, a.dictionary,
                                a.retries, start, a.prompt)
    calls = old_calls + calls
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
    from extract.tasks import ModelAnswerError
    try:
        sys.exit(main())
    except ModelAnswerError as e:            # ADR 0064: this job's stage fails, the error shown; the run goes on
        print(f"MODEL ANSWER ERROR: {e}", file=sys.stderr)
        sys.exit(3)
