"""The expected set (W1.86, ADR 0085; v2 W1.87, ADR 0086; v3 W1.99, ADR 0088): the firm's drawings-only take-off
rewritten ONCE in our terms. Laptop or cloud session only: the expected set lives outside the repo, in its own
folder beside the drawings-only set.

```
DRAWN/F-0xx (approved, ADR 0073) + dictionary nodes + the job's buildings (a frozen keyset.json)
  ─► rewrite --run 1   model, expected_rewrite.v3: per firm line node + building + storey [+ dimension] | no_node;
                       never a twin node (the dictionary's twin_of); a line priced per point on its point node
  ─► rewrite --run 2   the same, independently (the prompt says "Run 2": no answer cache is shared)
  ─► diff              plain code, per firm line: agreed | disputed                         EXP/F-0xx/diff.json
                       + two plain checks on agreed lines (W1.87): one item on a general and a specific node of
                       one family; one node fed by 2+ firm sub-elements (x.y.z): disputed, `why`, sent to verify
  ─► verify            model, expected_verify.v3: disputed lines, both answers, the pages the line check cited
                       (scan transcripts): run1 | run2 | other, page and what it saw; firm_vs_drawing flags
  ─► measure --run 1, 2 model, expected_measure.v1, twice, independently: a line whose unit differs and whose text
                       prints no converting dimension: the dimension from the pages (page, values) | none
  ─► count --run 1, 2  model, expected_count.v1, twice (W1.99): a line on a point node (split_kinds): each kind the
                       drawings show, page + count, from the cited and the symbol pages | none
  ─► sum               plain code: no twin node; split per kind (counts within 5%, sum within 10% of the firm's:
                       split_from; else split_differs | count_differs); alternatives (keep the first, flag the other), parts of one item (supply /
                       install: the quantity once; split_differs), unit check (one or two printed dimensions
                       convert; else the measured one, both runs within 5%; else measured_differs | unit_differs), sum per node + building + storey ─► expected.json + expected.md
  ─► approve           Florin reads expected.md: approver, date, file hash in EXP/expected-set.json
scorers: require(EXP, DRAWN, job) refuses an unapproved, changed or stale expected set
```

    python -m evals.expected_set rewrite --golden DRAWN --keyset KS.json --out EXP --job F-007 --run 1
    python -m evals.expected_set rewrite --golden DRAWN --keyset KS.json --out EXP --job F-007 --run 2
    python -m evals.expected_set diff    --golden DRAWN --out EXP --job F-007
    python -m evals.expected_set verify  --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007
    python -m evals.expected_set measure --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 1
    python -m evals.expected_set measure --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 2
    python -m evals.expected_set count   --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 1
    python -m evals.expected_set count   --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 2
    python -m evals.expected_set sum     --golden DRAWN --out EXP --job F-007
    python -m evals.expected_set approve --out EXP --job F-007 --by "Florin 16 Dec"

The AI calls run through ai.tasks.run_task and `claude -p` in a Claude session (AGENTS.md rule 5). No firm
text is written to git (rule 1).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import drawn_set as DS

PROMPTS = Path(__file__).with_name("prompts")
REWRITE, VERIFY = PROMPTS / "expected_rewrite.v3.md", PROMPTS / "expected_verify.v3.md"      # W1.99 (ADR 0088)
MEASURE = PROMPTS / "expected_measure.v1.md"     # W1.87 (ADR 0086 rule 7): the missing dimension, from the drawings
COUNT = PROMPTS / "expected_count.v1.md"         # W1.99 (ADR 0088): the kinds of a line priced per point, counted
# Prompts written before the dictionary marked twins and point nodes (W1.99): their node rows carry no mark, so their
# bench records replay unchanged.
UNMARKED = {"expected_rewrite.v1.md", "expected_rewrite.v2.md", "expected_verify.v1.md", "expected_verify.v2.md"}
MARKER, EXPECTED, TABLE, DIFF, VERIFIED = "expected-set.json", "expected.json", "expected.md", "diff.json", "verify.json"
SCHEMA, ADR = "expected.v3", "0088"        # v3 (W1.99): twins refused, point lines split into counted kinds
PER_STOREY = ("storey", "room")                 # node levels measured per storey (dictionary measured_at)
OUTCOMES = ("node", "no_node")
PICKS = ("run1", "run2", "other")
BATCH, VERIFY_BATCH, PAGES_PER_LINE, PAGE_CHARS = 60, 10, 4, 25000
# Units one printed dimension converts (firm unit, node unit): multiply (*) or divide (/) the firm quantity by it.
CONVERT = {("m3", "m2"): "/", ("m2", "m3"): "*", ("m2", "m"): "/", ("m", "m2"): "*"}
# Units two printed dimensions convert (W1.87): m3 to m by width x depth, both printed in the line.
CONVERT2 = {("m3", "m"): "/", ("m", "m3"): "*"}
DIM = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*$", re.I)
DIM2 = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?\s*[x×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*$", re.I)
# Words that make two lines of ONE item: supply, fix, install, labour, material (W1.87). Lines of one placement whose
# words differ only by these are one quantity, taken once.
SPLIT_WORDS = {"supply", "supplied", "supplying", "fix", "fixed", "fixing", "install", "installed", "installing",
               "installation", "labour", "material", "materials", "fit", "fitted", "fitting", "only", "and"}
STOP = {"to", "the", "of", "in", "a", "an", "with", "for", "on", "at", "inc", "incl", "including", "all", "as", "per",
        "&", "x", "nr", "no"}
WHY = ("general_vs_specific", "mixed_sub_elements")
# Measuring a dimension the line does not print (Florin, 15 Dec): twice, independently; the two runs' factors
# (product of the values) within MEASURE_TOL of each other, else measured_differs. Pages: the line check's, plus
# section, elevation and detail pages, at most PAGES_PER_MEASURE.
MEASURE_TOL, MEASURE_BATCH, PAGES_PER_MEASURE = 0.05, 10, 6
MEASURE_KINDS = ("section", "elevation", "detail")
MEASURED = "measure-{run}.json"
# A firm line priced per point (W1.99, ADR 0088): its kinds counted on the drawings, twice; each kind's two counts
# within COUNT_TOL (as measure); the kinds' sum within SPLIT_TOL of the firm's total, else split_differs.
COUNT_TOL, SPLIT_TOL, COUNT_BATCH, PAGES_PER_COUNT = 0.05, 0.10, 6, 6
COUNTED = "count-{run}.json"


class NotExpectedSet(Exception):
    """The expected set cannot be built or used; the message says why."""


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


UNITS = {"": "item", "no": "nr", "no.": "nr", "nr.": "nr", "sum": "item", "wk": "week", "wks": "week", "weeks": "week",
         "m²": "m2", "m³": "m3", "lm": "m"}


def unit(u: str | None) -> str:
    """A unit in one spelling: 'no.' -> 'nr', 'm²' -> 'm2', blank or 'sum' -> 'item'."""
    u = str(u or "").strip().lower()
    return UNITS.get(u, u)


# ----------------------------------------------------------------------------------------------------- the inputs
def node_table(dic: dict) -> dict[str, dict]:
    from evals import dictionary as DI
    return {n["id"]: n for n in DI.nodes(dic)}


def per_storey(node: dict | None) -> bool:
    return (node or {}).get("measured_at") in PER_STOREY


def buildings_of(ks: dict) -> list[dict]:
    """The job's buildings from a frozen inventory, always with `site`."""
    out = [{"id": b.get("id"), "aliases": b.get("aliases") or []} for b in ks.get("buildings") or [] if b.get("id")]
    if not any(b["id"] == "site" for b in out):
        out.append({"id": "site", "aliases": []})
    return out


def firm(golden: Path, job: str) -> list[dict]:
    """The drawings-only firm lines (refuses any other set) with ref, section, description, unit, quantity."""
    from evals import judge as J
    from evals import judge_nrm as N
    try:
        DS.require(golden, job)
    except DS.NotDrawnSet as e:
        raise NotExpectedSet(str(e)) from e
    lines = J.firm_lines(golden, job)
    tp = Path(golden) / job / "nrm-tags.json"                      # the judge's NRM 1 code per line (W1.87 check 4)
    tags = _read(tp)
    if not tags:
        raise NotExpectedSet(f"{job}: no {tp.name} beside the drawings-only take-off: the sub-element check needs "
                             f"each line's NRM 1 code; tag it first (python -m evals.judge_nrm)")
    for ln in lines:
        ln["code"] = tags.get(N._key(ln))
    untagged = [ln["ref"] for ln in lines if not ln["code"]]
    if untagged:
        raise NotExpectedSet(f"{job}: {len(untagged)} firm lines have no NRM 1 code in {tp.name} ({untagged[:5]}); "
                             f"tag them first (python -m evals.judge_nrm)")
    return lines


def drawn_sha(golden: Path, job: str) -> str:
    m = _read(Path(golden) / DS.MARKER) or {}
    return ((m.get("jobs") or {}).get(job) or {}).get("takeoff_sha256") or ""


# ------------------------------------------------------------------------------------------------------- rewrite
def line_view(f: dict) -> dict:
    v = {"ref": f["ref"], "section": f.get("section"), "text": " ".join(str(f.get("description") or "").split()),
         "unit": f.get("unit"), "qty": f.get("quantity")}
    return v | ({"code": f["code"]} if f.get("code") else {})


def mark(n: dict) -> str | None:
    """A node's mark for the prompts (W1.99): `twin of X`, or `per point; kinds: [...]`."""
    if n.get("twin_of"):
        return f"twin of {n['twin_of']}"
    if n.get("split_kinds"):
        return f"per point; kinds: {n['split_kinds']}"
    return None


def node_rows(nodes: dict[str, dict], marks: bool = False) -> list[list]:
    out = []
    for k, n in sorted(nodes.items()):
        row = [k, n.get("unit"), n.get("measured_at"), n.get("what")]
        m = mark(n) if marks else None
        out.append(row + [m] if m else row)
    return out


def _marks(prompt: Path) -> bool:
    return prompt.name not in UNMARKED


def render_rewrite(lines: list[dict], nodes: dict[str, dict], buildings: list[dict], storeys: list[str], job: str,
                   run: int, prompt: Path = REWRITE) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}, run {run}\n\n## Buildings\n```json\n{j(buildings)}"
            f"\n```\n\n## Storeys\n```json\n{j(storeys)}\n```\n\n## Nodes\n```json\n{j(node_rows(nodes, _marks(prompt)))}\n```\n\n"
            f"## Firm lines\n```json\n{j([line_view(f) for f in lines])}\n```\n")


def _answers(obj: dict) -> tuple[list[dict], list[str]]:
    a = obj.get("answers")
    if not isinstance(a, list) or not all(isinstance(x, dict) for x in a):
        return [], ["`answers` must be a list of objects, one per firm line"]
    return a, []


def clean(a: dict, nodes: dict[str, dict]) -> dict:
    """One placement in its plain form: outcome, node, building, storey (only for a per-storey node), dimension,
    reason. Used for the diff, so two runs that say the same thing compare equal."""
    if a.get("outcome") == "no_node":
        return {"outcome": "no_node", "reason": str(a.get("reason") or "").strip()}
    n = nodes.get(a.get("node"))
    st = a.get("storey") if per_storey(n) else None
    dim = a.get("dimension")
    if isinstance(dim, list):
        dim = [str(x).strip() for x in dim] or None
    elif dim not in (None, ""):
        dim = str(dim).strip()
    else:
        dim = None
    ref = lambda k: (str(a[k]).strip() or None) if a.get(k) not in (None, "") else None
    return {"outcome": "node", "node": a.get("node"), "building": a.get("building"), "storey": st or None,
            "dimension": dim, "part_of": ref("part_of"), "alternative_of": ref("alternative_of")}


def check_placement(a: dict, nodes: dict[str, dict], bids: set[str], storeys: list[str],
                    known: set[str] | None = None) -> list[str]:
    """Errors of one placement (rewrite answer or a verifier's own answer). `known`: the job's firm refs, which
    part_of and alternative_of must name."""
    r = a.get("ref")
    if a.get("outcome") not in OUTCOMES:
        return [f"{r}: outcome must be one of {list(OUTCOMES)}"]
    if a["outcome"] == "no_node":
        return [] if str(a.get("reason") or "").strip() else [f"{r}: no_node needs a reason"]
    errs = []
    n = nodes.get(a.get("node"))
    if n is None:
        errs.append(f"{r}: node {a.get('node')!r} is not in the node list")
    elif n.get("twin_of"):
        errs.append(f"{r}: node {a.get('node')} is a twin of {n['twin_of']}: place the line on {n['twin_of']}")
    if a.get("building") not in bids:
        errs.append(f"{r}: building {a.get('building')!r} is not one of {sorted(bids)}")
    if per_storey(n) and a.get("storey") not in storeys:
        errs.append(f"{r}: node {a.get('node')} is measured per storey: give a storey from {storeys}")
    dim = a.get("dimension")
    if dim not in (None, "") and not isinstance(dim, str) and not (
            isinstance(dim, list) and 1 <= len(dim) <= 2 and all(isinstance(x, str) for x in dim)):
        errs.append(f"{r}: dimension must be the characters printed in the line's text: a string, or a list of two")
    for k in ("part_of", "alternative_of"):
        v = a.get(k)
        if v in (None, ""):
            continue
        if v == r:
            errs.append(f"{r}: {k} names the line itself")
        elif known is not None and v not in known:
            errs.append(f"{r}: {k} {v!r} is not a firm line of this job")
    if a.get("part_of") not in (None, "") and a.get("alternative_of") not in (None, ""):
        errs.append(f"{r}: a line is part_of another or an alternative_of another, not both")
    return errs


def check_rewrite(answers: list[dict], refs: list[str], nodes: dict[str, dict], bids: set[str],
                  storeys: list[str], known: set[str] | None = None) -> list[str]:
    errs, seen = [], {}
    for a in answers:
        seen[a.get("ref")] = seen.get(a.get("ref"), 0) + 1
        errs += check_placement(a, nodes, bids, storeys, known if known is not None else set(refs))
    errs += [f"{r}: no answer" for r in refs if r not in seen]
    errs += [f"{r}: answered {k} times; give one answer" for r, k in seen.items() if k > 1 and r in refs]
    errs += [f"{r}: not a firm line of this batch" for r in seen if r not in refs]
    return errs


def rewrite(model, lines: list[dict], nodes: dict[str, dict], buildings: list[dict], storeys: list[str], job: str,
            run: int, prompt: Path = REWRITE, batch: int = BATCH, workers: int = 4) -> dict:
    """One rewrite run: batches of firm lines, each one task (run_task, at most 2 fixes). {ref: placement}."""
    from ai.tasks import run_task
    bids = {b["id"] for b in buildings}
    known = {f["ref"] for f in lines}
    chunks = [lines[i:i + batch] for i in range(0, len(lines), batch)]

    def one(chunk: list[dict]) -> list[dict]:
        refs = [f["ref"] for f in chunk]
        p = render_rewrite(chunk, nodes, buildings, storeys, job, run, prompt)
        return run_task(model, f"{job} expected set: rewrite run {run}", p, _answers,
                        lambda v: check_rewrite(v, refs, nodes, bids, storeys, known))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        got = [a for part in ex.map(one, chunks) for a in part]
    return {"schema": SCHEMA, "job": job, "run": run, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")),
            "answers": {a["ref"]: clean(a, nodes) for a in got}}


# ---------------------------------------------------------------------------------------------------------- diff
def _same(a: dict, b: dict) -> bool:
    if a["outcome"] == b["outcome"] == "no_node":
        return True
    keys = ("outcome", "node", "building", "storey", "dimension", "part_of", "alternative_of")
    return all(a.get(k) == b.get(k) for k in keys)


def words(text: str | None) -> list[str]:
    """A line's words, lower case, plural s dropped ('doors' -> 'door'); numbers kept, stop words left out."""
    out = []
    for w in re.findall(r"[a-z]+|\d+(?:\.\d+)?", str(text or "").lower()):
        if w in STOP:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def item_words(text: str | None) -> set[str]:
    """The words that name the item: no numbers, no supply / fix words, three letters or more."""
    return {w for w in words(text) if w.isalpha() and len(w) >= 3 and w not in SPLIT_WORDS}


def same_item_split(t1: str | None, t2: str | None) -> bool:
    """Two lines of ONE item that differ only by supply / fix / install / labour / material words (W1.87)."""
    w1, w2 = words(t1), words(t2)
    core1, core2 = [w for w in w1 if w not in SPLIT_WORDS], [w for w in w2 if w not in SPLIT_WORDS]
    role1, role2 = {w for w in w1 if w in SPLIT_WORDS} - {"and", "only"}, {w for w in w2 if w in SPLIT_WORDS} - {"and", "only"}
    return bool(core1) and sorted(core1) == sorted(core2) and role1 != role2 and bool(role1 | role2)


def _family(node: str | None) -> str:
    return str(node or "").split(".", 1)[0]


def plain_checks(agreed: dict, lines: dict[str, dict], nodes: dict[str, dict]) -> dict[str, dict]:
    """W1.87: agreed lines plain code sends to the verifier all the same. {ref: {why: [...], with: [refs]}}.
    general_vs_specific: two lines sharing item words (2, or all of the shorter's) on a general node and a specific
    node of one family (int_door.general_nr and int_door.room_pair_fd30). mixed_sub_elements: one node fed by lines
    of 2+ firm NRM 1 sub-elements (x.y.z, the judge's code)."""
    from evals.judge_flow import sub_code
    from evals.dictionary import general_node
    placed = {r: a for r, a in agreed.items() if a.get("outcome") == "node" and r in lines}
    out: dict[str, dict] = {}

    def mark(r: str, why: str, other: str) -> None:
        e = out.setdefault(r, {"why": [], "with": []})
        if why not in e["why"]:
            e["why"].append(why)
        if other not in e["with"]:
            e["with"].append(other)
    refs = sorted(placed)
    iw = {r: item_words(lines[r].get("description")) for r in refs}
    for i, r1 in enumerate(refs):
        for r2 in refs[i + 1:]:
            n1, n2 = placed[r1]["node"], placed[r2]["node"]
            if n1 == n2 or _family(n1) != _family(n2) or general_node(n1) == general_node(n2):
                continue
            share = iw[r1] & iw[r2]
            if share and len(share) >= min(2, len(iw[r1]), len(iw[r2])):
                mark(r1, "general_vs_specific", r2)
                mark(r2, "general_vs_specific", r1)
    by_node: dict[str, list[str]] = {}
    for r in refs:
        by_node.setdefault(placed[r]["node"], []).append(r)
    for rs in by_node.values():
        subs = {r: sub_code(lines[r].get("code")) for r in rs}
        if len({s for s in subs.values() if s}) > 1:
            for r in rs:
                for o in rs:
                    if o != r:
                        mark(r, "mixed_sub_elements", o)
    for e in out.values():
        e["why"] = [w for w in WHY if w in e["why"]]
        e["with"] = sorted(e["with"])
    return out


def diff(r1: dict, r2: dict, lines: list[dict] | None = None, nodes: dict[str, dict] | None = None) -> dict:
    """Per firm line: agreed (both runs place it the same) or disputed (both answers kept). With the job's lines and
    nodes, the plain checks (W1.87) move agreed lines to disputed, with `why` and `with` (the lines it goes with)."""
    a1, a2 = r1["answers"], r2["answers"]
    if set(a1) != set(a2):
        raise NotExpectedSet(f"run 1 and run 2 answer different lines: {sorted(set(a1) ^ set(a2))[:10]}")
    agreed = {r: a1[r] for r in sorted(a1) if _same(a1[r], a2[r])}
    disputed = {r: {"run1": a1[r], "run2": a2[r]} for r in sorted(a1) if r not in agreed}
    checked = 0
    if lines is not None and nodes is not None:
        flags = plain_checks(agreed, {f["ref"]: f for f in lines}, nodes)
        for r, e in sorted(flags.items()):
            disputed[r] = {"run1": agreed.pop(r), "run2": a2[r]} | e
        checked = len(flags)
        disputed = dict(sorted(disputed.items()))
    counts = {"lines": len(a1), "agreed": len(agreed), "disputed": len(disputed)}
    return {"schema": SCHEMA, "agreed": agreed, "disputed": disputed,
            "counts": counts | ({"by_check": checked} if lines is not None and nodes is not None else {})}


# -------------------------------------------------------------------------------------------------------- verify
def cited_pages(tag: dict | None) -> list[str]:
    """The pages the line check (drawn-tags.json) read for a line: its page, its find, the pages it searched."""
    t = tag or {}
    out = [t.get("page"), (t.get("found") or {}).get("page")]
    s = t.get("searched")
    out += s if isinstance(s, list) else [x.strip() for x in s.split(",")] if isinstance(s, str) else []
    return [p for p in dict.fromkeys(out) if isinstance(p, str) and p][:PAGES_PER_LINE]


def verify_nodes(disputed: dict, nodes: dict[str, dict]) -> dict[str, dict]:
    """The nodes the verifier sees: every node of the elements (x.y.z) either run named."""
    els = {nodes[d[k]["node"]]["element"] for d in disputed.values() for k in ("run1", "run2")
           if d[k].get("node") in nodes}
    out = {k: n for k, n in nodes.items() if n.get("element") in els}
    kept = {n["twin_of"] for n in out.values() if n.get("twin_of")}           # a twin's kept node, in any element
    return out | {k: nodes[k] for k in kept if k in nodes}


def render_verify(disputed: dict, lines: dict[str, dict], nodes: dict[str, dict], buildings: list[dict],
                  storeys: list[str], pages: dict[str, str], job: str, prompt: Path = VERIFY) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    view = [line_view(lines[r]) | {"run1": d["run1"], "run2": d["run2"]}
            | ({"why": d["why"], "with": d["with"]} if d.get("why") else {}) for r, d in disputed.items()]
    pg = "\n\n".join(f"### Page {ref}\n{text}" for ref, text in pages.items()) or "(no page readings)"
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}\n\n## Buildings\n```json\n{j(buildings)}\n```\n\n"
            f"## Storeys\n```json\n{j(storeys)}\n```\n\n## Nodes\n```json\n{j(node_rows(nodes, _marks(prompt)))}\n```\n\n"
            f"## Disputed lines\n```json\n{j(view)}\n```\n\n## Pages\n\n{pg}\n")


def check_verify(answers: list[dict], refs: list[str], nodes: dict[str, dict], bids: set[str], storeys: list[str],
                 shown: set[str], known: set[str] | None = None) -> list[str]:
    errs, seen = [], set()
    for a in answers:
        r = a.get("ref")
        if r not in refs:
            errs.append(f"{r}: not a disputed line of this batch")
            continue
        if r in seen:
            errs.append(f"{r}: answered twice; give one answer")
        seen.add(r)
        if a.get("pick") not in PICKS:
            errs.append(f"{r}: pick must be one of {list(PICKS)}")
        if a.get("pick") == "other":
            errs += check_placement(a, nodes, bids, storeys, known)
        if a.get("page") not in shown:
            errs.append(f"{r}: page {a.get('page')!r} is not one of the pages given ({sorted(shown)})")
        if not str(a.get("saw") or "").strip():
            errs.append(f"{r}: say in `saw` what the page shows")
        fv = a.get("firm_vs_drawing")
        if fv not in (None, {}):
            if not isinstance(fv, dict) or not isinstance(fv.get("value"), (int, float)) \
                    or isinstance(fv.get("value"), bool) or fv.get("page") not in shown \
                    or not str(fv.get("saw") or "").strip():
                errs.append(f"{r}: firm_vs_drawing needs a number `value`, `unit`, a `page` given, and `saw`")
    errs += [f"{r}: no answer" for r in refs if r not in seen]
    return errs


def verify(model, d: dict, lines: dict[str, dict], nodes: dict[str, dict], buildings: list[dict],
           storeys: list[str], tags: dict, read, job: str, prompt: Path = VERIFY,
           batch: int = VERIFY_BATCH) -> dict:
    """The disputed lines, in batches, each with the pages the line check cited for them. `read(ref) -> text`
    (a scan transcript). {ref: verdict}."""
    from ai.tasks import run_task
    bids = {b["id"] for b in buildings}
    known = set(lines)
    disputed = d["disputed"]
    # the lines one plain check joined go in one batch where they fit: ordered by the first ref of their cluster
    refs = sorted(disputed, key=lambda r: (min([r] + (disputed[r].get("with") or [])), r))
    out = {}
    for i in range(0, len(refs), batch):
        part = {r: disputed[r] for r in refs[i:i + batch]}
        want = list(dict.fromkeys(p for r in part for p in cited_pages(tags.get(r))))
        pages = {}
        for p in want:
            try:
                pages[p] = read(p)[:PAGE_CHARS]
            except FileNotFoundError:
                continue
        vn = verify_nodes(part, nodes)
        p = render_verify(part, lines, vn, buildings, storeys, pages, job, prompt)
        got = run_task(model, f"{job} expected set: verify", p, _answers,
                       lambda v, rs=list(part), sh=set(pages): check_verify(v, rs, nodes, bids, storeys, sh, known))
        for a in got:
            pick = a["pick"]
            final = clean(a, nodes) if pick == "other" else part[a["ref"]][pick]
            fv = a.get("firm_vs_drawing") or None
            out[a["ref"]] = {"pick": pick, "final": final, "page": a.get("page"), "saw": a.get("saw"),
                             "firm_vs_drawing": fv}
    return {"schema": SCHEMA, "job": job, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")), "verdicts": out}


# ------------------------------------------------------------------------------------------------------- measure
def dims_needed(firm_unit: str | None, node_unit: str | None) -> int:
    """How many dimensions convert the firm unit to the node's: 1 (CONVERT), 2 (CONVERT2), else 0 (cannot)."""
    k = (unit(firm_unit), unit(node_unit))
    return 1 if k in CONVERT else 2 if k in CONVERT2 else 0


def final_placements(lines: list[dict], d: dict, ver: dict | None) -> dict[str, tuple[dict, str]]:
    """{ref: (placement, 'agreed' | 'verified')}: the agreed answer, or the verifier's."""
    verdicts = (ver or {}).get("verdicts") or {}
    out = {}
    for f in lines:
        r = f["ref"]
        if r in d["agreed"]:
            out[r] = (d["agreed"][r], "agreed")
        elif r in verdicts:
            out[r] = (verdicts[r]["final"], "verified")
    return out


def to_measure(lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict]) -> dict[str, dict]:
    """The lines whose unit differs from their node's, that a dimension could convert, and whose text prints none
    (or not the one given): {ref: {node, firm_unit, node_unit, need}}. These are measured from the drawings."""
    by_ref = {f["ref"]: f for f in lines}
    out = {}
    for r, (a, _) in final_placements(lines, d, ver).items():
        if a.get("outcome") != "node" or a.get("node") not in nodes:
            continue
        n = nodes[a["node"]]
        need = dims_needed(by_ref[r].get("unit"), n.get("unit"))
        if need and quantity_of(by_ref[r], a, n)[1] == "unit_differs":
            out[r] = {"node": a["node"], "firm_unit": unit(by_ref[r].get("unit")), "node_unit": unit(n.get("unit")),
                      "need": need}
    return out


def measure_pages(tag: dict | None, index: dict[str, str]) -> list[str]:
    """The pages the line check cited, then the job's section, elevation and detail pages (index: ref -> 'kind |
    title | shows'), at most PAGES_PER_MEASURE."""
    kinds = [r for r, k in index.items() if str(k).split("|", 1)[0].strip().lower() in MEASURE_KINDS]
    return list(dict.fromkeys(cited_pages(tag) + kinds))[:PAGES_PER_MEASURE]


def render_measure(items: dict[str, dict], lines: dict[str, dict], nodes: dict[str, dict], pages: dict[str, str],
                   job: str, run: int, prompt: Path = MEASURE) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    view = [line_view(lines[r]) | {"node": it["node"], "node_what": nodes[it["node"]].get("what"),
                                   "node_unit": it["node_unit"], "need": it["need"]} for r, it in items.items()]
    pg = "\n\n".join(f"### Page {ref}\n{text}" for ref, text in pages.items()) or "(no page readings)"
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}, run {run}\n\n## Lines to measure\n```json\n"
            f"{j(view)}\n```\n\n## Pages\n\n{pg}\n")


def _positive(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0


def check_measure(answers: list[dict], items: dict[str, dict], shown: set[str]) -> list[str]:
    errs, seen = [], set()
    for a in answers:
        r = a.get("ref")
        if r not in items:
            errs.append(f"{r}: not a line of this batch")
            continue
        if r in seen:
            errs.append(f"{r}: answered twice; give one answer")
        seen.add(r)
        if not str(a.get("saw") or "").strip():
            errs.append(f"{r}: say in `saw` what you measured, or what the pages show instead")
        if a.get("none") is True:
            continue
        vals, need = a.get("values"), items[r]["need"]
        if not isinstance(vals, list) or len(vals) != need or not all(_positive(v) for v in vals):
            errs.append(f"{r}: `values` must be {need} positive number(s) in metres, or `none`: true")
        if a.get("page") not in shown:
            errs.append(f"{r}: page {a.get('page')!r} is not one of the pages given ({sorted(shown)})")
    errs += [f"{r}: no answer" for r in items if r not in seen]
    return errs


def measure(model, lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict], tags: dict,
            index: dict[str, str], read, job: str, run: int, prompt: Path = MEASURE,
            batch: int = MEASURE_BATCH) -> dict:
    """One measuring run (run 1 or 2, independent: the prompt names the run). {ref: {values | None, page, saw}}."""
    from ai.tasks import run_task
    items = to_measure(lines, d, ver, nodes)
    by_ref = {f["ref"]: f for f in lines}
    refs = sorted(items)
    out = {}
    for i in range(0, len(refs), batch):
        part = {r: items[r] for r in refs[i:i + batch]}
        pages = {}
        for pr in dict.fromkeys(p for r in part for p in measure_pages(tags.get(r), index)):
            try:
                pages[pr] = read(pr)[:PAGE_CHARS]
            except FileNotFoundError:
                continue
        p = render_measure(part, by_ref, nodes, pages, job, run, prompt)
        got = run_task(model, f"{job} expected set: measure run {run}", p, _answers,
                       lambda v, it=part, sh=set(pages): check_measure(v, it, sh))
        for a in got:
            none = a.get("none") is True
            out[a["ref"]] = {"values": None if none else [float(x) for x in a["values"]],
                             "page": None if none else a.get("page"), "saw": a.get("saw")}
    return {"schema": SCHEMA, "job": job, "run": run, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")), "items": items, "answers": out}


def measured(ref: str, m1: dict | None, m2: dict | None) -> dict:
    """The two measuring runs of one line: status measured (factors within MEASURE_TOL: their mean is used),
    measured_differs (apart, or one run found none: unscored until Florin picks) or not_on_drawings (neither found
    the dimension: unit_differs, flagged)."""
    def factor(m):
        if not m or not m.get("values"):
            return None
        v = 1.0
        for x in m["values"]:
            v *= x
        return v
    f1, f2 = factor(m1), factor(m2)
    row = {"ref": ref, "run1": m1, "run2": m2, "factor": None}
    if f1 is None and f2 is None:
        return row | {"status": "not_on_drawings"}
    if f1 is None or f2 is None or abs(f1 / f2 - 1) > MEASURE_TOL:
        return row | {"status": "measured_differs"}
    return row | {"status": "measured", "factor": (f1 + f2) / 2}


# --------------------------------------------------------------------------------------------------------- count
def to_count(lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict]) -> dict[str, dict]:
    """The lines placed on a point node (the dictionary lists its `split_kinds`) in its own unit: {ref: {node, kinds,
    building, storey, firm_qty}}. Their kinds are counted on the drawings (W1.99, ADR 0088)."""
    by_ref = {f["ref"]: f for f in lines}
    out = {}
    for r, (a, _) in final_placements(lines, d, ver).items():
        n = nodes.get(a.get("node")) if a.get("outcome") == "node" else None
        kinds = [k for k in (n or {}).get("split_kinds") or [] if k in nodes]
        if not kinds or unit(by_ref[r].get("unit")) != unit(n.get("unit")):
            continue
        out[r] = {"node": a["node"], "kinds": kinds, "building": a["building"], "storey": a.get("storey"),
                  "firm_qty": by_ref[r].get("quantity")}
    return out


def count_pages(tag: dict | None, symbol_pages: list[str]) -> list[str]:
    """The pages the line check cited, then the pages the scan counted symbols on, at most PAGES_PER_COUNT."""
    return list(dict.fromkeys(cited_pages(tag) + list(symbol_pages)))[:PAGES_PER_COUNT]


def render_count(items: dict[str, dict], lines: dict[str, dict], nodes: dict[str, dict], pages: dict[str, str],
                 job: str, run: int, prompt: Path = COUNT) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    view = [line_view(lines[r]) | {"node": it["node"], "node_what": nodes[it["node"]].get("what"),
                                   "building": it["building"],
                                   "kinds": [[k, nodes[k].get("what")] for k in it["kinds"]]} for r, it in items.items()]
    pg = "\n\n".join(f"### Page {ref}\n{text}" for ref, text in pages.items()) or "(no page readings)"
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}, run {run}\n\n## Lines to count\n```json\n"
            f"{j(view)}\n```\n\n## Pages\n\n{pg}\n")


def _whole(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def check_count(answers: list[dict], items: dict[str, dict], shown: set[str]) -> list[str]:
    errs, seen = [], set()
    for a in answers:
        r = a.get("ref")
        if r not in items:
            errs.append(f"{r}: not a line of this batch")
            continue
        if r in seen:
            errs.append(f"{r}: answered twice; give one answer")
        seen.add(r)
        if not str(a.get("saw") or "").strip() and a.get("none") is True:
            errs.append(f"{r}: say in `saw` what the pages show instead")
        if a.get("none") is True:
            continue
        ks = a.get("kinds")
        if not isinstance(ks, list) or not ks or not all(isinstance(k, dict) for k in ks):
            errs.append(f"{r}: give `kinds` (one per kind the drawings show), or `none`: true")
            continue
        named = [k.get("node") for k in ks]
        if len(set(named)) != len(named):
            errs.append(f"{r}: a kind is given twice; give each kind once")
        for k in ks:
            n = k.get("node")
            if n not in items[r]["kinds"]:
                errs.append(f"{r}: kind {n!r} is not one of the line's kinds {items[r]['kinds']}")
                continue
            if not _whole(k.get("count")):
                errs.append(f"{r}: {n}: `count` must be a whole number")
                continue
            pgs = k.get("pages")
            if not isinstance(pgs, list) or not pgs or not all(isinstance(x, dict) for x in pgs):
                errs.append(f"{r}: {n}: give `pages`, a list of {{page, count}}")
                continue
            bad = [x.get("page") for x in pgs if x.get("page") not in shown]
            if bad:
                errs.append(f"{r}: {n}: pages {bad} are not among the pages given ({sorted(shown)})")
            if not all(_whole(x.get("count")) for x in pgs) or sum(x.get("count") or 0 for x in pgs
                                                                     if _whole(x.get("count"))) != k["count"]:
                errs.append(f"{r}: {n}: the page counts must be whole numbers adding up to `count`")
            if not str(k.get("saw") or "").strip():
                errs.append(f"{r}: {n}: say in `saw` the legend symbol and where you counted it")
    errs += [f"{r}: no answer" for r in items if r not in seen]
    return errs


def count(model, lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict], tags: dict,
          symbol_pages: list[str], read, job: str, run: int, prompt: Path = COUNT, batch: int = COUNT_BATCH) -> dict:
    """One counting run (run 1 or 2, independent: the prompt names the run). {ref: {kinds: {node: {count, pages,
    saw}} | None, saw}}."""
    from ai.tasks import run_task
    items = to_count(lines, d, ver, nodes)
    by_ref = {f["ref"]: f for f in lines}
    refs = sorted(items)
    out = {}
    for i in range(0, len(refs), batch):
        part = {r: items[r] for r in refs[i:i + batch]}
        pages = {}
        for pr in dict.fromkeys(p for r in part for p in count_pages(tags.get(r), symbol_pages)):
            try:
                pages[pr] = read(pr)
            except FileNotFoundError:
                continue
        p = render_count(part, by_ref, nodes, pages, job, run, prompt)
        got = run_task(model, f"{job} expected set: count run {run}", p, _answers,
                       lambda v, it=part, sh=set(pages): check_count(v, it, sh))
        for a in got:
            if a.get("none") is True:
                out[a["ref"]] = {"kinds": None, "saw": a.get("saw")}
                continue
            out[a["ref"]] = {"kinds": {k["node"]: {"count": k["count"], "pages": k["pages"], "saw": k.get("saw")}
                                       for k in a["kinds"]}, "saw": a.get("saw")}
    return {"schema": SCHEMA, "job": job, "run": run, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")), "items": items, "answers": out}


def counted(ref: str, item: dict, c1: dict | None, c2: dict | None) -> dict:
    """The two counting runs of one line priced per point:
    - no_kinds: neither run saw any kind on the drawings: the line stays on its point node, as the firm counts it;
    - count_differs: a kind one run saw and the other did not, or two counts more than COUNT_TOL apart: not scored
      until Florin picks;
    - split: the kinds' sum (each the mean of its two counts) within SPLIT_TOL of the firm's total: one expected
      line per kind, `split_from` the firm line, scored per kind;
    - split_differs: the sum further from the firm's total: not scored, flagged for Florin."""
    k1, k2 = (c1 or {}).get("kinds") or {}, (c2 or {}).get("kinds") or {}
    row = {"ref": ref, "node": item["node"], "firm_qty": item["firm_qty"], "run1": c1, "run2": c2, "kinds": {},
           "sum": None}
    if not k1 and not k2:
        return row | {"status": "no_kinds"}
    kinds = {}
    for k in sorted(set(k1) | set(k2)):
        a, b = (k1.get(k) or {}).get("count"), (k2.get(k) or {}).get("count")
        if a is None or b is None or (a or b) and abs(a - b) > COUNT_TOL * max(a, b) + 1e-9:
            return row | {"status": "count_differs", "differs": k}
        if a or b:
            kinds[k] = (a + b) / 2
    total = sum(kinds.values())
    fq = item["firm_qty"]
    ok = isinstance(fq, (int, float)) and not isinstance(fq, bool) and fq > 0 and abs(total / fq - 1) <= SPLIT_TOL + 1e-9
    return row | {"kinds": kinds, "sum": total, "status": "split" if ok else "split_differs"}


# ----------------------------------------------------------------------------------------------------------- sum
def dimension_m(text: str | None) -> float | None:
    """'150mm' -> 0.15, '2.4 m' -> 2.4, '30 cm' -> 0.3; anything else None."""
    m = DIM.match(str(text or ""))
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    return v / {"mm": 1000.0, "cm": 100.0, "m": 1.0}[u] or None


def dimensions_m(dim) -> list[float] | None:
    """One or two dimensions in metres: '150mm' -> [0.15]; '600 x 225mm' -> [0.6, 0.225] (the unit printed once,
    after the second, counts for both); ['600mm', '225mm'] -> [0.6, 0.225]. Anything else None."""
    if isinstance(dim, list):
        vals = [dimension_m(x) for x in dim]
        return vals if 1 <= len(vals) <= 2 and all(v is not None for v in vals) else None
    one = dimension_m(dim)
    if one is not None:
        return [one]
    m = DIM2.match(str(dim or ""))
    if not m:
        return None
    to_m = {"mm": 1000.0, "cm": 100.0, "m": 1.0}
    u1, u2 = (m.group(2) or m.group(4)).lower(), m.group(4).lower()
    a, b = float(m.group(1)) / to_m[u1], float(m.group(3)) / to_m[u2]
    return [a, b] if a and b else None


def _squash(text: str | None) -> str:
    return re.sub(r"\s+", "", str(text or "").lower()).replace("×", "x")


def _printed(dim, text: str | None) -> bool:
    """Every dimension given is in the line's own text, character for character (spaces aside)."""
    parts = dim if isinstance(dim, list) else [dim]
    return all(_squash(x) and _squash(x) in _squash(text) for x in parts)


def quantity_of(f: dict, a: dict, node: dict) -> tuple[float | None, str | None, str | None]:
    """(quantity in the node's unit, why not scored, how converted). Never a guess: a unit that differs converts
    only by dimensions printed in the line's own text: one (CONVERT) or two (CONVERT2, W1.87), else unit_differs."""
    q = f.get("quantity")
    if not isinstance(q, (int, float)) or isinstance(q, bool):
        return None, "no_quantity", None
    fu, nu = unit(f.get("unit")), unit(node.get("unit"))
    if fu == nu:
        return float(q), None, None
    dim = a.get("dimension")
    vals = dimensions_m(dim)
    op = (CONVERT if len(vals) == 1 else CONVERT2).get((fu, nu)) if vals else None
    if op is None or not _printed(dim, f.get("description")):
        return None, "unit_differs", None
    v = 1.0
    for x in vals:
        v *= x
    shown = " x ".join(dim) if isinstance(dim, list) else dim
    return (float(q) * v if op == "*" else float(q) / v), None, f"{fu} {op} {shown} = {nu}"


def _pairs(entries: dict[str, dict], key: str, order: dict[str, int]) -> list[tuple[str, str]]:
    """(first, later) by take-off order, for each line whose `key` (part_of, alternative_of) names another placed line."""
    out = []
    for r, e in entries.items():
        o = e["a"].get(key)
        if o and o != r and o in entries:
            out.append(tuple(sorted((r, o), key=order.get)))
    return sorted(set(out), key=lambda p: (order[p[0]], order[p[1]]))


def build_expected(lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict], job: str,
                   meas: tuple[dict, dict] | None = None, counts: tuple[dict, dict] | None = None) -> dict:
    """Every firm line's final placement (agreed, or the verifier's), summed per node + building + storey.

    W1.87: two options for one area (alternative_of): the first line kept, the other not scored, flagged
    `alternative`. Lines of one item (part_of; or one placement whose words differ only by supply / fix / install /
    labour / material): the quantity once, of the first line; another quantity in a later part is flagged
    `split_differs`, never added. A unit no printed dimension converts: the two measuring runs (`meas`, rule 7)
    convert it when they agree within 5% (`measured`); else not scored, flagged `measured_differs` or, when neither
    run found the dimension on the drawings, `unit_differs`.

    W1.99 (ADR 0088): no line on a twin node (the dictionary's `twin_of`): refused. A line priced per point (a node
    with `split_kinds`) is split into the kinds the two counting runs (`counts`) saw on the drawings, when they agree
    and their sum is within 10% of the firm's total; see `counted`."""
    verdicts = (ver or {}).get("verdicts") or {}
    miss = sorted(set(d["disputed"]) - set(verdicts))
    if miss:
        raise NotExpectedSet(f"{job}: {len(miss)} disputed lines not verified yet ({miss[:5]}); run verify")
    twins = sorted(r for r, (a, _) in final_placements(lines, d, ver).items()
                   if a.get("outcome") == "node" and (nodes.get(a.get("node")) or {}).get("twin_of"))
    if twins:
        raise NotExpectedSet(f"{job}: {len(twins)} lines sit on a twin node ({twins[:5]}); the dictionary keeps one "
                             f"node per item (twin_of): rewrite or verify again")
    cneed = to_count(lines, d, ver, nodes)
    if cneed:
        if counts is None:
            raise NotExpectedSet(f"{job}: {len(cneed)} lines are priced per point ({sorted(cneed)[:5]}); their kinds "
                                 f"are counted on the drawings: run count --run 1 and --run 2")
        for k, c in enumerate(counts, 1):
            if (c or {}).get("items") != cneed:
                raise NotExpectedSet(f"{job}: count run {k} was made for other lines or nodes than the placements "
                                     f"now need; count again")
            gap = sorted(set(cneed) - set((c or {}).get("answers") or {}))
            if gap:
                raise NotExpectedSet(f"{job}: count run {k} has no answer for {len(gap)} lines ({gap[:5]}); "
                                     f"count again")
    crows = {r: counted(r, cneed[r], counts[0]["answers"][r], counts[1]["answers"][r]) for r in sorted(cneed)} \
        if cneed else {}
    need = to_measure(lines, d, ver, nodes)
    if need:
        if meas is None:
            raise NotExpectedSet(f"{job}: {len(need)} lines need a dimension measured from the drawings "
                                 f"({sorted(need)[:5]}); run measure --run 1 and --run 2")
        for k, m in enumerate(meas, 1):
            if (m or {}).get("items") != need:
                raise NotExpectedSet(f"{job}: measure run {k} was made for other lines or nodes than the placements "
                                     f"now need; measure again")
            gap = sorted(set(need) - set((m or {}).get("answers") or {}))
            if gap:
                raise NotExpectedSet(f"{job}: measure run {k} has no answer for {len(gap)} lines ({gap[:5]}); "
                                     f"measure again")
    mrows = {r: measured(r, meas[0]["answers"][r], meas[1]["answers"][r]) for r in sorted(need)} if need else {}
    by_ref = {f["ref"]: f for f in lines}
    order = {f["ref"]: i for i, f in enumerate(lines)}
    if set(by_ref) != set(d["agreed"]) | set(d["disputed"]):
        raise NotExpectedSet(f"{job}: the rewrite runs do not cover exactly the drawings-only firm lines; rewrite again")
    groups: dict[tuple, dict] = {}
    not_scored, flags, review = [], [], []
    entries: dict[str, dict] = {}
    for ref in sorted(by_ref, key=order.get):
        f = by_ref[ref]
        how = "agreed" if ref in d["agreed"] else "verified"
        a = d["agreed"][ref] if how == "agreed" else verdicts[ref]["final"]
        v = verdicts.get(ref) or {}
        if v.get("firm_vs_drawing"):
            flags.append({"ref": ref, "firm_qty": f.get("quantity"), "firm_unit": f.get("unit")} | v["firm_vs_drawing"])
        if a["outcome"] == "no_node":
            not_scored.append({"ref": ref, "why": "no_node", "reason": a.get("reason"), "how": how})
            continue
        entries[ref] = {"a": a, "how": how, "v": v, "key": (a["node"], a["building"], a.get("storey"))}
    # two options for one area: keep the first, flag the other (never both)
    dropped: dict[str, str] = {}
    for first, later in _pairs(entries, "alternative_of", order):
        if first not in dropped and later not in dropped:
            dropped[later] = first
    # parts of one item: union by part_of, and by words within one placement
    head = {r: r for r in entries}

    def root(r: str) -> str:
        while head[r] != r:
            r = head[r]
        return r
    why_part: dict[str, str] = {}
    live = {r: e for r, e in entries.items() if r not in dropped}
    for first, later in _pairs(live, "part_of", order):
        a, b = sorted((root(first), root(later)), key=order.get)
        head[b] = a
        why_part.setdefault(later, "part_of")
    rs = sorted(live, key=order.get)
    for i, r1 in enumerate(rs):
        for r2 in rs[i + 1:]:
            if live[r1]["key"] == live[r2]["key"] and root(r1) != root(r2) and \
                    same_item_split(by_ref[r1].get("description"), by_ref[r2].get("description")):
                a, b = sorted((root(r1), root(r2)), key=order.get)
                head[b] = a
                why_part.setdefault(r2, "words")
    for ref in sorted(entries, key=order.get):
        e, f = entries[ref], by_ref[ref]
        a, how, v = e["a"], e["how"], e["v"]
        n = nodes[a["node"]]
        if ref in dropped:
            not_scored.append({"ref": ref, "why": "alternative", "of": dropped[ref], "node": a["node"], "how": how})
            review.append({"ref": ref, "flag": "alternative", "with": dropped[ref]})
            continue
        qty, why, conv = quantity_of(f, a, n)
        mr = mrows.get(ref)
        if why == "unit_differs" and mr:
            if mr["status"] == "measured":
                op = (CONVERT if need[ref]["need"] == 1 else CONVERT2)[(need[ref]["firm_unit"], need[ref]["node_unit"])]
                qty = float(f["quantity"]) * mr["factor"] if op == "*" else float(f["quantity"]) / mr["factor"]
                why = None
                conv = (f"measured {need[ref]['firm_unit']} {op} {round(mr['factor'], 4)} m "
                        f"({mr['run1']['page']}: {mr['run1']['values']}; {mr['run2']['page']}: {mr['run2']['values']}) "
                        f"= {need[ref]['node_unit']}")
            else:
                why = "measured_differs" if mr["status"] == "measured_differs" else "unit_differs"
                review.append({"ref": ref, "flag": mr["status"], "with": "-"})
        if why:
            not_scored.append({"ref": ref, "why": why, "node": a["node"], "firm_unit": f.get("unit"),
                               "node_unit": n.get("unit"), "how": how})
            continue
        cr = crows.get(ref)
        if cr:
            alone = all(root(o) != root(ref) for o in entries if o != ref and o not in dropped)
            also = sorted(o for o in live if o != ref and live[o]["a"]["node"] in cneed[ref]["kinds"]
                          and live[o]["a"]["building"] == a["building"]) if cr["status"] == "split" else []
            if cr["status"] == "split" and alone and not also:
                for kn, kq in sorted(cr["kinds"].items()):
                    kk = (kn, a["building"], a.get("storey") if per_storey(nodes[kn]) else None)
                    g = groups.setdefault(kk, {"node": kn, "building": a["building"], "storey": kk[2],
                                               "unit": unit(nodes[kn].get("unit")), "quantity": 0.0, "from": [],
                                               "how": "agreed", "flags": []})
                    g["quantity"] += kq
                    g["from"].append(f"{ref}:{kn}")
                    g.setdefault("split_from", []).append(ref)
                    if how == "verified":
                        g["how"] = "verified"
                    g["flags"].append(f"{ref}: split from {a['node']} (firm {f.get('quantity')} per point; "
                                      f"kinds counted {round(cr['sum'], 3)})")
                e["in"] = True
                continue
            if cr["status"] in ("split_differs", "count_differs"):
                not_scored.append({"ref": ref, "why": cr["status"], "node": a["node"], "firm_unit": f.get("unit"),
                                   "node_unit": n.get("unit"), "how": how})
                review.append({"ref": ref, "flag": cr["status"], "with": "-"})
                continue
            if cr["status"] == "split":                        # kinds agree, but the line cannot be split alone
                cr["status"] = "kept_parts" if not alone else "kept_kind_also_priced"
                review.append({"ref": ref, "flag": cr["status"], "with": ", ".join(also) or "-"})
        e["qty"] = qty
        h = root(ref)
        first = next((r for r in sorted(entries, key=order.get) if root(r) == h and entries[r].get("in")), None)
        if first is not None and first != ref:                     # a later part of an item already counted
            g = groups[entries[first]["key"]]
            g["from"].append(ref)
            word = "part_of" if why_part.get(ref) == "part_of" else "supply / fix words"
            g["flags"].append(f"{ref}: part of {first} ({word})")
            if e["key"] != entries[first]["key"]:
                g["flags"].append(f"{ref}: part placed on {a['node']} {a['building']} {a.get('storey') or '-'}")
                review.append({"ref": ref, "flag": "part_elsewhere", "with": first})
            if abs(qty - entries[first]["qty"]) > 1e-9:
                g["flags"].append(f"{ref}: split_differs ({round(qty, 3)} vs {round(entries[first]['qty'], 3)} "
                                  f"of {first})")
                review.append({"ref": ref, "flag": "split_differs", "with": first})
            if how == "verified":
                g["how"] = "verified"
            continue
        e["in"] = True
        k = e["key"]
        g = groups.setdefault(k, {"node": a["node"], "building": a["building"], "storey": a.get("storey"),
                                  "unit": unit(n.get("unit")), "quantity": 0.0, "from": [], "how": "agreed",
                                  "flags": []})
        g["quantity"] += qty
        g["from"].append(ref)
        if how == "verified":
            g["how"] = "verified"
        if conv:
            g["flags"].append(f"{ref}: {conv}")
        if cr:
            g["flags"].append(f"{ref}: per point, {cr['status']}")
        if v.get("firm_vs_drawing"):
            g["flags"].append(f"{ref}: firm_vs_drawing")
        for alt, kept in dropped.items():
            if kept == ref:
                g["flags"].append(f"{alt}: alternative of {ref}, left out")
    out = []
    for i, k in enumerate(sorted(groups, key=lambda k: (k[0], k[1], k[2] or "")), 1):
        g = groups[k]
        out.append(g | {"id": f"X{i}", "quantity": round(g["quantity"], 3)})
    not_scored.sort(key=lambda x: order.get(x["ref"], 0))
    return {"schema": SCHEMA, "adr": ADR, "job": job, "lines": out, "not_scored": not_scored,
            "firm_vs_drawing": flags, "review": review, "measured": list(mrows.values()),
            "counted": list(crows.values()),
            "counts": {"firm_lines": len(by_ref), "expected_lines": len(out), "not_scored": len(not_scored),
                       "agreed": len(d["agreed"]), "disputed": len(d["disputed"]),
                       "alternatives": len(dropped), "parts": sum(1 for r in entries if root(r) != r),
                       "measured": sum(1 for x in mrows.values() if x["status"] == "measured"),
                       "split": sum(1 for x in crows.values() if x["status"] == "split")}}


def table(exp: dict) -> str:
    """The review table Florin approves (expected.md)."""
    c = exp["counts"]
    rows = [f"# Expected set {exp['job']} (ADR 0085)", "",
            f"Firm lines {c['firm_lines']}: agreed {c['agreed']}, disputed and verified {c['disputed']}. "
            f"Expected lines {c['expected_lines']}; not scored {c['not_scored']}.", "",
            "| Id | Node | Building | Storey | Unit | Quantity | Firm refs | How | Flags |",
            "|---|---|---|---|---|---|---|---|---|"]
    for x in exp["lines"]:
        rows.append(f"| {x['id']} | {x['node']} | {x['building']} | {x['storey'] or '-'} | {x['unit']} | "
                    f"{x['quantity']} | {', '.join(x['from'])} | {x['how']} | {'; '.join(x['flags']) or '-'} |")
    rows += ["", "## Not scored", "", "| Ref | Why | Of | Node | Firm unit | Node unit | Reason | How |",
             "|---|---|---|---|---|---|---|---|"]
    for x in exp["not_scored"]:
        rows.append(f"| {x['ref']} | {x['why']} | {x.get('of') or '-'} | {x.get('node') or '-'} | "
                    f"{x.get('firm_unit') or '-'} | {x.get('node_unit') or '-'} | {x.get('reason') or '-'} | {x['how']} |")
    rows += ["", "## For Florin: alternatives, split quantities (W1.87)", "", "| Ref | Flag | With |", "|---|---|---|"]
    for x in exp.get("review") or []:
        rows.append(f"| {x['ref']} | {x['flag']} | {x['with']} |")
    rows += ["", "## Measured from the drawings (W1.87 rule 7: twice, within 5%)", "",
             "| Ref | Status | Run 1 page | Run 1 values (m) | Run 2 page | Run 2 values (m) | Factor used | Saw (run 1) |",
             "|---|---|---|---|---|---|---|---|"]
    for x in exp.get("measured") or []:
        m1, m2 = x.get("run1") or {}, x.get("run2") or {}
        rows.append(f"| {x['ref']} | {x['status']} | {m1.get('page') or '-'} | {m1.get('values') or 'none'} | "
                    f"{m2.get('page') or '-'} | {m2.get('values') or 'none'} | "
                    f"{round(x['factor'], 4) if x.get('factor') else '-'} | {m1.get('saw') or '-'} |")
    rows += ["", "## Priced per point, kinds counted on the drawings (W1.99: twice, within 5%; sum within 10%)", "",
             "| Ref | Point node | Firm qty | Status | Kinds (mean of two counts) | Sum | Run 1 pages | Run 2 pages |",
             "|---|---|---|---|---|---|---|---|"]
    pages = lambda c: "; ".join(f"{k.split('.', 1)[-1]} " + ", ".join(f"{p['page']} {p['count']}" for p in v["pages"])
                                for k, v in sorted(((c or {}).get("kinds") or {}).items())) or "none"
    for x in exp.get("counted") or []:
        ks = ", ".join(f"{k} {round(v, 3)}" for k, v in sorted(x["kinds"].items())) or "-"
        rows.append(f"| {x['ref']} | {x['node']} | {x['firm_qty']} | {x['status']} | {ks} | "
                    f"{round(x['sum'], 3) if x.get('sum') is not None else '-'} | {pages(x['run1'])} | "
                    f"{pages(x['run2'])} |")
    rows += ["", "## Firm vs drawing (flags for Florin; the firm quantity is kept)", "",
             "| Ref | Firm qty | Firm unit | Drawing value | Unit | Page | Saw |", "|---|---|---|---|---|---|---|"]
    for x in exp["firm_vs_drawing"]:
        rows.append(f"| {x['ref']} | {x.get('firm_qty')} | {x.get('firm_unit')} | {x.get('value')} | "
                    f"{x.get('unit')} | {x.get('page')} | {x.get('saw')} |")
    return "\n".join(rows) + "\n"


def save_expected(out: Path, golden: Path, job: str, exp: dict, inputs: dict) -> Path:
    """Write expected.json and expected.md, and the job's row in the marker, not approved."""
    jd = Path(out) / job
    exp = exp | {"inputs": inputs}
    _write(jd / EXPECTED, exp)
    (jd / TABLE).write_text(table(exp), encoding="utf-8")
    mp = Path(out) / MARKER
    m = _read(mp) or {"adr": ADR, "schema": SCHEMA, "jobs": {}}
    m["jobs"][job] = {"expected_sha256": _sha(jd / EXPECTED), "drawn_takeoff_sha256": drawn_sha(golden, job),
                      "drawn_set": Path(golden).name, "approved": None}
    _write(mp, m)
    return jd / EXPECTED


def approve(out: Path, job: str, by: str) -> dict:
    """Florin read the job's expected.md: the expected set may count for this job."""
    mp = Path(out) / MARKER
    m = _read(mp)
    if not m or job not in (m.get("jobs") or {}):
        raise NotExpectedSet(f"{job}: no expected set built in {Path(out).name}; run sum first")
    j = m["jobs"][job]
    if _sha(Path(out) / job / EXPECTED) != j["expected_sha256"]:
        raise NotExpectedSet(f"{job}: expected.json changed since it was built; build it again")
    j["approved"] = {"by": by, "expected_sha256": j["expected_sha256"]}
    _write(mp, m)
    return m


def require(out: Path | str | None, golden: Path | None, job: str) -> dict:
    """The approved expected set of this job, or NotExpectedSet. Refuses an unapproved job, an expected.json
    changed since its approval, and one built from a drawings-only take-off that has changed. `out`: a local folder,
    an s3:// folder (copied first), or None: the calibrated take-offs (evals.s3paths.CALIBRATED, data-map.md).

    golden None: the everyday level (W1.196, design evals.md "Who reads what"). An everyday session has no
    drawings-only set (it holds firm lines), so only the check against it (staleness) is not made; approval, the
    hash and the key's own checks still are. A scope-basis key (ADR 0108) cannot be proven without it: refused."""
    from evals import s3paths
    out = s3paths.local_dir(out)
    m = _read(out / MARKER)
    if not m:
        raise NotExpectedSet(f"{out.name}: not an expected set (no {MARKER}); build it (python -m evals.expected_set)")
    j = (m.get("jobs") or {}).get(job)
    if j is None:
        raise NotExpectedSet(f"{job}: not in the expected set {out.name}")
    ap = j.get("approved") or {}
    if not ap or ap.get("expected_sha256") != j.get("expected_sha256"):
        raise NotExpectedSet(f"{job}: expected set not approved by Florin yet "
                             f"(python -m evals.expected_set approve --out {out.name} --job {job} --by ...)")
    p = out / job / EXPECTED
    if not p.exists() or _sha(p) != j["expected_sha256"]:
        raise NotExpectedSet(f"{job}: expected.json changed since it was approved; build and approve it again")
    key = _read(p)
    if j.get("basis") == "scope":                   # ADR 0108: no firm quantities; our full take-off, scope approved
        from evals import answer_key as AK
        if golden is None:
            raise NotExpectedSet(f"{job}: give the drawings-only set: a scope-basis key is checked against it, to "
                                 f"prove the job has no firm quantities (ADR 0108); answer-key builder only")
        dm = _read(Path(golden) / DS.MARKER)
        if dm and (not dm.get("jobs") or not dm.get("approved")
                   or dm["approved"].get("logs_sha256") != DS._logs_sha(Path(golden), dm)):
            raise NotExpectedSet(f"{job}: {Path(golden).name} is not an approved drawings-only set with jobs")
        if not dm:
            raise NotExpectedSet(f"{job}: give the drawings-only set ({Path(golden).name} has no {DS.MARKER}): a "
                                 f"scope-basis key is checked against it, to prove the job has no firm quantities")
        if job in (dm.get("jobs") or {}):
            raise NotExpectedSet(f"{job}: has firm quantities in {Path(golden).name}; a scope-basis key is only for "
                                 f"a job with none (ADR 0108)")
        problems = AK.check(key) + AK.check_scope(key, j)
        if problems:
            raise NotExpectedSet(f"{job}: answer key refused: {'; '.join(problems)}")
        return key
    if golden is not None:
        try:
            DS.require(golden, job)
        except DS.NotDrawnSet as e:
            raise NotExpectedSet(str(e)) from e
        if drawn_sha(golden, job) != j.get("drawn_takeoff_sha256"):
            raise NotExpectedSet(f"{job}: the drawings-only take-off changed since the expected set was built; "
                                 f"rewrite again")
    if key.get("schema") == "expected.v4":                  # W1.199 (ADR 0105, 0106): sources, evidence, gaps
        from evals import answer_key as AK
        problems = AK.check(key)
        if problems:
            raise NotExpectedSet(f"{job}: answer key refused: {'; '.join(problems)}")
    return key


# ----------------------------------------------------------------------------------------------------------- CLI
def symbol_pages(scan: Path) -> list[str]:
    """The pages the scan counted symbols on (ks-F-0xx/symbols/P0xx.json)."""
    return sorted(p.stem for p in (Path(scan) / "symbols").glob("*.json"))


def page_with_symbols(scan: Path, ref: str) -> str:
    """A page's reading, then the scan's legend and symbol counts of that page when it has them (W1.99)."""
    from evals import drawn_check as D
    text = D.reading(scan, ref)[:PAGE_CHARS]
    sp = Path(scan) / "symbols" / f"{ref}.json"
    sym = _read(sp)
    if sym:
        j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
        text += (f"\n\n#### Scan's symbol counts on {ref}\nLegend: {j(sym.get('legend') or [])}\n"
                 f"Per room: {j(sym.get('rooms') or [])}\nTotals: {j(sym.get('totals') or {})}\n"
                 f"Unsure: {j(sym.get('unsure') or [])}")
    return text


def _model(a):
    from ai import llm
    return llm.claude_model(a.model, a.budget, 1800, a.cache)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.expected_set", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("rewrite", "diff", "verify", "measure", "count", "sum", "approve"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True, type=Path, help="the expected set folder (outside the repo)")
        p.add_argument("--job", required=True)
        if name in ("rewrite", "diff", "verify", "measure", "count", "sum"):
            p.add_argument("--golden", required=True, type=Path, help="the approved drawings-only set")
        if name in ("rewrite", "verify", "measure", "count"):
            p.add_argument("--model", default="opus")
            p.add_argument("--budget", type=float, default=5.0)
            p.add_argument("--cache", type=Path, help="answer cache folder (opt-in)")
        if name == "rewrite":
            p.add_argument("--keyset", required=True, type=Path, help="a frozen keyset.json: the job's buildings")
        if name in ("rewrite", "measure", "count"):
            p.add_argument("--run", required=True, type=int, choices=(1, 2))
        if name in ("verify", "measure", "count"):
            p.add_argument("--extract", required=True, type=Path, help="folder holding ks-F-0xx scan outputs")
        if name == "approve":
            p.add_argument("--by", required=True, help="who read expected.md, and when")
    a = ap.parse_args(argv)
    from evals import dictionary as DI
    jd = a.out / a.job
    try:
        if a.cmd == "approve":
            approve(a.out, a.job, a.by)
            print(f"approved: {a.job} in {a.out.name}")
            return 0
        dic = DI.load()
        nodes = node_table(dic)
        lines = firm(a.golden, a.job)
        if a.cmd == "diff":
            r1, r2 = _read(jd / "rewrite-1.json"), _read(jd / "rewrite-2.json")
            if not r1 or not r2:
                raise NotExpectedSet(f"{a.job}: run rewrite --run 1 and --run 2 first")
            d = diff(r1, r2, lines, nodes)
            _write(jd / DIFF, d)
            print(f"{a.job}: {d['counts']}")
            return 0
        storeys = list(dic["enums"]["storeys"])
        if a.cmd == "rewrite":
            ks = json.loads(a.keyset.read_text(encoding="utf-8"))
            blds = buildings_of(ks)
            res = rewrite(_model(a), lines, nodes, blds, storeys, a.job, a.run)
            res |= {"buildings": blds, "drawn_takeoff_sha256": drawn_sha(a.golden, a.job)}
            _write(jd / f"rewrite-{a.run}.json", res)
            print(f"{a.job}: rewrite run {a.run}: {len(res['answers'])} lines")
            return 0
        d = _read(jd / DIFF)
        r1 = _read(jd / "rewrite-1.json") or {}
        if not d:
            raise NotExpectedSet(f"{a.job}: run diff first")
        if r1.get("drawn_takeoff_sha256") != drawn_sha(a.golden, a.job):
            raise NotExpectedSet(f"{a.job}: the drawings-only take-off changed since the rewrite; rewrite again")
        blds = r1.get("buildings") or []
        if a.cmd == "verify":
            from evals import drawn_check as D
            tags = _read(a.golden / a.job / DS.TAGS_FILE) or {}
            scan = a.extract / f"ks-{a.job}"
            v = verify(_model(a), d, {f["ref"]: f for f in lines}, nodes, blds, storeys, tags,
                       lambda r: D.reading(scan, r), a.job)
            _write(jd / VERIFIED, v)
            print(f"{a.job}: verified {len(v['verdicts'])} disputed lines")
            return 0
        ver = _read(jd / VERIFIED)
        if a.cmd == "measure":
            from evals import drawn_check as D
            tags = _read(a.golden / a.job / DS.TAGS_FILE) or {}
            scan = a.extract / f"ks-{a.job}"
            m = measure(_model(a), lines, d, ver, nodes, tags, D.page_index(scan), lambda r: D.reading(scan, r),
                        a.job, a.run)
            _write(jd / MEASURED.format(run=a.run), m)
            print(f"{a.job}: measure run {a.run}: {len(m['answers'])} lines")
            return 0
        if a.cmd == "count":
            from evals import drawn_check as D
            tags = _read(a.golden / a.job / DS.TAGS_FILE) or {}
            scan = a.extract / f"ks-{a.job}"
            c = count(_model(a), lines, d, ver, nodes, tags, symbol_pages(scan), lambda r: page_with_symbols(scan, r),
                      a.job, a.run)
            _write(jd / COUNTED.format(run=a.run), c)
            print(f"{a.job}: count run {a.run}: {len(c['answers'])} lines")
            return 0
        m1, m2 = _read(jd / MEASURED.format(run=1)), _read(jd / MEASURED.format(run=2))
        c1, c2 = _read(jd / COUNTED.format(run=1)), _read(jd / COUNTED.format(run=2))
        exp = build_expected(lines, d, ver, nodes, a.job, (m1, m2) if m1 and m2 else None,
                             (c1, c2) if c1 and c2 else None)
        exp["buildings"] = [b["id"] for b in blds]
        inputs = {k: (_sha(jd / f) if (jd / f).exists() else None)
                  for k, f in (("rewrite_1", "rewrite-1.json"), ("rewrite_2", "rewrite-2.json"), ("diff", DIFF),
                               ("verify", VERIFIED), ("measure_1", MEASURED.format(run=1)),
                               ("measure_2", MEASURED.format(run=2)), ("count_1", COUNTED.format(run=1)),
                               ("count_2", COUNTED.format(run=2)))}
        save_expected(a.out, a.golden, a.job, exp, inputs)
        print(table(exp))
        print(f"Not counted until Florin reads it: python -m evals.expected_set approve --out {a.out} "
              f"--job {a.job} --by ...")
        return 0
    except (NotExpectedSet, DS.NotDrawnSet) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    from ai.tasks import ModelAnswerError
    try:
        sys.exit(main())
    except ModelAnswerError as e:            # ADR 0064: the step fails, the error shown
        print(f"MODEL ANSWER ERROR: {e}", file=sys.stderr)
        sys.exit(3)
