"""Judge v2 (ADR 0030): scores a take-off against the ideal set as NRM 1 take-offs.

NRM 1 is the procedure. Several people wrote the firm's take-offs by hand, one line per build-up or one per
material, so a line count is a person's habit. Here each ideal line gets an NRM 1 code (one call per batch, cached
beside the ideal set on the laptop as nrm-tags.json); our lines carry their code in the section column (draft v5).
The judge says "same", "covers" (our line is the element or build-up that includes that work) or "none"; code drops
a "covers" whose NRM 1 group (first two levels) differs. Covered = same + covers. Descriptions only.

    python -m evals.judge_nrm --golden FOLDER --runs RUN_DIR [RUN_DIR ...] [--model sonnet]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

from evals import judge as J
from evals import run as R

PROMPT = Path(__file__).with_name("prompts") / "judge.v2.md"
TAG_PROMPT = Path(__file__).with_name("prompts") / "nrm_tag.v1.md"
CARDS = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "nrm1-rules.v1.json"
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
        for _ in range(2):
            text, c = call(f"{head}\n\nLINES ({len(part)}):\n{body}\n")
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
            text, c = call(render(part, ours, s))
            cost, calls = cost + c, calls + 1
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


def summary(res: dict, n: int) -> dict:
    v = list(res["verdicts"].values())
    same = sum(1 for x in v if x["kind"] == "same")
    covers = sum(1 for x in v if x["kind"] == "covers")
    return {"n": n, "same": same, "covers": covers, "covered": same + covers,
            "covered_share": round((same + covers) / n, 4) if n else None,
            "unjudged": res["unjudged"], "dropped_covers": res["dropped_covers"], "cost_usd": res["cost_usd"]}


def judge_runs(golden: Path, runs: list[Path], call, say=print, chunk: int = J.CHUNK) -> dict:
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
            res = judge(firm, ours, call, chunk)
            s = summary(res, len(firm)) | {"ours_lines": len(ours), "tag_cost_usd": tag_cost}
            (jd / "plain" / "judge-nrm.json").write_text(json.dumps(
                {"prompt_sha256": out["prompt_sha256"],
                 "verdicts": {firm[i]["ref"]: {"code": firm[i].get("code"), "kind": v["kind"],
                                               "ours": ours[v["ours"]]["ref"] if v["ours"] is not None else None}
                              for i, v in res["verdicts"].items()}}, indent=1) + "\n")
            out["jobs"][jd.name] = s
            say(f"{jd.name}: covered {s['covered']}/{s['n']} (same {s['same']}, covers {s['covers']}), "
                f"dropped covers {s['dropped_covers']}, unjudged {s['unjudged']}, "
                f"${s['cost_usd'] + tag_cost:.2f}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge_nrm", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument("--chunk", type=int, default=J.CHUNK)
    a = ap.parse_args(argv)
    for r in a.runs:
        R.check_out(r, a.golden)
    rep = judge_runs(a.golden, a.runs, J.claude_call(a.model, a.budget, a.timeout), chunk=a.chunk)
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
