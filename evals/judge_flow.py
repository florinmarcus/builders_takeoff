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

from evals import count_once as CO
from evals import judge as J
from evals import judge_nrm as N
from evals import kinds as K
from evals import qty_groups as Q
from evals import run as R
from extract import dictionary as DI

PIECES_PROMPT = Path(__file__).with_name("prompts") / "package_parts.v1.md"
MATCH_PROMPT = Path(__file__).with_name("prompts") / "part_match.v1.md"
PIECES_FILE, MEMO_FILE, OUT_FILE = "pieces.json", "flow-memo.json", "judge-flow.json"
CHUNK = 40
WORKERS = 4                     # model calls at once: each (chunk, vote) is one (W1.34)


class ModeError(ValueError):
    """A judge-flow.json scored under another counting mode (or none recorded), or by another judge, than the reader
    asks for."""


JUDGE_MODES = ("pair", "node")      # pair: this judge matches our lines to the firm's; node: evals/judge_node (ADR 0056)


def judge_mode(data: dict) -> str:
    """The judge that made a judge-flow.json: 'node' when it says so, else 'pair' (every file before ADR 0056)."""
    return (data.get("score") or {}).get("judge_mode") or "pair"


def groups_from(data: dict, firm: list[dict], ours: list[dict], kinds: dict) -> list[dict]:
    """Item groups rebuilt from a judge-flow.json's saved answers, by its own judge: the pair judge's matches, or the
    node judge's placements. No model."""
    if judge_mode(data) == "node":
        from evals import judge_node as JN
        return JN.node_groups(firm, ours, data["nodes"])
    return match_groups(firm, ours, data["pieces"], kinds, data.get("more"))


def pieces_of(data: dict, where) -> dict:
    """The pair judge's matches; a node-judge file has none, and a reader that needs them refuses it."""
    if judge_mode(data) != "pair":
        raise ModeError(f"{where}: judged by nodes; this reader needs the pair judge's matches")
    return data["pieces"]


def mode_stamp(golden: Path | None, job: str | None, once: bool, bykey: bool = False, join: bool = False,
               pull: bool = False) -> dict:
    """What a score was counted with (ADR 0053): count_mode plain|once|once-key; with once, the hash of the counting
    rule (count_once) and of the firm area-tag rules the job's tags were made with. Saved in judge-flow.json score.
    once-key: once, with the judge's groups mended by key (key_regroup, E38). "+join": our storey lines of one total
    joined into the group of their sibling (storey_join, E41). "+pull": our unmatched lines of a group's NRM 1
    item family pulled into it, a firm group with none of ours paired with its one candidate (code_pull, ADR 0081)."""
    tail = ("+join" if join else "") + ("+pull" if pull else "")
    if not once:
        return {"count_mode": "plain" + tail, "count_rules": None, "tags_rules": None}
    p = golden / job / CO.TAGS if golden and job else None
    tags = json.loads(p.read_text(encoding="utf-8")).get("rules_sha256") if p and p.exists() else None
    return {"count_mode": ("once-key" if bykey else "once") + tail, "count_rules": CO.RULES_SHA, "tags_rules": tags}


def load_flow(jd: Path, mode: str | None = None, golden: Path | None = None, judge: str | None = None) -> dict:
    """judge-flow.json of one job, refused (ModeError) when it records no count mode, another mode than `mode`, or,
    in once mode with golden given, other counting or tag rules than today's, or another judge than `judge`. Every
    reader of saved groups uses it."""
    p = jd / "plain" / OUT_FILE
    data = json.loads(p.read_text(encoding="utf-8"))
    if judge and judge_mode(data) != judge:
        raise ModeError(f"{p}: judged by {judge_mode(data)}, asked for {judge}")
    s = data.get("score") or {}
    got = s.get("count_mode")
    if got is None:
        raise ModeError(f"{p}: no count mode recorded; stamp it with "
                        f"python -m evals.qty_compare rescore --golden IDEAL --runs RUN [--once]")
    if mode and got != mode:
        raise ModeError(f"{p}: scored {got}, asked for {mode}")
    if got.startswith("once") and golden is not None:
        want = mode_stamp(golden, jd.name, True)
        bad = [k for k in ("count_rules", "tags_rules") if s.get(k) != want[k]]
        if bad:
            raise ModeError(f"{p}: scored with other {', '.join(bad)} than today's; rescore it")
    return data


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


def _our_idx(o, short: list[dict]):
    o = str(o or "")
    return int(o[1:]) - 1 if o[:1] == "O" and o[1:].isdigit() and 0 < int(o[1:]) <= len(short) else None


def ask_match(items: list[tuple[str, str]], short: list[dict], call, more: dict | None = None) -> tuple[dict, float]:
    """{piece id: our index or None} for one vote; pieces the answer leaves out are missing from the dict. A list
    answer (part_match.v2: every line of ours that makes the item) gives its first line here and the rest in
    `more` {piece id: [our index, ...]}."""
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
            named = r.get("ours") if isinstance(r.get("ours"), list) else [r.get("ours")]
            idx = [x for x in (_our_idx(o, short) for o in named) if x is not None]
            got[r["piece"]] = idx[0] if idx else None
            if more is not None:
                more[r["piece"]] = list(dict.fromkeys(idx[1:]))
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


def more_vote(primary, votes_more: list, answered: int) -> list:
    """Further lines of ours for a found piece (part_match.v2): a line counts when a majority of the answered votes
    name it, as any of their lines."""
    if primary is None or not answered:
        return []
    n = Counter(x for m in votes_more for x in set(m))
    return sorted(x for x, k in n.items() if x != primary and k * 2 > answered)


def match(firm: list[dict], ours: list[dict], piece_map: dict, call, memo: dict | None, votes: int = 3) -> dict:
    """Steps 5 to 7: {firm index: [our index or None per piece]}, plus cost and counts. A piece keeps its saved
    answer while its text and its shortlist (our lines in that NRM 1 group, word for word) are unchanged. "more"
    holds, per firm index and piece number, further lines of ours that make the same item (part_match.v2 only)."""
    memo = dict(memo or {})
    okeys = [N._key(o) for o in ours]
    where = {}
    for j, k in enumerate(okeys):
        where.setdefault(k, j)
    by_group, sigs = defaultdict(list), {}
    result, more = {}, defaultdict(dict)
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
                if e.get("more"):
                    more[i][n] = [where[k] for k in e["more"] if k in where]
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

    nv = max(1, votes)

    def ask(jv):
        """One vote on one chunk: every (chunk, vote) is its own call, run side by side under the worker limit."""
        (todo, short), _ = jv
        items = [(f"P{k + 1}", p) for k, (_, _, p, _) in enumerate(todo)]
        m = {}
        got, cc = ask_match(items, short, call, m)
        return got, m, cc

    def chunks():
        """The votes back per chunk, in vote order: the same lists the one-after-another loop made."""
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            answers = list(ex.map(ask, [(job, v) for job in jobs for v in range(nv)]))
        for k, (todo, short) in enumerate(jobs):
            mine = answers[k * nv:(k + 1) * nv]
            items = [(f"P{x + 1}", p) for x, (_, _, p, _) in enumerate(todo)]
            yield todo, short, items, [a[0] for a in mine], [a[1] for a in mine], sum(a[2] for a in mine)
    for todo, short, items, votes_got, mores, c in chunks():
        cost += c
        calls += len(votes_got)
        for (i, n, _, mk), (pid, _) in zip(todo, items):
            answered, top = vote([v.get(pid, "missing") for v in votes_got])
            if not answered:
                continue                                # asked again next run
            o = ours.index(short[top]) if top is not None else None
            result[i][n] = o
            memo[mk] = {"ours": okeys[o] if o is not None else None}
            named = [m.get(pid, []) + ([v[pid]] if v.get(pid) is not None else []) for v, m in zip(votes_got, mores)
                     if pid in v]
            extra = [ours.index(short[x]) for x in more_vote(top, named, len(named))]
            if extra:
                more[i][n] = extra
                memo[mk]["more"] = [okeys[x] for x in extra]
    return {"pieces": result, "more": {i: dict(v) for i, v in more.items() if v}, "memo": memo,
            "cost_usd": round(cost, 4), "calls": calls}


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
    merged, more = {}, {i: dict(v) for i, v in (first.get("more") or {}).items()}
    for i, got in first["pieces"].items():
        ps = pmap.get(N._key(firm[i])) or []
        names = pmap2.get(N._key(firm[i]), [])
        again = dict(zip(names, m2["pieces"].get(i, [])))
        again_more = {names[k]: v for k, v in (m2.get("more") or {}).get(i, {}).items()}
        merged[i] = [o if o is not None else again.get(p) for p, o in zip(ps, got)]
        for n, (p, o) in enumerate(zip(ps, got)):
            if o is None and again_more.get(p):
                more.setdefault(i, {})[n] = again_more[p]
    return {"pieces": merged, "more": more, "memo": m2["memo"],
            "cost_usd": round(first["cost_usd"] + m2["cost_usd"], 4), "calls": first["calls"] + m2["calls"]}


def match_groups(firm: list[dict], ours: list[dict], pieces_by_ref: dict, kinds: dict, more: dict | None = None) -> list[dict]:
    """Item groups built from the judge's own matches, plain code (E15): a firm measured line (not "item") and every
    line of ours one of its pieces was matched to are one item; items sharing a line on either side are joined.
    `more` {firm ref: [our ref, ...]}: further lines the judge named for the same item (part_match.v2)."""
    fr = {f["ref"]: f for f in firm}
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for ref, got in pieces_by_ref.items():
        f = fr.get(ref)
        if not f or kinds.get(N._key(f)) != "measured" or f.get("unit") in (None, "", "item"):
            continue
        find(("f", ref))
        for o in list(got or []) + list((more or {}).get(ref) or []):
            if o:
                parent[find(("o", o))] = find(("f", ref))
    groups = defaultdict(lambda: {"firm": [], "ours": []})
    for node in list(parent):
        side, ref = node
        groups[find(node)]["firm" if side == "f" else "ours"].append(ref)
    return [{"firm": sorted(g["firm"]), "ours": sorted(g["ours"])} for g in groups.values() if g["firm"]]


def _keys(line: dict) -> set[tuple[str, str, str]]:
    """(faces, storey, unit) of a line's keyed cells; storey unknown or our whole-building line give no key."""
    return {(c["faces"], c["storey"], c["unit"]) for c in CO.cells(line)
            if c["storey"] not in (CO.UNKNOWN, CO.ALL)}


def key_regroup(firm: list[dict], ours: list[dict], groups: list[dict]) -> tuple[list[dict], list[dict]]:
    """Mend the judge's groups by key (E38), in code, after the match: a keyed firm line (faces and a known storey)
    whose group holds none of our lines of its faces, storey and unit moves to the group that holds our line of that
    key (the group with the most of our lines of it; ties: the first). A firm line with no such line of ours stays.
    Returns (groups, moves); a group left with no firm line is dropped, as match_groups drops one."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    gk = [set().union(*(_keys(orr[o]) for o in g["ours"] if o in orr)) if g["ours"] else set() for g in groups]
    home: dict[tuple, int] = {}
    for k in {k for ks in gk for k in ks}:
        best = max(range(len(groups)), key=lambda i: (sum(1 for o in groups[i]["ours"] if o in orr and k in _keys(orr[o])),
                                                       -i))
        home[k] = best
    out = [{"firm": list(g["firm"]), "ours": list(g["ours"])} for g in groups]
    moves = []
    for i, g in enumerate(groups):
        for r in g["firm"]:
            ks = _keys(fr[r]) if r in fr else set()
            if len(ks) != 1:
                continue
            k = next(iter(ks))
            if k in gk[i] or k not in home or home[k] == i:
                continue
            out[i]["firm"].remove(r)
            out[home[k]]["firm"].append(r)
            moves.append({"ref": r, "key": list(k), "from": i, "to": home[k]})
    return [{"firm": sorted(g["firm"]), "ours": sorted(g["ours"])} for g in out if g["firm"]], moves


KEY_ID = re.compile(r"^k:([^/]+)/([^/]+)/([^/]+)/(.+)$")    # draft v13 line id: k:<entry>/<building>/<storey>/<part>
WHOLE_STOREY = {"all", "whole", ""}
STOREY_WORDS = re.compile(r"\b(?:lower\s+)?(?:ground|first|second|third|fourth|top)\s+floors?\b"
                          r"|\b(?:gf|ff|sf|tf)\b(?!\s*-?\s*\d)|\blevel\s*\d+\b", re.I)


def text_stem(o: dict) -> tuple | None:
    """Sibling key of an un-keyed line (E75, both routes alike): NRM 1 code, unit, layer and the description with its
    storey words removed (ground / first / second / GF / FF / level n). None when the description names no storey."""
    d = " ".join(str(o.get("description") or "").split())
    if not STOREY_WORDS.search(d) or not o.get("code"):
        return None
    rest = re.sub(r"[\s,;:()\-]+", " ", STOREY_WORDS.sub(" ", d)).strip().lower()
    return ("t", o.get("code"), o.get("unit"), o.get("layer"), rest)


def storey_stem(o: dict) -> tuple | None:
    """What one storey line of ours shares with its siblings under one total row (draft v10, map v6): its words
    without the storey and place words code added, the measures it cites without their storey, its layer, unit and
    NRM 1 code. None for a line that is not one storey of a measured line. Draft v13 (E75): the line id without its
    storey segment (entry, building, part), with layer and unit."""
    m = KEY_ID.match(str(o.get("line_id") or ""))
    if m:
        if m.group(3).lower() in WHOLE_STOREY:
            return None
        return ("k", m.group(1), m.group(2), m.group(4), o.get("layer"), o.get("unit"))
    cs = o.get("cells") or {}
    if not cs:
        return text_stem(o)
    sts = {k.partition(".")[2] for k in cs}
    if len(sts) != 1 or not next(iter(sts)):
        return None
    st = next(iter(sts)).upper()
    d = " ".join(str(o.get("description") or "").split())
    m = re.search(rf", {re.escape(st)}(?: \(.*\))?$", d)
    if not m:
        return None
    return (d[:m.start()], tuple(sorted({k.partition(".")[0] for k in cs})), o.get("layer"), o.get("unit"), o.get("code"))


def storey_join(ours: list[dict], groups: list[dict], firm: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """Join our storey lines of one total into the judge's group (E41), in code, after the match. Draft v10 writes a
    measured line over several storeys as a total row (not scored: no quantity) and one line per storey. The judge
    may pair a firm line for the whole building with one storey line and leave the others unpaired; its group then
    holds a part of our quantity. A sibling (same storey_stem, another storey) that is in no group joins the group
    of the first sibling found there. A sibling the judge put in a group of its own stays there. Firm lines never
    move. With firm given (E75): only into a group whose firm lines have no known storey (their area tag says none),
    so a firm line for one storey is never compared with our other storeys. Returns (groups, joins)."""
    fst = {f["ref"]: f.get("storey") for f in firm or []}
    open_ = lambda g: firm is None or all(fst.get(r) in (None, "", CO.UNKNOWN) for r in g["firm"])
    sib: dict[tuple, list[str]] = defaultdict(list)
    for o in ours:
        k = storey_stem(o)
        if k:
            sib[k].append(o["ref"])
    orr = {o["ref"]: o for o in ours}
    taken = {r for g in groups for r in g["ours"]}
    out, joins = [], []
    for i, g in enumerate(groups):
        add = []
        for r in (g["ours"] if open_(g) else []):
            k = storey_stem(orr[r]) if r in orr else None
            for s in sib.get(k, []) if k else []:
                if s not in taken:
                    taken.add(s)
                    add.append(s)
                    joins.append({"ref": s, "to": i, "with": r})
        out.append({"firm": list(g["firm"]), "ours": sorted(g["ours"] + add)})
    return out, joins


def sub_code(code: str | None) -> str | None:
    """The NRM 1 sub-element, three levels ("5.8.2.1" -> "5.8.2"); None when the code has fewer levels or none."""
    m = N.CODE_RE.match(code or "")
    parts = m.group(1).split(".") if m else []
    return ".".join(parts[:3]) if len(parts) >= 3 else None


def element_code(code: str | None) -> str | None:
    """The NRM 1 element, two levels ("5.6.1" -> "5.6"); None when the code has fewer levels or none."""
    m = N.CODE_RE.match(code or "")
    parts = m.group(1).split(".") if m else []
    return ".".join(parts[:2]) if len(parts) >= 2 else None


# One item family (ADR 0081): a dictionary node's stem, or this small alias table for one item drawn on two nodes.
# Never a table of things that only share a sub-code (radiators are not towel rails; a screen is not a shower).
FAMILY_ALIAS = {"towel_warmer": "towel_rail", "level_shower": "shower_tray"}
UNIT_TAIL = re.compile(r"_(nr|m|m2|m3|item|t|kg)$")


def family(node: str | None) -> str | None:
    """The item family of a dictionary node: 'heating.towel_rail_nr' -> 'towel_rail', 'local_heat.towel_warmer_nr'
    -> 'towel_rail' (FAMILY_ALIAS). None for no node, an 'other' node or a general one (it cannot prove an item)."""
    stem = UNIT_TAIL.sub("", str(node or "").strip().rsplit(".", 1)[-1])
    if not stem or stem == "other" or stem.startswith("general") or ".other" in str(node):
        return None
    return FAMILY_ALIAS.get(stem, stem)


_NODE_ELEMENT: dict[str, str] = {}


def node_element(node: str | None) -> str | None:
    """The NRM 1 element (x.y) the data dictionary places a node in: 'ext_wall.dpc_m' -> '2.5', 'fnd.dpc_m' -> '1.1'.
    A merged id follows its merge. None for no node, a group's `other`, or an id the dictionary does not hold."""
    if not _NODE_ELEMENT:
        dic = DI.load()
        _NODE_ELEMENT.update({n["id"]: element_code(n["element"]) for n in DI.nodes(dic)})
        _NODE_ELEMENT.update({a: _NODE_ELEMENT[t] for a, t in (dic.get("merged") or {}).items() if t in _NODE_ELEMENT})
    return _NODE_ELEMENT.get(str(node or "").strip())


# Item words (W1.65): another word a firm line may use for one word of a node's item. Small; a new row needs a case.
WORD_ALIAS = {"dpc": {"damp"}}
WORD_MIN = 3                    # shorter stem words ("up" of build_up) prove nothing
# Composite nodes (W1.66): a node whose stem names a set of layers or parts ("build_up", "system", "kit", "package",
# "room_set") is also named by the parts its dictionary row (`what`) lists, in a UK estimator's plain words. Keyed by
# node, not by word: "system" names gutters on rwg.system_item and drains on drain.system_item. Our own words, no
# firm text. The pair still needs the node's element, the firm sub-code and unit, and one candidate (pairs_item).
COMPOSITE_WORDS = {
    "low_floor.build_up_m2": {"slab", "screed", "hardcore", "blinding", "membrane", "dpm", "insulation", "concrete",
                              "floor", "levelling"},
    "timber_frame.kit_m2": {"frame", "panel"},
    "roof_struct.package_item": {"roof", "framing", "covering"},
    "rwg.system_item": {"gutter", "guttering", "rainwater", "downpipe"},
    "drain.system_item": {"drain", "drainage"},
    "heating.wet_radiator_system_m2": {"heating", "pipework"},
    "comms.av_system_item": {"audio", "visual"},
    "control.system_item": {"control", "bms"},
    "sanitary.room_set_item": {"suite", "sanitaryware", "appliance"},
}


def item_words(node: str | None) -> set[str]:
    """The words of a node's item: its stem and its family, split on '_', WORD_MIN letters or more
    ('low_floor.build_up_m2' -> {'build'}, 'local_heat.towel_warmer_nr' -> {'towel', 'warmer', 'rail'})."""
    stem = UNIT_TAIL.sub("", str(node or "").strip().rsplit(".", 1)[-1])
    return {w for w in f"{stem}_{family(node) or ''}".split("_") if len(w) >= WORD_MIN}


def names_item(node: str | None, text: str | None) -> bool:
    """Does this firm text name the node's item? One item word (or its WORD_ALIAS) is a word of the text, a plural
    's' aside: 'Ground floor build-up' names low_floor.build_up_m2; 'Concrete strip foundation' does not name
    fnd.dpc_m. A composite node is also named by its parts (COMPOSITE_WORDS, W1.66): 'Ground bearing slab, DPM and
    screed' names low_floor.build_up_m2. Plain word match, no model."""
    toks = set(re.findall(r"[a-z0-9]+", str(text or "").lower()))
    toks |= {t[:-1] for t in toks if len(t) > WORD_MIN and t.endswith("s")}
    return (any(({w} | WORD_ALIAS.get(w, set())) & toks for w in item_words(node))
            or bool(COMPOSITE_WORDS.get(str(node or "").strip(), set()) & toks))


def pairs_item(o: dict, element: str | None, texts: list[str] | None = None) -> bool:
    """May this line of ours be the one candidate of a firm group of NRM 1 element `element` (ADR 0081, W1.63, W1.65)?
    Its node must be of an item family (family), sit in that element in the dictionary, and the item must be named in
    one of the firm lines' texts (names_item). The line's sub-code alone is the section it was written under, not the
    item; the element is not the item either: fnd.dpc_m sits in 1.1.1 beside fnd.strip_m, and a DPC is no strip
    foundation. A floor build-up (low_floor.build_up_m2, 1.1) is the firm's 1.1.3 'Ground floor build-up'."""
    node = o.get("node")
    return (bool(element) and family(node) is not None and node_element(node) == element
            and any(names_item(node, t) for t in texts or []))


def code_pull(firm: list[dict], ours: list[dict], groups: list[dict]) -> tuple[list[dict], dict]:
    """Mend the judge's groups in code, after the match and the storey join (ADR 0081, replacing ADR 0076's rule).
    1. Family pull. A line of ours the judge left in no group joins a group when all hold:
      - it has a quantity, a unit, a node of an item family (family) and a code of two levels or more;
      - the group holds a line of ours of the same family and NRM 1 element (x.y): the same item, on another node or
        another sub-code of one element (towel rail 5.6.1 and towel warmer 5.6.2), never a different item that only
        shares the sub-code (radiators beside a towel rail);
      - the group holds a firm line in its unit.
    2. One-candidate pair. A group of firm lines with no line of ours takes the one line of ours, still in no group,
       with a quantity and the sub-code (x.y.z) and unit of its firm lines (and their room, when both sides name
       one), whose node is of the firm lines' NRM 1 element (W1.63) and whose item a firm line's text names (W1.65;
       pairs_item): code and unit alone, then element alone, joined a DPC to a strip foundation. Two candidates, or one line wanted by two groups: nothing moves (logged).
    Exactly one group must qualify for a pull: two or more, and the line stays out (logged). A line in a group never
    moves; firm lines never move. Returns (groups, log): log {"pulled": [{ref, group, why}], "paired": [{ref, group,
    why}], "left_out": [{ref, groups, why}]}."""
    fr = {f["ref"]: f for f in firm}
    orr = {o["ref"]: o for o in ours}
    taken = {r for g in groups for r in g["ours"]}
    out = [dict(g, ours=list(g["ours"])) for g in groups]
    log = {"pulled": [], "paired": [], "left_out": []}
    units = [{fr[r].get("unit") for r in g["firm"] if r in fr} for g in groups]
    fams = [{(family(orr[r].get("node")), element_code(orr[r].get("code"))) for r in g["ours"] if r in orr}
            for g in groups]
    for o in ours:
        k = (family(o.get("node")), element_code(o.get("code")))
        if o["ref"] in taken or None in k or not o.get("unit") or o.get("quantity") is None:
            continue
        hit = [i for i in range(len(groups)) if k in fams[i] and o["unit"] in units[i]]
        why = f"unmatched; family {k[0]} of {k[1]} in {o['unit']}"
        if len(hit) == 1:
            out[hit[0]]["ours"] = sorted(out[hit[0]]["ours"] + [o["ref"]])
            taken.add(o["ref"])
            log["pulled"].append({"ref": o["ref"], "group": hit[0], "why": why})
        elif hit:
            log["left_out"].append({"ref": o["ref"], "groups": hit, "why": why + f" in {len(hit)} groups"})
    room = lambda x: " ".join(str(x.get("room") or "").lower().split()) or None
    want: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(out):
        fl = [fr[r] for r in g["firm"] if r in fr]
        keys = {(sub_code(f.get("code")), f.get("unit")) for f in fl}
        if g["ours"] or len(keys) != 1 or None in next(iter(keys)):
            continue
        rooms = {room(f) for f in fl} - {None}
        cand = [o for o in ours if o["ref"] not in taken and o.get("quantity") is not None
                and (sub_code(o.get("code")), o.get("unit")) in keys
                and pairs_item(o, element_code(next(iter(keys))[0]), [f.get("description") for f in fl])
                and not (rooms and room(o) and room(o) not in rooms)]
        if len(cand) == 1:
            want[cand[0]["ref"]].append(i)
        elif cand:
            log["left_out"].append({"ref": None, "groups": [i], "why": f"no line of ours; {len(cand)} candidates of "
                                    f"{'/'.join(map(str, next(iter(keys))))}: {', '.join(o['ref'] for o in cand)}"})
    for ref, gs in want.items():
        k = (sub_code(orr[ref].get("code")), orr[ref].get("unit"))
        why = f"no line of ours; the one candidate of {k[0]} in {k[1]}"
        if len(gs) == 1:
            out[gs[0]]["ours"] = [ref]
            log["paired"].append({"ref": ref, "group": gs[0], "why": why})
        else:
            log["left_out"].append({"ref": ref, "groups": gs, "why": why + f" for {len(gs)} groups"})
    return out, log


def side_total(lines: list[dict], once: bool = False) -> dict:
    """Total per unit of one side of an item group. With once (E25, ADR 0052, both sides alike): the one counting
    rule, evals/count_once.py (each faces and storey once whatever its layers; un-keyed lines: equal areas within 0.5%
    once, a wall once not per leaf)."""
    if once:
        return CO.count_once(lines)
    tot = defaultdict(float)
    for x in lines:
        if x.get("unit") and x.get("quantity") is not None:
            tot[x["unit"]] += float(x["quantity"])
    return tot


# Bands (W1.52, ADR 0074): quantities are never exact, so a score is a spread over bands, by number only, never a word
# label. Per firm line: |ours / firm - 1| on its item group's totals in his unit (count once when asked).
BANDS = ("b10", "b25", "b50", "over50", "unit_mismatch", "not_found")        # exclusive, every counted line in one
BAND_WORDS = {"b10": "<=10%", "b25": "10-25%", "b50": "25-50%", "over50": ">50%",
              "unit_mismatch": "unit mismatch", "not_found": "not found"}
CUM = (("le10", 0.10), ("le25", 0.25), ("le50", 0.50))                       # cumulative: within 10, 25, 50%
CUM_WORDS = {"le10": "within 10%", "le25": "within 25%", "le50": "within 50%"}
CUM_OF = {"le10": {"b10"}, "le25": {"b10", "b25"}, "le50": {"b10", "b25", "b50"}}
EPS = 1e-9


def band_of(ours_total: float, firm_total: float) -> str:
    """The exclusive band of one total against the firm's: an edge (exactly 10, 25 or 50%) falls in the lower band."""
    if not firm_total:
        return "over50"
    d = abs(ours_total / firm_total - 1)
    for (key, tol), band in zip(CUM, BANDS):
        if d <= tol + EPS:
            return band
    return "over50"


def group_bands(grp: dict, fr: dict, orr: dict, once: bool = False) -> dict[str, str]:
    """{firm ref: band} for the firm lines of one item group. Ours in his unit: the band of the totals. Ours there,
    none in his unit: unit mismatch. Nothing of ours, or a node judge's generic node (it cannot prove a match, E79):
    not found."""
    fs = side_total([fr[r] for r in grp["firm"] if r in fr], once)
    os_ = side_total([orr[r] for r in grp["ours"] if r in orr], once)
    native = set(os_)
    for r in grp["ours"]:                       # a sourced second unit (alt_units), only where we have none native
        for u, v in ((orr.get(r) or {}).get("also") or {}).items():
            if u not in native:
                os_[u] += v
    out = {}
    for r in grp["firm"]:
        if r not in fr:
            continue
        u = fr[r].get("unit")
        if grp.get("generic") or not [o for o in grp["ours"] if o in orr]:
            out[r] = "not_found"
        elif u in os_:
            out[r] = band_of(os_[u], fs.get(u, 0.0))
        else:
            out[r] = "unit_mismatch"
    return out


def base_of(firm: list[dict], kinds: dict) -> list[dict]:
    """The counted firm lines: measured, with a quantity and a unit other than item."""
    return [f for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None]


def ref_bands(firm: list[dict], ours: list[dict], groups: list[dict], once: bool = False) -> dict[str, str]:
    """{firm ref: band} over every grouped firm line; a line in no group is not found (callers default it)."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    out = {}
    for grp in groups:
        out |= group_bands(grp, fr, orr, once)
    return out


def bands(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, once: bool = False) -> dict:
    """The bands of one job and draft, from its item groups (the saved matches; no new matching): the count in each
    exclusive band and the cumulative shares within 10, 25 and 50%. "le25" is the old quantity right."""
    rb = ref_bands(firm, ours, groups, once)
    base = base_of(firm, kinds)
    of = {f["ref"]: rb.get(f["ref"], "not_found") for f in base}
    counts = {b: sum(1 for v in of.values() if v == b) for b in BANDS}
    n = len(base)
    cum = {k: sum(counts[b] for b in CUM_OF[k]) for k, _ in CUM}
    return {"lines": n, "counts": counts, "cum": cum,
            "shares": {k: round(v / n, 4) if n else None for k, v in cum.items()}, "refs": of}


def band_text(n: int, total: int) -> str:
    """The one way a band is printed: 'n/N = p%'."""
    return f"{n}/{total} = {100 * n / total:.0f}%" if total else "-"


def qty_right(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, once: bool = False) -> dict:
    """Headline (E14, E15): of the firm's measured lines with a quantity (not "item"), the share whose item group
    totals within 25% of the firm's total, per unit. A line whose group has nothing of ours in its unit is not right.
    "Found" alone is not enough: a take-off of another house names most of the same kinds of work.
    once: the one counting rule (evals/count_once.py), both sides alike (E25, ADR 0052).
    Bands (ADR 0074): each group also keeps {firm ref: band}; "right" is the within 25% band, kept for old readers."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    right, out_groups = set(), []
    for grp in groups:
        gb = group_bands(grp, fr, orr, once)
        mine = {r for r, b in gb.items() if b in CUM_OF["le25"]}
        right |= mine
        out_groups.append(grp | {"right": sorted(mine), "bands": gb})
    base = base_of(firm, kinds)
    n = sum(1 for f in base if f["ref"] in right)
    b = bands(firm, ours, groups, kinds, once)
    return {"qty_lines": len(base), "qty_right": n, "headline_qty": round(n / len(base), 4) if base else None,
            "bands": b["counts"], "bands_within": b["cum"], "qty_groups": out_groups}


# step 9 -----------------------------------------------------------------------------------------------------------
NAMED_ONLY = re.compile(r"\s*(provisional|prov\.? ?sum|p\.?c\.? sum|ps\b|allow)", re.I)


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
    p = jd / "plain" / OUT_FILE
    if p.exists() and judge_mode(json.loads(p.read_text(encoding="utf-8"))) != "pair":
        raise ModeError(f"{p}: judged by nodes; the pair judge never writes over another judge")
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
    more = {firm[i]["ref"]: sorted({ours[o]["ref"] for x in v.values() for o in x}) for i, v in (m.get("more") or {}).items()}
    q = qty_right(firm, ours, match_groups(firm, ours, by_ref, kinds, more), kinds)    # headline: groups from the matches
    s |= {k: v for k, v in q.items() if k != "qty_groups"} | mode_stamp(golden, jd.name, False) | {"judge_mode": "pair"}
    s["cost_usd"] = round(c2 + c3 + c4 + m["cost_usd"] + c8, 4)
    (jd / "plain" / OUT_FILE).write_text(json.dumps(                            # step 10
        {"score": s, "pieces": by_ref, "more": more, "match_prompt": MATCH_PROMPT.name,
         "qty_groups": q["qty_groups"]}, indent=1) + "\n", encoding="utf-8")
    return s


def main(argv: list[str] | None = None) -> int:
    global MATCH_PROMPT
    ap = argparse.ArgumentParser(prog="python -m evals.judge_flow", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--votes", type=int, default=3)
    ap.add_argument("--no-totals", action="store_true", help="skip step 8 (totals by item)")
    ap.add_argument("--no-memo", action="store_true", help="forget saved piece answers (to measure judge noise)")
    ap.add_argument("--match-prompt", default="part_match.v1.md", help="match prompt file in evals/prompts (step 6)")
    ap.add_argument("--jobs", nargs="*", help="only these jobs (F-0xx)")
    a = ap.parse_args(argv)
    MATCH_PROMPT = MATCH_PROMPT.with_name(a.match_prompt)
    call = J.claude_call(a.model, 2.0, 300)
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    print("| Run | Job | Quantity right | Headline | Found and measured | Measured | Package | Allowance n | Running n | Qty ok (pairs) | Totals within 25% |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for run in a.runs:
        R.check_out(run, a.golden)
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / "takeoff.csv").exists() or (a.jobs and jd.name not in a.jobs):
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
