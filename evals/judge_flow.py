"""The judge as a fixed workflow (judge v3): plain code holds the order; each model step answers small questions.

    1 load both take-offs            code
    2 NRM 1 code per firm line       model, saved beside the ideal set (nrm-tags.json, as judge v2)
    3 kind of firm line              rules, then model, saved (kind-tags.json, ADR 0048)
    4 package lines into pieces      model, firm words only, saved and frozen (pieces.json)
    5 shortlist of our lines         code: our lines in the piece's NRM 1 group
    6 match each piece               model, 3 votes, majority (one call per NRM 1 group and vote)
   6b look again, whole take-off     the same, for pieces not found in their own group (filed elsewhere)
    7 remember                       code: a piece keeps its answer while its shortlist is unchanged (flow-memo.json)
    8 totals by item                 qty_groups (model groups, code adds), saved in the run folder
    9 score per kind                 code
   10 one report per job             code (judge-flow.json in the run folder; counts printed)

Measured lines are one piece each (the line itself); allowance and running-the-job lines are not matched (ADR 0048).
A package counts as the share of its pieces found. Firm text and verdicts stay on the laptop.

    python -m evals.judge_flow --golden IDEAL --runs RUN [RUN ...] [--model sonnet] [--votes 3]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import judge_nrm as N
from evals import kinds as K
from evals import qty_groups as Q
from evals import run as R

PIECES_PROMPT = Path(__file__).with_name("prompts") / "package_parts.v1.md"
MATCH_PROMPT = Path(__file__).with_name("prompts") / "part_match.v1.md"
PIECES_FILE, MEMO_FILE, OUT_FILE = "pieces.json", "flow-memo.json", "judge-flow.json"
CHUNK = 40


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _words(ln: dict) -> str:
    return " ".join(str(ln.get("description") or "").split())


# step 4 -----------------------------------------------------------------------------------------------------------
def pieces(lines: list[dict], kinds: dict, call, saved: dict | None = None) -> tuple[dict, float]:
    """{line key: [piece, ...]}: measured lines are one piece (their own words); packages are broken up by the model
    from their words only, asked once and kept. Allowance and running lines get no pieces."""
    out = dict(saved or {})
    todo = []
    for ln in lines:
        k = N._key(ln)
        kind = kinds.get(k)
        if kind == "measured":
            out[k] = [_words(ln)[:200]]
        elif kind == "package" and k not in out:
            todo.append(ln)
    head, cost = PIECES_PROMPT.read_text(encoding="utf-8"), 0.0
    for s in range(0, len(todo), CHUNK):
        part = todo[s:s + CHUNK]
        body = "\n".join(f"L{i + 1} | {_words(ln)[:300]}" for i, ln in enumerate(part))
        got = {}
        for _ in range(2):
            reply = N._ask(call, f"{head}\n\nLINES ({len(part)}):\n{body}\n")
            if reply is None:
                continue
            text, c = reply
            cost += c
            try:
                got = {r.get("line"): [str(p)[:160] for p in (r.get("pieces") or []) if str(p).strip()][:6]
                       for r in J._json_in(text).get("parts") or [] if isinstance(r, dict)}
                break
            except (J.JudgeError, json.JSONDecodeError, AttributeError):
                got = {}
        for i, ln in enumerate(part):
            p = got.get(f"L{i + 1}")
            if p:
                out[N._key(ln)] = p                 # unanswered lines are asked again next run, not frozen empty
    return out, round(cost, 4)


# step 5 -----------------------------------------------------------------------------------------------------------
def shortlist(ours: list[dict], group: str | None) -> list[dict]:
    """Our lines in the NRM 1 group; all our lines when the firm line's group is unknown."""
    return [o for o in ours if group is None or N.group(o.get("code")) == group]


# step 6 -----------------------------------------------------------------------------------------------------------
def render(items: list[tuple[str, str]], short: list[dict]) -> str:
    f = "\n".join(f"{pid} | {text}" for pid, text in items)
    o = "\n".join(f"O{j + 1} | {o.get('unit') or ''} | {_words(o)[:200]}" for j, o in enumerate(short))
    return (f"{MATCH_PROMPT.read_text(encoding='utf-8')}\n\nFIRM PIECES ({len(items)}):\n{f}\n\n"
            f"OURS ({len(short)} lines):\n{o}\n")


def ask_match(items: list[tuple[str, str]], short: list[dict], call) -> tuple[dict, float]:
    """{piece id: our index or None} for one vote; pieces the answer leaves out are missing from the dict."""
    cost = 0.0
    for _ in range(2):
        reply = N._ask(call, render(items, short))
        if reply is None:
            continue
        text, c = reply
        cost += c
        try:
            rows = J._json_in(text).get("pieces") or []
        except (J.JudgeError, json.JSONDecodeError, AttributeError):
            continue
        got = {}
        ids = {pid for pid, _ in items}
        for r in rows:
            if not isinstance(r, dict) or r.get("piece") not in ids:
                continue
            o = str(r.get("ours") or "")
            got[r["piece"]] = int(o[1:]) - 1 if o[:1] == "O" and o[1:].isdigit() and 0 < int(o[1:]) <= len(short) else None
        return got, cost
    return {}, cost


def vote(answers: list) -> tuple[bool, object]:
    """(answered, majority our index or None). Missing answers are not votes; a tie between found and not found
    goes to not found."""
    got = [a for a in answers if a != "missing"]
    if not got:
        return False, None
    top, n = Counter(got).most_common(1)[0]
    if top is not None and n * 2 <= len(got):
        return True, None
    return True, top


def match(firm: list[dict], ours: list[dict], piece_map: dict, call, memo: dict | None, votes: int = 3) -> dict:
    """Steps 5 to 7: {firm index: [our index or None per piece]}, plus cost and counts. A piece keeps its saved
    answer while its text and its shortlist (our lines in that NRM 1 group, word for word) are unchanged."""
    memo = dict(memo or {})
    okeys = [N._key(o) for o in ours]
    where = {}
    for j, k in enumerate(okeys):
        where.setdefault(k, j)
    by_group, sigs = defaultdict(list), {}
    result = {}
    for i, f in enumerate(firm):
        ps = piece_map.get(N._key(f))
        if not ps:
            continue
        g = N.group(f.get("code"))
        if g not in sigs:
            sigs[g] = _sha("\n".join(sorted(N._key(o) for o in shortlist(ours, g))) + MATCH_PROMPT.read_text(encoding="utf-8"))
        result[i] = [None] * len(ps)
        for n, p in enumerate(ps):
            mk = _sha(f"{p}|{sigs[g]}")
            e = memo.get(mk)
            if e is not None:
                result[i][n] = where.get(e["ours"]) if e["ours"] is not None else None
            else:
                by_group[g].append((i, n, p, mk))
    cost, calls = 0.0, 0
    jobs = []
    for g, todo in by_group.items():
        short = shortlist(ours, g)
        if not short:
            for i, n, p, mk in todo:
                memo[mk] = {"ours": None}
            continue
        for s in range(0, len(todo), CHUNK):
            jobs.append((todo[s:s + CHUNK], short))

    def run(job):
        todo, short = job
        items = [(f"P{k + 1}", p) for k, (_, _, p, _) in enumerate(todo)]
        votes_got, c = [], 0.0
        for _ in range(max(1, votes)):
            got, cc = ask_match(items, short, call)
            votes_got.append(got)
            c += cc
        return todo, short, items, votes_got, c
    with ThreadPoolExecutor(max_workers=4) as ex:
        for todo, short, items, votes_got, c in ex.map(run, jobs):
            cost += c
            calls += len(votes_got)
            for (i, n, _, mk), (pid, _) in zip(todo, items):
                answered, top = vote([v.get(pid, "missing") for v in votes_got])
                if not answered:
                    continue                                # asked again next run
                o = ours.index(short[top]) if top is not None else None
                result[i][n] = o
                memo[mk] = {"ours": okeys[o] if o is not None else None}
    return {"pieces": result, "memo": memo, "cost_usd": round(cost, 4), "calls": calls}


def second_pass(firm: list[dict], ours: list[dict], pmap: dict, first: dict, call, votes: int = 3) -> dict:
    """Step 6b: pieces not found in their own NRM 1 group are looked for in the whole take-off. Two estimators often
    file one thing under different groups (padstones under walls or under frame), and that is not a miss."""
    missed = defaultdict(set)
    for i, got in first["pieces"].items():
        ps = pmap.get(N._key(firm[i])) or []
        for p, o in zip(ps, got):
            if o is None:
                missed[N._key(firm[i])].add(p)
    if not missed:
        return first
    pmap2 = {k: sorted(v) for k, v in missed.items()}
    anywhere = [dict(f, code=None) for f in firm]
    m2 = match(anywhere, ours, pmap2, call, first["memo"], votes)
    merged = {}
    for i, got in first["pieces"].items():
        ps = pmap.get(N._key(firm[i])) or []
        again = dict(zip(pmap2.get(N._key(firm[i]), []), m2["pieces"].get(i, [])))
        merged[i] = [o if o is not None else again.get(p) for p, o in zip(ps, got)]
    return {"pieces": merged, "memo": m2["memo"], "cost_usd": round(first["cost_usd"] + m2["cost_usd"], 4),
            "calls": first["calls"] + m2["calls"]}


JOINS = ("layers", "ours_split", "firm_split")   # E16: each one alone, switched on by name
FLAT_UNITS = ("m", "m2", "m3")
STOP = {"with", "and", "the", "for", "from", "into", "onto", "over", "under", "type", "extra", "allow"}


def _head(ln: dict, n: int = 2) -> tuple:
    """The first words of a line: how an estimator names the item before saying where it goes."""
    return tuple(re.findall(r"[a-z0-9.]+", str(ln.get("description") or "").lower())[:n])


def _content(ln: dict) -> set:
    return {w for w in re.findall(r"[a-z]{4,}", str(ln.get("description") or "").lower()) if w not in STOP}


def match_groups(firm: list[dict], ours: list[dict], pieces_by_ref: dict, kinds: dict, joins=()) -> list[dict]:
    """Item groups built from the judge's own matches, plain code (E15): a firm measured line (not "item") and every
    line of ours one of its pieces was matched to are one item; items sharing a line on either side are joined.

    The judge names ONE of our lines per piece, so an item we write per area (screed GF, screed upper floors) gets
    one line in. Two joins finish the item from lines nobody else claimed, and never move a matched line (E16):
      ours_split  our line no firm line matched, same NRM code, unit and first two words as one of our lines in
                  exactly one group, and measured (not a provisional sum): it joins that group's total.
      firm_split  firm measured line the judge found nothing for, same NRM code and unit as a firm line in exactly
                  one group and a shared word: it joins that group's firm total as "firm_extra", never scored right
                  (no match of its own), so it can only make the total stricter or fairer, not add a right line."""
    fr = {f["ref"]: f for f in firm}
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    measured = lambda f: kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
    for ref, got in pieces_by_ref.items():
        f = fr.get(ref)
        if not f or not measured(f):
            continue
        find(("f", ref))
        for o in got or []:
            if o:
                parent[find(("o", o))] = find(("f", ref))
    extra: dict = {}
    if "ours_split" in joins:
        by_key = defaultdict(set)
        for o in ours:
            if ("o", o["ref"]) in parent and o.get("code") and o.get("unit"):
                by_key[(o["code"], o["unit"], _head(o))].add(find(("o", o["ref"])))
        for o in ours:
            roots = by_key.get((o.get("code"), o.get("unit"), _head(o))) if ("o", o["ref"]) not in parent else None
            if roots and len(roots) == 1 and not named_only(o):
                parent[find(("o", o["ref"]))] = next(iter(roots))
    if "firm_split" in joins:
        with_ours = {find(n) for n in parent if n[0] == "o"}
        for f in firm:
            if find(("f", f["ref"])) in with_ours or not measured(f) or not f.get("code") or f.get("quantity") is None:
                continue
            words = _content(f)
            roots = {find(("f", g["ref"])) for g in firm if ("f", g["ref"]) in parent and g.get("code") == f["code"]
                     and g.get("unit") == f["unit"] and find(("f", g["ref"])) in with_ours and words & _content(g)}
            if len(roots) == 1:
                extra.setdefault(next(iter(roots)), []).append(f["ref"])
    groups = defaultdict(lambda: {"firm": [], "ours": []})
    for node in list(parent):
        side, ref = node
        groups[find(node)]["firm" if side == "f" else "ours"].append(ref)
    out = []
    for root, g in groups.items():
        if not g["firm"]:
            continue
        grp = {"firm": sorted(g["firm"]), "ours": sorted(g["ours"])}
        if extra.get(root):
            grp["firm_extra"] = sorted(extra[root])
        out.append(grp)
    return out


def _side_total(lines: list[dict], layers: bool) -> dict:
    """Total per unit. With layers, a length, area or volume that repeats exactly on one side counts once: the
    same surface written again for its next layer (board, then skim) is one area, not two (E16)."""
    tot, seen = defaultdict(float), set()
    for x in lines:
        if not x.get("unit") or x.get("quantity") is None:
            continue
        key = (x["unit"], round(float(x["quantity"]), 2))
        if layers and x["unit"] in FLAT_UNITS and x["quantity"] > 0:
            if key in seen:
                continue
            seen.add(key)
        tot[x["unit"]] += x["quantity"]
    return tot


def qty_right(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, joins=()) -> dict:
    """Headline (E14, E15): of the firm's measured lines with a quantity (not "item"), the share whose item group
    totals within 25% of the firm's total, per unit. A line whose group has nothing of ours in its unit is not right.
    "Found" alone is not enough: a take-off of another house names most of the same kinds of work."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    layers = "layers" in joins
    right, out_groups = set(), []
    for grp in groups:
        fs = _side_total([fr[r] for r in grp["firm"] + grp.get("firm_extra", []) if r in fr], layers)
        os_ = _side_total([orr[r] for r in grp["ours"] if r in orr], layers)
        ok = {u for u in fs if fs[u] and u in os_ and abs(os_[u] / fs[u] - 1) <= 0.25 + 1e-9}
        mine = {r for r in grp["firm"] if r in fr and fr[r].get("unit") in ok}
        right |= mine
        out_groups.append(grp | {"right": sorted(mine)})
    base = [f for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None]
    n = sum(1 for f in base if f["ref"] in right)
    return {"qty_lines": len(base), "qty_right": n, "headline_qty": round(n / len(base), 4) if base else None,
            "qty_groups": out_groups}


# step 9 -----------------------------------------------------------------------------------------------------------
NAMED_ONLY = re.compile(r"\s*(provisional|prov\.? ?sum|p\.?c\.? sum|ps|allow)", re.I)


def named_only(o: dict) -> bool:
    """Our line names the work but measures nothing: a provisional sum, an allowance, or no quantity."""
    return bool(NAMED_ONLY.match(str(o.get("description") or ""))) or o.get("quantity") in (None, "")


def score(firm: list[dict], kinds: dict, matched: dict, ours: list[dict], totals: dict | None = None) -> dict:
    """Measured: covered when its one piece is found; quantity on that pair. Package: share of pieces found.
    Headline: (measured covered + package shares) / (measured + package lines). Headline measured: the same, counting
    only pieces found on our lines that carry a quantity (not a provisional sum or allowance), so naming a thing
    without measuring it does not count (E14)."""
    n = Counter(kinds.get(N._key(f), "package") for f in firm)
    m_cov, p_share, qc, qok, m_meas, p_meas = 0, 0.0, 0, 0, 0, 0.0
    for i, f in enumerate(firm):
        kind = kinds.get(N._key(f), "package")
        got = matched.get(i)
        if not got:
            continue
        found = [o for o in got if o is not None]
        meas = [o for o in found if not named_only(ours[o])]
        if kind == "measured" and found:
            m_cov += 1
            m_meas += bool(meas)
            ok = N.qty_ok(f, ours[found[0]])
            if ok is not None:
                qc += 1
                qok += ok
        elif kind == "package":
            p_share += len(found) / len(got)
            p_meas += len(meas) / len(got)
    nm, np_ = n["measured"], n["package"]
    share = lambda a, b: round(a / b, 4) if b else None
    out = {"measured_n": nm, "measured_covered": m_cov, "package_n": np_, "package_found": round(p_share, 2),
           "allowance_n": n["allowance"], "running_n": n["running"],
           "headline": share(m_cov + p_share, nm + np_), "measured": share(m_cov, nm), "package": share(p_share, np_),
           "headline_measured": share(m_meas + p_meas, nm + np_),
           "qty_comparable": qc, "qty_ok": qok}
    if totals:
        out |= {"totals_compared": totals["compared"], "totals_within_tolerance": totals["within_tolerance"],
                "totals_within_25": totals["within_25"]}
    return out


# the runner -------------------------------------------------------------------------------------------------------
def judge_job(golden: Path, jd: Path, call, votes: int = 3, with_totals: bool = True) -> dict:
    firm, ours = Q.job_lines(golden, jd)                                        # step 1 (ours carry their codes)
    gdir = golden / jd.name
    read = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    write = lambda p, d: p.write_text(json.dumps(d, indent=0) + "\n", encoding="utf-8")
    tags, c2 = N.tag(firm, call, read(gdir / "nrm-tags.json"))                  # step 2
    write(gdir / "nrm-tags.json", tags)
    for ln in firm:
        ln["code"] = tags.get(N._key(ln))
    kinds, c3 = K.tag(firm, call, read(gdir / K.FILE))                          # step 3
    write(gdir / K.FILE, kinds)
    pmap, c4 = pieces(firm, kinds, call, read(gdir / PIECES_FILE))              # step 4
    write(gdir / PIECES_FILE, pmap)
    m = match(firm, ours, pmap, call, read(gdir / MEMO_FILE), votes)            # steps 5 to 7
    m = second_pass(firm, ours, pmap, m, call, votes)                           # step 6b: whole take-off
    write(gdir / MEMO_FILE, m["memo"])
    totals, c8 = None, 0.0
    if with_totals:                                                             # step 8
        keep = jd / "plain" / Q.FILE
        made, c8 = Q.make_groups(firm, ours, call, (read(keep) or {}).get("made"))
        totals = Q.compare(firm, ours, made)
        keep.write_text(json.dumps({"made": made, "result": totals, "cost_usd": c8}, indent=1) + "\n", encoding="utf-8")
    s = score(firm, kinds, m["pieces"], ours, totals)                           # step 9
    by_ref = {firm[i]["ref"]: [ours[o]["ref"] if o is not None else None for o in v] for i, v in m["pieces"].items()}
    q = qty_right(firm, ours, match_groups(firm, ours, by_ref, kinds), kinds)    # headline: groups from the matches
    s |= {k: v for k, v in q.items() if k != "qty_groups"}
    s["cost_usd"] = round(c2 + c3 + c4 + m["cost_usd"] + c8, 4)
    (jd / "plain" / OUT_FILE).write_text(json.dumps(                            # step 10
        {"score": s, "pieces": by_ref, "qty_groups": q["qty_groups"]}, indent=1) + "\n", encoding="utf-8")
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge_flow", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--votes", type=int, default=3)
    ap.add_argument("--no-totals", action="store_true", help="skip step 8 (totals by item)")
    ap.add_argument("--no-memo", action="store_true", help="forget saved piece answers (to measure judge noise)")
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 300)
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    print("| Run | Job | Quantity right | Headline | Found and measured | Measured | Package | Allowance n | Running n | Qty ok (pairs) | Totals within 25% |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for run in a.runs:
        R.check_out(run, a.golden)
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / "takeoff.csv").exists():
                continue
            if a.no_memo:
                (a.golden / jd.name / MEMO_FILE).unlink(missing_ok=True)
            s = judge_job(a.golden, jd, call, a.votes, not a.no_totals)
            print(f"| {run.name} | {jd.name} | {pct(s.get('headline_qty'))} | {pct(s['headline'])} | {pct(s['headline_measured'])} | {pct(s['measured'])} ({s['measured_n']}) | "
                  f"{pct(s['package'])} ({s['package_n']}) | {s['allowance_n']} | {s['running_n']} | "
                  f"{s['qty_ok']}/{s['qty_comparable']} | {pct(s.get('totals_within_25'))} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
