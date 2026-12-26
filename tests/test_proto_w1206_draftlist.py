"""W1.226 prototype (scratch): the first draft take-off list, from the BIM model alone. A made-up building, every
number invented: the 10 x 8 m main block of 2 storeys (2.7 m and 2.5 m) with a 4 x 3 m single-storey wing, 3.1 m high,
walls 0.3 m, that tests/test_proto_w1206_modelopen.py builds."""
import pytest

from bim.bimmodel import quantities as q
from proto.w1206 import draftlist as D
from proto.w1206 import modelopen as MO
from proto.w1206 import storeys as ST
from takeoff.review import validate
from tests.test_proto_w1206_modelopen import FIRST, FIRST_IN, GROUND, GROUND_IN, GROUND_PARTS, MAIN, WING, floor, op

DRAWING = dict(sha256="0" * 64, pages=1, revision="A", scale="1:50", scale_check=dict(status="checked", how="made up"))
CFG = {"job": {"id": "X-1", "title": "made-up block"}, "saved_at": "2026-01-01",
       "drawings": [dict(DRAWING, id=f"D{i}", file=f"{i}.pdf", number=n, title=n)
                    for i, n in enumerate(("PLAN-0", "PLAN-1", "ELEV", "SCHED"), 1)],
       "plans": {"0": "D1", "1": "D2"}, "height_sheets": {"X1": "D3"}, "elevations": ["D3"],
       "wall": {"name": "outside wall", "outside": "render", "inside": "block"},
       "schedule": {"drawing": "D4", "marks": {
           "W1": {"width": 1200, "height": 1500, "page": 1}, "W2": {"width": 1200, "height": 1500, "page": 1},
           "D1": {"width": 1000, "height": 2100, "page": 1}, "W9": {"width": 600, "height": 600, "page": 1},
           "R1": {"width": 700, "height": 900, "page": 1, "roof": True}}},
       "questions": [{"section": "external_walls", "text": "Which brick?"}], "not_covered": ["the roof"]}
OPS = [("W1", op("O1", 5.0, 0.9, 1.2, 1.5), 0, 0), ("D1", op("O2", 2.0, 0.0, 1.0, 2.1, kind="door"), 0, 0),
       ("W2", op("O3", 10.2, 0.9, 1.2, 1.5), 0, 0),          # past the wall's end: found, refused by the BIM model
       ("W1", op("O4", 5.0, 0.9, 1.2, 1.5), 1, 0)]


def made(ops=OPS, ai=(), basis="assumed"):
    floors = {0: floor(GROUND, GROUND_IN, GROUND_PARTS), 1: floor(FIRST, FIRST_IN, ["P1"] * 4)}
    got, walls = [], {}

    def before_close(bm, faces):
        for (s, i), f in faces.items():
            walls[f["id"]] = dict(storey=s, part=floors[s]["parts"][i], ai_point=(s, i) in ai)
        for mark, o, s, i in ops:
            outer, wid = floors[s]["outer"], faces[(s, i)]["id"]
            a = MO.add(bm, o, [wid], outer[i], outer[(i + 1) % len(outer)])
            got.append(dict(id=o["id"], mark=mark, kind=o["kind"], storey=s, width=o["width"], height=o["height"], size=o["basis"],
                            held=a["accepted"], model_id=a.get("model_id"), wall=wid, wall_held=True,
                            why=None if a["accepted"] else "runs past the wall's end", place_measured=False))
        return []
    r = ST.to_storey_model([MAIN, WING], floors, None, before_close=before_close)
    row = lambda p, s, mm: dict(part=p, storey=s, height_mm=mm, basis=basis, sheet="X1", why="printed, not checked")
    facts = dict(walls=walls, openings=got, parts=[MAIN, WING], thickness=0.3, thickness_printed=False, closed=True,
                 heights=[row("P1", "ground", 2700), row("P1", "first", 2500), row("P2", "ground", 3100)])
    return r["model"], facts


def line(doc, *words):
    hit = [x for x in D.rows(doc) if all(w in x["description"] for w in words)]
    assert len(hit) == 1, [x["description"] for x in hit]
    return hit[0]


def test_every_number_is_the_bim_models_own_and_an_opening_not_held_takes_nothing_off():
    bm, facts = made()
    doc = D.build(bm, facts, CFG)
    assert validate(doc) == []
    main = [w for w, x in facts["walls"].items() if x["storey"] == 0 and x["part"] == "P1"]
    x = line(doc, "Ground floor, main walls", "OUTSIDE face")
    assert x["quantity"] == D._m(sum(q.wall_areas(bm, w).net[0].number for w in main))
    assert x["quantity"] == pytest.approx((36 - 3) * 2.7 - 1.8 - 2.1, abs=0.06)      # W2 (1.8 m2) is NOT taken off
    assert x["not_held"].startswith(D.NOT_HELD) and "1.8 m2" in x["not_held"] and "W2" in x["not_held"]
    assert line(doc, "First floor, main walls", "OUTSIDE face")["quantity"] == pytest.approx(36 * 2.5 - 1.8, abs=0.06)
    assert line(doc, "Ground floor, wing", "OUTSIDE face")["quantity"] == pytest.approx(11 * 3.1, abs=0.06)
    assert line(doc, "First floor, main walls", "INSIDE face")["quantity"] < 36 * 2.5 - 1.8 - 2
    assert line(doc, "First floor: length round")["quantity"] == pytest.approx(5.4)


def test_windows_and_doors_count_what_is_held_and_name_what_is_not():
    bm, facts = made()
    doc = D.build(bm, facts, CFG)
    win = line(doc, "Window, opening size 1200 x 1500")
    assert (win["quantity"], win["unit"], win["sure"], win["drawing"]) == (2, "nr", "Counted", "SCHED")
    assert "1 nr, 1.8 m2 (W2)" in win["not_held"] and win["questions"]
    assert line(doc, "Outside door, opening size 1000 x 2100")["quantity"] == 1
    assert line(doc, "Windows: total opening area")["quantity"] == pytest.approx(3.6)
    text = " ".join(x["text"] for x in doc["questions"])
    assert "W9 (600 x 600 mm) is on the schedule but was not found" in text
    assert "1 dormer windows 700 x 900 mm" in text and "Which brick?" in text


def test_a_size_nothing_of_which_is_held_still_has_its_line():
    bm, facts = made([OPS[0], ("W2", op("O3", 10.2, 0.9, 0.8, 1.5), 0, 0)])
    x = line(D.build(bm, facts, CFG), "Window, opening size 800 x 1500")
    assert x["quantity"] == 0 and "1 nr, 1.2 m2 (W2)" in x["not_held"] and x["questions"]


def test_walls_code_measured_and_walls_that_keep_the_ais_points_are_told_apart():
    bm, facts = made(ai={(1, 0)})
    doc = D.build(bm, facts, CFG)
    ground, first = line(doc, "Ground floor, main walls: length"), line(doc, "First floor, main walls: length")
    assert ground["sure"] == "Measured" and not ground["questions"] and ground["quantity"] == pytest.approx(33)
    assert first["sure"] == "Assumed" and first["questions"] and "code then measured 3 of 4 (26.0 m)" in first["how"]
    sh = D.shares(bm, facts)
    assert (sh["wall_m_by_ai"], sh["walls_by_ai"], sh["openings_found"], sh["openings_held"]) == (10.0, 1, 4, 3)


def test_every_assumed_line_has_a_question_and_the_list_says_it_is_rough():
    bm, facts = made(ai={(0, 0)}, basis="printed")
    doc = D.build(bm, facts, CFG)
    assert all(x["questions"] for x in D.rows(doc) if x["sure"] == "Assumed")
    assert "prototype reader" in doc["header"]["job"]["title"]
    assert all(D.ROUGH in s["notes"][0]["text"] for s in doc["sections"] if s["status"] == "applies")


def test_what_was_refused_or_not_measured_is_a_question():
    bm, facts = made()
    facts |= dict(closed=False, close_reason="a gap", walls_refused=["wall 9: too thin"], no_size=["O7"], plan_lost=[("O8", "no wall")],
                  plan_only=[dict(kind="window", mark=None, storey=0, width=1.0)],
                  walls_not_measured=[dict(storey=1, part="P1", length=2.5)], above_not_measured=[dict(storey=1, part="P1", length=3.5)])
    text = " ".join(x["text"] for x in D.build(bm, facts, CFG)["questions"])
    for w in ("a gap", "wall 9: too thin", "(O7)", "(O8)", "with no mark", "2.50 m of wall", "3.50 m long"):
        assert w in text


def test_the_workbook_holds_the_list_the_questions_and_what_is_not_covered(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    bm, facts = made()
    doc = D.build(bm, facts, CFG)
    D.write_xlsx(doc, tmp_path / "a.xlsx", CFG)
    wb = openpyxl.load_workbook(tmp_path / "a.xlsx")
    assert wb.sheetnames == ["Take-off", "Questions", "Not covered"]
    refs = [r[0].value for r in wb["Take-off"].iter_rows(min_row=5)]
    assert [x["ref"] for x in D.rows(doc)] == [r for r in refs if r and r[0].isdigit() and r in {x["ref"] for x in D.rows(doc)}]
    assert wb["Questions"].max_row == 4 + len(doc["questions"])
