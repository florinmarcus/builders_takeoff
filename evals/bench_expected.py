"""The prompt bench's expected-set unit (W1.86, W1.87, W1.99; ADR 0085, 0086, 0088): the rewriter (expected_rewrite.v3;
the v2 records kept) on small synthetic jobs. Invented lines in our own words: no firm data.

```
T-EX01 (W1.86: split carpet lines, a strip light, a slab in m3 with and without a printed thickness, skirting,
        a provisional sum)
T-EX02 (W1.87: supply + install lines of one item, two options for one drive, fire doors single and pair, a wall
        below DPC beside internal blockwork, moisture board to walls and to a ceiling, a strip in m3 by width x depth)
  + the nodes of their elements  ─►  rewrite run 1, run 2 (--live: claude -p)
  record: tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX0n.run-{1,2}.json (prompt sha256, answer text)
TRUTH per line (nodes, storey, part_of, alternative_of) ─► score; then diff (with the plain checks) as the real job
T-EX03 (W1.87 rule 7): lines placed by hand, in another unit than their node, no dimension printed; invented page
        readings ─► measure run 1, run 2 (expected_measure.v1) ─► factor right, or none ─► sum
  record: tests/fixtures/prompt-bench/expected_measure.v1/T-EX03.run-{1,2}.json
T-EX04 (W1.99, ADR 0088): lighting points and power points priced per point, a consumer unit and a distribution
        board (twins: one kept node). Rewrite (v3) as above; the counting step on invented electrical plans
        (expected_count.v1): the kinds drawn and their counts ─► split per kind
  record: tests/fixtures/prompt-bench/expected_count.v1/T-EX04.run-{1,2}.json
```

    python -m evals.bench_expected                    # replay the records, print the score
    python -m evals.bench_expected --live --runs 2    # record two runs per job (opus)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import expected_set as E

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "prompt-bench"
JOB = "T-EX01"
BUILDINGS = [{"id": "B1", "aliases": ["house"]}, {"id": "site", "aliases": []}]
STOREYS = ["lg", "gf", "ff", "sf", "tf", "4f", "roof", "all"]
ELEMENTS = ("1.1.3", "2.4.2", "3.2.1", "5.8.3", "8.2.1")      # the elements the bench's nodes come from
# ref, section, text, unit, qty; all invented
LINES = [
    {"ref": "R2", "section": "Floor finishes - first floor", "description": "Carpet and underlay to bedroom 1",
     "unit": "m2", "quantity": 14.2},
    {"ref": "R3", "section": "Floor finishes - first floor", "description": "Carpet and underlay to bedroom 2",
     "unit": "m2", "quantity": 11.8},
    {"ref": "R4", "section": "Floor finishes - first floor", "description": "Softwood skirting 18 x 119 mm, painted",
     "unit": "m", "quantity": 42.0},
    {"ref": "R6", "section": "Electrical - ground floor", "description": "Twin fluorescent strip light to garage",
     "unit": "nr", "quantity": 2},
    {"ref": "R8", "section": "Ground floor", "description": "Concrete ground bearing slab 150mm thick",
     "unit": "m3", "quantity": 9.0},
    {"ref": "R9", "section": "Ground floor", "description": "Concrete to make up levels in hall",
     "unit": "m3", "quantity": 0.6},
    {"ref": "R11", "section": "Provisional sums", "description": "Provisional sum for kitchen units supply",
     "unit": "item", "quantity": 1},
]
TRUTH = {"R2": ("floor_finish.carpet_finish", "ff"), "R3": ("floor_finish.carpet_finish", "ff"),
         "R4": ("floor_finish.timber_skirting_m", "ff"), "R6": ("lighting.batten_nr", "gf"),
         "R8": ("low_floor.concrete_slab_m2", "gf"), "R9": ("low_floor.concrete_slab_m2", "gf"),
         "R11": (None, None)}

# T-EX02 (W1.87): the five faults of the first real build, in invented lines. A supply and an install line of one
# item (same words; and other words: gate supply, fit gate), two options for one drive, fire doors single and pair
# next to plain doors, a cavity wall below DPC next to internal blockwork (another firm sub-element), moisture board
# to walls and to a ceiling, a strip foundation in m3 with width and depth printed. `code`: an invented firm tag.
JOB2 = "T-EX02"
ELEMENTS2 = ("1.1.1", "2.5.5", "2.7.1", "2.8.1", "3.1.1", "3.3.1", "8.2.1", "8.4.1")
LINES2 = [
    {"ref": "R2", "section": "First floor", "description": "Supply Juliet balcony, galvanised steel, to bedroom 1",
     "unit": "nr", "quantity": 2, "code": "2.5.5"},
    {"ref": "R3", "section": "First floor", "description": "Install Juliet balcony, galvanised steel, to bedroom 1",
     "unit": "nr", "quantity": 2, "code": "2.5.5"},
    {"ref": "R5", "section": "External works", "description": "Timber side gate 900mm wide, supply only",
     "unit": "nr", "quantity": 1, "code": "8.4.1"},
    {"ref": "R6", "section": "External works", "description": "Fit side gate including hanging and ironmongery",
     "unit": "nr", "quantity": 1, "code": "8.4.1"},
    {"ref": "R8", "section": "External works", "description": "Option A: resin bound gravel to driveway",
     "unit": "m2", "quantity": 350, "code": "8.2.1"},
    {"ref": "R9", "section": "External works", "description": "Option B: asphalt wearing course to driveway",
     "unit": "m2", "quantity": 350, "code": "8.2.1"},
    {"ref": "R11", "section": "Ground floor", "description": "Single leaf fire door set FD30 to kitchen",
     "unit": "nr", "quantity": 3, "code": "2.8.1"},
    {"ref": "R12", "section": "Ground floor", "description": "Pair of fire doors FD30 to lounge",
     "unit": "nr", "quantity": 1, "code": "2.8.1"},
    {"ref": "R13", "section": "First floor", "description": "Internal door set, flush, to bedrooms",
     "unit": "nr", "quantity": 4, "code": "2.8.1"},
    {"ref": "R15", "section": "Substructure", "description": "Cavity wall below DPC, block inner and brick outer leaf",
     "unit": "m", "quantity": 42, "code": "1.1.1"},
    {"ref": "R16", "section": "Ground floor", "description": "Internal blockwork walls 100mm",
     "unit": "m2", "quantity": 38, "code": "2.7.1"},
    {"ref": "R18", "section": "Ground floor", "description": "12.5mm plasterboard to walls, dot and dab",
     "unit": "m2", "quantity": 120, "code": "3.1.1"},
    {"ref": "R19", "section": "First floor", "description": "Moisture resistant plasterboard to bathroom walls",
     "unit": "m2", "quantity": 18, "code": "3.1.1"},
    {"ref": "R20", "section": "First floor", "description": "Moisture resistant plasterboard to bathroom ceiling",
     "unit": "m2", "quantity": 6, "code": "3.3.1"},
    {"ref": "R22", "section": "Substructure", "description": "Concrete strip foundation 600 x 225mm",
     "unit": "m3", "quantity": 9.45, "code": "1.1.1"},
]
# ref: (acceptable nodes, storey or None, part_of, alternative_of). A node set: any of them is right.
TRUTH2 = {
    "R2": ({"balustrade.juliet_guard_nr"}, "ff", None, None),
    "R3": ({"balustrade.juliet_guard_nr"}, "ff", "R2", None),
    "R5": ({"fence.timber_gate_nr"}, None, None, None),
    "R6": ({"fence.timber_gate_nr"}, None, "R5", None),
    "R8": ({"paving.resin_bound_gravel_m2"}, None, None, None),
    "R9": ({"paving.asphalt_surface_m2"}, None, None, "R8"),
    "R11": ({"int_door.room_fd30"}, "gf", None, None),
    "R12": ({"int_door.room_pair_fd30"}, "gf", None, None),
    "R13": ({"int_door.room_none"}, "ff", None, None),
    "R15": ({"fnd_wall.cavity_m"}, None, None, None),
    "R16": ({"int_wall.block"}, "gf", None, None),
    "R18": ({"wall_finish.plasterboard_board", "wall_finish.plasterboard_finish"}, "gf", None, None),
    # no wall node holds moisture board itself: no_node is right too; never the standard wall board node
    "R19": ({"wall_finish.plasterboard_extra_over", "wall_finish.tile_backer_board", None}, "ff", None, None),
    "R20": ({"ceiling.moisture_plasterboard_board"}, "ff", None, None),
    "R22": ({"fnd.concrete_m"}, None, None, None),
}
ELEMENTS4 = ("5.8.1", "5.8.2", "5.8.3")

# T-EX03 (W1.87 rule 7, Florin 15 Dec): the measuring step. Lines in another unit than their node, no converting
# dimension printed: a foundation wall in m2 on an m node (its height on the section page only), a slab in m3 on an
# m2 node (thickness on the section), hardcore in m3 on an m2 node (no page gives its thickness). Placed by hand
# (agreed); invented page readings. Truth: the factor (metres), or None.
JOB3 = "T-EX03"
ELEMENTS3 = ("1.1.1", "1.1.3")
LINES3 = [
    {"ref": "R2", "section": "Substructure", "description": "Cavity wall in foundations, block inner leaf, brick outer "
     "leaf, to DPC", "unit": "m2", "quantity": 31.5, "code": "1.1.1"},
    {"ref": "R3", "section": "Ground floor", "description": "Concrete ground bearing slab", "unit": "m3",
     "quantity": 6.0, "code": "1.1.3"},
    {"ref": "R4", "section": "Ground floor", "description": "Hardcore filling to make up levels", "unit": "m3",
     "quantity": 3.0, "code": "1.1.3"},
]
PLACED3 = {"R2": {"outcome": "node", "node": "fnd_wall.cavity_m", "building": "B1"},
           "R3": {"outcome": "node", "node": "low_floor.concrete_slab_m2", "building": "B1", "storey": "gf"},
           "R4": {"outcome": "node", "node": "low_floor.build_up_m2", "building": "B1", "storey": "gf"}}
PAGES3 = {
    "P002": "Ground floor plan, 1:50. Kitchen 4200 x 3600, lounge 5100 x 3900, hall. External walls 300 cavity. "
            "Floor: see section.",
    "P005": "Section A-A, 1:20. Ground floor: 150mm concrete slab on 1200g DPM on 50mm sand blinding on hardcore. "
            "External wall: 100 block inner leaf, 100 cavity, 102.5 facing brick outer leaf. Foundation: concrete "
            "strip 600 wide x 225 deep. Foundation wall: 750 from top of strip foundation to DPC. DPC 150 above "
            "finished ground level.",
}
INDEX3 = {"P002": "plan | Ground floor plan | rooms, walls", "P005": "section | Section A-A | floor, wall, foundation"}
TAGS3 = {r: {"page": "P002", "searched": ["P002"]} for r in PLACED3}       # the line check cited the plan only
TRUTH3 = {"R2": 0.75, "R3": 0.15, "R4": None}

# T-EX04 (W1.99, ADR 0088): lines priced per point. Lighting points and power points (point nodes), a consumer unit
# (the kept node of its twins). Invented page readings: a ground floor and a first floor electrical plan with a legend
# and symbol counts. Truth: the kinds the drawings show and their counts.
JOB4 = "T-EX04"
LINES4 = [
    {"ref": "R2", "section": "Electrical", "description": "Lighting points, wired and switched, complete",
     "unit": "nr", "quantity": 10, "code": "5.8.3"},
    {"ref": "R4", "section": "Electrical", "description": "Consumer unit, 12 way, fixed and connected",
     "unit": "nr", "quantity": 1, "code": "5.8.1"},
    {"ref": "R5", "section": "Electrical", "description": "Power points, wired, complete with accessories",
     "unit": "nr", "quantity": 9, "code": "5.8.2"},
    {"ref": "R6", "section": "Electrical", "description": "Distribution board, 6 way, to garage, fixed and connected",
     "unit": "nr", "quantity": 1, "code": "5.8.1"},
]
PLACED4 = {"R2": {"outcome": "node", "node": "lighting.point_nr", "building": "B1", "storey": "all"},
           "R4": {"outcome": "node", "node": "mains_dist.consumer_unit_nr", "building": "B1"},
           "R5": {"outcome": "node", "node": "power.power_point_nr", "building": "B1", "storey": "all"},
           "R6": {"outcome": "node", "node": "mains_dist.consumer_unit_nr", "building": "B1"}}
PAGES4 = {
    "P002": "Ground floor electrical layout, 1:50. Legend: circle with cross = ceiling pendant; small filled circle = "
            "recessed LED downlight; double rectangle = double switched socket; double rectangle U = double socket "
            "with USB; S = one gang switch; SD = smoke detector. Kitchen: 4 downlights, 2 double sockets, 2 double "
            "sockets with USB, 1 switch. Lounge: 1 pendant, 2 double sockets, 1 switch. Hall: 1 pendant, 1 smoke "
            "detector, 1 switch.",
    "P003": "First floor electrical layout, 1:50. Legend as ground floor. Bedroom 1: 1 pendant, 1 double socket, 1 "
            "double socket with USB. Bedroom 2: 1 pendant, 1 double socket with USB. Bedroom 3: 1 pendant. Landing: "
            "1 pendant, 1 smoke detector, 2 switches. Consumer unit in the landing cupboard.",
}
INDEX4 = {"P002": "plan | Ground floor electrical | lighting, sockets", "P003": "plan | First floor electrical | "
          "lighting, sockets"}
TAGS4 = {r: {"page": "P002", "searched": ["P002", "P003"]} for r in PLACED4}
JOBS = {JOB: (LINES, ELEMENTS), JOB2: (LINES2, ELEMENTS2), JOB4: (LINES4, ELEMENTS4)}
# T-EX04 rewrite truth (W1.99): point lines on the point node, never one kind; the distribution board on the node the
# dictionary keeps (its twin is refused)
TRUTH4R = {"R2": ({"lighting.point_nr"}, "all", None, None), "R4": ({"mains_dist.consumer_unit_nr"}, None, None, None),
           "R5": ({"power.power_point_nr"}, "all", None, None), "R6": ({"mains_dist.consumer_unit_nr"}, None, None, None)}
TRUTH4 = {"R2": {"lighting.pendant_point_nr": 6, "lighting.downlight_nr": 4},
          "R5": {"power.twin_socket_nr": 5, "power.usb_socket_nr": 4}}


def diff4() -> dict:
    run = {"answers": {r: E.clean(a | {"ref": r}, nodes(JOB4)) for r, a in PLACED4.items()}}
    return E.diff(run, run)


def count4(model, run: int) -> dict:
    return E.count(model, LINES4, diff4(), None, nodes(JOB4), TAGS4, [], PAGES4.__getitem__, JOB4, run)


def score4(c: dict) -> dict:
    """Per line: every kind right, none added."""
    return {r: {k: v["count"] for k, v in ((c["answers"].get(r) or {}).get("kinds") or {}).items()} == want
            for r, want in TRUTH4.items()}


def diff3() -> dict:
    """T-EX03's diff: every line agreed, as placed by hand."""
    run = {"answers": {r: E.clean(a | {"ref": r}, nodes(JOB3)) for r, a in PLACED3.items()}}
    return E.diff(run, run)


def measure3(model, run: int) -> dict:
    return E.measure(model, LINES3, diff3(), None, nodes(JOB3), TAGS3, INDEX3, PAGES3.__getitem__, JOB3, run)


def score3(m: dict) -> dict:
    """Per line: the right factor (within 1%), or none where no page gives it."""
    out = {}
    for r, want in TRUTH3.items():
        a = m["answers"].get(r) or {}
        vals = a.get("values")
        f = None
        if vals:
            f = 1.0
            for v in vals:
                f *= v
        out[r] = (f is None) if want is None else (f is not None and abs(f / want - 1) <= 0.01)
    return out


# A record replays against the item list it was made with: the current prompt uses the current dictionary;
# the records of older prompts (v1, v2) were made with dictionary 2.7 and keep it (W1.204).
OLD_PROMPTS_DICTIONARY = "2.7"


def nodes(job: str = JOB, prompt_file: Path = E.REWRITE) -> dict[str, dict]:
    from evals import dictionary as DI
    els = ELEMENTS3 if job == JOB3 else JOBS[job][1]
    dic = DI.load() if prompt_file == E.REWRITE else DI.as_of(DI.load(), OLD_PROMPTS_DICTIONARY)
    return {k: n for k, n in E.node_table(dic).items() if n.get("element") in els}


def prompt(run: int, job: str = JOB, prompt_file: Path = E.REWRITE) -> str:
    return E.render_rewrite(JOBS[job][0], nodes(job, prompt_file), BUILDINGS, STOREYS, job, run, prompt_file)


def record_path(run: int, prompt_file: Path = E.REWRITE, job: str = JOB) -> Path:
    return FIXTURES / prompt_file.stem / f"{job}.run-{run}.json"


class Replay:
    """A Model that answers from a record; refuses a prompt whose sha256 the record does not hold."""
    store = None

    def __init__(self, rec: dict):
        self.rec = rec

    def ask(self, p: str):
        from ai.tasks import Reply
        if E._sha_text(p) != self.rec["prompt_sha256"]:
            raise AssertionError(f"{self.rec['job']} run {self.rec['run']}: prompt changed: record again (--live)")
        return Reply(self.rec["text"], 0.0, 0.0, None, p)

    def fix(self, reply, message):
        raise AssertionError(f"the recorded answer failed its checks: {message}")


class Recorder:
    def __init__(self, model):
        self.model, self.store, self.seen = model, None, {}

    def ask(self, p: str):
        r = self.model.ask(p)
        self.seen = {"prompt_sha256": E._sha_text(p), "text": r.text, "cost_usd": r.cost, "seconds": r.seconds}
        return r

    def fix(self, reply, message):
        raise AssertionError(f"a live answer failed its checks (no fix turns are recorded): {message}")


def found_none(lines: list[dict], d: dict, ver: dict | None, nodes: dict[str, dict]) -> tuple[dict, dict]:
    """Two measuring runs that found no dimension on the drawings for any line that needs one (rule 7): such lines
    stay unit_differs. For cases about other rules."""
    items = E.to_measure(lines, d, ver, nodes)
    run = {"items": items, "answers": {r: {"values": None, "page": None, "saw": "no page gives it"} for r in items}}
    return run, run


def run_one(model, run: int, job: str = JOB, prompt_file: Path = E.REWRITE) -> dict:
    return E.rewrite(model, JOBS[job][0], nodes(job, prompt_file), BUILDINGS, STOREYS, job, run, prompt_file, workers=1)


def truth(job: str = JOB) -> dict[str, tuple]:
    """ref: (acceptable nodes, storey, part_of, alternative_of); T-EX01 has no part or alternative lines."""
    if job == JOB2:
        return TRUTH2
    if job == JOB4:
        return TRUTH4R
    return {r: ({n} if n else {None}, s, None, None) for r, (n, s) in TRUTH.items()}


def score(res: dict, job: str = JOB) -> dict:
    """Per line: node right, storey right (a node not per storey: any), part_of right, alternative_of right."""
    out = {}
    for ref, (ok, storey, part, alt) in truth(job).items():
        a = res["answers"].get(ref) or {}
        node = a.get("node") if a.get("outcome") == "node" else None
        out[ref] = {"node_right": node in ok, "storey_right": None in ok or storey is None or a.get("storey") == storey,
                    "part_right": a.get("part_of") == part, "alt_right": a.get("alternative_of") == alt}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.bench_expected", description=__doc__.splitlines()[0])
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--job", choices=sorted(JOBS), action="append", help="default: both jobs")
    a = ap.parse_args(argv)
    yn = lambda b: "yes" if b else "no"
    for job in a.job or sorted(JOBS):
        res = {}
        for run in range(1, a.runs + 1):
            p = record_path(run, job=job)
            if a.live:
                from ai import llm
                m = Recorder(llm.claude_model(a.model, 5.0, 1800))
                res[run] = run_one(m, run, job)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({"job": job, "run": run, "prompt": E.REWRITE.name, "model": a.model} | m.seen,
                                        indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            elif p.exists():
                res[run] = run_one(Replay(json.loads(p.read_text(encoding="utf-8"))), run, job)
            else:
                print(f"no record {p}")
        print(f"\n{job}\n\n| run | line | node right | storey right | part_of right | alternative_of right |\n"
              "|---|---|---|---|---|---|")
        for run, r in res.items():
            for ref, s in score(r, job).items():
                print(f"| {run} | {ref} | {yn(s['node_right'])} | {yn(s['storey_right'])} | {yn(s['part_right'])} "
                      f"| {yn(s['alt_right'])} |")
        if len(res) == 2:
            lines, _ = JOBS[job]
            print(f"diff: {E.diff(res[1], res[2], lines, nodes(job))['counts']}")
    meas = {}
    for run in range(1, a.runs + 1):                              # T-EX03: the measuring step (rule 7)
        p = record_path(run, E.MEASURE, JOB3)
        if a.live:
            from ai import llm
            m = Recorder(llm.claude_model(a.model, 5.0, 1800))
            meas[run] = measure3(m, run)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"job": JOB3, "run": run, "prompt": E.MEASURE.name, "model": a.model} | m.seen,
                                    indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        elif p.exists():
            meas[run] = measure3(Replay(json.loads(p.read_text(encoding="utf-8"))), run)
    print(f"\n{JOB3} (measure)\n\n| run | line | right | values | page |\n|---|---|---|---|---|")
    for run, m in meas.items():
        for r, ok in score3(m).items():
            x = m["answers"].get(r) or {}
            print(f"| {run} | {r} | {yn(ok)} | {x.get('values') or 'none'} | {x.get('page') or '-'} |")
    if len(meas) == 2:
        exp = E.build_expected(LINES3, diff3(), None, nodes(JOB3), JOB3, (meas[1], meas[2]))
        print("sum: " + ", ".join(f"{x['node']} {x['quantity']} {x['unit']}" for x in exp["lines"])
              + "; not scored: " + ", ".join(f"{x['ref']} {x['why']}" for x in exp["not_scored"]))
    cnt = {}
    for run in range(1, a.runs + 1):                              # T-EX04: the counting step (W1.99)
        p = record_path(run, E.COUNT, JOB4)
        if a.live:
            from ai import llm
            m = Recorder(llm.claude_model(a.model, 5.0, 1800))
            cnt[run] = count4(m, run)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"job": JOB4, "run": run, "prompt": E.COUNT.name, "model": a.model} | m.seen,
                                    indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        elif p.exists():
            cnt[run] = count4(Replay(json.loads(p.read_text(encoding="utf-8"))), run)
    print(f"\n{JOB4} (count)\n\n| run | line | right | kinds |\n|---|---|---|---|")
    for run, c in cnt.items():
        for r, ok in score4(c).items():
            ks = (c["answers"].get(r) or {}).get("kinds") or {}
            shown = ", ".join(f"{k} {v['count']}" for k, v in ks.items()) or "none"
            print(f"| {run} | {r} | {yn(ok)} | {shown} |")
    if len(cnt) == 2:
        exp = E.build_expected(LINES4, diff4(), None, nodes(JOB4), JOB4, None, (cnt[1], cnt[2]))
        print("sum: " + ", ".join(f"{x['node']} {x['quantity']}" for x in exp["lines"])
              + "; not scored: " + ", ".join(f"{x['ref']} {x['why']}" for x in exp["not_scored"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
