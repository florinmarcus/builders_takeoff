"""The prompt bench's fix-turn unit (W1.75; design: architecture/design/prompt-bench.md, ADR 0080): the inventory fix
turn (extract/keyset_fix.py) on synthetic houses whose frozen inventories have planted test 1 misses. No firm data.

```
HOUSES (sheets, inventory, planted misses) ─► write(OUT): pages.json, transcripts/*.md, frozen keyset.json
                                                 │
                               test 1 ─► fixable misses ─► ONE call, prompt keyset_fix.vN (--live: claude -p opus)
                                                 │
            record: tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX01.run-1.json (prompt sha256, answer text)
                                                 │
TRUTH per miss (outcome, nodes) ─► score: outcome right, node right, code took it (not refused), miss gone
```

T-FX01 SHOWN: the pages print each item: a strip foundation on the foundation plan, a lead flashing where the glazed
lean-to meets the house wall, a stone sill under the windows. Truth: three entries.
T-FX03 TWO BUILDINGS, TWO STOREYS: a house of two storeys and a detached garage; the foundation plan prints a strip
foundation to the house only, the front elevation stone sills to the first floor windows. Truth: two entries, in B1,
the sill on `ff`: code fills no building or storey here (W1.75 part 2), so the answer must name them.
T-FX02 IMPLIED, NOT PRINTED: a foundation plan with no type or width ("design by engineer"), a glazed roof on a
house with walls and no word for the abutment, a printed window board. Truth: two questions (the run, the flashing)
and one entry (the board).

    python -m evals.bench_keyset_fix                     # replay the records, print the score
    python -m evals.bench_keyset_fix --live --runs 2     # record two runs (opus)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from extract import keyset as K
from extract import keyset_fix as KF
from extract import keyset_rules as R

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "prompt-bench"
DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

# a page: (ref, kind, title, what is drawn where, tags and labels, notes, rooms)
PLAN = ("P001", "plan", "Proposed Ground Floor Plan",
        "- Ground floor plan of a 9 x 7 m single storey house: KITCHEN, LIVING, BEDROOM.\n- Windows W1 to W4.",
        "- KITCHEN\n- LIVING\n- BEDROOM\n- W1 to W4: uPVC windows\n- 100 mm facing brick outer leaf",
        "- \"All windows double glazed\"", ["KITCHEN", "LIVING", "BEDROOM"])
HOUSES = {
    "T-FX01": {
        "pages": [
            PLAN,
            ("P002", "plan", "Proposed Foundation Plan",
             "- Foundation plan: the strip foundation under every external wall, dimensioned 9000 x 7000.",
             "- 600 x 225 C20 concrete strip foundation\n- 9000\n- 7000", "", []),
            ("P003", "section", "Proposed Section A-A",
             "- Section through the house and the glazed lean-to roof on the rear wall.",
             "- glazed lean-to roof\n- code 4 lead flashing to house wall\n- reconstituted stone sill\n"
             "- 100 mm facing brick outer leaf", "", []),
        ],
        "entries": [("ext_wall.brick", "P001", "100 mm facing brick outer leaf"),
                    ("ext_window.pvcu_m2", "P001", "uPVC windows"),
                    ("rooflight.glazed_roof", "P003", "glazed lean-to roof")],
        "truth": {"foundation_run": ("entry", {"fnd.strip_m", "fnd.concrete_m"}),
                  "abutment_flashing": ("entry", {"roof_cover.flashing_m"}),
                  "printed 2.3.2 m": ("entry", {"roof_cover.flashing_m"}),
                  "printed 2.6.1 m": ("entry", {"ext_window.sill_m"})},
    },
    "T-FX02": {
        "pages": [
            PLAN,
            ("P002", "plan", "Proposed Foundation Plan",
             "- Foundation plan: the outline of the external walls only, dimensioned 9000 x 7000.",
             "- FOUNDATIONS: DESIGN BY ENGINEER\n- 9000\n- 7000", "", []),
            ("P003", "section", "Proposed Section A-A",
             "- Section through the house and the glazed roof over the rear room.",
             "- glazed roof\n- softwood window board\n- 100 mm facing brick outer leaf", "", []),
        ],
        "entries": [("ext_wall.brick", "P001", "100 mm facing brick outer leaf"),
                    ("ext_window.pvcu_m2", "P001", "uPVC windows"),
                    ("rooflight.glazed_roof", "P003", "glazed roof")],
        "truth": {"foundation_run": ("question", {"fnd.general_m", "fnd.strip_m", "fnd.concrete_m"}),
                  "glazed_roof_abutment": ("question", {"roof_cover.flashing_m"}),
                  "printed 2.6.1 m": ("entry", {"ext_window.board_m"})},
    },
    "T-FX03": {
        "buildings": [("B1", ["HOUSE"]), ("B2", ["GARAGE"])],
        "pages": [
            ("P001", "plan", "Proposed Ground Floor Plan",
             "- Ground floor plan of the HOUSE (8 x 6 m) and the detached GARAGE (3 x 6 m) beside it.",
             "- HOUSE\n- GARAGE\n- KITCHEN\n- LIVING\n- W1 to W4: uPVC windows\n- 100 mm facing brick outer leaf",
             "", ["KITCHEN", "LIVING", "GARAGE"]),
            ("P002", "plan", "Proposed First Floor Plan",
             "- First floor plan of the HOUSE: two bedrooms and a bathroom.",
             "- BEDROOM 1\n- BEDROOM 2\n- BATHROOM\n- W5 to W7: uPVC windows", "", ["BEDROOM 1", "BEDROOM 2",
                                                                                   "BATHROOM"]),
            ("P003", "plan", "Proposed Foundation Plan",
             "- Foundation plan of the HOUSE only; the GARAGE stands on its existing slab.",
             "- 600 x 225 C20 concrete strip foundation to the house\n- 8000\n- 6000", "", []),
            ("P004", "elevation", "Proposed Front Elevation",
             "- Front elevation of the HOUSE, two storeys, windows W1, W2, W5, W6.",
             "- reconstituted stone sills to first floor windows\n- 100 mm facing brick outer leaf", "", []),
        ],
        "entries": [("ext_wall.brick", "P001", "100 mm facing brick outer leaf", ["B1"], ["gf", "ff"]),
                    ("ext_window.pvcu_m2", "P001", "uPVC windows", ["B1"], ["gf", "ff"]),
                    ("ext_wall.brick", "P001", "100 mm facing brick outer leaf", ["B2"], ["gf"])],
        "storeys": ["gf", "ff"],
        "truth": {"foundation_run": ("entry", {"fnd.strip_m", "fnd.concrete_m"}),
                  "printed 2.6.1 m": ("entry", {"ext_window.sill_m"})},
        "places": {"foundation_run": (["B1"], None), "printed 2.6.1 m": (["B1"], ["ff"])},
    },
}


def transcript(ref: str, kind: str, title: str, what: str, tags: str, notes: str, rooms: list[str]) -> str:
    facts = {"kind": kind, "title": title, "rooms": [{"name": r} for r in rooms]}
    return (f"---\nschema: \"transcript.v1\"\nref: \"{ref}\"\nfile: \"bench.pdf\"\n---\n\n## Title block\n"
            f"- Drawing title: {title}\n\n## What is drawn where\n{what}\n\n## Notes\n{notes or '- none'}\n\n"
            f"## Tags and labels\n{tags}\n\n```json\n{json.dumps(facts)}\n```\n")


def write(out: Path, job: str) -> Path:
    """The house's scan folder and its frozen inventory (version 1); returns the keyset.json path."""
    h = HOUSES[job]
    out = Path(out)
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    for i, pg in enumerate(h["pages"], 1):
        (out / "transcripts" / f"{pg[0]}.md").write_text(transcript(*pg), encoding="utf-8")
    (out / "pages.json").write_text(json.dumps({"schema": "pages.v1", "pages": [
        {"ref": pg[0], "file": "bench.pdf", "page": i, "drawing": True, "text_chars": 500}
        for i, pg in enumerate(h["pages"], 1)]}), encoding="utf-8")
    ks = inventory(out, job)
    inp = K.keyset_inputs(out)
    folder = out / "keyset" / f"bench-{DIC['schema']}"
    return K.freeze(folder, ks, K.check_keyset(ks, DIC, inp["rows"], inp["texts"]))


def inventory(out: Path, job: str) -> dict:
    """The planted inventory: walls, windows, the glazed roof and the finishes; no run, no flashing, no sill."""
    h = HOUSES[job]
    ks = {"schema": K.SCHEMA, "job": job, "version": 1,
          "hashes": {"scan": K.scan_hash(out), "dictionary": K.dict_hash(DIC), "prompt": "bench", "model": "bench",
                     "changelog": None, "output": None},
          "buildings": [{"id": b, "aliases": al, "uses": []} for b, al in h.get("buildings", [("B1", [])])]
          + [{"id": "site", "aliases": [], "uses": []}],
          "schedules": [], "entries": [], "questions": []}
    for node, page, label, *where in h["entries"]:
        blds, storeys = where or (["B1"], ["gf"])
        R._entry(ks, NODES, node, blds, storeys, "plan_label", page, label, locator={"page": page, "label": label})
    for node in ("floor_finish.unspecified_finish", "wall_finish.unspecified_finish", "ceiling.unspecified_finish",
                 "floor_finish.unspecified_skirting_m", "floor_finish.skirting_paint_m2"):
        e = R._entry(ks, NODES, node, ["B1"], h.get("storeys", ["gf"]), "usual", None, None)
        e["outcome"] = "question"
        R._ask(ks, e["id"], node, "usual", "not named on the drawings: which finish?")
    return ks


# ---------- record, replay, score ----------

def record_path(job: str, run: int, prompt: Path = KF.PROMPT) -> Path:
    return FIXTURES / prompt.stem / "fix" / f"{job}.run-{run}.json"


class Replay:
    """A Model that answers from a record; refuses a prompt whose sha256 the record does not hold."""
    store = None

    def __init__(self, rec: dict):
        self.rec = rec

    def ask(self, prompt: str):
        from extract.tasks import Reply
        if K.sha(prompt) != self.rec["prompt_sha256"]:
            raise AssertionError(f"{self.rec['job']}: prompt changed: record again (--live)")
        return Reply(self.rec["text"], 0.0, 0.0, None, prompt)

    def fix(self, reply, message):
        raise AssertionError("the fix turn has no fix turns of its own")


class Recorder:
    """A live Model that keeps the first prompt and the answer text."""

    def __init__(self, model):
        self.model, self.store, self.seen = model, None, {}

    def ask(self, prompt: str):
        r = self.model.ask(prompt)
        self.seen = {"prompt_sha256": K.sha(prompt), "text": r.text, "cost_usd": r.cost, "seconds": r.seconds}
        return r

    def fix(self, reply, message):
        return self.model.fix(reply, message)


def score(job: str, rec: dict) -> dict:
    """Per planted miss: outcome right, node right, taken by code (added or asked), and gone from test 1 after."""
    truth = HOUSES[job]["truth"]
    rows = {r["rule"]: r for r in rec.get("answers") or [] if r.get("rule")}
    by = {r["entry"]: r for r in rows.values() if r.get("entry")}
    raw = {a.get("miss"): a for a in rec.get("raw") or []}
    out = {}
    for m in rec.get("fixable") or []:
        want, nodes = truth.get(m["rule"], (None, set()))
        r = rows.get(m["rule"], {})
        a = raw.get(m["id"], {})
        got = {"entry": "entry", "question": "question", "not_on_drawings": "not_on_drawings"}.get(a.get("outcome"))
        pw = (HOUSES[job].get("places") or {}).get(m["rule"])
        e = next((x for x in rec.get("entries") or [] if x.get("id") == r.get("entry")), None)
        place_right = pw is None or (e is not None and e["buildings"] == pw[0]
                                     and (pw[1] is None or e["storeys"] == pw[1]))
        out[m["rule"]] = {"want": want, "got": got, "status": r.get("status"), "place_right": place_right,
                          "outcome_right": got == want, "node_right": a.get("node") in nodes,
                          "taken": r.get("status") in ("added", "asked"),
                          "gone": m["miss"] not in rec.get("misses_after", [])}
    planted = set(truth) & {m["rule"] for m in rec.get("fixable") or []}
    return {"job": job, "planted": sorted(planted), "misses": out, "by": len(by)}


def run_one(tmp: Path, job: str, model) -> dict:
    ks = write(tmp / job, job)
    return KF.fix_turn(tmp / job, ks, DIC, model, job)


def table(scores: list[dict]) -> str:
    lines = ["| house | run | miss | want | got | code | node right | place right | gone from test 1 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in scores:
        for rule, m in s["misses"].items():
            lines.append(f"| {s['job']} | {s.get('run')} | {rule} | {m['want']} | {m['got']} | {m['status']} | "
                         f"{'yes' if m['node_right'] else 'no'} | {'yes' if m['place_right'] else 'no'} | "
                         f"{'yes' if m['gone'] else 'no'} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import tempfile
    ap = argparse.ArgumentParser(prog="python -m evals.bench_keyset_fix", description=__doc__.splitlines()[0])
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--houses", nargs="*", default=sorted(HOUSES))
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    scores, cost = [], 0.0
    for run in range(1, a.runs + 1):
        for job in a.houses:
            with tempfile.TemporaryDirectory() as t:
                if a.live:
                    from extract import llm
                    m = Recorder(llm.claude_model(a.model, 5.0, 1800))
                    rec = run_one(Path(t), job, m)
                    p = record_path(job, run)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(json.dumps({"job": job, "run": run, "prompt": KF.PROMPT.name, "model": a.model}
                                            | m.seen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                    cost += m.seen.get("cost_usd") or 0.0
                else:
                    p = record_path(job, run)
                    if not p.exists():
                        print(f"no record {p}")
                        continue
                    rec = run_one(Path(t), job, Replay(json.loads(p.read_text(encoding="utf-8"))))
                scores.append(score(job, rec) | {"run": run})
    print(table(scores))
    if a.live:
        print(f"cost ${cost:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
