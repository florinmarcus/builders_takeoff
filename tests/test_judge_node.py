"""The node judge (ADR 0056): the model places lines on dictionary nodes, code compares node with node.
A made-up job end to end with a fake model, and a wrong-job control that must score low."""
import json
import re

import pytest

from evals import judge_flow as F
from evals import judge_node as JN
from evals import kinds as K
from evals import qty_compare as QC
from evals import run as R
from extract import draft as D

FIRM = [  # ref, code, unit, quantity, words
    ("R1", "2.3.2", "m2", 120.0, "Concrete interlocking tiles on battens and felt to pitched roof"),
    ("R2", "2.3.2", "m", 12.0, "Hip tiles bedded and pointed"),
    ("R3", "2.3.2", "m", 30.0, "Fascia and soffit boards"),
    ("R4", "2.8.1", "nr", 6.0, "FD30 internal door sets"),
    ("R5", "3.2.1", "m2", 40.0, "Oak floor to living room"),
    ("R6", "3.2.1", "m2", 12.0, "Oak floor to hall"),
    ("R7", "2.3.2", "item", 1.0, "Lead work generally"),
]
WORDS = {"tiles on battens": "roof_pitched", "slates": "roof_pitched", "hip": "roof_hip", "fascia": "roof_fascia_soffit",
         "door": "int_door", "living": "floor_living", "hall": "floor_circulation", "oak floor": "floor_living"}


def firm_lines():
    return [{"ref": r, "code": c, "unit": u, "quantity": q, "description": w} for r, c, u, q, w in FIRM]


def our_csv(path, scale=1.0, nodes=True):
    """A v12-like take-off: code lines on nodes (a joined oak floor over two nodes), scaled for the wrong-job
    control."""
    lines = [
        {"section": "2.3.2 Roof coverings", "description": "Slates, pitched roof", "unit": "m2", "quantity": 118.0 * scale,
         "node": "roof_pitched"},
        {"section": "2.3.2 Roof coverings", "description": "Hips", "unit": "m", "quantity": 12.5 * scale, "node": "roof_hip"},
        {"section": "2.3.2 Roof coverings", "description": "Fascia", "unit": "m", "quantity": 29.0 * scale,
         "node": "roof_fascia_soffit"},
        {"section": "2.8.1 Internal doors", "description": "Doors FD30", "unit": "nr", "quantity": 6.0 * scale,
         "node": "int_door"},
        {"section": "3.2.1 Finishes to floors", "description": "Oak floor, living rooms and halls", "unit": "m2",
         "quantity": 52.0 * scale, "nodes": ["floor_circulation", "floor_living"]},
        {"section": "9 Preliminaries", "description": "Site set-up", "unit": "item", "quantity": None, "node": "9.other"}]
    if not nodes:
        for ln in lines:
            ln.pop("node", None), ln.pop("nodes", None)
    D.write_csv(lines, path)


class FakeModel:
    """Places a line by a word in it; counts calls."""
    def __init__(self):
        self.calls = 0

    def __call__(self, text):
        self.calls += 1
        allowed = {n["id"] for n in json.loads(text.split("NODES:\n")[1].split("\n\nLINES")[0])}
        rows = []
        for m in re.finditer(r"^(L\d+) \| [^|]* \| (.*)$", text.split("LINES (")[1], re.M):
            words = m.group(2).lower()
            node = next((n for w, n in WORDS.items() if w in words and n in allowed), "other")
            rows.append({"line": m.group(1), "node": node})
        return json.dumps({"lines": rows}), 0.01


@pytest.fixture
def job(tmp_path, monkeypatch):
    golden, run = tmp_path / "IDEAL", tmp_path / "RUN"
    (golden / "F-000").mkdir(parents=True)
    from evals import judge_nrm as N
    kinds = {N._key(f): ("measured" if f["unit"] != "item" else "package") for f in firm_lines()}
    (golden / "F-000" / K.FILE).write_text(json.dumps(kinds))
    jd = run / "F-000"
    our_csv(jd / "plain" / "takeoff.csv")

    def job_lines(g, j, once=False):
        ours, codes = R.plain_lines(j / "plain" / "takeoff.csv"), N.our_codes(j / "plain" / "takeoff.csv")
        for o in ours:
            o["code"] = codes.get(" ".join(str(o.get("description") or "").split()))
        return firm_lines(), ours
    monkeypatch.setattr(JN.Q, "job_lines", job_lines)
    return golden, run, jd


def test_csv_carries_the_node_column_and_the_reader_reads_it(job):
    _, _, jd = job
    ours = R.plain_lines(jd / "plain" / "takeoff.csv")
    assert [o["node"] for o in ours] == ["roof_pitched", "roof_hip", "roof_fascia_soffit", "int_door",
                                         "floor_circulation+floor_living", "9.other"]
    assert JN.our_nodes(ours[4]) == ["floor_circulation", "floor_living"]
    assert JN.our_nodes({"node": "made_up"}) is None


def test_vote_majority_tie_is_other():
    assert JN.vote(["roof_hip", "roof_hip", "other"]) == "roof_hip"
    assert JN.vote(["roof_hip", "roof_ridge"]) == "other"
    assert JN.vote([None, "roof_hip"]) == "roof_hip" and JN.vote([None, None]) is None


def test_joined_line_joins_its_nodes_into_one_group():
    firm = [{"ref": "R5"}, {"ref": "R6"}]
    ours = [{"ref": "O1"}]
    gs = JN.node_groups(firm, ours, {"firm": {"R5": "floor_living", "R6": "floor_circulation"},
                                     "ours": {"O1": ["floor_circulation", "floor_living"]}})
    assert gs == [{"node": "floor_circulation+floor_living", "firm": ["R5", "R6"], "ours": ["O1"]}]


def test_made_up_job_end_to_end(job):
    golden, run, jd = job
    m = FakeModel()
    s = JN.judge_job(golden, jd, m, votes=3, once=False)
    assert s["judge_mode"] == "node" and s["count_mode"] == "plain"
    assert (s["qty_right"], s["qty_lines"]) == (6, 6)              # every measured firm line right, node by node
    assert s["firm_other"] == 1 and s["ours_from_draft"] == 6      # lead work generally: its group's other
    data = json.loads((jd / "plain" / F.OUT_FILE).read_text())
    assert data["nodes"]["firm"]["R1"] == "roof_pitched" and data["nodes"]["firm"]["R7"] == "2.3.other"
    log = json.loads((golden / "F-000" / JN.TAGS_FILE).read_text())["lines"]
    assert {x["ref"] for x in log} == {r for r, *_ in FIRM} and log[0]["votes"] == ["roof_pitched"] * 3
    n = m.calls
    JN.judge_job(golden, jd, m, votes=3, once=False)                # remembered: no new call
    assert m.calls == n
    again = QC.rescore(golden, jd)                                  # code alone rebuilds the node groups
    assert (again["qty_right"], again["judge_mode"]) == (6, "node")


def test_wrong_job_control_scores_low(job, tmp_path):
    golden, _, _ = job
    wrong = tmp_path / "WRONG" / "F-000"
    our_csv(wrong / "plain" / "takeoff.csv", scale=2.4)            # another house's quantities, same words
    s = JN.judge_job(golden, wrong, FakeModel(), votes=3, once=False)
    assert s["qty_right"] == 0


def test_our_lines_without_nodes_are_placed_by_the_model(job, tmp_path):
    golden, _, _ = job
    old = tmp_path / "OLD" / "F-000"
    our_csv(old / "plain" / "takeoff.csv", nodes=False)
    s = JN.judge_job(golden, old, FakeModel(), votes=3, once=False)
    assert s["ours_from_draft"] == 0
    assert s["qty_right"] == 4        # the joined oak floor lands on one node: living 52 vs 40 is off, hall unmatched


def test_readers_refuse_mixing_judges(job, tmp_path):
    golden, run, jd = job
    JN.judge_job(golden, jd, FakeModel(), votes=1, once=False)
    node = json.loads((jd / "plain" / F.OUT_FILE).read_text())
    with pytest.raises(F.ModeError):
        F.pieces_of(node, jd)
    with pytest.raises(F.ModeError):
        F.load_flow(jd, judge="pair")
    with pytest.raises(F.ModeError):                               # the pair judge never writes over a node file
        F.judge_job(golden, jd, FakeModel())
    pair = tmp_path / "PAIR" / "F-000" / "plain"
    pair.mkdir(parents=True)
    (pair / F.OUT_FILE).write_text(json.dumps({"score": {"count_mode": "plain"}, "pieces": {}, "qty_groups": []}))
    with pytest.raises(F.ModeError):                               # and the node judge never over a pair file
        JN.judge_job(golden, pair.parent, FakeModel(), once=False)
    with pytest.raises(F.ModeError):                               # McNemar refuses node against pair
        QC.compare(golden, [tmp_path / "PAIR"], [run])


def test_no_memo_asks_again_and_keeps_the_saved_answers(job):
    golden, _, jd = job
    m = FakeModel()
    JN.judge_job(golden, jd, m, votes=1, once=False)
    saved = (golden / "F-000" / JN.MEMO_FILE).read_text()
    n = m.calls
    (jd / "plain" / F.OUT_FILE).unlink()
    JN.judge_job(golden, jd, m, votes=1, once=False, memo=False)
    assert m.calls > n and (golden / "F-000" / JN.MEMO_FILE).read_text() == saved
