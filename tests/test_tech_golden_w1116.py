"""Technical golden set, W1.116 (ADR 0066; causes.md K50): an external works run or area the house asks or
assumes, while the site sheet's transcript prints dimensions next to that item, is sent back quoting them; still
there, a code question. Printed figures only: code never scales the drawing and never writes the quantity.

Golden bug (W1.109 F-012 houses r1 and r2, W1.115 side finding; numbers only): the site plan's transcript prints
the fence runs (27706 + 11459 + 2954 = 42.1 m, answer 44), the front boundary chain (27.5 m, answer 28) and the
drive (11137 x 10058); both houses asked "not dimensioned" for the fence and the drive and took 10-11 m of the
boundary wall on an assumption. The transcript's Dimensions lines say which run is the fence; its JSON
dimensions do not (label null), and the house never saw the lines.

Bench sheet P010 (invented, no firm data, no model): a proposed site plan v1 (1:200), a fence detail v2 (NTS),
an existing site plan v3. Dimensions lines: the fence runs 20000 (d1) and 8000 (d2), the drive 9000 (d3) x 6000
(d4); chain c1 the front boundary (d5 4000 + d6 3000); chain c2 the fence panel (d7 1830, detail: never a run);
v3 an existing fence 15000 (d8: never quoted).
"""
import copy
import json

import pytest

from extract import dictionary as DI
from extract import house as H
from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import coverage as C

pytestmark = [pytest.mark.techgolden]

DIC = DI.load()
NODES = K.dict_nodes(DIC)

TRANSCRIPT = """---
ref: P010
---
## Notes
- New 1.8m closeboard fence to boundaries.

## Dimensions
**v1 Proposed site plan**
- Left boundary, vertical: 20000, the fence run (r1c0).
- Right boundary, vertical: 8000, the rear fence run (r1c1).
- Driveway: 9000 along the drive (r1c0); 6000 across the drive (r1c0, r1c1).
- Front boundary main chain: 4000 + 3000 (r1c0).

**v2 Typical fence detail**
- Panel: 1830 between posts (r0c1).

**v3 Existing site plan**
- Existing fence on the left: 15000 (r0c0).

## Tags and labels
- "NEW FENCE" (r1c0).

```json
{"kind": "site", "title": "EXTERNAL WORKS", "drawing_number": "T-10", "scale": "1:200",
 "views": [{"id": "v1", "what": "proposed site plan 1:200"}, {"id": "v2", "what": "typical fence detail NTS"},
           {"id": "v3", "what": "existing site plan"}],
 "dimensions": [{"id": "d1", "mm": 20000, "view": "v1"}, {"id": "d2", "mm": 8000, "view": "v1"},
                {"id": "d3", "mm": 9000, "view": "v1"}, {"id": "d4", "mm": 6000, "view": "v1"},
                {"id": "d5", "mm": 4000, "view": "v1"}, {"id": "d6", "mm": 3000, "view": "v1"},
                {"id": "d7", "mm": 1830, "view": "v2"}, {"id": "d8", "mm": 15000, "view": "v3"}],
 "chains": [{"id": "c1", "parts": ["d5", "d6"], "overall": null, "along": "front boundary, left to right", "view": "v1"},
            {"id": "c2", "parts": ["d7"], "overall": null, "along": "fence panel between posts", "view": "v2"}]}
```
"""


@pytest.fixture
def sheets(tmp_path):
    (tmp_path / "transcripts").mkdir()
    (tmp_path / "transcripts" / "P010.md").write_text(TRANSCRIPT, encoding="utf-8")
    return H.sheets(tmp_path)


def _e(i, node):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "unit": n["unit"], "buildings": ["site"], "storeys": ["all"], "type": {"status": "confirmed", "codes": []},
            "rows": []}


KS = {"job": "T-W1116", "buildings": [{"id": "site"}], "questions": [], "entries": [
    _e("e1", "fence.timber_close_board_m"),
    _e("e2", "bnd_wall.brick_m"),
    _e("e3", "paving.asphalt_surface_m2"),
    _e("e4", "fence.timber_gate_nr"),
    _e("e5", "roof_struct.kerb_m")]}


def q(i, e, expr, refs, basis):
    return {"id": i, "entry": e, "building": "site", "storey": "all", "expr": expr, "value": eval(expr),
            "refs": refs, "basis": basis, "unit": NODES[[x for x in KS["entries"] if x["id"] == e][0]["node"]]["unit"]}


WRONG = {"assumptions": [{"id": "a1", "what": "wall run", "value": 3.0, "guess": True},
                         {"id": "a2", "what": "kerb run", "value": 12.0, "guess": True}],
         "questions": [{"entry": "e1", "kind": "measure", "text": "fence runs not dimensioned"},
                       {"entry": "e3", "kind": "measure", "text": "drive area not dimensioned"}],
         "quantities": [q("e2.q1", "e2", "3", ["a1"], "front wall, assumed"),
                        q("e4.q1", "e4", "1", ["P010:v1"], "one gate"),
                        q("e5.q1", "e5", "12", ["a2"], "roof kerb, assumed")]}
RIGHT = {"assumptions": [], "questions": [], "quantities": [
    q("e1.q1", "e1", "20+8", ["P010:d1", "P010:d2"], "the fence runs printed on the site plan"),
    q("e2.q1", "e2", "4+3", ["P010:d5", "P010:d6"], "the front boundary chain c1"),
    q("e3.q1", "e3", "9*6", ["P010:d3", "P010:d4"], "the drive, printed 9000 x 6000"),
    q("e4.q1", "e4", "1", ["P010:v1"], "one gate"),
    q("e5.q1", "e5", "12", ["P010:v1"], "roof kerb")]}


def found(h, sh):
    return {f.entry: f.text for f in C.coverage_findings(KS, h, NODES, sh)}


# ---------------------------------------------------------------- the scan holds the words; the prompt is unchanged
def test_w1116_the_transcript_dimensions_lines_are_read_by_view_tiles_cut(sheets):
    """Fails on main: sheet facts held no Dimensions lines (the words saying which run is the fence)."""
    lines = sheets["P010"]["dimension_lines"]
    assert lines[0] == {"view": "v1", "text": "Left boundary, vertical: 20000, the fence run."}
    assert [ln["view"] for ln in lines] == ["v1"] * 4 + ["v2", "v3"]


def test_w1116_the_house_prompt_does_not_carry_the_lines(sheets):
    assert "dimension_lines" not in H.trim(sheets)["P010"]
    assert "dimensions" in H.trim(sheets)["P010"]


# ---------------------------------------------------------------- F: sent back quoting the printed figures
def test_w1116_an_asked_fence_is_sent_back_quoting_the_printed_runs_with_their_ids(sheets):
    """Fails on main: no such check (F-012: the fence asked 'not dimensioned' while P332 prints 27706, 11459,
    2954 as the fence runs)."""
    t = found(WRONG, sheets)["e1"]
    assert "asked (no quantity)" in t and "20000 [d1], the fence run" in t and "8000 [d2]" in t
    assert "e.g. P010:d1" in t and "never scaled off the drawing" in t
    assert "1830" not in t and "15000" not in t                     # a detail and an existing plan: never quoted


def test_w1116_an_assumed_boundary_wall_is_sent_back_quoting_the_chain_never_its_sum(sheets):
    t = found(WRONG, sheets)["e2"]
    assert t.startswith("e2 (bnd_wall.brick_m): assumed") and "P010:c1 (front boundary, left to right): d5 4000 + d6 3000" in t
    assert "7000" not in t                                            # rule 4: code never adds the chain


def test_w1116_an_asked_drive_area_quotes_the_drive_figures(sheets):
    t = found(WRONG, sheets)["e3"]
    assert "Driveway: 9000 [d3] along the drive; 6000 [d4] across the drive" in t


def test_w1116_control_counts_and_non_site_nodes_are_never_asked(sheets):
    f = found(WRONG, sheets)
    assert "e4" not in f and "e5" not in f                          # a gate count; a roof kerb


def test_w1116_control_measured_from_the_printed_figures_is_quiet(sheets):
    assert found(RIGHT, sheets) == {}


def test_w1116_no_printed_figure_next_to_the_item_no_finding(sheets):
    """The scan misses the figures (no line or chain names the item): a scan fix, not this check."""
    sh = copy.deepcopy(sheets)
    sh["P010"]["dimension_lines"] = [ln for ln in sh["P010"]["dimension_lines"] if "fence" not in ln["text"]]
    assert "e1" not in found(WRONG, sh)
    sh["P010"]["kind"], sh["P010"]["views"][0]["what"] = "plan", "existing ground floor plan"
    assert found(WRONG, sh) == {}


# ---------------------------------------------------------------- send back first, then a code question
def test_w1116_left_after_the_send_back_is_a_code_question_never_a_number(sheets):
    h = copy.deepcopy(WRONG)
    qs = H8.coverage_questions(KS, h, NODES, sheets)
    assert sorted((x["entry"], x["kind"]) for x in qs) == [("e1", "dimension"), ("e2", "dimension"),
                                                           ("e3", "dimension")]
    assert all(x["by"] == H8.COVERAGE_BY for x in qs)
    assert h["quantities"] == WRONG["quantities"]                   # rule 4: no quantity written
    assert H8.coverage_questions(KS, copy.deepcopy(RIGHT), NODES, sheets) == []


class Replay:
    def __init__(self, *answers):
        self.texts, self.turns = [json.dumps(a) for a in answers], []

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def _answer(h, ids):
    by, asked = {}, {x["entry"]: x["text"] for x in h["questions"]}
    for x in h["quantities"]:
        if x["entry"] in ids:
            by.setdefault(x["entry"], []).append({k: x[k] for k in ("building", "storey", "expr", "refs", "basis")})
    res = [{"entry": i, "outcome": "question", "question": asked[i]} if i in asked and i not in by
           else {"entry": i, "outcome": "measured", "quantities": by[i]} for i in ids]
    return {"results": res, "assumptions": h["assumptions"]}


def _run(sheets, *answers):
    ks = {**KS, "entries": [e for e in KS["entries"] if e["id"] in ("e1", "e2")]}
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    hj = HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", sheets, {}, "", [])
    m = Replay(*answers)
    HC.measure_entries(m, hj, "svc", [views["e1"], views["e2"]], [], {})
    return m


def test_w1116_the_svc_call_is_sent_back_once_quoting_the_site_figures(sheets):
    wrong, right = _answer(WRONG, ["e1", "e2"]), _answer(RIGHT, ["e1", "e2"])
    m = _run(sheets, wrong, right)
    assert len(m.turns) == 2 and "20000 [d1], the fence run" in m.turns[1]
    m = _run(sheets, wrong, wrong, wrong)
    assert len(m.turns) == 2                                           # once, never twice
    m = _run(sheets, right)
    assert len(m.turns) == 1                                           # control: quiet
