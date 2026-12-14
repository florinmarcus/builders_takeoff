"""Technical golden set, level 3: the box house through the full route (tech-golden.md, L3).

Live (records):  draw -> extract.pages --render -> extract.transcribe (claude -p) -> extract.keyset -> extract.house8
                 -> extract.draft v13. Each stage is its own `main`, run in this process with `extract.llm.claude_call`
                 wrapped so every model answer is saved by the sha256 of its prompt. Each run in its own process.
Replay (no model, seconds): the stored transcripts, pages.json and answers (tests/fixtures/tech-golden/l3/run-N/)
                 through the same plain code; a prompt not recorded fails with "prompt changed: record again".
Then a plain-code compare with KNOWN, node by node.

    python -m tests.tech_golden.l3.run OUT [--runs 2]           live, records into OUT/run-N/fixture/
    python -m tests.tech_golden.l3.run OUT --replay              replay every stored run
    python -m tests.tech_golden.l3.run OUT --store               copy OUT/run-N/fixture/ into the fixtures folder
    --job T-L3B                                                  the bigger house (draw_big.py), fixtures in l3b/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from tests.tech_golden.l3 import draw as BOX
from tests.tech_golden.l3 import draw_big as BIG

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "tech-golden" / "l3"
JOB = "T-L3"
TOL = 0.05                      # m and m2: the pair check's tolerance (evals/score.py TOLERANCE); nr exact
DRAFT_PROMPT = ROOT / "extract" / "prompts" / "draft.v13.md"

# known item -> (nodes, unit) the house measures it on: a head ending in "." is a prefix, else one node exactly
ITEMS = {"wall_girth_m": (("fnd.",), "m"), "ext_wall_net_m2": (("ext_wall.",), "m2"),
         "windows_m2": (("ext_window.",), "m2"), "doors_nr": (("ext_door.",), "nr"),
         "floor_m2": (("low_floor.", "floor_finish."), "m2"), "roof_m2": (("roof_cover.",), "m2")}
ITEMS_BIG = {"wall_girth_m": (("fnd.",), "m"), "ext_wall_net_m2": (("ext_wall.",), "m2"),
             "windows_m2": (("ext_window.",), "m2"), "doors_nr": (("ext_door.",), "nr"),
             "floor_m2": (("low_floor.",), "m2"), "upper_floor_m2": (("upper_floor.",), "m2"),
             "roof_m2": (("roof_cover.",), "m2"), "int_block_m2": (("int_wall.block",), "m2"),
             "int_stud_m2": (("int_wall.stud_partition",), "m2"), "stair_nr": (("stair.",), "nr"),
             "patio_m2": (("paving.",), "m2"), "drain_m": (("drain.",), "m"),
             "chambers_nr": (("drain.inspection_chamber_nr",), "nr"), "water_main_m": (("water_main.",), "m")}


@dataclass(frozen=True)
class Case:
    """One synthetic job: its drawing module, known answers, items, fixtures and the nodes it must only ask about."""
    job: str
    drawing: ModuleType
    items: dict
    fixtures: Path
    asked: tuple[str, ...] = ()

    @property
    def known(self) -> dict:
        return self.drawing.KNOWN

    def draw(self, folder: Path) -> Path:
        return self.drawing.draw(folder)


CASES = {"T-L3": Case("T-L3", BOX, ITEMS, FIXTURES),
         "T-L3B": Case("T-L3B", BIG, ITEMS_BIG, FIXTURES.parent / "l3b", BIG.ASKED)}


def on(node: str, heads: tuple[str, ...]) -> bool:
    return any(node.startswith(h) if h.endswith(".") else node == h for h in heads)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Model:
    """claude_call stand-in: live calls the real one and records; replay answers from the record."""

    def __init__(self, record: dict, live: bool):
        self.record, self.live, self.lock, self.calls = record, live, threading.Lock(), []

    def factory(self, model: str, budget: float, timeout: float):
        from extract import llm
        real = llm.REAL_CLAUDE_CALL(model, budget, timeout) if self.live else None

        def call(prompt: str):
            k = sha(prompt)
            if self.live:
                t0 = time.time()
                text, cost, secs = real(prompt)
                with self.lock:
                    self.record[k] = text
                    self.calls.append({"sha": k[:12], "chars": len(prompt), "seconds": round(time.time() - t0, 1)})
                return text, cost, secs
            if k not in self.record:
                raise AssertionError(f"prompt changed: record again (python -m tests.tech_golden.l3.run OUT): {k[:12]}")
            return self.record[k], 0.0, 0.0
        return call

    def typed(self, model: str, budget: float, timeout: float, cache=None):
        """The Model typed tasks use (ADR 0064): its store is the record, the final answer under the sha256 of the
        task's first prompt. Live: the real model (a session per task, fixes resume it), finals recorded. Replay:
        a store hit, no model; a prompt not in the record fails as before."""
        from extract import llm
        from extract.tasks import CallModel, ShaStore
        store = ShaStore(self.record)
        if self.live:
            real = llm.REAL_CLAUDE_MODEL(model, budget, timeout)
            real.store = store
            return real

        def missing(prompt: str):
            raise AssertionError(f"prompt changed: record again (python -m tests.tech_golden.l3.run OUT): "
                                 f"{sha(prompt)[:12]}")
        return CallModel(missing, store)


def _patched(model: Model):
    from extract import draft, llm
    if not hasattr(llm, "REAL_CLAUDE_CALL"):
        llm.REAL_CLAUDE_CALL = llm.claude_call
        llm.REAL_CLAUDE_MODEL = llm.claude_model
    llm.claude_call = draft.claude_call = model.factory
    llm.claude_model = model.typed


ACCEPT = "test1-accepted.json"   # a run's test 1 misses, accepted by name (W1.44); a replay accepts only these
RECORD_REASON = ("tech golden live record (W1.44): the box houses draw only what their known take-off needs, so the "
                 "sheet map's yields (a floor plan: stair, partitions, doors, finishes, services) name misses the "
                 "known answers do not need. Kept with the fixture; a replay accepts only these, any new miss "
                 "refuses the house")


def record_test1(out: Path, ks: Path) -> Path:
    """Live only: test 1's misses on this run, accepted by name with RECORD_REASON, written as OUT/ACCEPT."""
    from extract import fillcheck, keyset
    rep = fillcheck.run_test1(out, ks, json.loads(keyset.DICTIONARY.read_text(encoding="utf-8")))
    f = out / ACCEPT
    f.write_text(json.dumps({"reason": RECORD_REASON, "misses": rep["misses"]}, indent=1) + "\n", encoding="utf-8")
    return f


def stages(out: Path, drafts: Path, model: Model, times: dict, job: str = JOB, accept: Path | None = None) -> dict:
    """Key set, house, draft: each stage's own main, in this process. Exit codes by stage. `accept`: the run's
    accepted test 1 misses (the house refuses a key set with any other, exit 4); "record" writes them first (live)."""
    from extract import draft, house8, keyset, keyset_specs
    _patched(model)
    codes = {}
    t = time.time()
    if keyset_specs.unsent_pages(out):    # the route's order (W1.45): spec documents read whole before the key set
        keyset_specs.digest(out, Path(json.loads((out / "pages.json").read_text(encoding="utf-8"))["job_dir"]),
                            model.factory("sonnet", 4.0, 1200))
    codes["keyset"] = keyset.main([str(out), "--job", job])
    times["keyset"] = round(time.time() - t, 1)
    ks = next((out / "keyset").glob("*/keyset.json"), None)
    t = time.time()
    if ks and accept == "record":
        accept = record_test1(out, ks)
    more = ["--accept-test1", str(accept)] if accept else []
    codes["house"] = house8.main([str(out), "--keyset", str(ks), *more]) if ks else None
    times["house"] = round(time.time() - t, 1)
    house = next((out / "house8").glob("*/house.json"), None) if ks else None
    t = time.time()
    codes["draft"] = draft.main([str(out), "--run", str(drafts), "--job", job, "--prompt", str(DRAFT_PROMPT),
                                 "--keyset", str(ks), "--house", str(house)]) if house else None
    times["draft"] = round(time.time() - t, 1)
    dj = next(Path(drafts).glob("**/draft.json"), None) or next((out / "draft13").glob("draft.json"), None)
    return {"keyset": str(ks) if ks else None, "house": str(house) if house else None, "codes": codes,
            "draft": str(dj) if dj else None, "job": job}


def live(run: Path, case: Case = CASES[JOB]) -> dict:
    """One live run, recording; its fixture (transcripts, pages.json, answers) in run/fixture/."""
    t0, times = time.time(), {}
    run.mkdir(parents=True, exist_ok=True)
    case.draw(run / "job")
    out = run / "out"
    from extract import pages
    t = time.time()
    pages.main([str(run / "job"), "--out", str(out), "--render"])
    times["pages"] = round(time.time() - t, 1)
    refs = [p["ref"] for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]]
    t = time.time()
    code = subprocess.run([sys.executable, "-m", "extract.transcribe", str(out), "--refs", *refs, "--model", "opus",
                           "--jobs", str(len(refs))], cwd=ROOT).returncode
    times["transcribe"] = round(time.time() - t, 1)
    model = Model({}, live=True)
    r = stages(out, run / "drafts", model, times, case.job, accept="record")
    r["codes"] = {"transcribe": code} | r["codes"]
    fx = run / "fixture"
    shutil.copytree(out / "transcripts", fx / "transcripts", dirs_exist_ok=True)
    shutil.copy(out / "pages.json", fx / "pages.json")
    if (out / ACCEPT).exists():
        shutil.copy(out / ACCEPT, fx / ACCEPT)
    (fx / "answers.json").write_text(json.dumps(model.record, indent=1, sort_keys=True), encoding="utf-8")
    return r | {"run": str(run), "times": times, "calls": model.calls, "seconds": round(time.time() - t0)}


def replay(fixture: Path, work: Path, case: Case = CASES[JOB]) -> dict:
    """A stored run again, no model: the transcripts and answers through today's plain code."""
    t0, times = time.time(), {}
    out = work / "out"
    shutil.copytree(fixture / "transcripts", out / "transcripts")
    shutil.copy(fixture / "pages.json", out / "pages.json")
    record = json.loads((fixture / "answers.json").read_text(encoding="utf-8"))
    accept = fixture / ACCEPT if (fixture / ACCEPT).exists() else None
    r = stages(out, work / "drafts", Model(record, live=False), times, case.job, accept)
    return r | {"run": str(work), "fixture": str(fixture), "times": times, "seconds": round(time.time() - t0, 1)}


def compare(house: dict, ks: dict, case: Case = CASES[JOB]) -> list[dict]:
    """Each known item against the house's quantities on its nodes, node by node: a layered element (brick, cavity
    insulation, block; slab, membrane, screed) carries the item's area on every layer, so each node's total must be
    within TOL (m, m2) or exact (nr). Summing the layers would count the area once per layer."""
    rows = []
    for item, (heads, unit) in case.items.items():
        by: dict[str, float] = {}
        for q in house.get("quantities") or []:
            if on(str(q.get("node") or ""), heads) and q.get("unit") == unit and \
                    isinstance(q.get("value"), (int, float)):
                by[q["node"]] = by.get(q["node"], 0.0) + q["value"]
        want = case.known[item]
        got = {n: round(v, 3) for n, v in sorted(by.items())}
        ok = bool(got) and all(v == want if unit == "nr" else abs(v - want) <= TOL * want + 1e-9
                               for v in got.values())
        rows.append({"item": item, "unit": unit, "known": want, "got": got, "ok": ok})
    wins = [e for e in ks.get("entries") or [] if str(e.get("node")).startswith("ext_window.")]
    n = sum(e.get("expect_count") or len(e.get("rows") or []) for e in wins) if wins else None
    rows.append({"item": "windows_nr", "unit": "nr", "known": case.known["windows_nr"], "got": n,
                 "ok": n == case.known["windows_nr"]})
    return rows


def asked(house: dict, ks: dict, case: Case) -> dict:
    """The entries on the not-to-scale sketch (case.asked): each a question, none with a quantity."""
    ids = {e["id"]: e["node"] for e in ks.get("entries") or [] if e.get("outcome") == "listed"
           and str(e.get("node")).startswith(case.asked)}
    res = {r.get("entry"): r.get("outcome") for r in house.get("results") or []}
    with_q = sorted({ids[q["entry"]] for q in house.get("quantities") or [] if q.get("entry") in ids
                     and isinstance(q.get("value"), (int, float))})
    return {"entries": sorted(ids.values()), "measured": with_q,
            "not_asked": sorted(n for i, n in ids.items() if res.get(i) != "question")}


def judge(r: dict, case: Case | None = None) -> dict:
    case = case or CASES[r.get("job") or JOB]
    house = json.loads(Path(r["house"]).read_text(encoding="utf-8")) if r.get("house") else {}
    ks = json.loads(Path(r["keyset"]).read_text(encoding="utf-8")) if r.get("keyset") else {}
    m = house.get("_meta") or {}
    rows = compare(house, ks, case) if house else []
    draft = json.loads(Path(r["draft"]).read_text(encoding="utf-8")) if r.get("draft") else {}
    kc = draft.get("key_check") or {}
    listed = [e for e in ks.get("entries") or [] if e.get("outcome") == "listed"]
    return r | {"items": rows, "right": sum(x["ok"] for x in rows), "of": len(rows),
                "entries": sorted(e["node"] for e in listed),
                "generic_entries": sorted(e["node"] for e in listed if any(w in e["node"] for w in
                                                                           ("general", "unspecified"))),
                "house_problems": m.get("problems"), "ungrounded": m.get("ungrounded"),
                "draft_ok": r["codes"].get("draft") == 0,
                "asked": asked(house, ks, case) if case.asked and house else None,
                "groups_missing": kc.get("groups_missing"), "groups_asked": kc.get("groups_asked")}


def report(runs: list[dict]) -> int:
    for r in runs:
        print(f"{Path(r['run']).name}: {r['right']}/{r['of']} right, {r['seconds']} s {r.get('times')}, "
              f"codes {r['codes']}, entries {len(r['entries'])}, generic {len(r['generic_entries'])}")
        for x in r["items"]:
            print(f"  {'ok ' if x['ok'] else 'BAD'} {x['item']:16} known {x['known']:>8} got {x['got']}")
        if r.get("asked") is not None:
            print(f"  asked (not to scale): {r['asked']}; groups asked {r.get('groups_asked')}, "
                  f"missing {r.get('groups_missing')}")
    return 0 if all(r["right"] == r["of"] and r["draft_ok"] and not (r.get("asked") or {}).get("measured")
                    for r in runs) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tests.tech_golden.l3.run", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--one", help="internal: one live run in this process, into OUT/<name>")
    ap.add_argument("--replay", action="store_true", help="replay every stored run (no model)")
    ap.add_argument("--store", action="store_true", help="copy OUT/run-N/fixture/ into the fixtures folder")
    ap.add_argument("--job", choices=sorted(CASES), default=JOB, help="which synthetic house (default T-L3)")
    a = ap.parse_args(argv)
    case = CASES[a.job]
    if a.one:
        r = live(a.out / a.one, case)
        (a.out / a.one / "result.json").write_text(json.dumps(judge(r), indent=1), encoding="utf-8")
        return 0
    if a.replay:
        runs = [judge(replay(f, a.out / f.name, case)) for f in sorted(case.fixtures.glob("run-*"))]
        return report(runs)
    if a.store:
        for f in sorted(a.out.glob("run-*/fixture")):
            to = case.fixtures / f.parent.name
            shutil.rmtree(to, ignore_errors=True)
            shutil.copytree(f, to)
        (case.fixtures / "pdf.sha256").write_text(hashlib.sha256(
            case.draw(a.out / "pdf-check").read_bytes()).hexdigest() + "\n", encoding="utf-8")
        print(f"stored {len(list(a.out.glob('run-*/fixture')))} runs in {case.fixtures}")
        return 0
    t0 = time.time()
    ps = [subprocess.Popen([sys.executable, "-m", "tests.tech_golden.l3.run", str(a.out), "--one", f"run-{i + 1}",
                            "--job", case.job], cwd=ROOT) for i in range(a.runs)]
    for p in ps:
        p.wait()
    runs = [json.loads((a.out / f"run-{i + 1}" / "result.json").read_text(encoding="utf-8")) for i in range(a.runs)]
    (a.out / "l3-result.json").write_text(json.dumps({"known": case.known, "runs": runs}, indent=1), encoding="utf-8")
    print(f"wall time {round(time.time() - t0)} s")
    return report(runs)


if __name__ == "__main__":
    sys.exit(main())
