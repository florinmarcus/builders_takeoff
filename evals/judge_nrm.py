"""Judge v2 (ADR 0030): scores a take-off against the ideal set as NRM 1 take-offs.

NRM 1 is the procedure. Several people wrote the firm's take-offs by hand, one line per build-up or one per
material, so a line count is a person's habit. Here each ideal line gets an NRM 1 code (one call per batch, cached
beside the ideal set on the laptop as nrm-tags.json); our lines carry their code in the section column (draft v5).
The judge says "same", "covers" (our line is the element or build-up that includes that work) or "none"; code drops
a "covers" whose NRM 1 group (first two levels) differs. Covered = same + covers. Descriptions only.

    python -m evals.judge_nrm --golden FOLDER --runs RUN_DIR [RUN_DIR ...] [--model sonnet] [--votes 3] [--no-memo]

Verdicts are remembered per job (ADR 0032, judge-memo.json beside the ideal set): only new or changed lines are
judged, 3 times, majority saved.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import ledger
from evals import run as R
from evals.score import TOLERANCE

PROMPT = Path(__file__).with_name("prompts") / "judge.v2.md"
TAG_PROMPT = Path(__file__).with_name("prompts") / "nrm_tag.v1.md"
CARDS = Path(__file__).resolve().parents[1] / "method" / "nrm1-rules.v1.json"
KINDS = ("same", "covers", "none")
TAG_CHUNK = 60
CODE_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\b")


def group(code: str | None) -> str | None:
    """The NRM 1 group element: the first two levels ("2.3.2" -> "2.3", "9" -> "9"); None when unknown."""
    if not code or not CODE_RE.match(code):
        return None
    return ".".join(CODE_RE.match(code).group(1).split(".")[:2])


def _key(ln: dict) -> str:
    text = f"{ln.get('unit') or ln.get('unit_raw') or ''}|{' '.join(str(ln.get('description') or '').split())}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def card_brief() -> list[dict]:
    cards = json.loads(CARDS.read_text(encoding="utf-8"))["cards"]
    return [{"code": c["code"], "element": c["element"], "include": c.get("include"),
             "exclude": c.get("exclude")} for c in cards]


def _ask(call, text: str):
    """One model call. A stall (TimeoutExpired) or a JudgeError from the call is not fatal: returns None and the
    caller retries. Before, either one escaped judge() and lost the whole job's verdicts."""
    try:
        return call(text)
    except (J.JudgeError, subprocess.TimeoutExpired):
        return None


def tag(lines: list[dict], call, cache: dict[str, str] | None = None) -> tuple[dict[str, str], float]:
    """{line key: code} for every line, asking only for keys not in the cache. Returns (cache, cost)."""
    cache = dict(cache or {})
    todo = [ln for ln in lines if _key(ln) not in cache]
    head = TAG_PROMPT.read_text(encoding="utf-8") + "\n\nCARDS:\n" + json.dumps(card_brief(), separators=(",", ":"))
    cost = 0.0
    for s in range(0, len(todo), TAG_CHUNK):
        part = todo[s:s + TAG_CHUNK]
        body = "\n".join(f"L{i + 1} | {ln.get('unit') or ln.get('unit_raw') or ''} | "
                         f"{' '.join(str(ln.get('description') or '').split())[:200]}" for i, ln in enumerate(part))
        rows = []
        for _ in range(2):
            reply = _ask(call, f"{head}\n\nLINES ({len(part)}):\n{body}\n")
            if reply is None:
                continue
            text, c = reply
            cost += c
            try:
                rows = J._json_in(text).get("codes") or []
                break
            except (J.JudgeError, json.JSONDecodeError, AttributeError):
                rows = []
        got = {r.get("line"): str(r.get("code")) for r in rows if isinstance(r, dict)}
        for i, ln in enumerate(part):
            cache[_key(ln)] = got.get(f"L{i + 1}", "other")
    return cache, round(cost, 4)


def our_codes(csv_path: Path) -> dict[str, str]:
    """{description: code} from the section column of our takeoff.csv (draft v5 writes "2.3.2 Roof coverings")."""
    out = {}
    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            m = CODE_RE.match(row.get("section") or "")
            if m:
                out[" ".join((row.get("description") or "").split())] = m.group(1)
    return out


def render(firm: list[dict], ours: list[dict], start: int) -> str:
    def line(tag_, ln):
        unit = ln.get("unit") or ln.get("unit_raw") or ""
        return f"{tag_} | {ln.get('code') or '?'} | {unit} | {' '.join(str(ln.get('description') or '').split())[:200]}"
    f = "\n".join(line(f"F{start + i + 1}", ln) for i, ln in enumerate(firm))
    o = "\n".join(line(f"O{j + 1}", ln) for j, ln in enumerate(ours))
    return (f"{PROMPT.read_text(encoding='utf-8')}\n\nFIRM ({len(firm)} lines):\n{f}\n\n"
            f"OURS ({len(ours)} lines):\n{o}\n")


def judge(firm: list[dict], ours: list[dict], call, chunk: int = J.CHUNK) -> dict:
    """Like judge.judge with kinds same / covers / none; a covers across NRM 1 groups becomes none."""
    order = sorted(range(len(firm)), key=lambda i: (firm[i].get("code") or "~", i))   # batches by element
    verdicts, cost, calls, unjudged, dropped = {}, 0.0, 0, 0, 0
    for s in range(0, len(order), chunk):
        idx = order[s:s + chunk]
        part = [firm[i] for i in idx]
        tags = [f"F{s + k + 1}" for k in range(len(part))]
        got = {}
        for _ in range(2):
            reply = _ask(call, render(part, ours, s))
            calls += 1
            if reply is None:
                got = {}
                continue
            text, c = reply
            cost += c
            try:
                got = J.parse(text, tags, len(ours), KINDS)
                break
            except (J.JudgeError, json.JSONDecodeError):
                got = {}
        for k, t in enumerate(tags):
            v = got.get(t)
            if v is None:
                unjudged += 1
                continue
            o = int(v["ours"][1:]) - 1 if v["ours"] else None
            kind = v["kind"]
            if kind == "covers" and group(part[k].get("code")) != group(ours[o].get("code")):
                kind, o, dropped = "none", None, dropped + 1
            verdicts[idx[k]] = {"ours": o, "kind": kind}
    return {"verdicts": verdicts, "unjudged": unjudged, "dropped_covers": dropped,
            "cost_usd": round(cost, 4), "calls": calls}


MEMO_FILE = "judge-memo.json"      # laptop only, beside the ideal set (ADR 0032)


def vote(answers: list[dict | None]) -> tuple[dict | None, bool]:
    """One verdict from several runs: the (ours, kind) most runs gave, if more than half gave it; else the kind most
    runs gave and, within it, the first our line most runs named. Returns (verdict, split); None if no run answered."""
    got = [a for a in answers if a is not None]
    if not got:
        return None, False
    pairs = [(a["ours"], a["kind"]) for a in got]
    top = max(pairs, key=pairs.count)
    if pairs.count(top) * 2 > len(pairs):
        return {"ours": top[0], "kind": top[1]}, False
    kinds = [k for _, k in pairs]
    kind = max(kinds, key=kinds.count)
    named = [o for o, k in pairs if k == kind]
    return {"ours": max(named, key=named.count), "kind": kind}, True


def _group_sig(ours_keys: list[str], ours: list[dict], g: str | None) -> str:
    """A fingerprint of our lines in one NRM 1 group (all our lines when the group is unknown)."""
    keys = sorted(k for k, o in zip(ours_keys, ours) if g is None or group(o.get("code")) == g)
    return hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()[:16]


def judge_memo(firm: list[dict], ours: list[dict], call, memo: dict | None, votes: int = 3,
               chunk: int = J.CHUNK) -> dict:
    """Judge v2 with remembered verdicts (ADR 0032). A firm line keeps its saved verdict while the evidence it rested
    on is unchanged: a match while our matched line (unit and words) is still there and a covers stays in its group;
    a none while our lines in the firm line's NRM 1 group are unchanged. Every other line is judged `votes` times
    and the majority is saved. Same input, same score; a draft change re-judges only what it touched."""
    prompt = hashlib.sha256(PROMPT.read_bytes()).hexdigest()
    saved = (memo or {}).get("lines", {}) if (memo or {}).get("prompt") == prompt else {}
    fkeys, okeys = [_key(f) for f in firm], [_key(o) for o in ours]
    where = {}
    for j, k in enumerate(okeys):
        where.setdefault(k, j)
    sigs = {}

    def sig(i):
        g = group(firm[i].get("code"))
        if g not in sigs:
            sigs[g] = _group_sig(okeys, ours, g)
        return sigs[g]
    verdicts, todo = {}, []
    for i, k in enumerate(fkeys):
        e = saved.get(k)
        if e and e.get("ours") is not None and e["ours"] in where:
            o = where[e["ours"]]
            if e["kind"] != "covers" or group(firm[i].get("code")) == group(ours[o].get("code")):
                verdicts[i] = {"ours": o, "kind": e["kind"]}
                continue
        if e and e.get("ours") is None and e.get("kind") == "none" and e.get("group_sig") == sig(i):
            verdicts[i] = {"ours": None, "kind": "none"}
            continue
        todo.append(i)
    reused = len(verdicts)
    cost, calls, dropped, unjudged, split = 0.0, 0, 0, 0, 0
    if todo:
        part = [firm[i] for i in todo]
        with ThreadPoolExecutor(max_workers=max(1, votes)) as ex:   # the votes are independent: run them at once
            runs = list(ex.map(lambda _: judge(part, ours, call, chunk), range(max(1, votes))))
        cost = sum(r["cost_usd"] for r in runs)
        calls = sum(r["calls"] for r in runs)
        dropped = round(sum(r["dropped_covers"] for r in runs) / len(runs))
        for n, i in enumerate(todo):
            v, s = vote([r["verdicts"].get(n) for r in runs])
            if v is None:
                unjudged += 1
                continue
            split += s
            verdicts[i] = v
    lines = {}
    for i, v in sorted(verdicts.items()):        # word-for-word duplicates share one verdict: the first line's
        lines.setdefault(fkeys[i], {"ours": okeys[v["ours"]] if v["ours"] is not None else None, "kind": v["kind"],
                                    "group_sig": sig(i)})
    for i in verdicts:                           # so this run scores exactly as the next one will
        e = lines[fkeys[i]]
        verdicts[i] = {"ours": where[e["ours"]] if e["ours"] is not None else None, "kind": e["kind"]}
    return {"verdicts": verdicts, "unjudged": unjudged, "dropped_covers": dropped, "cost_usd": round(cost, 4),
            "calls": calls, "reused": reused, "split": split, "memo": {"prompt": prompt, "lines": lines}}


def qty_ok(f: dict, o: dict) -> bool | None:
    """Our quantity within the unit's tolerance of the firm's (score.TOLERANCE); None when not comparable."""
    fq, oq = f.get("quantity"), o.get("quantity")
    if fq in (None, 0) or oq is None or not f.get("unit") or f.get("unit") != o.get("unit"):
        return None
    return abs(oq - fq) <= TOLERANCE.get(f["unit"], 0.0) * abs(fq) + 1e-9


def summary(res: dict, n: int, firm: list[dict] | None = None, ours: list[dict] | None = None,
            drawing: set[int] | None = None) -> dict:
    """Coverage (headline), same, quantities right on same pairs, our lines no firm line points to. With
    `drawing` (firm line indices tagged drawing-sourced, evals/drawing_tags.py): coverage on those lines too, beside
    the headline, never instead of it (Florin, 13 Dec 2026)."""
    v = res["verdicts"]
    same = sum(1 for x in v.values() if x["kind"] == "same")
    covers = sum(1 for x in v.values() if x["kind"] == "covers")
    out = {"n": n, "same": same, "covers": covers, "covered": same + covers,
           "covered_share": round((same + covers) / n, 4) if n else None,
           "unjudged": res["unjudged"], "dropped_covers": res["dropped_covers"], "cost_usd": res["cost_usd"]}
    if drawing is not None:
        dc = sum(1 for i, x in v.items() if i in drawing and x["kind"] in ("same", "covers"))
        out |= {"drawing_n": len(drawing), "drawing_covered": dc,
                "drawing_share": round(dc / len(drawing), 4) if drawing else None}
    if firm is not None and ours is not None:
        checks = [qty_ok(firm[i], ours[x["ours"]]) for i, x in v.items() if x["kind"] == "same"]
        named = {x["ours"] for x in v.values() if x["ours"] is not None}
        out |= {"qty_comparable": sum(1 for c in checks if c is not None), "qty_ok": sum(1 for c in checks if c),
                "ours_lines": len(ours), "unpaired_ours": len(ours) - len(named)}
    return out


def judge_runs(golden: Path, runs: list[Path], call, say=print, chunk: int = J.CHUNK, votes: int | None = None) -> dict:
    """Judge every job in the run folders. votes=None: one plain judge run (the old way). votes=N: remembered
    verdicts (judge_memo), N runs for each line not settled yet, the memo saved beside the ideal set."""
    out = {"prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(),
           "tag_prompt_sha256": hashlib.sha256(TAG_PROMPT.read_bytes()).hexdigest(), "jobs": {}}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            p = jd / "plain" / "takeoff.csv"
            if not p.exists():
                continue
            firm = J.firm_lines(golden, jd.name)
            cache_p = golden / jd.name / "nrm-tags.json"          # laptop only, beside the ideal set
            cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
            cache, tag_cost = tag(firm, call, cache)
            cache_p.write_text(json.dumps(cache, indent=0) + "\n", encoding="utf-8")
            for ln in firm:
                ln["code"] = cache.get(_key(ln))
            ours = R.plain_lines(p)
            codes = our_codes(p)
            for ln in ours:
                ln["code"] = codes.get(" ".join(str(ln.get("description") or "").split()))
            if votes is None:
                res = judge(firm, ours, call, chunk)
            else:
                memo_p = golden / jd.name / MEMO_FILE
                memo = json.loads(memo_p.read_text(encoding="utf-8")) if memo_p.exists() else None
                res = judge_memo(firm, ours, call, memo, votes, chunk)
                memo_p.write_text(json.dumps(res.pop("memo"), indent=0) + "\n", encoding="utf-8")
            tp = golden / jd.name / "drawing-tags.json"       # laptop only, beside the ideal set; absent: not tagged
            dtags = json.loads(tp.read_text(encoding="utf-8")) if tp.exists() else None
            drawing = None if dtags is None else {i for i, ln in enumerate(firm)
                                                  if (dtags.get(_key(ln)) or {}).get("drawing")}
            s = summary(res, len(firm), firm, ours, drawing) | {"tag_cost_usd": tag_cost} | context(golden, run, jd.name)
            s |= {k: res[k] for k in ("reused", "split") if k in res}
            (jd / "plain" / "judge-nrm.json").write_text(json.dumps(
                {"prompt_sha256": out["prompt_sha256"],
                 "verdicts": {firm[i]["ref"]: {"code": firm[i].get("code"), "kind": v["kind"],
                                               "ours": ours[v["ours"]]["ref"] if v["ours"] is not None else None}
                              for i, v in res["verdicts"].items()}}, indent=1) + "\n")
            out["jobs"][jd.name] = s
            say(f"{jd.name}: covered {s['covered']}/{s['n']} (same {s['same']}, covers {s['covers']}), "
                f"qty ok {s['qty_ok']}/{s['qty_comparable']}, unpaired ours {s['unpaired_ours']}/{s['ours_lines']}, "
                f"dropped covers {s['dropped_covers']}, unjudged {s['unjudged']}, "
                + (f"drawing-only covered {s['drawing_covered']}/{s['drawing_n']}, " if "drawing_n" in s else "") +
                + (f"reused {s['reused']}, split votes {s['split']}, " if "reused" in s else "") +
                f"${s['cost_usd'] + tag_cost:.2f}")
    return out


def context(golden: Path, run: Path, job: str) -> dict:
    """What a ledger row needs to say it was scored with: the ideal file's hash, the split, the draft's prompts."""
    ideal = next((p for p in sorted((golden / job).glob("takeoff.*")) if p.suffix in (".csv", ".xlsx")), None)
    split = golden / "holdout.json"
    hold = json.loads(split.read_text(encoding="utf-8")).get("holdout", []) if split.exists() else []
    d = {}
    for p in (run / job / "draft.json", run / "draft.json"):
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            break
    return {"golden_sha": hashlib.sha256(ideal.read_bytes()).hexdigest()[:12] if ideal else "",
            "set": "holdout" if job in hold or job in R.HOLDOUT else "work",
            "draft_sha": str(d.get("prompt_sha256") or "")[:12], "review_sha": str(d.get("review_prompt_sha256") or "")[:12],
            "draft_usd": round(float(d.get("cost_usd") or 0) + float(d.get("review_cost_usd") or 0), 4)}


def ledger_rows(rep: dict, run_no: int, label: str, commit: str, when: str) -> list[dict]:
    return [{"when": when, "label": label, "commit": commit, "set": s["set"], "job": job, "run": run_no,
             "golden_sha": s["golden_sha"], "judge_sha": rep["prompt_sha256"][:12],
             "tag_sha": rep["tag_prompt_sha256"][:12], "draft_sha": s["draft_sha"], "review_sha": s["review_sha"],
             "firm_lines": s["n"], "ours_lines": s["ours_lines"], "covered": s["covered"], "same": s["same"],
             "covers": s["covers"], "qty_comparable": s["qty_comparable"], "qty_ok": s["qty_ok"],
             "unpaired_ours": s["unpaired_ours"], "judge_usd": round(s["cost_usd"] + s["tag_cost_usd"], 4),
             "draft_usd": s["draft_usd"], "drawing_lines": s.get("drawing_n", ""),
             "drawing_covered": s.get("drawing_covered", "")} for job, s in sorted(rep["jobs"].items())]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge_nrm", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=300, help="seconds per model call; measured calls take 8-17 s")
    ap.add_argument("--chunk", type=int, default=J.CHUNK)
    ap.add_argument("--votes", type=int, default=3, help="runs per unsettled line; the majority is remembered")
    ap.add_argument("--no-memo", action="store_true", help="the old way: plain runs, nothing remembered")
    ap.add_argument("--repeat", type=int, default=3, help="with --no-memo: judge runs per job (the ledger keeps each)")
    ap.add_argument("--label", help="add the rows to the score ledger (evals/scores.csv) under this label")
    a = ap.parse_args(argv)
    for r in a.runs:
        R.check_out(r, a.golden)
    call = J.claude_call(a.model, a.budget, a.timeout)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parents[1]).stdout.strip()
    when = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    for i in range(1, (a.repeat if a.no_memo else 1) + 1):
        rep = judge_runs(a.golden, a.runs, call, chunk=a.chunk, votes=None if a.no_memo else a.votes)
        if a.label:
            ledger.append(ledger_rows(rep, i, a.label, commit, when))
    if a.label:
        print(ledger.to_markdown([r for r in ledger.read() if r["label"] == a.label]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
