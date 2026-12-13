"""Technical golden set, level 3: the box house drawn by code, through the full route (tech-golden.md, L3).

Replay (default, marker techgolden): the stored runs (tests/fixtures/tech-golden/l3/run-N: transcripts, pages.json,
the model's answers by prompt hash) through today's key set, house and draft code, no model, seconds.
Drawing (marker extract, needs PyMuPDF): the generator still draws the stored PDF hash.
Live (markers live and tech_l3): real Claude calls; to record again, `python -m tests.tech_golden.l3.run OUT --runs 2`
then `--store`.
"""
import json

import pytest

from tests.tech_golden.l3 import draw as D

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]


def test_l3_known_answers_are_the_designs():
    assert D.KNOWN == {"wall_girth_m": 34.8, "ext_wall_gross_m2": 83.52, "windows_m2": 5.76, "doors_m2": 3.78,
                       "ext_wall_net_m2": 73.98, "windows_nr": 4, "doors_nr": 2, "floor_m2": 69.56, "roof_m2": 80.0}


# A model-layer miss the code check reports (P143): a run's house writes a figure it worked out, not one printed (the
# first recording: 250 mm, 300 less half of 100; the re-recording of 13 Dec, house v14 prompt: 200 mm on e11). The
# grounding check lists it; the quantity is still right.
UNGROUNDED = {"run-1": [], "run-2": ["e11.q1:200", "e11.q1:200"]}


@pytest.mark.parametrize("run", ["run-1", "run-2"])
def test_l3_replay_measures_every_known_item(tmp_path, run):
    from tests.tech_golden.l3 import run as R
    r = R.judge(R.replay(R.FIXTURES / run, tmp_path))
    assert r["codes"] == {"keyset": 0, "house": 0, "draft": 0}
    assert [x["item"] for x in r["items"] if not x["ok"]] == []
    assert r["house_problems"] == [] and r["ungrounded"] == UNGROUNDED[run]
    assert r["generic_entries"] == []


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
