"""The node judge (ADR 0056): the model places each line on a node of the data dictionary; code compares node with node.

    1 load both take-offs              code (firm NRM 1 codes and kinds as saved by judge v3; count-once tags)
    2 our lines' nodes                 code: the draft's node column (draft v12); a line without one is placed in 3
    3 place each line on a node        model, 3 votes, majority, remembered (node-memo.json beside the ideal set);
                                       candidates: the dictionary nodes of the line's NRM 1 group, or '<group>.other'
    4 groups                           code: nodes joined by any line that sits on two (a joined line) are one group
    5 quantity right, money right      code: the same rules as judge v3 (qty_right, count-once, money_right)
    6 one report per job               judge-flow.json with judge_mode "node"; every firm placement logged in
                                       node-tags.json beside the ideal set (laptop) so Florin can read them

The model never pairs our lines with the firm's: both sides are placed on the same fixed nodes, and code adds.
Firm text and verdicts stay on the laptop.

    python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...] [--once] [--votes 3] [--no-memo]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import qty_groups as Q
from evals import run as R
from extract import nodes as ND

PROMPT = Path(__file__).with_name("prompts") / "node_place.v1.md"
MEMO_FILE, TAGS_FILE = "node-memo.json", "node-tags.json"
MODE = "node"
CHUNK = 40


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def other(code: str | None) -> str:
    g = N.group(code)
    return f"{g}.other" if g else "other"


def candidates(code: str | None, nodes: list[dict] | None = None) -> list[dict]:
    """The dictionary nodes of a line's NRM 1 group (2.3.2 -> the 2.3 nodes); none when the group has no nodes."""
    g = N.group(code)
    return [n for n in (nodes or ND.nodes()) if g and n["group"] == g]


def known(node: str | None, nodes: list[dict] | None = None) -> bool:
    ids = {n["id"] for n in (nodes or ND.nodes())}
    return bool(node) and (node in ids or node == "other" or node.endswith(".other"))


def our_nodes(ln: dict, nodes: list[dict] | None = None) -> list[str] | None:
    """The nodes the draft wrote for one of our lines (draft v12's node column, '+' between nodes of a joined line);
    None when there is none or one is not a dictionary node."""
    raw = [x for x in str(ln.get("node") or "").split("+") if x]
    return raw if raw and all(known(x, nodes) for x in raw) else None


def ask(items: list[tuple[str, dict]], cands: list[dict], call) -> tuple[dict, float]:
    """One vote: {line id: node id or 'other'}; an answer outside the candidates is 'other'; lines left out are
    missing (not a vote)."""
    allowed = {n["id"] for n in cands}
    nodes = [{"id": n["id"], "what": n["what"], "unit": n["unit"]} for n in cands] + [
        {"id": "other", "what": "anything no node above measures", "unit": "any"}]
    body = "\n".join(f"{i} | {ln.get('unit') or ln.get('unit_raw') or ''} | "
                     f"{' '.join(str(ln.get('description') or '').split())[:240]}" for i, ln in items)
    text = (PROMPT.read_text(encoding="utf-8") + "\n\nNODES:\n" + json.dumps(nodes, separators=(",", ":")) +
            f"\n\nLINES ({len(items)}):\n{body}\n")
    cost = 0.0
    for _ in range(2):
        reply = N._ask(call, text)
        if reply is None:
            continue
        ans, c = reply
        cost += c
        try:
            rows = J._json_in(ans).get("lines") or []
        except (J.JudgeError, json.JSONDecodeError, AttributeError):
            continue
        ids = {i for i, _ in items}
        return {r["line"]: (r.get("node") if r.get("node") in allowed else "other")
                for r in rows if isinstance(r, dict) and r.get("line") in ids}, cost
    return {}, cost


def vote(answers: list[str | None]) -> str | None:
    """Majority of the answered votes; a tie is 'other' (never forced onto a node); no answer at all is None."""
    got = [a for a in answers if a is not None]
    if not got:
        return None
    (top, n), *rest = Counter(got).most_common()
    return top if not rest or rest[0][1] < n else "other"


def place(lines: list[dict], call, memo: dict | None = None, votes: int = 3,
          nodes: list[dict] | None = None) -> tuple[dict[str, dict], dict, float]:
    """{line key: {"node", "votes"}} for every line: no candidates -> its group's other, by code; else the model,
    votes times, remembered while the line's words, unit, candidates and prompt are unchanged."""
    nodes = nodes or ND.nodes()
    memo = dict(memo or {})
    head = _sha(PROMPT.read_text(encoding="utf-8"))
    out, todo = {}, {}
    for ln in lines:
        k = N._key(ln)
        if k in out:
            continue
        cands = candidates(ln.get("code"), nodes)
        if not cands:
            out[k] = {"node": other(ln.get("code")), "votes": "no node in its group"}
            continue
        mk = _sha(k + "|" + ",".join(n["id"] for n in cands) + "|" + head)
        if mk in memo:
            out[k] = memo[mk]
            continue
        todo.setdefault(N.group(ln.get("code")), []).append((k, mk, ln))
    jobs = [(part, candidates(part[0][2].get("code"), nodes)) for g, rows in todo.items()
            for part in (rows[s:s + CHUNK] for s in range(0, len(rows), CHUNK))]

    def run(job):
        part, cands = job
        items = [(f"L{i + 1}", ln) for i, (_, _, ln) in enumerate(part)]
        got, c = [], 0.0
        for _ in range(max(1, votes)):
            a, cc = ask(items, cands, call)
            got.append(a)
            c += cc
        return part, items, got, c
    cost = 0.0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for part, items, got, c in ex.map(run, jobs):
            cost += c
            for (k, mk, ln), (lid, _) in zip(part, items):
                vs = [g.get(lid) for g in got]
                top = vote(vs)
                if top is None:
                    out[k] = {"node": other(ln.get("code")), "votes": "unanswered"}   # asked again next run
                    continue
                node = top if top != "other" else other(ln.get("code"))
                out[k] = memo[mk] = {"node": node, "votes": [v or "-" for v in vs]}
    return out, memo, round(cost, 4)


def node_groups(firm: list[dict], ours: list[dict], places: dict) -> list[dict]:
    """Groups of nodes: nodes that one line sits on together (a joined line of ours) are one group. Each group with
    a firm line: {"node", "firm": refs, "ours": refs}. places = {"firm": {ref: node}, "ours": {ref: [node, ...]}}."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    on_f = {r: [n] for r, n in places["firm"].items()}
    on_o = {r: list(n) for r, n in places["ours"].items()}
    for ns in list(on_f.values()) + list(on_o.values()):
        for n in ns[1:]:
            parent[find(n)] = find(ns[0])
        find(ns[0])
    groups: dict[str, dict] = {}
    for side, on, lines in (("firm", on_f, firm), ("ours", on_o, ours)):
        for ln in lines:
            ns = on.get(ln["ref"])
            if not ns:
                continue
            root = find(ns[0])
            g = groups.setdefault(root, {"nodes": set(), "firm": [], "ours": []})
            g["nodes"] |= set(ns)
            g[side].append(ln["ref"])
    return [{"node": "+".join(sorted(g["nodes"])), "firm": sorted(g["firm"]), "ours": sorted(g["ours"])}
            for g in groups.values() if g["firm"]]


def placements(golden: Path, jd: Path, firm: list[dict], ours: list[dict], call, votes: int = 3,
               memo: bool = True) -> tuple[dict, float]:
    """Steps 2 and 3: {"firm": {ref: node}, "ours": {ref: [node, ...]}, "ours_from": {draft, judge}}; the memo and the
    firm log are written beside the ideal set."""
    gdir = golden / jd.name
    mp = gdir / MEMO_FILE
    saved = json.loads(mp.read_text(encoding="utf-8")) if memo and mp.exists() else {}
    drafted = {o["ref"]: our_nodes(o) for o in ours}
    todo = [o for o in ours if not drafted[o["ref"]]] + firm
    got, saved, cost = place(todo, call, saved, votes)
    if memo:                                   # a no-memo judging (noise) leaves the saved answers as they were
        mp.write_text(json.dumps(saved, indent=0) + "\n", encoding="utf-8")
    pf = {f["ref"]: got[N._key(f)]["node"] for f in firm}
    po = {o["ref"]: drafted[o["ref"]] or [got[N._key(o)]["node"]] for o in ours}
    (gdir / TAGS_FILE).write_text(json.dumps(
        {"prompt": PROMPT.name, "lines": [{"ref": f["ref"], "code": f.get("code"), "unit": f.get("unit"),
                                           "node": pf[f["ref"]], "votes": got[N._key(f)]["votes"]} for f in firm]},
        indent=1) + "\n", encoding="utf-8")
    return {"firm": pf, "ours": po, "ours_from": {"draft": sum(1 for v in drafted.values() if v),
                                                   "judge": sum(1 for v in drafted.values() if not v)}}, cost


def score(firm: list[dict], ours: list[dict], places: dict, kinds: dict, once: bool) -> tuple[dict, list[dict]]:
    groups = node_groups(firm, ours, places)
    q = F.qty_right(firm, ours, groups, kinds, once)
    gs = q.pop("qty_groups")
    on = lambda n: not (n == "other" or n.endswith(".other"))
    base = [f for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None]
    with_ours = {r for g in gs for r in g["firm"] if any(
        o.get("quantity") is not None for o in ours if o["ref"] in set(g["ours"]))}
    s = q | {"judge_mode": MODE, "firm_on_node": sum(1 for n in places["firm"].values() if on(n)),
             "firm_other": sum(1 for n in places["firm"].values() if not on(n)),
             "ours_on_node": sum(1 for ns in places["ours"].values() if all(on(n) for n in ns)),
             "ours_other": sum(1 for ns in places["ours"].values() if not all(on(n) for n in ns)),
             "ours_from_draft": places.get("ours_from", {}).get("draft"),
             "measured_found": sum(1 for f in base if f["ref"] in with_ours), "measured_n": len(base)}
    return s, gs


def judge_job(golden: Path, jd: Path, call, votes: int = 3, once: bool = True, memo: bool = True) -> dict:
    p = jd / "plain" / F.OUT_FILE
    if p.exists():
        old = (json.loads(p.read_text(encoding="utf-8")).get("score") or {}).get("judge_mode", "pair")
        if old != MODE:
            raise F.ModeError(f"{p}: judged {old}; node judge writes into a copy of the run, never over another judge")
    firm, ours = Q.job_lines(golden, jd, once)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    places, cost = placements(golden, jd, firm, ours, call, votes, memo)
    s, gs = score(firm, ours, places, kinds, once)
    s |= F.mode_stamp(golden, jd.name, once) | {"cost_usd": cost, "node_prompt": PROMPT.name}
    p.write_text(json.dumps({"score": s, "nodes": {"firm": places["firm"], "ours": places["ours"]},
                             "qty_groups": gs}, indent=1) + "\n", encoding="utf-8")
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge_node", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--votes", type=int, default=3)
    ap.add_argument("--plain", action="store_true", help="count plain, not once (once is the default here)")
    ap.add_argument("--no-memo", action="store_true", help="forget saved placements (to measure judge noise)")
    ap.add_argument("--jobs", nargs="*", help="only these jobs (F-0xx)")
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 300)
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    print("| Run | Job | Quantity right | Right / lines | Firm on a node | Firm other | Ours on a node | Ours other |")
    print("|---|---|---|---|---|---|---|---|")
    for run in a.runs:
        R.check_out(run, a.golden)
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / "takeoff.csv").exists() or (a.jobs and jd.name not in a.jobs):
                continue
            s = judge_job(a.golden, jd, call, a.votes, not a.plain, not a.no_memo)
            print(f"| {run.name} | {jd.name} | {pct(s['headline_qty'])} | {s['qty_right']}/{s['qty_lines']} | "
                  f"{s['firm_on_node']} | {s['firm_other']} | {s['ours_on_node']} | {s['ours_other']} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
