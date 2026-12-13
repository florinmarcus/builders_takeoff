"""Technical golden set, level 3: the box house drawn by code, through the full route (tech-golden.md, L3).

The drawing test needs PyMuPDF (marker extract, laptop). The route test runs Claude: opt-in with
`pytest -m "tech_l3 and live"`, or `python -m tests.tech_golden.l3.run OUT --runs 2` for the two-run report.
"""
import json

import pytest

from tests.tech_golden.l3 import draw as D

pytestmark = [pytest.mark.tech_l3, pytest.mark.extract]


def test_l3_known_answers_are_the_designs():
    assert D.KNOWN == {"wall_girth_m": 34.8, "ext_wall_gross_m2": 83.52, "windows_m2": 5.76, "doors_m2": 3.78,
                       "ext_wall_net_m2": 73.98, "windows_nr": 4, "doors_nr": 2, "floor_m2": 69.56, "roof_m2": 80.0}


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
def test_l3_route_measures_every_known_item(tmp_path):
    from tests.tech_golden.l3 import run as R
    r = R.judge(R.route(tmp_path / "run-1"))
    assert r["codes"] == {"pages": 0, "transcribe": 0, "keyset": 0, "house": 0, "draft": 0}
    assert [x["item"] for x in r["items"] if not x["ok"]] == []
    assert r["house_problems"] == [] and r["ungrounded"] == []
