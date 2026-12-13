"""The node judge (ADR 0056, stage 5 of the data dictionary contract): the model places each line on nodes of the
data dictionary (v2); code compares node with node.

    1 load both take-offs              code (firm NRM 1 codes and kinds as saved by judge v3; count-once tags)
    2 provisional sums and prelims     code: a firm line in section A10-A54 or worded as a provisional / PC sum or an
                                       allowance goes to 9.other, never on a work node
    3 place each firm line, once/job   model, 3 votes on sets (a node kept when 2 of 3 votes hold it), remembered in
                                       node-memo.json beside the ideal set; candidates: every dictionary node of the
                                       line's NRM 1 group, never our key set; a wrong-group or no-group line is
                                       placed again on all nodes; an empty set is the group's other
    4 our lines' nodes                 code: the draft's node column when it names nodes of this dictionary; else
                                       the model, as in 3
    5 groups                           code: nodes joined by any line on two or more (ours or the firm's) are one group;
                                       a group holding a generic node (other, or type all 'unspecified') is never
                                       quantity right: such a node cannot prove a match (E79)
    6 quantity right, money right      code: the judge v3 rules (qty_right, count once, money_right)
    7 one report per job               judge-flow.json with judge_mode "node"; every firm placement logged in
                                       node-tags.json beside the ideal set (laptop) so Florin can read them
    control and noise                  the wrong-job control (evals/controls.json pairs, a copy folder named for the
                                       firm's job holding the other job's draft); noise: the firm lines placed again
                                       with no memo (node-tags.nomemo.json), the share whose node set changed

The model never pairs our lines with the firm's: both sides are placed on the same fixed nodes, and code adds.
Firm text and verdicts stay on the laptop.

    python -m evals.judge_node --golden IDEAL --jobs F-0xx ... --place [--no-memo]     firm placements (and noise)
    python -m evals.judge_node --golden IDEAL --jobs F-0xx ... --noise                 noise from the two tags files
    python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...] [--weights DIR] [--control DIR] [--plain]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import money_right as MR
from evals import qty_groups as Q
from evals import run as R
from extract import dictionary as DI

PROMPT = Path(__file__).with_name("prompts") / "node_place.v2.md"
MEMO_FILE, TAGS_FILE, NOISE_TAGS = "node-memo.json", "node-tags.json", "node-tags.nomemo.json"
CONTROLS = Path(__file__).with_name("controls.json")
MODE = "node"
CHUNK = 40
WRONG = "wrong_group"
PRELIM = re.compile(r"^\s*A(\d{2})\b")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def all_nodes() -> list[dict]:
    """Every node of the data dictionary in use (v2, extract/dictionary.py), flat, with its group."""
    return DI.nodes(DI.load())


def other(code: str | None) -> str:
    g = N.group(code)
    return f"{g}.other" if g else "other"


def provisional(ln: dict) -> str | None:
    """Why a firm line is a provisional sum or prelims, placed on 9.other by code (5-judge-compare.md 2): its section
    is A54 (provisional) or A10 to A53 (prelims), or its words start as a provisional or PC sum or an allowance."""
    m = PRELIM.match(str(ln.get("section") or ""))
    if m and 10 <= int(m.group(1)) <= 54:
        return "provisional" if int(m.group(1)) == 54 else "prelims"
    return "provisional" if F.NAMED_ONLY.match(str(ln.get("description") or "")) else None


def candidates(code: str | None, nodes: list[dict] | None = None) -> list[dict]:
    """The dictionary nodes of a line's NRM 1 group (2.3.2 -> the 2.3 nodes); all nodes when the line has no group.
    Never the key set: placements stay the same whatever a draft chose (5-judge.md, C4)."""
    nodes = all_nodes() if nodes is None else nodes
    g = N.group(code)
    return [n for n in nodes if n["group"] == g] if g else list(nodes)


def our_nodes(ln: dict, nodes: list[dict] | None = None) -> list[str] | None:
    """The nodes the draft wrote for one of our lines ('+' between nodes of a joined line); None (the model places
    the line) when there is none, one is not a node of the dictionary in use (a v12 draft wrote v1 ids), or one is an
    other: a draft's other says only that its own dictionary had no node, so the judge gives the line its chance."""
    raw = [x for x in str(ln.get("node") or "").split("+") if x]
    ids = {n["id"] for n in (all_nodes() if nodes is None else nodes)}
    return raw if raw and all(x in ids for x in raw) else None


def ask(items: list[tuple[str, dict]], cands: list[dict], call) -> tuple[dict, float]:
    """One vote: {line id: sorted node ids (empty: other) or WRONG}; ids outside the candidates are dropped; lines left
    out are missing (not a vote)."""
    allowed = {n["id"] for n in cands}
    nodes = "\n".join(f"{n['id']} | {n['unit']} | {n['what']}" for n in cands)
    body = "\n".join(f"{i} | {ln.get('unit') or ln.get('unit_raw') or ''} | "
                     f"{' '.join(str(ln.get('description') or '').split())[:240]}" for i, ln in items)
    text = PROMPT.read_text(encoding="utf-8") + f"\n\nNODES:\n{nodes}\n\nLINES ({len(items)}):\n{body}\n"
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
        ids, out = {i for i, _ in items}, {}
        for r in rows:
            if not isinstance(r, dict) or r.get("line") not in ids:
                continue
            got = r.get("nodes")
            got = [got] if isinstance(got, str) else (got or [])
            picked = sorted({x for x in got if x in allowed})
            out[r["line"]] = WRONG if r.get("wrong_group") is True and not picked else picked
        return out, cost
    return {}, cost


def vote(answers: list) -> list[str] | str | None:
    """Votes on sets (5-judge-compare.md 4): a node is kept when at least a majority of the votes asked (2 of 3) hold
    it; WRONG when that many say wrong group; [] (other) when no node reaches it; None when no vote was answered."""
    got = [a for a in answers if a is not None]
    if not got:
        return None
    need = len(answers) // 2 + 1
    if sum(1 for a in got if a == WRONG) >= need:
        return WRONG
    count = Counter(n for a in got if a != WRONG for n in a)
    return sorted(n for n, c in count.items() if c >= need)


def _ask_votes(jobs: list[tuple[list, list[dict]]], call, votes: int) -> tuple[list, float]:
    def run(job):
        part, cands = job
        items = [(f"L{i + 1}", row[-1]) for i, row in enumerate(part)]
        got, c = [], 0.0
        for _ in range(max(1, votes)):
            a, cc = ask(items, cands, call)
            got.append(a)
            c += cc
        return part, [[g.get(lid) for g in got] for lid, _ in items], c
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(run, jobs))
    return res, sum(c for *_, c in res)


def _chunks(todo: dict, nodes: list[dict]) -> list:
    return [(rows[s:s + CHUNK], candidates(g, nodes)) for g, rows in sorted(todo.items(), key=lambda x: str(x[0]))
            for s in range(0, len(rows), CHUNK)]


def place(lines: list[dict], call, memo: dict | None = None, votes: int = 3, nodes: list[dict] | None = None,
          firm: bool = True) -> tuple[dict[str, dict], dict, float]:
    """{line key: {"nodes": [...], "votes", "scope"}} for every line, once per line key whatever the draft:
    a firm provisional or prelim line -> 9.other, by code; a group with no node -> its other, by code;
    else the model, votes times, on the group's nodes; a wrong-group or no-group line on all nodes.
    Remembered while the line's words, unit, candidates and prompt are unchanged (no key set in the memo key)."""
    nodes = all_nodes() if nodes is None else nodes
    memo = dict(memo or {})
    head = _sha(PROMPT.read_text(encoding="utf-8"))
    every = _sha(",".join(sorted(n["id"] for n in nodes)))
    mkey = lambda k, g: _sha(k + "|" + (",".join(n["id"] for n in candidates(g, nodes)) if g else every) + "|" + head)
    out, todo = {}, {}
    for ln in lines:
        k = N._key(ln)
        if k in out:
            continue
        why = provisional(ln) if firm else None
        g = N.group(ln.get("code"))
        if why:
            out[k] = {"nodes": ["9.other"], "votes": why, "scope": "code"}
        elif g and not candidates(g, nodes):
            out[k] = {"nodes": [other(g)], "votes": "no node in its group", "scope": "code"}
        elif mkey(k, g) in memo:
            out[k] = memo[mkey(k, g)]
        else:
            todo.setdefault(g, []).append((k, ln))
    cost, again = 0.0, {}
    res, c = _ask_votes(_chunks(todo, nodes), call, votes)
    cost += c
    for part, vss, _ in res:
        for (k, ln), vs in zip(part, vss):
            g = N.group(ln.get("code"))
            top = vote(vs)
            shown = [v if v is not None else "-" for v in vs]
            if top is None:
                out[k] = {"nodes": [other(g)], "votes": "unanswered", "scope": "group" if g else "all"}
                continue
            if top == WRONG and g:
                again.setdefault(None, []).append((k, ln))
                out[k] = {"wrong_group": shown}
                continue
            if top == WRONG:
                top = []
            out[k] = memo[mkey(k, g)] = {"nodes": top or [other(g)], "votes": shown, "scope": "group" if g else "all"}
    res, c = _ask_votes(_chunks(again, nodes), call, votes)        # wrong group: placed again on all nodes
    cost += c
    for part, vss, _ in res:
        for (k, ln), vs in zip(part, vss):
            g = N.group(ln.get("code"))
            top = vote(vs)
            first = out[k]["wrong_group"]
            if top is None:
                out[k] = {"nodes": [other(g)], "votes": "unanswered", "scope": "all", "wrong_group": first}
                continue
            top = [] if top == WRONG else top
            out[k] = memo[mkey(k, g)] = {"nodes": top or [other(g)], "scope": "all", "wrong_group": first,
                                         "votes": [v if v is not None else "-" for v in vs]}
    return out, memo, round(cost, 4)


def _as_list(n) -> list[str]:
    return [n] if isinstance(n, str) else list(n)


def generic(node: str, nodes: list[dict] | None = None) -> bool:
    """A node that cannot prove a match (E79): an other, or a node whose type is 'unspecified' on every axis (the
    general nodes of v2.1 and the model-made 'unspecified' ones). Two take-offs agree there by what they leave out."""
    if node == "other" or node.endswith(".other"):
        return True
    t = next((n.get("type") for n in (all_nodes() if nodes is None else nodes) if n["id"] == node), None) or {}
    return bool(t) and all(v == "unspecified" for v in t.values())


def node_groups(firm: list[dict], ours: list[dict], places: dict, nodes: list[dict] | None = None) -> list[dict]:
    """Groups of nodes: nodes that one line sits on together (a joined line of ours, a firm line on a set) are one
    group. Each group with a firm line: {"node", "firm": refs, "ours": refs, "generic"}; a group holding a generic
    node is never quantity right (judge_flow.qty_right reads "generic").
    places = {"firm": {ref: node or [node, ...]}, "ours": {ref: [node, ...]}}."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    on_f = {r: _as_list(n) for r, n in places["firm"].items()}
    on_o = {r: _as_list(n) for r, n in places["ours"].items()}
    for ns in list(on_f.values()) + list(on_o.values()):
        for n in ns[1:]:
            parent[find(n)] = find(ns[0])
        if ns:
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
    nodes = all_nodes() if nodes is None else nodes
    return [{"node": "+".join(sorted(g["nodes"])), "firm": sorted(g["firm"]), "ours": sorted(g["ours"]),
             "generic": any(generic(n, nodes) for n in g["nodes"])} for g in groups.values() if g["firm"]]


def firm_placements(golden: Path, job: str, firm: list[dict], call, votes: int = 3, memo: bool = True,
                    nodes: list[dict] | None = None) -> tuple[dict, dict, float]:
    """The firm lines of one job placed once (memo beside the ideal set): ({ref: [node, ...]}, {key: placement}, cost).
    Every placement is logged in node-tags.json (node-tags.nomemo.json for a no-memo noise run)."""
    gdir = golden / job
    mp = gdir / MEMO_FILE
    saved = json.loads(mp.read_text(encoding="utf-8")) if memo and mp.exists() else {}
    got, saved, cost = place(firm, call, saved, votes, nodes, firm=True)
    if memo:
        old = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
        mp.write_text(json.dumps(old | saved, indent=0) + "\n", encoding="utf-8")
    pf = {f["ref"]: got[N._key(f)]["nodes"] for f in firm}
    (gdir / (TAGS_FILE if memo else NOISE_TAGS)).write_text(json.dumps(
        {"prompt": PROMPT.name, "dictionary": DI.load().get("version") if nodes is None else "given",
         "lines": [{"ref": f["ref"], "code": f.get("code"), "unit": f.get("unit"), "nodes": pf[f["ref"]]}
                   | {x: got[N._key(f)][x] for x in ("votes", "scope", "wrong_group") if x in got[N._key(f)]}
                   for f in firm]}, indent=1) + "\n", encoding="utf-8")
    return pf, got, cost


def placements(golden: Path, jd: Path, firm: list[dict], ours: list[dict], call, votes: int = 3,
               memo: bool = True, job: str | None = None, nodes: list[dict] | None = None) -> tuple[dict, float]:
    """{"firm": {ref: [node, ...]}, "ours": {ref: [node, ...]}, "ours_from": {draft, judge}}. The firm side is placed
    once per job (the same answer for every draft); ours from the draft's node column, else the model (also
    remembered beside the ideal set, keyed by the line, so two drafts with the same line ask once)."""
    job = job or jd.name
    pf, _, cost = firm_placements(golden, job, firm, call, votes, memo, nodes)
    drafted = {o["ref"]: our_nodes(o, nodes) for o in ours}
    todo = [o for o in ours if not drafted[o["ref"]]]
    mp = golden / job / MEMO_FILE
    saved = json.loads(mp.read_text(encoding="utf-8")) if memo and mp.exists() else {}
    got, saved, c = place(todo, call, saved, votes, nodes, firm=False)
    if memo and todo:
        mp.write_text(json.dumps(saved, indent=0) + "\n", encoding="utf-8")
    po = {o["ref"]: drafted[o["ref"]] or got[N._key(o)]["nodes"] for o in ours}
    return {"firm": pf, "ours": po, "ours_from": {"draft": sum(1 for v in drafted.values() if v),
                                                   "judge": sum(1 for v in drafted.values() if not v)}}, cost + c


def _on(n: str) -> bool:
    return not (n == "other" or n.endswith(".other"))


def score(firm: list[dict], ours: list[dict], places: dict, kinds: dict, once: bool,
          weights: dict | None = None) -> tuple[dict, list[dict]]:
    groups = node_groups(firm, ours, places)
    q = F.qty_right(firm, ours, groups, kinds, once)
    gs = q.pop("qty_groups")
    base = [f for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None]
    with_ours = {r for g in gs for r in g["firm"] if any(
        o.get("quantity") is not None for o in ours if o["ref"] in set(g["ours"]))}
    fl = [_as_list(n) for n in places["firm"].values()]
    s = q | {"judge_mode": MODE, "firm_on_node": sum(1 for ns in fl if all(_on(n) for n in ns)),
             "firm_other": sum(1 for ns in fl if not all(_on(n) for n in ns)),
             "firm_on_set": sum(1 for ns in fl if len(ns) > 1),
             "ours_on_node": sum(1 for ns in places["ours"].values() if all(_on(n) for n in ns)),
             "ours_other": sum(1 for ns in places["ours"].values() if not all(_on(n) for n in ns)),
             "ours_from_draft": places.get("ours_from", {}).get("draft"),
             "measured_found": sum(1 for f in base if f["ref"] in with_ours), "measured_n": len(base)}
    if weights is not None:
        m = MR.money_right(firm, ours, gs, kinds, weights)
        s |= {"money_right": m["money_right"], "priced_lines": m["priced_lines"]}
    return s, gs


def judge_job(golden: Path, jd: Path, call, votes: int = 3, once: bool = True, memo: bool = True,
              weights: Path | None = None, nodes: list[dict] | None = None) -> dict:
    """Judge one draft folder against the ideal set of the job it is named for. The wrong-job control is a copy
    folder named for the firm's job holding another job's draft (control_run)."""
    job = jd.name
    p = jd / "plain" / F.OUT_FILE
    if p.exists():
        old = (json.loads(p.read_text(encoding="utf-8")).get("score") or {}).get("judge_mode", "pair")
        if old != MODE:
            raise F.ModeError(f"{p}: judged {old}; node judge writes into a copy of the run, never over another judge")
    firm, ours = Q.job_lines(golden, jd, once)
    kinds = json.loads((golden / job / K.FILE).read_text(encoding="utf-8"))
    places, cost = placements(golden, jd, firm, ours, call, votes, memo, job, nodes)
    w = MR.load_weights(weights, job) if weights else None
    s, gs = score(firm, ours, places, kinds, once, w)
    s |= F.mode_stamp(golden, job, once) | {"cost_usd": cost, "node_prompt": PROMPT.name}
    if memo:
        p.write_text(json.dumps({"score": s, "nodes": {"firm": places["firm"], "ours": places["ours"]},
                                 "qty_groups": gs}, indent=1) + "\n", encoding="utf-8")
    return s


def control_run(src: Path, out: Path, pairs: dict[str, str]) -> list[Path]:
    """The wrong-job control folders: out/<firm job>/plain/takeoff.csv holds the draft of the paired job from src
    (F-011 <- F-007). Returns the folders made."""
    made = []
    for firm_job, draft_job in sorted(pairs.items()):
        s = src / draft_job / "plain" / "takeoff.csv"
        if not s.exists():
            continue
        d = out / firm_job / "plain"
        d.mkdir(parents=True, exist_ok=True)
        (d / "takeoff.csv").write_bytes(s.read_bytes())
        (d / "control.json").write_text(json.dumps({"draft_of": draft_job, "from": src.name}) + "\n", encoding="utf-8")
        made.append(d.parent)
    return made


def noise(golden: Path, job: str) -> dict:
    """Judge noise (5-judge-compare.md): the share of the job's firm lines whose node set differs between the
    remembered placement (node-tags.json) and one placed again with no memo (node-tags.nomemo.json)."""
    a, b = ({x["ref"]: sorted(x["nodes"]) for x in json.loads((golden / job / f).read_text(encoding="utf-8"))["lines"]}
            for f in (TAGS_FILE, NOISE_TAGS))
    asked = [r for r in a if r in b]
    changed = sum(1 for r in asked if a[r] != b[r])
    return {"job": job, "lines": len(asked), "changed": changed,
            "noise": round(changed / len(asked), 4) if asked else None}


def controls(path: Path | None = None) -> dict:
    """The wrong-job control pairs and bar (evals/controls.json): {"bar": share, "pairs": {firm job: draft job}}."""
    return json.loads((path or CONTROLS).read_text(encoding="utf-8"))


def control_rises(s: dict, bar: float) -> bool:
    """A control rises when its quantity-right share passes the bar: the scoring it stands beside does not count."""
    return s.get("headline_qty") is not None and s["headline_qty"] > bar


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge_node", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", nargs="+", type=Path, default=[])
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--votes", type=int, default=3)
    ap.add_argument("--plain", action="store_true", help="count plain, not once (once is the default here)")
    ap.add_argument("--weights", type=Path, help="mr-weights folder (laptop): adds money right")
    ap.add_argument("--jobs", nargs="*", help="only these jobs (F-0xx)")
    ap.add_argument("--place", action="store_true", help="place the firm lines of --jobs only (no draft)")
    ap.add_argument("--no-memo", action="store_true",
                    help="place again with no memo (judge noise): writes node-tags.nomemo.json, keeps the memo")
    ap.add_argument("--noise", action="store_true", help="report the noise of --jobs from the two tags files")
    ap.add_argument("--control", type=Path, help="make the wrong-job control of each run under this folder "
                    "(evals/controls.json pairs) and judge it")
    a = ap.parse_args(argv)
    if a.noise:
        for j in a.jobs or []:
            print(json.dumps(noise(a.golden, j)))
        return 0
    call = J.claude_call(a.model, 2.0, 300)
    if a.place:
        for j in a.jobs or []:
            firm = J.firm_lines(a.golden, j)
            tags = json.loads((a.golden / j / "nrm-tags.json").read_text(encoding="utf-8"))
            for ln in firm:
                ln["code"] = tags.get(N._key(ln))
            pf, _, _ = firm_placements(a.golden, j, firm, call, a.votes, not a.no_memo)
            fl = list(pf.values())
            print(f"{j}: {len(fl)} lines, on a node {sum(all(_on(n) for n in ns) for ns in fl)}, "
                  f"on a set {sum(len(ns) > 1 for ns in fl)}", flush=True)
        return 0
    runs = list(a.runs)
    if a.control:
        pairs = controls()["pairs"]
        for run in a.runs:
            control_run(run, a.control / f"ctl-{run.name}", pairs)
            runs.append(a.control / f"ctl-{run.name}")
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    print("| Run | Job | Quantity right | Right / lines | Money right | Firm on a node | Firm other |"
          " Ours on a node | Ours other |")
    print("|---|---|---|---|---|---|---|---|---|")
    for run in runs:
        R.check_out(run, a.golden)
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / "takeoff.csv").exists() or (a.jobs and jd.name not in a.jobs):
                continue
            s = judge_job(a.golden, jd, call, a.votes, not a.plain, not a.no_memo, a.weights)
            print(f"| {run.name} | {jd.name} | {pct(s['headline_qty'])} | {s['qty_right']}/"
                  f"{s['qty_lines']} | {pct(s.get('money_right'))} | {s['firm_on_node']} | {s['firm_other']} | "
                  f"{s['ours_on_node']} | {s['ours_other']} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
