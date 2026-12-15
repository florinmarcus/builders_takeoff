"""Technical golden set, level 2: key set and house logic on the mocked job T-L2 (tech-golden.md). No model.

T-L2 as the scan leaves it: a door schedule of 7 doors in 3 types over two pages (one tag with a storey prefix), a
services legend of 5 items, a room finish schedule of 4 rows on 2 storeys, a garden room sketch with no scale and no
figures, and a repeat view of the ground floor. The key set call and the house calls answer from canned files.
The real code runs: schedule rows, key set checks and freeze, the rebuild rules (rung5, sheet roles, cited views),
fillcheck (test 1), drawing tags (test 2) and house v13.
"""
import json

import pytest

from evals import drawing_tags as DT
from extract import fillcheck as FC
from extract import house8 as H8
from extract import keyset as KS
from extract import schedules as S
from extract.tasks import FIX_STATELESS, MAX_FIXES, ModelAnswerError
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]


@pytest.fixture(scope="module")
def job(tmp_path_factory):
    """The canned key set frozen (v1), then the rebuild rules (v4); both kept to compare."""
    tmp = tmp_path_factory.mktemp("tl2")
    out, f = T.frozen_keyset(tmp / "v1", rules=())
    out4, f4 = T.frozen_keyset(tmp / "v4")
    return {"v1": (out, f), "v4": (out4, f4)}


def _ks(f):
    return json.loads(f.read_text(encoding="utf-8"))


def _fill(out, f):
    d = FC.load(out, f.parent)
    return FC.fill_check(d["all_pages"], d["inp"], d["ks"], d["dic"])


def test_l2_schedule_rows_by_code(job):
    out, _ = job["v1"]
    res = S.schedule_rows(out)
    assert [(s["id"], s["title"], s["pages"]) for s in res["schedules"]] == [
        ("sch1", "Door schedule", ["P003", "P004"]), ("sch2", "Electrical legend", ["P005"]),
        ("sch3", "Room finish schedule", ["P006"])]
    doors = [(r["tag"], r["storey"], r["storey_from"], r["page"]) for r in res["rows"] if r["schedule"] == "sch1"]
    assert doors == [("1D07", "ff", "tag", "P003"), ("D01", "gf", "band", "P003"), ("D02", "gf", "band", "P003"),
                     ("D03", "gf", "band", "P003"), ("D04", "ff", "band", "P003"), ("D05", "ff", "band", "P003"),
                     ("D06", "ff", "band", "P004")]                    # continuation page: the band carries over
    assert sum(r["schedule"] == "sch2" for r in res["rows"]) == 5
    assert [r["storey"] for r in res["rows"] if r["schedule"] == "sch3"] == ["gf", "gf", "ff", "ff"]
    assert res["problems"] == []


def test_l2_canned_key_set_passes_its_checks_and_test_1_names_the_planted_misses(job):
    out, f = job["v1"]
    ks = _ks(f)
    assert KS.verify(f) and ks["version"] == 1 and len(ks["entries"]) == 20
    assert [(e["id"], e["expect_count"]) for e in ks["entries"] if e["expect_count"] is not None] == [
        ("e1", 5), ("e2", 2), ("e3", 1), ("e4", 1), ("e5", 1), ("e6", 1)]
    rep = _fill(out, f)
    assert rep["misses"] == [
        "legend item 'Fused spur' on P005 (sch2.r5) held only by catch-all e20 (5.8.other)",   # the planted slip
        "skirting: storey gf drawn with rooms, no skirting entry or question (3.2.1 m)",      # W1.64: no skirting
        "skirting: storey ff drawn with rooms, no skirting entry or question (3.2.1 m)",      # named, none listed
        "floor plan P002 (First floor plan) is no entry's source or check",                     # nothing cites it yet
        "floor plan P008 (Ground floor furniture layout) is no entry's source or check"]
    assert rep["sheets"] == {"read: floor_plan": 4, "read: schedule": 3, "read: services_plan": 1,
                             "read: elevation": 1,
                             "skipped: CDM information (no quantities, judged by title)": 1}
    assert rep["rows"] == {"entry (door)": 7, "entry (finish)": 4}
    assert rep["storeys"] == {"gf": {"have": ["3.1", "3.2", "3.3"], "plans": ["P001", "P008"]},
                              "ff": {"have": ["3.1", "3.2", "3.3"], "plans": ["P002"]}}


def test_l2_rules_split_the_doors_add_the_legend_item_and_give_every_sheet_a_role(job):
    out, f = job["v4"]
    ks = _ks(f)
    assert KS.verify(f) and ks["version"] == 4
    doors = {e["node"]: (e["rows"], e["expect_count"], e["type"]["codes"], e["storeys"]) for e in ks["entries"]
             if e["group"] == "2.8" and e["outcome"] == "listed"}
    assert doors == {
        "int_door.room_none": (["sch1.r1", "sch1.r2", "sch1.r5"], 3, ["1D07", "D01", "D04"], ["gf", "ff"]),
        "int_door.room_fd30": (["sch1.r3", "sch1.r7"], 2, ["D02", "D06"], ["gf", "ff"]),
        "int_door.cupboard_or_store_none": (["sch1.r4", "sch1.r6"], 2, ["D03", "D05"], ["gf", "ff"])}
    spur = next(e for e in ks["entries"] if e["node"] == "power.fused_spur_nr")
    assert (spur["id"], spur["type"]["status"], spur["type"]["page"]) == ("e22", "confirmed", "P005")
    assert ks["questions"] == [{"id": "q1", "entry": "e22", "node": "power.fused_spur_nr", "kind": "locator",
                                "page": "P005", "text": "count each symbol of this legend item per room on the "
                                                        "plans (legend P005: Fused spur)"}]
    rep = _fill(out, f)
    assert rep["misses"] == ["skirting: storey gf drawn with rooms, no skirting entry or question (3.2.1 m)",
                             "skirting: storey ff drawn with rooms, no skirting entry or question (3.2.1 m)"]
    assert rep["skirting"] == {"gf": [], "ff": []}            # W1.64: the rules list no skirting; asked, not guessed
    assert rep["legend_items"] == {"entry (node already listed)": 4, "entry (legend)": 1}
    assert rep["sheet_roles"] == {"not ours": 1, "source": 7, "check": 2}
    assert rep["storeys"] == {"gf": {"have": ["3.1", "3.2", "3.3"], "plans": ["P001", "P008"]},
                              "ff": {"have": ["3.1", "3.2", "3.3"], "plans": ["P002"]}}
    # the repeat view: a check, never a source
    row_page = {r["id"]: r["page"] for r in S.schedule_rows(out)["rows"]}
    listed = [e for e in ks["entries"] if e["outcome"] == "listed"]
    assert not any("P008" in FC._sources(e, row_page) for e in listed)
    checked = {e["node"] for e in listed if any(c["page"] == "P008" for c in e.get("checks") or [])}
    assert {"stair.timber_nr", "int_wall.stud_partition"} <= checked
    log = json.loads((f.parent / "changelog.json").read_text(encoding="utf-8"))
    assert [(x["version"], x["entries"]) for x in log][:2] == [(2, ["e1", "e21", "e22"]), (3, [])]


def test_l2_a_storey_with_no_ceiling_entry_is_a_miss(tmp_path):
    def drop_ceiling(a):
        a["entries"] = [e for e in a["entries"] if e["node"] != "ceiling.plasterboard_board"]
    out = T.scan(tmp_path)
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(drop_ceiling)), T.DIC, "canned", retries=0)
    assert probs == []
    f = KS.freeze(KS.run_folder(out, T.DIC), ks, probs)
    m = _fill(out, f)["misses"]
    assert "storey gf: no ceiling finish" in m and "storey ff: no ceiling finish" in m


def test_l2_a_label_only_in_the_notes_fails_the_key_set_check(tmp_path):
    def add_ufh(a):
        a["entries"].append(T.entry(["e21", "heating.wet_ufh_m2", ["gf"], "plan_label", "P001",
                                     "Underfloor heating", []]))
    out = T.scan(tmp_path)
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(add_ufh)), T.DIC, "canned", retries=0)
    assert probs == ["e21: label 'Underfloor heating' is only under ## Notes on P001 (no rung)",
                     "e21 locator: label 'Underfloor heating' is only under ## Notes on P001 (no rung)"]
    with pytest.raises(ValueError):                                     # never frozen
        KS.freeze(KS.run_folder(out, T.DIC), ks, probs)


def _test2(out, f):
    ks = _ks(f)
    inp = KS.keyset_inputs(out)
    lines = T.read("firm-placements.json")["lines"]
    tags = DT.tag_lines(lines, ks, T.DIC, DT.groups_shown(inp["pages"], ks),
                        DT.sheet_words(inp["pages"], inp["texts"], ks, inp["rows"]))
    return DT.counts(tags), {t["key"]: t for t in tags}


def test_l2_test_2_short_circuit_named_exact_and_same_unit(job):
    c1, t1 = _test2(*job["v1"])
    c4, t4 = _test2(*job["v4"])
    assert (c1["lines"], c1["counted"], c1["named"], c1["named_exact"], c1["named_same_unit"], c1["unit_gap"]) == \
           (12, 10, 9, 7, 6, 1)                                     # P140: k06, k07 named on the schedule
    assert (c4["lines"], c4["counted"], c4["named"], c4["named_exact"], c4["named_same_unit"], c4["unit_gap"]) == \
           (12, 10, 9, 9, 8, 1)
    assert t1["k03"]["bucket"] == "off" and t4["k03"]["bucket"] == "on_list"     # cupboard doors: the door rule
    assert t1["k04"]["bucket"] == "off" and t4["k04"]["bucket"] == "on_list"     # fused spur: the legend rule
    assert not t4["k09"]["unit_ok"] and t4["k09"]["bucket"] == "on_list"         # windows in nr: the unit gap
    assert t4["k10"]["bucket"] == "off" and not t4["k10"]["named"]               # ironmongery: named nowhere
    assert not t4["k11"]["counted"] and not t4["k12"]["counted"]                 # running item, provisional sum
    assert t4["k06"]["shown"] and t4["k06"]["named"]                             # named only on a schedule (P140)


def test_l2_test_2_a_finish_named_on_the_finish_schedule_is_named(job):
    _, t4 = _test2(*job["v4"])
    assert t4["k06"]["named"] and t4["k07"]["named"]          # ceramic floor tiles, emulsion: P140, schedule words
    old = DT.tag_lines(T.read("firm-placements.json")["lines"], _ks(job["v4"][1]), T.DIC,
                       DT.groups_shown(KS.keyset_inputs(job["v4"][0])["pages"], _ks(job["v4"][1])),
                       DT.sheet_words(KS.keyset_inputs(job["v4"][0])["pages"], KS.keyset_inputs(job["v4"][0])["texts"]))
    assert not {t["key"]: t for t in old}["k06"]["named"]     # without the key set and rows: the old reading


def _house(job, guess=None):
    out, f = job["v4"]
    return H8.build(out, f, T.DIC, T.house_call(T.house_answers(guess)), jobs=1)


def test_l2_house_no_scale_sheet_gives_a_question_never_a_number(job):
    h = _house(job)
    m = h["_meta"]
    assert m["problems"] == [] and m["ungrounded"] == [] and m["uncited"] == []
    res = {r["entry"]: r["outcome"] for r in h["results"]}
    assert res["e13"] == "question" and not [q for q in h["quantities"] if q["entry"] == "e13"]
    assert [(q["entry"], q["kind"]) for q in h["questions"] if q["entry"] == "e13"] == [("e13", "measure")]
    assert [(q["id"], q["value"], q["refs"]) for q in h["quantities"]] == [("e8.q1", 16.2, ["P001:d3"])]


@pytest.mark.parametrize("guess", ["small", "mm"])
def test_l2_house_refuses_a_number_off_a_sheet_with_no_scale(job, guess):
    # P138: house8.blind_problems. ADR 0064: the int task is sent back twice in its own session with the error, then
    # raises ModelAnswerError: this job's house stage fails, the error shown; no number off the blind sheet survives.
    out, f = job["v4"]
    canned, prompts = T.house_call(T.house_answers(guess)), []

    def call(prompt):
        prompts.append(prompt)
        return canned(prompt)
    with pytest.raises(ModelAnswerError) as e:
        H8.build(out, f, T.DIC, call, jobs=1)
    blind = "e13.q1: measured off P007, which print no scale and no figure: ask a question, or cite an assumption"
    assert e.value.task == "T-L2 house: int" and e.value.errors == [blind]
    fixes = [p for p in prompts if FIX_STATELESS in p]
    assert len(fixes) == MAX_FIXES and all(blind in p for p in fixes)


@pytest.mark.xfail(strict=True, reason="P139: cite_views cites a sheet on an entry when the node's words are on the "
                                       "page, and those words include type values ('none', 'room'): the garden room "
                                       "sketch, which prints 'none' and 'room', checks the room door entries; "
                                       "'Timber stair' on the furniture layout checks the timber floor")
def test_l2_a_sheet_checks_only_the_entries_it_shows(job):
    _, f = job["v4"]
    ks = _ks(f)
    by_page = {}
    for e in ks["entries"]:
        for c in e.get("checks") or []:
            by_page.setdefault(c["page"], set()).add(e["node"])
    assert not any(n.startswith("int_door.") for n in by_page.get("P007", set()))
    assert "floor_finish.timber_finish" not in by_page.get("P008", set())
