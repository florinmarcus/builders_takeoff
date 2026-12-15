"""The expected set (W1.86, ADR 0085): the firm's drawings-only take-off rewritten ONCE in our terms. Laptop or cloud
session only: the expected set lives outside the repo, in its own folder beside the drawings-only set.

```
DRAWN/F-0xx (approved, ADR 0073) + dictionary nodes + the job's buildings (a frozen keyset.json)
  ─► rewrite --run 1   model, expected_rewrite.v1: per firm line node + building + storey [+ dimension] | no_node
  ─► rewrite --run 2   the same, independently (the prompt says "Run 2": no answer cache is shared)
  ─► diff              plain code, per firm line: agreed | disputed                         EXP/F-0xx/diff.json
  ─► verify            model, expected_verify.v1: disputed lines, both answers, the pages the line check cited
                       (scan transcripts): run1 | run2 | other, page and what it saw; firm_vs_drawing flags
  ─► sum               plain code: unit check (a printed dimension converts, else unit_differs), sum per
                       node + building + storey ─► EXP/F-0xx/expected.json + expected.md
  ─► approve           Florin reads expected.md: approver, date, file hash in EXP/expected-set.json
scorers: require(EXP, DRAWN, job) refuses an unapproved, changed or stale expected set
```

    python -m evals.expected_set rewrite --golden DRAWN --keyset KS.json --out EXP --job F-007 --run 1
    python -m evals.expected_set rewrite --golden DRAWN --keyset KS.json --out EXP --job F-007 --run 2
    python -m evals.expected_set diff    --out EXP --job F-007
    python -m evals.expected_set verify  --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007
    python -m evals.expected_set sum     --golden DRAWN --out EXP --job F-007
    python -m evals.expected_set approve --out EXP --job F-007 --by "Florin 16 Dec"

The model calls run through extract.tasks.run_task and `claude -p` in a Claude session (AGENTS.md rule 5). No firm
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
REWRITE, VERIFY = PROMPTS / "expected_rewrite.v1.md", PROMPTS / "expected_verify.v1.md"
MARKER, EXPECTED, TABLE, DIFF, VERIFIED = "expected-set.json", "expected.json", "expected.md", "diff.json", "verify.json"
SCHEMA, ADR = "expected.v1", "0085"
PER_STOREY = ("storey", "room")                 # node levels measured per storey (dictionary measured_at)
OUTCOMES = ("node", "no_node")
PICKS = ("run1", "run2", "other")
BATCH, VERIFY_BATCH, PAGES_PER_LINE, PAGE_CHARS = 60, 10, 4, 25000
# Units one printed dimension converts (firm unit, node unit): multiply (*) or divide (/) the firm quantity by it.
CONVERT = {("m3", "m2"): "/", ("m2", "m3"): "*", ("m2", "m"): "/", ("m", "m2"): "*"}
DIM = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*$", re.I)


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


def unit(u: str | None) -> str:
    from extract.dictbuild import unit as U
    return U(u)


# ----------------------------------------------------------------------------------------------------- the inputs
def node_table(dic: dict) -> dict[str, dict]:
    from extract import dictionary as DI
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
    try:
        DS.require(golden, job)
    except DS.NotDrawnSet as e:
        raise NotExpectedSet(str(e)) from e
    return J.firm_lines(golden, job)


def drawn_sha(golden: Path, job: str) -> str:
    m = _read(Path(golden) / DS.MARKER) or {}
    return ((m.get("jobs") or {}).get(job) or {}).get("takeoff_sha256") or ""


# ------------------------------------------------------------------------------------------------------- rewrite
def line_view(f: dict) -> dict:
    return {"ref": f["ref"], "section": f.get("section"), "text": " ".join(str(f.get("description") or "").split()),
            "unit": f.get("unit"), "qty": f.get("quantity")}


def node_rows(nodes: dict[str, dict]) -> list[list]:
    return [[k, n.get("unit"), n.get("measured_at"), n.get("what")] for k, n in sorted(nodes.items())]


def render_rewrite(lines: list[dict], nodes: dict[str, dict], buildings: list[dict], storeys: list[str], job: str,
                   run: int, prompt: Path = REWRITE) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}, run {run}\n\n## Buildings\n```json\n{j(buildings)}"
            f"\n```\n\n## Storeys\n```json\n{j(storeys)}\n```\n\n## Nodes\n```json\n{j(node_rows(nodes))}\n```\n\n"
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
    return {"outcome": "node", "node": a.get("node"), "building": a.get("building"), "storey": st or None,
            "dimension": (str(dim).strip() if dim not in (None, "") else None)}


def check_placement(a: dict, nodes: dict[str, dict], bids: set[str], storeys: list[str]) -> list[str]:
    """Errors of one placement (rewrite answer or a verifier's own answer)."""
    r = a.get("ref")
    if a.get("outcome") not in OUTCOMES:
        return [f"{r}: outcome must be one of {list(OUTCOMES)}"]
    if a["outcome"] == "no_node":
        return [] if str(a.get("reason") or "").strip() else [f"{r}: no_node needs a reason"]
    errs = []
    n = nodes.get(a.get("node"))
    if n is None:
        errs.append(f"{r}: node {a.get('node')!r} is not in the node list")
    if a.get("building") not in bids:
        errs.append(f"{r}: building {a.get('building')!r} is not one of {sorted(bids)}")
    if per_storey(n) and a.get("storey") not in storeys:
        errs.append(f"{r}: node {a.get('node')} is measured per storey: give a storey from {storeys}")
    if a.get("dimension") not in (None, "") and not isinstance(a.get("dimension"), str):
        errs.append(f"{r}: dimension must be the characters printed in the line's text, as a string")
    return errs


def check_rewrite(answers: list[dict], refs: list[str], nodes: dict[str, dict], bids: set[str],
                  storeys: list[str]) -> list[str]:
    errs, seen = [], {}
    for a in answers:
        seen[a.get("ref")] = seen.get(a.get("ref"), 0) + 1
        errs += check_placement(a, nodes, bids, storeys)
    errs += [f"{r}: no answer" for r in refs if r not in seen]
    errs += [f"{r}: answered {k} times; give one answer" for r, k in seen.items() if k > 1 and r in refs]
    errs += [f"{r}: not a firm line of this batch" for r in seen if r not in refs]
    return errs


def rewrite(model, lines: list[dict], nodes: dict[str, dict], buildings: list[dict], storeys: list[str], job: str,
            run: int, prompt: Path = REWRITE, batch: int = BATCH, workers: int = 4) -> dict:
    """One rewrite run: batches of firm lines, each one task (run_task, at most 2 fixes). {ref: placement}."""
    from extract.tasks import run_task
    bids = {b["id"] for b in buildings}
    chunks = [lines[i:i + batch] for i in range(0, len(lines), batch)]

    def one(chunk: list[dict]) -> list[dict]:
        refs = [f["ref"] for f in chunk]
        p = render_rewrite(chunk, nodes, buildings, storeys, job, run, prompt)
        return run_task(model, f"{job} expected set: rewrite run {run}", p, _answers,
                        lambda v: check_rewrite(v, refs, nodes, bids, storeys))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        got = [a for part in ex.map(one, chunks) for a in part]
    return {"schema": SCHEMA, "job": job, "run": run, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")),
            "answers": {a["ref"]: clean(a, nodes) for a in got}}


# ---------------------------------------------------------------------------------------------------------- diff
def _same(a: dict, b: dict) -> bool:
    if a["outcome"] == b["outcome"] == "no_node":
        return True
    keys = ("outcome", "node", "building", "storey", "dimension")
    return all(a.get(k) == b.get(k) for k in keys)


def diff(r1: dict, r2: dict) -> dict:
    """Per firm line: agreed (both runs place it the same) or disputed (both answers kept)."""
    a1, a2 = r1["answers"], r2["answers"]
    if set(a1) != set(a2):
        raise NotExpectedSet(f"run 1 and run 2 answer different lines: {sorted(set(a1) ^ set(a2))[:10]}")
    agreed = {r: a1[r] for r in sorted(a1) if _same(a1[r], a2[r])}
    disputed = {r: {"run1": a1[r], "run2": a2[r]} for r in sorted(a1) if r not in agreed}
    return {"schema": SCHEMA, "agreed": agreed, "disputed": disputed,
            "counts": {"lines": len(a1), "agreed": len(agreed), "disputed": len(disputed)}}


# -------------------------------------------------------------------------------------------------------- verify
def cited_pages(tag: dict | None) -> list[str]:
    """The pages the line check (drawn-tags.json) read for a line: its page, its find, the pages it searched."""
    t = tag or {}
    out = [t.get("page"), (t.get("found") or {}).get("page")]
    s = t.get("searched")
    out += s if isinstance(s, list) else []
    return [p for p in dict.fromkeys(out) if isinstance(p, str) and p][:PAGES_PER_LINE]


def verify_nodes(disputed: dict, nodes: dict[str, dict]) -> dict[str, dict]:
    """The nodes the verifier sees: every node of the elements (x.y.z) either run named."""
    els = {nodes[a["node"]]["element"] for d in disputed.values() for a in d.values()
           if a.get("node") in nodes}
    return {k: n for k, n in nodes.items() if n.get("element") in els}


def render_verify(disputed: dict, lines: dict[str, dict], nodes: dict[str, dict], buildings: list[dict],
                  storeys: list[str], pages: dict[str, str], job: str, prompt: Path = VERIFY) -> str:
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    view = [line_view(lines[r]) | {"run1": d["run1"], "run2": d["run2"]} for r, d in disputed.items()]
    pg = "\n\n".join(f"### Page {ref}\n{text}" for ref, text in pages.items()) or "(no page readings)"
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}\n\n## Buildings\n```json\n{j(buildings)}\n```\n\n"
            f"## Storeys\n```json\n{j(storeys)}\n```\n\n## Nodes\n```json\n{j(node_rows(nodes))}\n```\n\n"
            f"## Disputed lines\n```json\n{j(view)}\n```\n\n## Pages\n\n{pg}\n")


def check_verify(answers: list[dict], refs: list[str], nodes: dict[str, dict], bids: set[str], storeys: list[str],
                 shown: set[str]) -> list[str]:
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
            errs += check_placement(a, nodes, bids, storeys)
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
    from extract.tasks import run_task
    bids = {b["id"] for b in buildings}
    disputed = d["disputed"]
    refs = sorted(disputed)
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
                       lambda v, rs=list(part), sh=set(pages): check_verify(v, rs, nodes, bids, storeys, sh))
        for a in got:
            pick = a["pick"]
            final = clean(a, nodes) if pick == "other" else part[a["ref"]][pick]
            fv = a.get("firm_vs_drawing") or None
            out[a["ref"]] = {"pick": pick, "final": final, "page": a.get("page"), "saw": a.get("saw"),
                             "firm_vs_drawing": fv}
    return {"schema": SCHEMA, "job": job, "prompt": prompt.name,
            "prompt_sha256": _sha_text(prompt.read_text(encoding="utf-8")), "verdicts": out}


# ----------------------------------------------------------------------------------------------------------- sum
def dimension_m(text: str | None) -> float | None:
    """'150mm' -> 0.15, '2.4 m' -> 2.4, '30 cm' -> 0.3; anything else None."""
    m = DIM.match(str(text or ""))
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    return v / {"mm": 1000.0, "cm": 100.0, "m": 1.0}[u] or None


def _squash(text: str | None) -> str:
    return re.sub(r"\s+", "", str(text or "").lower())


def quantity_of(f: dict, a: dict, node: dict) -> tuple[float | None, str | None, str | None]:
    """(quantity in the node's unit, why not scored, how converted). Never a guess: a unit that differs converts
    only by a dimension printed in the line's own text (CONVERT), else unit_differs."""
    q = f.get("quantity")
    if not isinstance(q, (int, float)) or isinstance(q, bool):
        return None, "no_quantity", None
    fu, nu = unit(f.get("unit")), unit(node.get("unit"))
    if fu == nu:
        return float(q), None, None
    op, dim = CONVERT.get((fu, nu)), a.get("dimension")
    v = dimension_m(dim)
    if op is None or v is None or _squash(dim) not in _squash(f.get("description")):
        return None, "unit_differs", None
    return (float(q) * v if op == "*" else float(q) / v), None, f"{fu} {op} {dim} = {nu}"


def build_expected(lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict], job: str) -> dict:
    """Every firm line's final placement (agreed, or the verifier's), summed per node + building + storey."""
    verdicts = (ver or {}).get("verdicts") or {}
    miss = sorted(set(d["disputed"]) - set(verdicts))
    if miss:
        raise NotExpectedSet(f"{job}: {len(miss)} disputed lines not verified yet ({miss[:5]}); run verify")
    by_ref = {f["ref"]: f for f in lines}
    if set(by_ref) != set(d["agreed"]) | set(d["disputed"]):
        raise NotExpectedSet(f"{job}: the rewrite runs do not cover exactly the drawings-only firm lines; rewrite again")
    groups: dict[tuple, dict] = {}
    not_scored, flags = [], []
    for ref in sorted(by_ref):
        f = by_ref[ref]
        how = "agreed" if ref in d["agreed"] else "verified"
        a = d["agreed"][ref] if how == "agreed" else verdicts[ref]["final"]
        v = verdicts.get(ref) or {}
        if v.get("firm_vs_drawing"):
            flags.append({"ref": ref, "firm_qty": f.get("quantity"), "firm_unit": f.get("unit")} | v["firm_vs_drawing"])
        if a["outcome"] == "no_node":
            not_scored.append({"ref": ref, "why": "no_node", "reason": a.get("reason"), "how": how})
            continue
        n = nodes[a["node"]]
        qty, why, conv = quantity_of(f, a, n)
        if why:
            not_scored.append({"ref": ref, "why": why, "node": a["node"], "firm_unit": f.get("unit"),
                               "node_unit": n.get("unit"), "how": how})
            continue
        k = (a["node"], a["building"], a.get("storey"))
        g = groups.setdefault(k, {"node": a["node"], "building": a["building"], "storey": a.get("storey"),
                                  "unit": unit(n.get("unit")), "quantity": 0.0, "from": [], "how": "agreed",
                                  "flags": []})
        g["quantity"] += qty
        g["from"].append(ref)
        if how == "verified":
            g["how"] = "verified"
        if conv:
            g["flags"].append(f"{ref}: {conv}")
        if v.get("firm_vs_drawing"):
            g["flags"].append(f"{ref}: firm_vs_drawing")
    out = []
    for i, k in enumerate(sorted(groups, key=lambda k: (k[0], k[1], k[2] or "")), 1):
        g = groups[k]
        out.append(g | {"id": f"X{i}", "quantity": round(g["quantity"], 3)})
    return {"schema": SCHEMA, "adr": ADR, "job": job, "lines": out, "not_scored": not_scored,
            "firm_vs_drawing": flags,
            "counts": {"firm_lines": len(by_ref), "expected_lines": len(out), "not_scored": len(not_scored),
                       "agreed": len(d["agreed"]), "disputed": len(d["disputed"])}}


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
    rows += ["", "## Not scored", "", "| Ref | Why | Node | Firm unit | Node unit | Reason | How |",
             "|---|---|---|---|---|---|---|"]
    for x in exp["not_scored"]:
        rows.append(f"| {x['ref']} | {x['why']} | {x.get('node') or '-'} | {x.get('firm_unit') or '-'} | "
                    f"{x.get('node_unit') or '-'} | {x.get('reason') or '-'} | {x['how']} |")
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


def require(out: Path, golden: Path, job: str) -> dict:
    """The approved expected set of this job, or NotExpectedSet. Refuses an unapproved job, an expected.json
    changed since its approval, and one built from a drawings-only take-off that has changed."""
    out = Path(out)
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
    try:
        DS.require(golden, job)
    except DS.NotDrawnSet as e:
        raise NotExpectedSet(str(e)) from e
    if drawn_sha(golden, job) != j.get("drawn_takeoff_sha256"):
        raise NotExpectedSet(f"{job}: the drawings-only take-off changed since the expected set was built; rewrite again")
    return _read(p)


# ----------------------------------------------------------------------------------------------------------- CLI
def _model(a):
    from extract import llm
    return llm.claude_model(a.model, a.budget, 1800, a.cache)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.expected_set", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("rewrite", "diff", "verify", "sum", "approve"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True, type=Path, help="the expected set folder (outside the repo)")
        p.add_argument("--job", required=True)
        if name in ("rewrite", "verify", "sum"):
            p.add_argument("--golden", required=True, type=Path, help="the approved drawings-only set")
        if name in ("rewrite", "verify"):
            p.add_argument("--model", default="opus")
            p.add_argument("--budget", type=float, default=5.0)
            p.add_argument("--cache", type=Path, help="answer cache folder (opt-in)")
        if name == "rewrite":
            p.add_argument("--keyset", required=True, type=Path, help="a frozen keyset.json: the job's buildings")
            p.add_argument("--run", required=True, type=int, choices=(1, 2))
        if name == "verify":
            p.add_argument("--extract", required=True, type=Path, help="folder holding ks-F-0xx scan outputs")
        if name == "approve":
            p.add_argument("--by", required=True, help="who read expected.md, and when")
    a = ap.parse_args(argv)
    from extract import dictionary as DI
    jd = a.out / a.job
    try:
        if a.cmd == "approve":
            approve(a.out, a.job, a.by)
            print(f"approved: {a.job} in {a.out.name}")
            return 0
        if a.cmd == "diff":
            r1, r2 = _read(jd / "rewrite-1.json"), _read(jd / "rewrite-2.json")
            if not r1 or not r2:
                raise NotExpectedSet(f"{a.job}: run rewrite --run 1 and --run 2 first")
            d = diff(r1, r2)
            _write(jd / DIFF, d)
            print(f"{a.job}: {d['counts']}")
            return 0
        dic = DI.load()
        nodes = node_table(dic)
        lines = firm(a.golden, a.job)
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
        exp = build_expected(lines, d, ver, nodes, a.job)
        exp["buildings"] = [b["id"] for b in blds]
        inputs = {k: (_sha(jd / f) if (jd / f).exists() else None)
                  for k, f in (("rewrite_1", "rewrite-1.json"), ("rewrite_2", "rewrite-2.json"), ("diff", DIFF),
                               ("verify", VERIFIED))}
        save_expected(a.out, a.golden, a.job, exp, inputs)
        print(table(exp))
        print(f"Not counted until Florin reads it: python -m evals.expected_set approve --out {a.out} "
              f"--job {a.job} --by ...")
        return 0
    except (NotExpectedSet, DS.NotDrawnSet) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    from extract.tasks import ModelAnswerError
    try:
        sys.exit(main())
    except ModelAnswerError as e:            # ADR 0064: the step fails, the error shown
        print(f"MODEL ANSWER ERROR: {e}", file=sys.stderr)
        sys.exit(3)
