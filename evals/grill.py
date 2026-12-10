"""Grill the estimator, one question at a time, top down (ADR 0038, the question loop, measured).

The asker is Claude as the drafter: it has the house (figures, assumptions, its own open questions) and the sheet
images. It asks one question at a time, top down: the job's story first, then the big figures, then the figures it
measured only in part or assumed, biggest first (the grilling wording, evals/prompts/grill_asker.v1.md). An
answerer plays the estimator (evals.oracle arms: expert or firm). When the frontier is empty the asker says it has
grilled the estimator and lists the changes; the estimator confirms or corrects them. The confirmed changes swap
the house figures and the same draft is recomputed in code (evals.oracle.swap_draft): no new draft, no model.

    python -m evals.grill SRC DEST --arm expert|firm --job F-0xx [--golden IDEAL] [--swap-run RUN]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from evals.oracle import PROMPT, TAG, caller, images_for, swap_draft
from extract.draft import write_csv
from extract.trace import QUESTIONS_AT, event as trace_event, wait_answer

ASKER = Path(__file__).parent / "prompts" / "grill_asker.v1.md"
MAX_Q = 15
CONFIRM = """The drafter says it has grilled you and asks: proceed with these changes to its figures?
Check each against what you know (the same rules as above). Reply with one JSON object only:
{"confirm": true, "corrections": [{"replaces": "id", "what": "...", "unit": "m2", "value": 1.0, "how": "..."}]}
List only changes that are wrong (with the right value), or a change it missed. Empty list if all are right.
The changes:
"""


def figures(house: dict) -> list[dict]:
    return [{k: q.get(k) for k in ("id", "what", "unit", "value", "storey", "basis")}
            for q in house.get("quantities") or [] if not str(q.get("id", "")).startswith("ANS-")]


def apply(house: dict, changes: list[dict], arm: str) -> dict:
    """A copy of the house with the agreed changes: a change naming a house figure swaps its value (keeping
    "was"); one naming none is new work, added as a quantity (id GRL-<arm>-<k>). Later changes to one id win."""
    h = json.loads(json.dumps(house))
    own = {q.get("id"): q for q in h.get("quantities") or []}
    swapped, added = set(), 0
    for k, c in enumerate(changes):
        try:
            v = float(c.get("value"))
        except (TypeError, ValueError):
            continue
        rid = c.get("replaces")
        how = f"grilled, {TAG[arm]}: {str(c.get('how') or '')[:120]}"
        if rid in own:
            q = own[rid]
            q.setdefault("was", q.get("value"))
            q.update(value=v, expr=repr(v), basis=f"{how} (was {q['was']})")
            swapped.add(rid)
        else:
            added += 1
            h.setdefault("quantities", []).append({
                "id": f"GRL-{arm}-{k + 1}", "what": str(c.get("what") or "")[:160], "unit": c.get("unit"),
                "expr": repr(v), "value": v, "refs": ["ANSWER"], "storey": c.get("storey"), "basis": how})
    h.setdefault("_meta", {})["grill"] = {"arm": arm, "changes": len(changes), "replaced": len(swapped),
                                          "added": added}
    return h


def picture(house: dict, targets, pages: Path | None, trace: Path, n: int) -> tuple[str | None, str | None]:
    """The drawing a question is about: the first sheet its target figures were measured on, copied as qN.png."""
    own = {q.get("id"): q for q in house.get("quantities") or []}
    for tid in targets or []:
        for r in (own.get(tid) or {}).get("refs") or []:
            ref = str(r).split(":")[0]
            src = pages / ref / "overview.png" if pages else None
            if src and src.exists():
                shutil.copy(src, trace / f"q{n}.png")
                return f"q{n}.png", f"Drawing {ref}"
    return None, None


def human(house: dict, pages: Path | None, trace: Path):
    """The customer answers in the live page (ADR 0047): each question is a trace event with its drawing, and the
    answer is read from answers.jsonl, word for word. Returns person(n, o, total, intro) for session()."""
    def person(n: int, o: dict, total: int, intro: str | None = None) -> str:
        img, name = picture(house, o.get("targets"), pages, trace, n)
        q = {"n": n, "total": total, "text": o.get("question"), "rec": o.get("recommended"), "drawing": name,
             "img": img} | ({"intro": intro} if intro else {})
        pct = min(95, QUESTIONS_AT + round((95 - QUESTIONS_AT) * (n - 1) / max(total, 1)))
        trace_event(trace, "grill", pct, f"Waiting for you: question {n}", state="waiting", q=q)
        text = wait_answer(trace, n)
        trace_event(trace, "grill", pct, f"Your answer: {text[:140]}")
        return text
    return person


def session(house: dict, arm: str, ask, answer, pages: Path | None, firm: str, cwd: Path,
            max_q: int = MAX_Q, person=None) -> dict:
    """The grill: one question, one answer, until the asker is done. Returns the transcript and agreed changes."""
    figs = json.dumps(figures(house), separators=(",", ":"))
    lead = "\n".join(f"- {q.get('q')}" for q in house.get("questions") or [])
    sheets = sorted({p.name for p in pages.iterdir() if p.is_dir()}) if pages and pages.exists() else []
    head = ASKER.read_text(encoding="utf-8").format(max_q=max_q)
    head += f"\nYour figures (house quantities):\n{figs}\n\nYour open questions from the draft:\n{lead}\n"
    head += f"\nAssumptions you made:\n{json.dumps(house.get('assumptions') or [], separators=(',', ':'))}\n"
    if sheets:
        head += "\nSheet images you may open:\n" + "\n".join(images_for(pages, sheets)) + "\n"
    ans_head = PROMPT[arm].read_text(encoding="utf-8") if arm in PROMPT else ""
    ans_tail = f"\nWhat the draft measured (house quantities; ids for \"replaces\"):\n{figs}\n"
    if arm == "firm":
        ans_tail += "\nThe firm's take-off (section, description, quantity, unit):\n" + firm + "\n"
    elif sheets:
        ans_tail += "\nSheet images you may open:\n" + "\n".join(images_for(pages, sheets)) + "\n"
    turns, cost, end = [], 0.0, {}
    for n in range(1, max_q + 2):
        talk = "\n".join(f"Q{t['n']} ({t.get('round')}): {t['question']}\n  your recommended: {t.get('recommended')}"
                         f"\n  estimator: {t['answer']}" for t in turns)
        o, c = ask(head + "\n## The grill so far\n" + (talk or "(nothing yet)") +
                   ("\n\nYou have asked the most questions allowed: end now." if n > max_q else ""), cwd)
        cost += c
        if not o or o.get("done") or n > max_q:
            end = o or {}
            break
        q = f"{o.get('question')} (Recommended: {o.get('recommended')})"
        if person:
            a1 = {"answer": person(n, o, max_q, o.get("intro") if n == 1 else None), "source": "the estimator"}
        else:
            a, c = answer(ans_head + f"1. {q}\n" + ans_tail, cwd)
            cost += c
            a1 = (a.get("answers") or [{}])[0] if isinstance(a.get("answers"), list) else {}
        turns.append({"n": n, "round": o.get("round"), "question": o.get("question"),
                      "recommended": o.get("recommended"), "targets": o.get("targets"),
                      "answer": a1.get("answer") or "cannot tell", "source": a1.get("source"),
                      "quantities": a1.get("quantities") or []})
    changes = [c for c in end.get("changes") or [] if isinstance(c, dict)]
    fixes = []
    if changes and person:
        lines = "; ".join(f"{x.get('what')}: {x.get('value')} {x.get('unit') or ''}" for x in changes)
        reply = person(len(turns) + 1, {"question": f"I think I have asked enough. Proceed with these {len(changes)} "
                                                    f"changes? {lines}", "recommended": "Yes", "targets": []},
                       len(turns) + 1)
        if not reply.lower().startswith("yes"):
            o, c = ask(head + "\n## The grill so far\n" + talk + "\n\nYou listed these changes: "
                       + json.dumps(changes) + "\nThe estimator replied: " + reply +
                       "\nGive the final list now (done).", cwd)
            cost += c
            changes = [x for x in (o or {}).get("changes") or [] if isinstance(x, dict)] or changes
    elif changes:
        o, c = answer(ans_head.split("The questions, numbered:")[0] + ans_tail + "\n" + CONFIRM +
                      json.dumps(changes, indent=0), cwd)
        cost += c
        fixes = [x for x in o.get("corrections") or [] if isinstance(x, dict)]
    return {"arm": arm, "turns": turns, "summary": end.get("summary"), "changes": changes,
            "corrections": fixes, "ended": "done" if end.get("done") else "cap or empty", "cost_usd": round(cost, 2)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.grill", description=__doc__.split("\n")[0])
    ap.add_argument("src", type=Path, help="built job folder (house.json, draft.json)")
    ap.add_argument("dest", type=Path, help="folder for the grill record and the changed house")
    ap.add_argument("--arm", choices=("expert", "firm", "human"), required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--golden", type=Path, help="ideal sets folder (firm arm)")
    ap.add_argument("--pages", type=Path, help="page renders; default <src parent>/<job>-out/pages")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--max-q", type=int, default=MAX_Q)
    ap.add_argument("--budget", type=float, default=2.0, help="dollar cap per call")
    ap.add_argument("--timeout", type=float, default=1200)
    ap.add_argument("--trace", type=Path, help="human arm: the job folder the live page watches (ADR 0047)")
    ap.add_argument("--swap-run", type=Path, help="write the recomputed draft to SWAP_RUN/<job>/plain/takeoff.csv")
    a = ap.parse_args(argv)
    house = json.loads((a.src / "house.json").read_text(encoding="utf-8"))
    pages = a.pages or a.src.parent / f"{a.job}-out" / "pages"
    firm = ""
    if a.arm == "firm":
        if not a.golden:
            raise SystemExit("--golden is needed for the firm arm")
        firm = (a.golden / a.job / "takeoff.csv").read_text(encoding="utf-8")
    ask = caller(a.model, a.budget, a.timeout, True)
    answer = caller(a.model, a.budget, a.timeout, a.arm == "expert")
    if a.arm == "human" and not a.trace:
        raise SystemExit("--trace is needed for the human arm")
    person = human(house, pages, a.trace) if a.arm == "human" else None
    res = session(house, a.arm, ask, answer, pages, firm, a.src, a.max_q, person)
    a.dest.mkdir(parents=True, exist_ok=True)
    (a.dest / f"grill-{a.arm}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    h = apply(house, res["changes"] + res["corrections"], a.arm)
    (a.dest / "house.json").write_text(json.dumps(h, indent=1) + "\n", encoding="utf-8")
    m = h["_meta"]["grill"]
    if a.swap_run:
        d = swap_draft(json.loads((a.src / "draft.json").read_text(encoding="utf-8")), h)
        (a.dest / "draft.swapped.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        write_csv(d["lines"], a.swap_run / a.job / "plain" / "takeoff.csv")
        m["lines_changed"] = d["changed"]
    print(f"{a.job} grill {a.arm}: {len(res['turns'])} questions, ended {res['ended']}, changes {m['changes']} "
          f"(replaced {m['replaced']}, new {m['added']}), lines changed {m.get('lines_changed', '-')}, "
          f"${res['cost_usd']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
