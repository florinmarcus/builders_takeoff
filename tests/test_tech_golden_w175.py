"""Technical golden set, W1.75: test 1 catches a missing item, the inventory fix turn repairs it (ADR 0066, ADR 0084).

Causes K5a (no foundation run, 1.1.1 m), K5c (no abutment flashing, 2.3.2 m), K5e (window edge work 2.6.1 listed
only in m2 or nr, the firm needs m). Before W1.75 test 1 named K5a and K5c, nothing repaired them, and on real
F-007 3 of 4 rebuilt inventories still had no run: the house refused (exit 4). K5e was not named at all.

The houses are the prompt bench's (evals/bench_keyset_fix.py): a scan folder written by code and a frozen inventory
with the misses planted. The model is a stub with a fixed answer: no live call. Numbers and node ids only.
"""
import json
import shutil

import pytest

from evals import bench_keyset_fix as B
from extract import fillcheck as FC
from extract import keyset as K
from extract import keyset_fix as KF
from extract import route
from extract.tasks import CallModel, ModelAnswerError

pytestmark = [pytest.mark.techgolden]

DIC = B.DIC
RUN = "foundation plan present: no 1.1.1 run entry (m)"
LEAN = "lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)"
FLASH = "printed 2.3.2 m: 'flashing' on P003, no entry or question on a 2.3.2 node in m"
SILL = "printed 2.6.1 m: 'sill' on P003, no entry or question on a 2.6.1 node in m"
GOOD = [
    {"miss": "m1", "outcome": "entry", "node": "fnd.strip_m", "unit": "m", "pages": ["P002"],
     "evidence": [{"page": "P002", "words": "600 x 225 C20 concrete strip foundation"}], "storeys": ["gf"]},
    {"miss": "m2", "outcome": "entry", "node": "roof_cover.flashing_m", "unit": "m", "pages": ["P003"],
     "evidence": [{"page": "P003", "words": "code 4 lead flashing to house wall"}]},
    {"miss": "m3", "outcome": "entry", "node": "roof_cover.flashing_m", "unit": "m", "pages": ["P003"],
     "evidence": [{"page": "P003", "words": "code 4 lead flashing to house wall"}]},
    {"miss": "m4", "outcome": "entry", "node": "ext_window.sill_m", "unit": "m", "pages": ["P003"],
     "evidence": [{"page": "P003", "words": "reconstituted stone sill"}]},
]


class Stub(CallModel):
    """A model with one fixed answer; counts its calls and keeps the prompts."""

    def __init__(self, answer):
        self.prompts = []
        text = answer if isinstance(answer, str) else json.dumps({"answers": answer})

        def call(p):
            self.prompts.append(p)
            return text, 0.0, 0.0
        super().__init__(call)


def _house(tmp_path, job="T-FX01"):
    return tmp_path / job, B.write(tmp_path / job, job)


def _turn(tmp_path, answer, job="T-FX01"):
    out, ks = _house(tmp_path, job)
    m = Stub(answer)
    return out, ks, m, KF.fix_turn(out, ks, DIC, m, job)


# ---------- the misses are named (old code: K5e not named, nothing fixable) ----------

def test_w175_test1_names_the_planted_misses_with_their_evidence():
    """Old code: no `fixable` list, and a printed window sill named no 2.6.1 m miss (K5e)."""
    import tempfile
    from pathlib import Path
    out, ks = _house(Path(tempfile.mkdtemp()))
    rep = FC.run_test1(out, ks, DIC)
    assert {RUN, LEAN, FLASH, SILL} <= set(rep["misses"])
    got = {m["rule"]: (m["element"], m["unit"], m["pages"], m["word"]) for m in rep["fixable"]}
    assert got == {"foundation_run": ("1.1.1", "m", ["P002"], ""), "abutment_flashing": ("2.3.2", "m", ["P003"],
                                                                                         "lean-to"),
                   "printed 2.3.2 m": ("2.3.2", "m", ["P003"], "flashing"),
                   "printed 2.6.1 m": ("2.6.1", "m", ["P003"], "sill")}
    fx = {m["rule"]: set(m["nodes"]) for m in rep["fixable"]}
    assert "fnd.strip_m" in fx["foundation_run"] and fx["printed 2.6.1 m"] >= {"ext_window.sill_m",
                                                                               "ext_window.board_m"}


def test_w175_a_sill_height_is_no_sill():
    assert FC.printed_items({"pages": [{"ref": "P1", "kind": "elevation", "title": "Proposed Front Elevation",
                                        "tags": "sill height 900\nsill level +0.900", "notes": ""}],
                             "rows": {"rows": []}}) == {}


# ---------- the fix turn turns each miss into an entry ----------

def test_w175_the_fix_turn_adds_the_run_the_flashing_and_the_sill_and_test1_clears_them(tmp_path):
    out, ks, m, rec = _turn(tmp_path, GOOD)
    assert len(m.prompts) == 1                                    # ONE call
    p = m.prompts[0]
    assert "600 x 225 C20 concrete strip foundation" in p and '"m1"' in p and "fnd.strip_m" in p
    assert "Proposed Ground Floor Plan" not in p                  # only the cited pages go to the model
    assert [r["status"] for r in rec["answers"]] == ["added", "added", "added", "added"]
    assert rec["answers"][2]["entry"] == rec["answers"][1]["entry"]          # one flashing holds both misses
    assert not {RUN, LEAN, FLASH, SILL} & set(rec["misses_after"])
    knock_on = {"foundation plan P002 (Proposed Foundation Plan) is no entry's source or check",
                "foundation plan present: no listed entry in group 1.", "section present: no listed entry in group 1."}
    assert set(rec["misses_after"]) == set(rec["misses_before"]) - {RUN, LEAN, FLASH, SILL} - knock_on
    new = json.loads(ks.read_text(encoding="utf-8"))
    assert new["version"] == 2 and K.verify(ks)
    assert (ks.parent / "keyset.v1.json").exists()
    log = json.loads((ks.parent / "changelog.json").read_text(encoding="utf-8"))
    assert log[-1]["version"] == 2 and log[-1]["fix_turn"]["prompt"] == "keyset_fix.v1.md"
    by = {e["node"]: e for e in new["entries"] if e.get("fix_turn")}
    assert set(by) == {"fnd.strip_m", "roof_cover.flashing_m", "ext_window.sill_m"}
    run = by["fnd.strip_m"]
    assert run["outcome"] == "listed" and run["unit"] == "m" and run["page"] == "P002"
    assert run["type"]["label"] == "600 x 225 C20 concrete strip foundation" and run["type"]["rung"] == "plan_label"
    assert "quantity" not in run and run["storeys"] == ["gf"] and run["buildings"] == ["B1"]
    assert (ks.parent / KF.RECORD).exists()


def test_w175_one_turn_only(tmp_path):
    out, ks, _, _ = _turn(tmp_path, GOOD)
    again = Stub(GOOD)
    rec = KF.fix_turn(out, ks, DIC, again, "T-FX01")
    assert rec["ran"] is False and again.prompts == []
    assert json.loads(ks.read_text(encoding="utf-8"))["version"] == 2


def test_w175_an_implied_item_no_page_prints_becomes_a_question(tmp_path):
    ans = [{"miss": "m1", "outcome": "question", "node": "fnd.general_m",
            "text": "P002 prints no foundation type or width: what is the foundation?"},
           {"miss": "m2", "outcome": "question", "node": "roof_cover.flashing_m",
            "text": "No flashing is drawn where the glazed roof meets the wall: what flashing?"},
           {"miss": "m3", "outcome": "entry", "node": "ext_window.board_m", "unit": "m", "pages": ["P003"],
            "evidence": [{"page": "P003", "words": "softwood window board"}]}]
    out, ks, _, rec = _turn(tmp_path, ans, "T-FX02")
    assert [r["status"] for r in rec["answers"]] == ["asked", "asked", "added"]
    new = json.loads(ks.read_text(encoding="utf-8"))
    q = {e["node"]: e for e in new["entries"] if e.get("fix_turn")}
    assert q["fnd.general_m"]["outcome"] == "question" and q["fnd.general_m"]["type"]["rung"] == "usual"
    assert any(x["entry"] == q["fnd.general_m"]["id"] and x["kind"] == "usual" and "foundation" in x["text"]
               for x in new["questions"])
    assert RUN not in rec["misses_after"]


# ---------- never invent: code refuses an entry with no page evidence ----------

@pytest.mark.parametrize("bad,why", [
    ({"evidence": []}, "no page evidence"),
    ({"evidence": [{"page": "P002", "words": "1200 x 300 mass fill trench foundation"}]}, "not printed on P002"),
    ({"evidence": [{"page": "P001", "words": "KITCHEN"}]}, "not one of the cited pages"),
    ({"node": "fnd.excavate_trench_m3", "unit": "m3"}, "is not one of"),
    ({"quantity": 32.0}, "carries no quantity"),
    ({"evidence": [{"page": "P002", "words": "9000"}]}, "name a 1.1.1 item"),
])
def test_w175_a_bad_entry_is_refused_and_the_miss_stays(tmp_path, bad, why):
    ans = [GOOD[0] | bad]
    out, ks, _, rec = _turn(tmp_path, ans)
    r = rec["answers"][0]
    assert r["status"] == "refused" and why in r["why"]
    assert RUN in rec["misses_after"]
    assert json.loads(ks.read_text(encoding="utf-8"))["version"] == 1          # nothing added: no refreeze
    assert not any(e.get("fix_turn") for e in json.loads(ks.read_text(encoding="utf-8"))["entries"])


@pytest.mark.parametrize("bad,why", [
    ({"storeys": ["mezzanine"]}, "storeys"), ({"storeys": "gf"}, "storeys"),
    ({"buildings": ["B7"]}, "buildings"), ({"buildings": ["site"]}, "buildings"),
    ({"unit": "m2"}, "unit 'm2'"),
])
def test_w175_an_unknown_storey_building_or_unit_is_refused_never_guessed(tmp_path, bad, why):
    _, ks, _, rec = _turn(tmp_path, [GOOD[0] | bad])
    r = rec["answers"][0]
    assert r["status"] == "refused" and why in r["why"]
    assert RUN in rec["misses_after"] and json.loads(ks.read_text(encoding="utf-8"))["version"] == 1


def test_w175_no_storeys_or_buildings_given_takes_the_defaults(tmp_path):
    ans = [{k: v for k, v in GOOD[0].items() if k not in ("storeys", "unit")}]
    _, ks, _, rec = _turn(tmp_path, ans)
    assert rec["answers"][0]["status"] == "added"
    e = next(x for x in json.loads(ks.read_text(encoding="utf-8"))["entries"] if x.get("fix_turn"))
    assert e["storeys"] == ["gf"] and e["buildings"] == ["B1"] and e["unit"] == "m"


# ---------- part 2: a building or storey the job leaves open is never guessed ----------

RUN3 = {"miss": "m1", "outcome": "entry", "node": "fnd.strip_m", "unit": "m", "pages": ["P003"],
        "evidence": [{"page": "P003", "words": "600 x 225 C20 concrete strip foundation to the house"}]}
SILL3 = {"miss": "m2", "outcome": "entry", "node": "ext_window.sill_m", "unit": "m", "pages": ["P004"],
         "evidence": [{"page": "P004", "words": "reconstituted stone sills to first floor windows"}]}


def test_w175_two_buildings_and_no_buildings_given_is_refused(tmp_path):
    """Part 1 code put the run in B1 (the first building) on a guess; the garage is B2."""
    _, ks, _, rec = _turn(tmp_path, [RUN3, SILL3 | {"buildings": ["B1"], "storeys": ["ff"]}], "T-FX03")
    rows = {r["miss"]: r for r in rec["answers"]}
    assert rows["m1"]["status"] == "refused" and "2 buildings" in rows["m1"]["why"]
    assert rows["m2"]["status"] == "added"
    assert RUN in rec["misses_after"]


def test_w175_two_storeys_and_no_storeys_given_is_refused_for_a_sill(tmp_path):
    """Part 1 code put the sill on `all`; the job has gf and ff."""
    _, _, _, rec = _turn(tmp_path, [RUN3 | {"buildings": ["B1"]}, SILL3 | {"buildings": ["B1"]}], "T-FX03")
    rows = {r["miss"]: r for r in rec["answers"]}
    assert rows["m1"]["status"] == "added"                  # a run with no lower ground floor: gf, the one choice
    assert rows["m2"]["status"] == "refused" and "storeys ['ff', 'gf']" in rows["m2"]["why"]


def test_w175_named_buildings_and_storeys_on_a_two_building_job_are_taken(tmp_path):
    _, ks, _, rec = _turn(tmp_path, [RUN3 | {"buildings": ["B1"]}, SILL3 | {"buildings": ["B1"], "storeys": ["ff"]}],
                          "T-FX03")
    assert [r["status"] for r in rec["answers"]] == ["added", "added"]
    by = {e["node"]: e for e in json.loads(ks.read_text(encoding="utf-8"))["entries"] if e.get("fix_turn")}
    assert by["fnd.strip_m"]["buildings"] == ["B1"] and by["fnd.strip_m"]["storeys"] == ["gf"]
    assert by["ext_window.sill_m"]["storeys"] == ["ff"]


def test_w175_a_question_on_a_two_building_job_names_its_building_too(tmp_path):
    q = {"miss": "m1", "outcome": "question", "node": "fnd.general_m", "text": "What foundation?"}
    _, _, _, rec = _turn(tmp_path, [q], "T-FX03")
    assert rec["answers"][0]["status"] == "refused" and "buildings" in rec["answers"][0]["why"]
    _, _, _, rec = _turn(tmp_path / "b", [q | {"buildings": ["B1"]}], "T-FX03")
    assert rec["answers"][0]["status"] == "asked"


def test_w175_a_foundation_with_a_lower_ground_floor_needs_its_storey(tmp_path):
    out, ks = _house(tmp_path)
    inv = json.loads(ks.read_text(encoding="utf-8"))
    inv["entries"][0]["storeys"] = ["lg", "gf"]
    from extract import keyset_fix as KF2
    miss = {"element": "1.1.1"}
    assert KF2.places({}, miss, inv, DIC["enums"]["storeys"])[2].startswith("no storeys given")
    assert KF2.places({"storeys": ["lg"]}, miss, inv, DIC["enums"]["storeys"]) == (["B1"], ["lg"], None)
    assert KF2.places({}, {"element": "2.3.2"}, inv, DIC["enums"]["storeys"]) == (["B1"], ["roof"], None)
    assert KF2.places({"storeys": []}, miss, inv, DIC["enums"]["storeys"])[2].startswith("storeys []")


def test_w175_the_prompt_shows_each_building_with_its_names(tmp_path):
    _, _, m, _ = _turn(tmp_path, [], "T-FX03")
    assert '{"id": "B1", "aliases": ["HOUSE"]}' in m.prompts[0] and '"GARAGE"' in m.prompts[0]


def test_w175_a_turn_that_added_nothing_is_still_the_one_turn(tmp_path):
    out, ks, _, rec = _turn(tmp_path, [GOOD[0] | {"evidence": []}])
    assert rec["ran"] and all(r["status"] != "added" for r in rec["answers"])
    again = Stub(GOOD)
    rec2 = KF.fix_turn(out, ks, DIC, again, "T-FX01")
    assert rec2["ran"] is False and again.prompts == []
    assert json.loads(ks.read_text(encoding="utf-8"))["version"] == 1


def test_w175_a_glazed_roof_alone_is_no_flashing_evidence(tmp_path):
    """Bench T-FX02 run 2 (prompt before the NAMES guard): an entry on 'glazed roof' words; code refuses it."""
    ans = [{"miss": "m2", "outcome": "entry", "node": "roof_cover.flashing_m", "unit": "m", "pages": ["P003"],
            "evidence": [{"page": "P003", "words": "glazed roof"}]}]
    _, _, _, rec = _turn(tmp_path, ans, "T-FX02")
    r = next(x for x in rec["answers"] if x["miss"] == "m2")
    assert r["status"] == "refused" and "name a 2.3.2 item" in r["why"]
    assert "glazed roof meets a wall: no abutment flashing entry (2.3.2 m)" in rec["misses_after"]


def test_w175_not_on_the_drawings_adds_nothing_and_keeps_the_reason(tmp_path):
    ans = [{"miss": "m4", "outcome": "not_on_drawings", "reason": "P003 prints the sill as a level only."},
           {"miss": "m9", "outcome": "entry", "node": "fnd.strip_m"}]
    _, ks, _, rec = _turn(tmp_path, ans)
    rows = {r["miss"]: r for r in rec["answers"]}
    assert rows["m4"]["status"] == "not_on_drawings" and rows["m4"]["reason"].startswith("P003")
    assert rows["m9"]["status"] == "refused" and rows["m1"]["status"] == "no answer"
    assert SILL in rec["misses_after"] and json.loads(ks.read_text(encoding="utf-8"))["version"] == 1


def test_w175_a_note_only_leaves_the_type_and_place_to_confirm(tmp_path):
    out, ks = _house(tmp_path)
    t = out / "transcripts" / "P002.md"
    t.write_text(t.read_text(encoding="utf-8").replace(
        "## Notes\n- none", "## Notes\n- \"Trench fill foundations to engineer's design\""), encoding="utf-8")
    shutil.rmtree(ks.parent)                                      # the scan moved: freeze the planted inventory again
    inp = K.keyset_inputs(out)
    inv = B.inventory(out, "T-FX01")
    ks = K.freeze(ks.parent, inv, K.check_keyset(inv, DIC, inp["rows"], inp["texts"]))
    ans = [{"miss": "m1", "outcome": "entry", "node": "fnd.concrete_m", "unit": "m", "pages": ["P002"],
            "evidence": [{"page": "P002", "words": "Trench fill foundations to engineer's design"}]}]
    rec = KF.fix_turn(out, ks, DIC, Stub(ans), "T-FX01")
    assert rec["answers"][0]["status"] == "added"
    new = json.loads(ks.read_text(encoding="utf-8"))
    e = next(x for x in new["entries"] if x.get("fix_turn"))
    assert e["type"]["status"] == "to_confirm" and e["locator"] is None and e["page"] == "P002"
    assert {q["kind"] for q in new["questions"] if q["entry"] == e["id"]} == {"type", "locator"}
    assert RUN not in rec["misses_after"]


def test_w175_an_answer_with_no_json_fails_the_stage(tmp_path):
    out, ks = _house(tmp_path)
    with pytest.raises(ModelAnswerError):
        KF.fix_turn(out, ks, DIC, Stub("I cannot see the pages."), "T-FX01")
    assert json.loads(ks.read_text(encoding="utf-8"))["version"] == 1


# ---------- the route: opt-in, between the freeze and test 1 ----------

def test_w175_the_route_runs_the_fix_turn_only_when_asked(tmp_path, monkeypatch):
    out, ks = _house(tmp_path)
    runs = []

    def fake_run(name, args, log, o, j, total=None):
        runs.append(args[0])
        return 0
    monkeypatch.setattr(route, "_run", fake_run)
    monkeypatch.setattr(route, "scan", lambda a, log: ([], []))
    from extract import keyset
    monkeypatch.setattr(keyset, "run_folder", lambda o, d, p=None: ks.parent)
    for flag, want in (([], []), (["--fix-turn"], ["extract.keyset_fix"])):
        runs.clear()
        code = route.main([str(tmp_path / "job"), "--out", str(out), "--run", str(tmp_path / "run"),
                           "--job", "T-FX01", *flag])
        assert code == FC.REFUSED                                 # test 1 still refuses (the stub fixed nothing)
        assert runs == want
