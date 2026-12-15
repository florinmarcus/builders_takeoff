"""The prompt bench: one house call with one prompt version, on synthetic houses with known answers (W1.58,
ADR 0080, design: architecture/design/prompt-bench.md).

```
bench_houses.HOUSES ─► write scan folder ─► house8.sheet_context + HouseJob (the real code)
       │                                            │
       │                         house_calls.frame(model, hj, part)  (run_task: checks, fix turns)
       │                                            │
       │      --live: claude -p, the final answer recorded by its prompt's sha256
       │      replay (default): the record, today's prompt must hash the same, today's checks
       ▼                                            ▼
     truth ───────────────────────────────► score: band per figure, invented, asks, flags
```

    python -m evals.prompt_bench --call frame-plan --prompt extract/prompts/house.v15.md [--live] [--houses ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.bench_houses import HOUSES, House, Truth
from evals.judge_flow import BAND_WORDS, BANDS, CUM, CUM_OF, CUM_WORDS, band_of, band_text

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "tests" / "fixtures" / "prompt-bench"
FRAME_CALLS = {"frame-plan": "plan", "frame-faces": "faces", "frame-roof": "roof"}
ENTRY_CALLS = ("sub", "env", "int", "svc")
SCHEMA = "prompt-bench.v1"
UNIT_SLIPS = (1000.0, 0.001, 1e6, 1e-6)       # mm for m, mm2 for m2: a unit mismatch, not a band


class PromptChanged(RuntimeError):
    """The record was made with another prompt (prompt file, house generator or prompt code): record again."""


# ---------- the call, as a job runs it ----------

def house_job(house: House, prompt: Path, folder: Path):
    """(HouseJob, frame parts {plan, faces, roof: text}) for one house and prompt, by the house's own code."""
    from extract import house8 as H8
    from extract import house_calls as HC
    from extract import keyset as KS
    dic = json.loads(Path(KS.DICTIONARY).read_text(encoding="utf-8"))
    nodes = KS.dict_nodes(dic)
    ks = house.inventory
    house.write(folder)
    fs, context, grounds = H8.sheet_context(folder, None)
    head, fpart, epart = H8.prompt_parts(prompt)
    split = H8.frame_parts(fpart)
    if split is None:
        raise SystemExit(f"{prompt.name}: the frame is one call (v14 or before); the bench needs the v15 split")
    entries = {e["id"]: e for e in ks["entries"]}
    views = {e["id"]: H8.entry_view(e, nodes[e["node"]], checks=True) for e in ks["entries"]}
    return HC.HouseJob(ks, nodes, dic["enums"], entries, views, head, fpart, epart, fs, grounds, context, []), split


class RecordStore:
    """The run_task store of one (call, house): replay gives the recorded answer only to the prompt it was
    recorded with; live keeps the prompt and the final answer."""

    def __init__(self, record: dict | None = None):
        self.record, self.prompt, self.text = record, None, None

    def get(self, prompt: str) -> str | None:
        self.prompt = prompt
        if self.record is None:
            return None
        if self.record.get("prompt_sha256") != sha(prompt):
            raise PromptChanged(f"{self.record.get('call')} {self.record.get('house')}: prompt changed: record again")
        return self.record.get("answer")

    def put(self, prompt: str, text: str) -> None:
        self.prompt, self.text = prompt, text


class ReplayModel:
    """No model: the record's answer is the store's; anything that would ask the model fails."""

    def __init__(self, store: RecordStore):
        self.store = store

    def ask(self, prompt: str):
        r = self.store.record or {}
        if r.get("error"):
            from extract.tasks import ModelAnswerError
            raise ModelAnswerError(f"{r.get('call')} {r.get('house')}", [r["error"]])
        raise PromptChanged(f"{r.get('call')} {r.get('house')}: the recorded answer fails today's checks: record again")

    def fix(self, reply, message: str):
        raise AssertionError("unreachable: ask never returns")


class LiveModel:
    """The live model with a RecordStore in place of the answer cache."""

    def __init__(self, inner, store: RecordStore):
        self.inner, self.store = inner, store

    def ask(self, prompt: str):
        return self.inner.ask(prompt)

    def fix(self, reply, message: str):
        return self.inner.fix(reply, message)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_one(call: str, house: House, prompt: Path, record: dict | None = None, live=None) -> dict:
    """One (call, house): replay a record, or (live = a Model) ask and return a new record. The record holds the
    final answer (None when the call failed after its fixes, with the error)."""
    from extract import house_calls as HC
    from extract.tasks import ModelAnswerError
    part = FRAME_CALLS[call]
    store = RecordStore(record)
    model = ReplayModel(store) if live is None else LiveModel(live, store)
    with tempfile.TemporaryDirectory() as tmp:
        hj, split = house_job(house, prompt, Path(tmp))
        error = None
        try:
            HC.frame(model, hj, part, split[part])
        except ModelAnswerError as e:
            error = "; ".join(e.errors)[:2000]
    if live is None:
        return record
    return {"schema": SCHEMA, "call": call, "house": house.job, "prompt": Path(prompt).name,
            "prompt_sha256": sha(store.prompt or ""), "model": getattr(live, "model", None),
            "answer": store.text, "error": error,
            "turns": [{k: t[k] for k in ("attempt", "cost_usd", "seconds")} for t in hj.log],
            "cost_usd": round(sum(t["cost_usd"] for t in hj.log), 4),
            "seconds": round(sum(t["seconds"] for t in hj.log), 1)}


# ---------- the score ----------

FACE_WORDS = (("front", ("front",)), ("rear", ("rear", "back")), ("left", ("left",)), ("right", ("right",)))


def face_of(name) -> str | None:
    """The face a row's name gives, by the first face word in it ("right (rear wing side)" is right)."""
    n = str(name or "").lower()
    at = [(n.find(w), face) for face, words in FACE_WORDS for w in words if w in n]
    return min(at)[1] if at else None


def no_part(p) -> bool:
    return p in (None, "", "null", "whole", "all")


def rows_of(answer: dict | None, call: str) -> list[dict]:
    """The call's frame rows with their values computed (code's compute_frame); rows of another call's kinds out."""
    from extract import house8 as H8
    if not answer:
        return []
    rows = json.loads(json.dumps([f for f in answer.get("frame") or [] if isinstance(f, dict)]))
    H8.compute_frame(rows)
    kinds = H8.FRAME_SPLIT[FRAME_CALLS[call]]
    return [f for f in rows if f.get("kind") in kinds and isinstance(f.get("value"), (int, float))]


def _key(call: str, f: dict) -> tuple:
    b = f.get("building") or "B1"
    if call == "frame-plan":
        return (b, str(f.get("storey") or "").lower(), f.get("kind"))
    if call == "frame-faces":
        return (str(f.get("storey") or "").lower(), face_of(f.get("face")), f.get("entry"))
    return (b, f.get("roof"))


def ours_for(call: str, t: Truth, rows: list[dict]) -> tuple[list[dict], float | None]:
    """The rows on one truth key and our value for it (None: no row)."""
    if call == "frame-plan":
        b, st, kind, part = t.key
        on = [f for f in rows if _key(call, f) == (b, st, kind)]
        if part is None:
            whole = [f for f in on if no_part(f.get("part"))]
            got = whole or on
        else:
            got = [f for f in on if not no_part(f.get("part"))
                   and any(w in str(f.get("part")).lower() for w in t.names)]
    elif call == "frame-faces":
        st, face, entry = t.key
        got = [f for f in rows if _key(call, f)[:2] == (st, face) and (t.expect in ("ask", "flag")
                                                                       or f.get("entry") == entry)]
    else:
        b, roof, what = t.key
        got = [f for f in rows if _key(call, f) == (b, roof)]
        if what == "pitch":
            p = [(f["value"], f.get("pitch_deg")) for f in got if isinstance(f.get("pitch_deg"), (int, float))]
            area = sum(a for a, _ in p)
            return got, (sum(a * d for a, d in p) / area if area else None)
    return got, (round(sum(f["value"] for f in got), 4) if got else None)


def band(ours: float, truth: float) -> str:
    if truth and ours:
        r = ours / truth
        if any(abs(r / s - 1) <= 0.10 for s in UNIT_SLIPS):
            return "unit_mismatch"
    return band_of(ours, truth)


def flagged(rows: list[dict], answer: dict) -> bool:
    """Every row rests on a guess the answer lists (rule 4: a guess is marked as one)."""
    guesses = {a.get("id") for a in answer.get("assumptions") or [] if isinstance(a, dict) and a.get("guess")}
    return bool(rows) and all(set(map(str, f.get("refs") or [])) & guesses for f in rows)


def score(house: House, call: str, record: dict) -> dict:
    """Each truth figure's outcome and the call's counts: bands (figures), invented, asks, flags."""
    from extract.llm import first_json
    answer = first_json(record.get("answer") or "") if record.get("answer") else None
    answer = answer if isinstance(answer, dict) else None
    rows = rows_of(answer, call)
    truths = house.truth.get(call) or []
    used, items = set(), []
    for t in truths:
        got, ours = ours_for(call, t, rows)
        used |= {id(f) for f in got}
        if t.expect == "figure":
            out = "not_found" if ours is None else band(ours, t.value)
        elif t.expect == "ask":
            out = ("asked" if (answer or {}).get("questions") else "silent") if not got else \
                ("flagged_guess" if flagged(got, answer) else "bare_number")
        else:
            out = "flag_ok" if got and all(f.get("material_read") is False for f in got) else "flag_missing"
        items.append({"key": list(t.key), "expect": t.expect, "truth": t.value, "ours": ours, "outcome": out})
    covered = {(t.key[:3] if call == "frame-plan" else t.key[:2]) for t in truths}
    invented = [f for f in rows if id(f) not in used and (_key(call, f)[:3] if call == "frame-plan"
                                                          else _key(call, f)[:2]) not in covered]
    extra = [f for f in rows if id(f) not in used and f not in invented]
    return {"house": house.job, "call": call, "failed": bool(record.get("error")) and not answer, "items": items,
            "invented": [{k: f.get(k) for k in ("id", "kind", "storey", "face", "part", "roof", "entry", "value")}
                         for f in invented],
            "extra_rows": len(extra), "questions": len((answer or {}).get("questions") or [])}


def summary(scores: list[dict]) -> dict:
    """The band counts over houses (and runs): figures only; asks and flags apart; invented = rows on no truth key
    plus bare numbers where the truth asks."""
    figs = [i for s in scores for i in s["items"] if i["expect"] == "figure"]
    counts = {b: sum(1 for i in figs if i["outcome"] == b) for b in BANDS}
    asks = [i for s in scores for i in s["items"] if i["expect"] == "ask"]
    flags = [i for s in scores for i in s["items"] if i["expect"] == "flag"]
    return {"figures": len(figs), "counts": counts,
            "cum": {k: sum(counts[b] for b in CUM_OF[k]) for k, _ in CUM},
            "invented": sum(len(s["invented"]) for s in scores) + sum(1 for i in asks if i["outcome"] == "bare_number"),
            "asks": len(asks), "asks_ok": sum(1 for i in asks if i["outcome"] in ("asked", "flagged_guess")),
            "flagged_guesses": sum(1 for i in asks if i["outcome"] == "flagged_guess"),
            "flags": len(flags), "flags_ok": sum(1 for i in flags if i["outcome"] == "flag_ok"),
            "failed_calls": sum(1 for s in scores if s["failed"]), "calls": len(scores)}


def table(by_call: dict[str, dict]) -> str:
    """The band table, one row per call, numbers only (ADR 0074)."""
    head = ("| Call | Figures | " + " | ".join(CUM_WORDS[k] for k, _ in CUM) + " | "
            + " | ".join(BAND_WORDS[b] for b in BANDS[3:]) + " | Invented | Asks right | Flags right | Calls failed |")
    out = [head, "|" + "---|" * (head.count("|") - 1)]
    for call, s in by_call.items():
        n = s["figures"]
        out.append(f"| {call} | {n} | " + " | ".join(band_text(s["cum"][k], n) for k, _ in CUM) + " | "
                   + " | ".join(str(s["counts"][b]) for b in BANDS[3:])
                   + f" | {s['invented']} | {s['asks_ok']}/{s['asks']} | {s['flags_ok']}/{s['flags']} | "
                     f"{s['failed_calls']}/{s['calls']} |")
    return "\n".join(out)


# ---------- records ----------

def record_path(root: Path, prompt: Path, call: str, house: str, run: int) -> Path:
    return Path(root) / Path(prompt).stem / call / f"{house}.run-{run}.json"


def records(root: Path, prompt: Path, call: str, houses: list[str]) -> list[tuple[str, dict]]:
    out = []
    for h in houses:
        for p in sorted((Path(root) / Path(prompt).stem / call).glob(f"{h}.run-*.json")):
            out.append((h, json.loads(p.read_text(encoding="utf-8"))))
    return out


def replay(call: str, prompt: Path, houses: list[str], root: Path = RECORD) -> list[dict]:
    """Every stored run of the call on these houses, through today's prompt, checks and scorer."""
    got = records(root, prompt, call, houses)
    if not got:
        raise SystemExit(f"no record for {call} with {Path(prompt).name} in {root}: run with --live first")
    return [score(HOUSES[h], call, run_one(call, HOUSES[h], prompt, rec)) | {"run": int(rec.get("run") or 1)}
            for h, rec in got]




def live(call: str, prompt: Path, houses: list[str], runs: int, root: Path, model_name: str, budget: float,
         timeout: float) -> list[dict]:
    from extract import llm
    jobs = [(h, n) for h in houses for n in range(1, runs + 1)]

    def one(job):
        h, n = job
        rec = run_one(call, HOUSES[h], prompt, live=llm.claude_model(model_name, budget, timeout))
        rec["run"] = n
        p = record_path(root, prompt, call, h, n)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{call} {h} run {n}: ${rec['cost_usd']:.2f}, {rec['seconds']:.0f} s, {len(rec['turns'])} turn(s)"
              + (f", FAILED: {rec['error'][:200]}" if rec["error"] else ""), file=sys.stderr)
        return rec
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(one, jobs))
    return replay(call, prompt, houses, root)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.prompt_bench", description=__doc__.splitlines()[0])
    ap.add_argument("--call", required=True, choices=list(FRAME_CALLS) + list(ENTRY_CALLS) + ["all"])
    ap.add_argument("--prompt", type=Path, default=ROOT / "extract" / "prompts" / "house.v15.md")
    ap.add_argument("--live", action="store_true", help="ask the model and record (default: replay the records)")
    ap.add_argument("--runs", type=int, default=1, help="live runs per house (2 for the noise)")
    ap.add_argument("--houses", nargs="+", default=sorted(HOUSES), help="default: every house")
    ap.add_argument("--record", type=Path, default=RECORD, help="records folder (default: the test fixtures)")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=5.0)
    ap.add_argument("--timeout", type=float, default=1200)
    ap.add_argument("--json", type=Path, help="write every item's outcome here")
    ap.add_argument("--write-baseline", action="store_true",
                    help="write the band counts per call to RECORD/<prompt>/baseline.json (the replay test reads it)")
    a = ap.parse_args(argv)
    unknown = [h for h in a.houses if h not in HOUSES]
    if unknown:
        ap.error(f"unknown houses {unknown}; known: {sorted(HOUSES)}")
    calls = list(FRAME_CALLS) if a.call == "all" else [a.call]
    if any(c in ENTRY_CALLS for c in calls):
        print(f"{a.call}: no entry call cases yet (parking lot P185)", file=sys.stderr)
        return 2
    by_call, every = {}, []
    for c in calls:
        sc = (live(c, a.prompt, a.houses, a.runs, a.record, a.model, a.budget, a.timeout) if a.live
              else replay(c, a.prompt, a.houses, a.record))
        by_call[c] = summary(sc)
        every += sc
    print(f"{a.prompt.name}, houses {', '.join(a.houses)}\n")
    print(table(by_call))
    if a.write_baseline:
        bp = Path(a.record) / a.prompt.stem / "baseline.json"
        old = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else {}
        bp.write_text(json.dumps(old | by_call, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps({"summary": by_call, "scores": every}, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
