"""Technical golden set, level 3: the box house drawn by code, through the full route (tech-golden.md, L3).

Replay (default, marker techgolden): the stored runs (tests/fixtures/tech-golden/l3/run-N: transcripts, pages.json,
the model's answers by prompt hash) through today's key set, house and draft code, no model, seconds.
Drawing (marker extract, needs PyMuPDF): the generator still draws the stored PDF hash.
Live (markers live and tech_l3): real Claude calls; to record again, `python -m tests.tech_golden.l3.run OUT --runs 2`
then `--store`.
"""
import json
from pathlib import Path

import pytest

from tests.tech_golden.l3 import draw as D

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]


def test_l3_known_answers_are_the_designs():
    assert D.KNOWN == {"wall_girth_m": 34.8, "ext_wall_gross_m2": 83.52, "windows_m2": 5.76, "doors_m2": 3.78,
                       "ext_wall_net_m2": 73.98, "windows_nr": 4, "doors_nr": 2, "floor_m2": 69.56, "roof_m2": 80.0}


# Recorded 13 Dec with the split calls (keyset.v2 by NRM group part, house.v15 frame in three; P144, E90). No
# ungrounded figure and no general entry in either run (the older record's P143 miss, a worked-out 250 mm, did not
# recur).
UNGROUNDED = {"run-1": [], "run-2": []}
GENERIC = {"run-1": [], "run-2": []}


@pytest.mark.parametrize("run", ["run-1", "run-2"])
def test_l3_replay_measures_every_known_item(tmp_path, run):
    from tests.tech_golden.l3 import run as R
    r = R.judge(R.replay(R.FIXTURES / run, tmp_path))
    assert r["codes"] == {"keyset": 0, "house": 0, "draft": 0}
    assert [x["item"] for x in r["items"] if not x["ok"]] == []
    assert r["house_problems"] == [] and r["ungrounded"] == UNGROUNDED[run]
    assert r["generic_entries"] == GENERIC[run]


@pytest.mark.extract
def test_l3_the_stored_pdf_hash_is_the_generators(tmp_path):
    from tests.tech_golden.l3 import run as R
    stored = (R.FIXTURES / "pdf.sha256").read_text(encoding="utf-8").strip()
    assert D.pdf_hash(tmp_path) == stored, "draw.py changed: regenerate (python -m tests.tech_golden.l3.run OUT " \
                                           "--runs 2, then --store)"


@pytest.mark.extract
def test_l3_the_drawing_is_four_a3_sheets_whose_text_layer_prints_the_figures(tmp_path):
    from extract import pages as P
    pdf = D.draw(tmp_path / "job")
    assert P.main([str(tmp_path / "job"), "--out", str(tmp_path / "out")]) == 0
    pages = json.loads((tmp_path / "out" / "pages.json").read_text(encoding="utf-8"))["pages"]
    assert [p["ref"] for p in pages if p.get("drawing")] == ["P001", "P002", "P003", "P004"]
    import pymupdf
    text = " ".join(p.get_text() for p in pymupdf.open(str(pdf)))
    for s in ("10000", "8000", "9400", "7400", "2400", "1:100", "W1", "D2", "Door and window schedule",
              "no parapet"):
        assert s in text


@pytest.mark.live
@pytest.mark.extract
def test_l3_live_route_measures_every_known_item(tmp_path):
    from tests.tech_golden.l3 import run as R
    r = R.judge(R.live(tmp_path / "run-1"))
    assert r["codes"] == {"transcribe": 0, "keyset": 0, "house": 0, "draft": 0}
    assert [x["item"] for x in r["items"] if not x["ok"]] == []
    assert r["house_problems"] == [] and r["ungrounded"] == []


def test_l3_p142_a_key_set_on_general_nodes_takes_the_printed_types(tmp_path):
    """P142: a stored first run put 6 of its 9 entries on general nodes though the sheets print every type (the
    other run typed them). Rule `typewords` on that run's own transcripts types the wall, floor, foundation and roof
    entries, the layers as entries of their own; the ceiling, whose finish no sheet prints, stays general."""
    import copy
    import shutil
    from extract import keyset as K, keyset_rules as KR
    from tests.tech_golden.l3 import run as R
    src = R.FIXTURES / "p142"
    shutil.copytree(src / "transcripts", tmp_path / "transcripts")
    shutil.copy(src / "pages.json", tmp_path / "pages.json")
    ks = json.loads((src / "keyset.json").read_text(encoding="utf-8"))
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    nodes = K.dict_nodes(dic)
    general = lambda k: sorted(e["node"] for e in k["entries"] if e.get("outcome") == "listed"
                               and K.is_general(nodes[e["node"]]))
    assert len(general(ks)) == 6
    after = copy.deepcopy(ks)
    KR.typed_from_sheets(after, dic, K.keyset_inputs(tmp_path))
    assert general(after) == ["ceiling.unspecified_finish"]
    assert sorted(e["node"] for e in after["entries"] if e.get("outcome") == "listed") == sorted(
        [e["node"] for e in ks["entries"] if not K.is_general(nodes[e["node"]])] + [
            "ceiling.unspecified_finish", "ext_wall.block", "ext_wall.brick", "ext_wall.cavity_insulation",
            "fnd.concrete_m", "low_floor.concrete_slab_m2", "low_floor.dpm", "low_floor.insulation",
            "roof_cover.single_ply", "roof_struct.flat_joist_m2"])
    again = copy.deepcopy(after)                            # plain code: a second pass changes nothing
    assert KR.typed_from_sheets(again, dic, K.keyset_inputs(tmp_path)) == [] and again == after


# T-L3B, the bigger house (tech-golden.md, L3B): two storeys, internal walls, patio, drain, water main, and a fence
# on a sketch NOT TO SCALE that must be questions only, with the draft still written (the rung 6 lost-group bug).
def test_l3b_known_answers_are_the_designs():
    from tests.tech_golden.l3 import draw_big as B
    assert B.KNOWN == {"wall_girth_m": 34.8, "ext_wall_net_m2": 172.62, "windows_m2": 11.52, "windows_nr": 8,
                       "doors_nr": 2, "floor_m2": 69.56, "upper_floor_m2": 69.56, "roof_m2": 80.0,
                       "int_block_m2": 17.76, "int_stud_m2": 17.76, "stair_nr": 1, "patio_m2": 18.0,
                       "drain_m": 12.0, "chambers_nr": 2, "water_main_m": 15.0}


@pytest.mark.parametrize("run", ["run-1", "run-2"])
def test_l3b_replay_measures_every_known_item_and_only_asks_on_the_sketch(tmp_path, run):
    from tests.tech_golden.l3 import run as R
    case = R.CASES["T-L3B"]
    r = R.judge(R.replay(case.fixtures / run, tmp_path, case), case)
    assert r["codes"] == {"keyset": 0, "house": 0, "draft": 0}
    assert [x["item"] for x in r["items"] if not x["ok"]] == []
    assert r["asked"]["entries"] and r["asked"]["measured"] == [] and r["asked"]["not_asked"] == []
    # ADR 0066, rung 6's lost-group bug: groups_asked is a group of LOST_GROUP_MIN or more entries with no quantity,
    # exactly what the old guard (quantities only) refused; the draft must be written (codes above) with it recorded.
    assert r["groups_missing"] == [] and "8.4" in [g["group"] for g in r["groups_asked"]]


def test_l3b_a_house_that_lost_the_sketch_group_is_refused_at_the_house(tmp_path):
    """ADR 0066 / ADR 0068 step 1 (W1.36): the lost-group rule now refuses the house, not the draft. The replayed
    L3B house with group 8.4's answers taken away (no quantity, no question: a broken call) fails `validate_house`,
    is kept as house.failed.json and no house.json is written; the replayed house itself is valid."""
    import copy
    from extract import house8 as H8
    from extract import keyset as K
    from extract.measurement import groups_asked, validate_house
    from tests.tech_golden.l3 import run as R
    case = R.CASES["T-L3B"]
    r = R.replay(case.fixtures / "run-1", tmp_path / "replay", case)
    ks = json.loads(Path(r["keyset"]).read_text(encoding="utf-8"))
    house = json.loads(Path(r["house"]).read_text(encoding="utf-8"))
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    nodes = K.dict_nodes(dic)
    assert validate_house(ks, house, nodes, dic["enums"]) == [] and "8.4" in [g["group"] for g in
                                                                            groups_asked(ks, house, nodes)]
    sketch = {e["id"] for e in ks["entries"] if (nodes.get(e["node"]) or {}).get("group") == "8.4"}
    broken = copy.deepcopy(house)
    for k in ("results", "quantities", "questions"):
        broken[k] = [x for x in broken.get(k) or [] if x.get("entry") not in sketch]
    broken["_meta"]["problems"] = validate_house(ks, broken, nodes, dic["enums"])
    assert any(p.startswith("NRM group 8.4 lost:") for p in broken["_meta"]["problems"])
    with pytest.raises(H8.HouseRefused):
        H8.save(tmp_path / "broken", broken)
    assert (tmp_path / "broken" / "house.failed.json").exists() and not (tmp_path / "broken" / "house.json").exists()


def test_l3b_replay_house_records_the_accepted_test1_misses(tmp_path):
    """W1.44: the stored runs' key sets have test 1 misses (work the box houses do not draw); the replay accepts
    exactly those, by name, and the house keeps them in `_meta.test1`."""
    from tests.tech_golden.l3 import run as R
    case = R.CASES["T-L3B"]
    r = R.replay(case.fixtures / "run-1", tmp_path, case)
    accepted = json.loads((case.fixtures / "run-1" / R.ACCEPT).read_text(encoding="utf-8"))
    t1 = json.loads(Path(r["house"]).read_text(encoding="utf-8"))["_meta"]["test1"]
    assert t1["accepted"] == accepted["misses"] and t1["reason"] == accepted["reason"]


def test_l3b_a_key_set_missing_a_group_the_drawings_show_is_refused_before_the_house(tmp_path, monkeypatch):
    """ADR 0066 golden bug, W1.44 (F-007 cloud baseline, 14 Dec: test 1 named 8 misses, a whole NRM group among them,
    and the house ran anyway; about 5 firm lines lost). T-L3B's frozen key set with its internal walls (2.7, drawn
    on the floor plans) taken out: test 1 names the group, the accept file does not, so the house refuses it with
    exit 4 before any model call. Old code: `main` went straight to `build` (shown with the gate stubbed out)."""
    from extract import fillcheck as FC
    from extract import house8 as H8
    from extract import keyset as K
    from tests.tech_golden.l3 import run as R
    case = R.CASES["T-L3B"]
    r = R.replay(case.fixtures / "run-1", tmp_path / "replay", case)
    out = Path(r["keyset"]).parents[2]
    ks = json.loads(Path(r["keyset"]).read_text(encoding="utf-8"))
    walls = [e for e in ks["entries"] if str(e.get("group")).startswith("2.7")]
    assert walls and r["codes"]["house"] == 0                               # the replay measures them
    ks["entries"] = [e for e in ks["entries"] if e not in walls]
    lost = K.freeze(out / "keyset" / "lost-2.7", ks, [])
    accept = case.fixtures / "run-1" / R.ACCEPT
    folder = tmp_path / "house"
    monkeypatch.setattr(R.Model, "typed", lambda *a, **k: pytest.fail("no model call before test 1"))
    R._patched(R.Model({}, live=False))
    assert H8.main([str(out), "--keyset", str(lost), "--accept-test1", str(accept), "--to", str(folder)]) == FC.REFUSED
    rep = json.loads((folder / FC.REFUSED_FILE).read_text(encoding="utf-8"))
    assert "floor plan present: no listed entry in group 2.7" in rep["unaccepted"]
    assert not (folder / "house.json").exists()
    from extract import llm                                                 # the old path: no gate, the house runs

    class Built(Exception):
        pass

    def build(*a, **k):
        raise Built
    monkeypatch.setattr(FC, "gate", lambda *a, **k: {"passes": True, "record": None})
    monkeypatch.setattr(llm, "claude_model", lambda *a, **k: None)
    monkeypatch.setattr(H8, "build", build)
    with pytest.raises(Built):
        H8.main([str(out), "--keyset", str(lost), "--to", str(tmp_path / "old")])


@pytest.mark.extract
def test_l3b_the_stored_pdf_hash_is_the_generators(tmp_path):
    from tests.tech_golden.l3 import draw_big as B
    from tests.tech_golden.l3 import run as R
    stored = (R.CASES["T-L3B"].fixtures / "pdf.sha256").read_text(encoding="utf-8").strip()
    assert B.pdf_hash(tmp_path) == stored, "draw_big.py changed: regenerate (python -m tests.tech_golden.l3.run " \
                                           "OUT --job T-L3B --runs 2, then --store)"


def test_l3b_finishes_on_the_ground_floor_only_are_a_miss_on_the_first(tmp_path):
    """ADR 0066 golden bug, W1.46 (cloud baseline, 14 Dec: F-002 had floor, wall and ceiling finishes on the ground
    floor only, none on the upper storeys; F-007 had no floor finish at all; 16 firm lines). T-L3B run-1's key set
    with its ceiling on the ground floor only and its first floor entries on "all": the first floor plan has rooms,
    so test 1 names each finish the first floor lacks. Old code took storeys from the entries only: none names ff,
    so it named no first floor miss."""
    from extract import fillcheck as FC
    from extract import keyset as K
    from tests.tech_golden.l3 import run as R
    case = R.CASES["T-L3B"]
    r = R.replay(case.fixtures / "run-1", tmp_path / "replay", case)
    out = Path(r["keyset"]).parents[2]
    ks = json.loads(Path(r["keyset"]).read_text(encoding="utf-8"))
    for e in ks["entries"]:
        if e["node"] == "ceiling.plasterboard_board":
            e["storeys"] = ["gf"]
        elif "ff" in (e.get("storeys") or []):
            e["storeys"] = ["all"]
    ff = FC.load(out, K.freeze(out / "keyset" / "gf-finishes-only", ks, []).parent)
    rep = FC.fill_check(ff["all_pages"], ff["inp"], ff["ks"], ff["dic"])
    assert rep["storeys"]["ff"]["plans"] == ["P002"]
    assert {"storey ff: no floor finish", "storey ff: no wall finish", "storey ff: no ceiling finish"} <= \
        set(rep["misses"])
    old = {s for e in ks["entries"] if e.get("outcome") == "listed" for s in e.get("storeys") or []}
    assert "ff" not in old                                  # the old rule's storeys: the first floor never checked
