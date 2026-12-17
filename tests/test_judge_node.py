"""The node judge (ADR 0056): the model places lines on dictionary nodes, code compares node with node.
A made-up job end to end with a fake model, and a wrong-job control that must score low."""
import csv
import json
import re

import pytest

from evals import judge_flow as F
from evals import judge_node as JN
from evals import kinds as K
from evals import qty_compare as QC
from evals import run as R

FIRM = [  # ref, code, unit, quantity, words
    ("R1", "2.3.2", "m2", 120.0, "Concrete interlocking tiles on battens and felt to pitched roof"),
    ("R2", "2.3.2", "m", 12.0, "Hip tiles bedded and pointed"),
    ("R3", "2.3.2", "m", 30.0, "Fascia and soffit boards"),
    ("R4", "2.8.1", "nr", 6.0, "FD30 internal door sets"),
    ("R5", "3.2.1", "m2", 40.0, "Oak floor to living room"),
    ("R6", "3.2.1", "m2", 12.0, "Oak floor to hall"),
    ("R7", "2.3.2", "item", 1.0, "Lead work generally"),
]
NODES = [{"id": i, "group": g, "unit": u, "what": i.replace("_", " ")} for i, g, u in (
    ("roof_pitched", "2.3", "m2"), ("roof_hip", "2.3", "m"), ("roof_fascia_soffit", "2.3", "m"),
    ("int_door", "2.8", "nr"), ("floor_living", "3.2", "m2"), ("floor_circulation", "3.2", "m2"),
    ("ext_door", "2.6", "nr"), ("wall_finish_general", "3.1", "m2"))]
NODES[-1]["type"] = {"material": "unspecified"}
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
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:     # a draft takeoff.csv, as the scorer reads it
        w = csv.writer(f)
        w.writerow(R.DRAFT_COLUMNS)                               # the columns run.plain_lines reads
        for ln in lines:
            q = ln.get("quantity")
            w.writerow([ln.get("section") or "", ln["description"], 1 if q is None else round(q, 2),
                        "item" if q is None else (ln.get("unit") or ""), "", "", "",
                        "+".join(ln.get("nodes") or ([ln["node"]] if ln.get("node") else []))])


def shown_nodes(text):
    return [ln.split(" | ")[0] for ln in text.split("NODES:\n")[1].split("\n\nLINES")[0].splitlines()]


class FakeModel:
    """Places a line by a word in it (every node whose word it holds); 'wrong group' when a word's node is not
    listed; counts calls and keeps the node lists it was shown."""
    def __init__(self, words=None):
        self.calls, self.shown, self.words = 0, [], words or WORDS

    def __call__(self, text):
        self.calls += 1
        allowed = set(shown_nodes(text))
        self.shown.append(allowed)
        rows = []
        for m in re.finditer(r"^(L\d+) \| [^|]* \| (.*)$", text.split("LINES (")[1], re.M):
            words = m.group(2).lower()
            hit = sorted({n for w, n in self.words.items() if w in words})
            on = [n for n in hit if n in allowed]
            rows.append({"line": m.group(1), "nodes": on} | ({"wrong_group": True} if hit and not on else {}))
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
    monkeypatch.setattr(JN, "all_nodes", lambda: [dict(n) for n in NODES])
    monkeypatch.setattr(JN.DI, "load", lambda path=None: {"version": "test"})
    return golden, run, jd


def test_csv_carries_the_node_column_and_the_reader_reads_it(job):
    _, _, jd = job
    ours = R.plain_lines(jd / "plain" / "takeoff.csv")
    assert [o["node"] for o in ours] == ["roof_pitched", "roof_hip", "roof_fascia_soffit", "int_door",
                                         "floor_circulation+floor_living", "9.other"]
    assert JN.our_nodes(ours[4]) == ["floor_circulation", "floor_living"]
    assert JN.our_nodes({"node": "made_up"}) is None and JN.our_nodes(ours[5]) is None    # a draft's other: placed


def test_vote_majority_tie_is_other():
    assert JN.vote([["roof_hip"], ["roof_hip"], []]) == ["roof_hip"]
    assert JN.vote([["roof_hip"], ["roof_ridge"], []]) == []                 # no node in 2 of 3: other
    assert JN.vote([None, ["roof_hip"], ["roof_hip"]]) == ["roof_hip"] and JN.vote([None, None]) is None
    assert JN.vote([None, ["roof_hip"], []]) == []                           # 2 of the 3 asked, not of the answered


def test_set_vote_two_of_three():
    got = JN.vote([["floor_living", "floor_circulation"], ["floor_living"], ["floor_circulation", "floor_living"]])
    assert got == ["floor_circulation", "floor_living"]
    assert JN.vote([["a", "b"], ["a"], ["a", "c"]]) == ["a"]
    assert JN.vote([JN.WRONG, JN.WRONG, ["a"]]) == JN.WRONG


def test_candidates_ignore_the_key_set(job, tmp_path):
    golden, run, jd = job
    m = FakeModel()
    JN.judge_job(golden, jd, m, votes=1, once=False)
    (jd / "plain" / "keyset.json").write_text(json.dumps({"entries": [{"node": "roof_hip"}]}))  # a key set beside it
    assert [n["id"] for n in JN.candidates("2.3.2")] == ["roof_pitched", "roof_hip", "roof_fascia_soffit"]
    assert all(s <= {n["id"] for n in NODES} for s in m.shown)
    assert {"roof_pitched", "roof_hip", "roof_fascia_soffit"} in m.shown   # the whole group, whatever the draft holds


def test_one_placement_per_job_across_drafts(job, tmp_path):
    golden, _, jd = job
    m = FakeModel()
    JN.judge_job(golden, jd, m, votes=3, once=False)
    first = json.loads((golden / "F-000" / JN.TAGS_FILE).read_text())
    other = tmp_path / "OTHER" / "F-000"
    our_csv(other / "plain" / "takeoff.csv", scale=0.5)                  # another draft of the same job
    n = m.calls
    JN.judge_job(golden, other, m, votes=3, once=False)
    assert m.calls == n                                                  # firm lines not asked again; ours drafted
    assert json.loads((golden / "F-000" / JN.TAGS_FILE).read_text()) == first


def test_firm_line_on_two_nodes_joins_them(job, tmp_path):
    golden, _, _ = job
    joined = dict(WORDS, **{"oak floor": "floor_living", "halls and living": "floor_circulation"})
    firm = [{"ref": "F1", "code": "3.2.1", "unit": "m2", "quantity": 52.0,
             "description": "Oak floor to halls and living rooms"}]
    got, _, _ = JN.place(firm, FakeModel(joined), votes=3, nodes=NODES)
    assert got[JN.N._key(firm[0])]["nodes"] == ["floor_circulation", "floor_living"]
    ours = [{"ref": "O1"}, {"ref": "O2"}]
    gs = JN.node_groups(firm, ours, {"firm": {"F1": ["floor_circulation", "floor_living"]},
                                     "ours": {"O1": ["floor_living"], "O2": ["floor_circulation"]}})
    assert gs == [{"node": "floor_circulation+floor_living", "firm": ["F1"], "ours": ["O1", "O2"], "generic": False}]


def test_provisional_never_on_a_work_node():
    m = FakeModel(dict(WORDS, provisional="roof_pitched", allow="roof_pitched"))
    firm = [{"ref": "P1", "code": "2.3.2", "unit": "item", "description": "Provisional sum for roof repairs"},
            {"ref": "P2", "code": "2.3.2", "unit": "item", "description": "Allow for scaffold to roof slopes"},
            {"ref": "P3", "code": "2.3.2", "unit": "item", "section": "A41 site accommodation",
             "description": "Roof slopes, site hut"},
            {"ref": "P4", "code": "2.3.2", "unit": "m2", "description": "Slates to roof slopes"}]
    got, _, _ = JN.place(firm, m, votes=3, nodes=NODES)
    on = [got[JN.N._key(f)]["nodes"] for f in firm]
    assert on[:3] == [["9.other"]] * 3 and on[3] == ["roof_pitched"]
    assert [got[JN.N._key(f)]["votes"] for f in firm[:3]] == ["provisional", "provisional", "prelims"]
    assert m.calls == 3                                                  # only the slates line was asked


def test_no_group_line_placed_against_all_nodes():
    m = FakeModel()
    firm = [{"ref": "X1", "code": None, "unit": "nr", "description": "FD30 door sets"},          # no group
            {"ref": "X2", "code": "2.3.2", "unit": "nr", "description": "Front entrance sets"}]
    words = dict(WORDS, entrance="ext_door")
    m.words = words
    got, _, _ = JN.place(firm, m, votes=3, nodes=NODES)
    assert got[JN.N._key(firm[0])] | {} == {"nodes": ["int_door"], "votes": [["int_door"]] * 3, "scope": "all"}
    x2 = got[JN.N._key(firm[1])]
    assert x2["nodes"] == ["ext_door"] and x2["scope"] == "all" and x2["wrong_group"] == ["wrong_group"] * 3
    assert {n["id"] for n in NODES} in m.shown                           # the whole dictionary was shown


def test_joined_line_joins_its_nodes_into_one_group():
    firm = [{"ref": "R5"}, {"ref": "R6"}]
    ours = [{"ref": "O1"}]
    gs = JN.node_groups(firm, ours, {"firm": {"R5": "floor_living", "R6": "floor_circulation"},
                                     "ours": {"O1": ["floor_circulation", "floor_living"]}})
    assert gs == [{"node": "floor_circulation+floor_living", "firm": ["R5", "R6"], "ours": ["O1"], "generic": False}]


def test_made_up_job_end_to_end(job):
    golden, run, jd = job
    m = FakeModel()
    s = JN.judge_job(golden, jd, m, votes=3, once=False)
    assert s["judge_mode"] == "node" and s["count_mode"] == "plain"
    assert (s["qty_right"], s["qty_lines"]) == (6, 6)              # every measured firm line right, node by node
    assert s["firm_other"] == 1 and s["ours_from_draft"] == 5      # lead work generally: its group's other
    data = json.loads((jd / "plain" / F.OUT_FILE).read_text())
    assert data["nodes"]["firm"]["R1"] == ["roof_pitched"] and data["nodes"]["firm"]["R7"] == ["2.3.other"]
    log = json.loads((golden / "F-000" / JN.TAGS_FILE).read_text())["lines"]
    assert {x["ref"] for x in log} == {r for r, *_ in FIRM} and log[0]["votes"] == [["roof_pitched"]] * 3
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
    assert s["qty_right"] == 0 and JN.control_rises(s, JN.controls()["bar"]) is False


def test_control_run_copies_the_paired_draft(tmp_path):
    src = tmp_path / "RUN"
    our_csv(src / "F-007" / "plain" / "takeoff.csv")
    made = JN.control_run(src, tmp_path / "CTL", {"F-011": "F-007", "F-099": "F-098"})
    assert made == [tmp_path / "CTL" / "F-011"]
    assert (made[0] / "plain" / "takeoff.csv").read_bytes() == (src / "F-007" / "plain" / "takeoff.csv").read_bytes()
    assert JN.controls()["pairs"]["F-011"] == "F-007" and JN.control_rises({"headline_qty": 0.2}, 0.1)


def test_noise_counts_lines_whose_set_changed(job):
    golden, _, jd = job
    JN.judge_job(golden, jd, FakeModel(), votes=1, once=False)
    flip = dict(WORDS, hip="roof_fascia_soffit")
    firm = firm_lines()
    JN.firm_placements(golden, "F-000", firm, FakeModel(flip), votes=1, memo=False, nodes=NODES)
    n = JN.noise(golden, "F-000")
    assert (n["lines"], n["changed"]) == (7, 1)


def test_our_lines_without_nodes_are_placed_by_the_model(job, tmp_path):
    golden, _, _ = job
    old = tmp_path / "OLD" / "F-000"
    our_csv(old / "plain" / "takeoff.csv", nodes=False)
    s = JN.judge_job(golden, old, FakeModel(), votes=3, once=False)
    assert s["ours_from_draft"] == 0
    assert s["qty_right"] == 6        # the joined oak floor is placed on a set (living + hall): one group, 52 vs 52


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


def test_generic_node_never_proves_a_match(job):
    """E79: an other or an all-'unspecified' node cannot prove a match, even when the totals agree."""
    assert JN.generic("3.1.other") and JN.generic("wall_finish_general") and not JN.generic("floor_living")
    firm = [{"ref": "W1", "code": "3.1.1", "unit": "m2", "quantity": 100.0, "description": "wall finish"},
            {"ref": "W2", "code": "3.2.1", "unit": "m2", "quantity": 40.0, "description": "oak"}]
    ours = [{"ref": "O1", "unit": "m2", "quantity": 101.0}, {"ref": "O2", "unit": "m2", "quantity": 40.0}]
    kinds = {JN.N._key(f): "measured" for f in firm}
    places = {"firm": {"W1": ["wall_finish_general"], "W2": ["floor_living"]},
              "ours": {"O1": ["wall_finish_general"], "O2": ["floor_living"]}}
    s, gs = JN.score(firm, ours, places, kinds, once=False)
    assert s["qty_right"] == 1 and {g["node"]: g["right"] for g in gs} == {"wall_finish_general": [], "floor_living": ["W2"]}
    joined = dict(places, ours={"O1": ["wall_finish_general", "floor_living"], "O2": ["floor_living"]})
    s, _ = JN.score(firm, ours, joined, kinds, once=False)
    assert s["qty_right"] == 0                       # a group that holds a generic node counts nothing


def test_draft_csv_columns_round_trip_through_the_reader(tmp_path):
    """The test writer and the scorer's reader share run.DRAFT_COLUMNS: a node written is a node read."""
    p = tmp_path / "takeoff.csv"
    lines = [{"section": "2.8.1 Internal doors", "description": "Doors FD30", "unit": "nr", "quantity": 6.0,
              "node": "int_door"}]
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(R.DRAFT_COLUMNS)
        w.writerow(["2.8.1 Internal doors", "Doors FD30", 6, "nr", "", "", "", "int_door"])
    (ln,) = R.plain_lines(p)
    assert (ln["description"], ln["quantity"], ln["unit"], ln["node"]) == ("Doors FD30", 6.0, "nr", "int_door")
    assert lines[0]["node"] == ln["node"]
