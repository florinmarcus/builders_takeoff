"""The counting tool that lists printed door widths (proto/w1254/list_widths.py): a place on a close-up comes back to its place on the page."""
import hashlib
import json

import pytest

pymupdf = pytest.importorskip("pymupdf")

from proto.w1254.list_widths import checked, cut, freeze, on_page, starts  # noqa: E402
from proto.w1254.score import frozen  # noqa: E402

MM = 25.4 / 72
SCALE = 100                                              # a made-up plan at 1:100
POINTS = [(200, 160), (431.7, 288.3), (700, 505), (1009.3, 611.9), (1050, 740)]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_a_known_point_comes_back_within_a_few_millimetres_from_every_close_up(tmp_path, rotation):
    page = pymupdf.open().new_page(width=1190.55, height=841.89)
    for p in POINTS:
        page.draw_circle(p, 2, color=(0, 0, 0), fill=(0, 0, 0))
    page.set_rotation(rotation)
    w, h = page.rect.width, page.rect.height
    true = [pymupdf.Point(p) * page.rotation_matrix for p in POINTS]
    box = [0.0713, 0.0637, 0.9671, 0.9519]
    boxes = cut(page, "plan", box, 220, tmp_path)
    assert all(b[k] >= box[k] - 0.001 for b in boxes.values() for k in (0, 1)) and all(b[k] <= box[k] + 0.001 for b in boxes.values() for k in (2, 3))
    seen = set()
    for name in boxes:
        pix = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.Pixmap(str(tmp_path / name)))
        for i, p in enumerate(true):
            b = boxes[name]
            at = ((p.x / w - b[0]) / (b[2] - b[0]) * pix.width, (p.y / h - b[1]) / (b[3] - b[1]) * pix.height)
            if not (30 < at[0] < pix.width - 30 and 30 < at[1] < pix.height - 30):
                continue
            dark = [(x + .5, y + .5, 255 - pix.pixel(x, y)[0]) for x in range(int(at[0]) - 25, int(at[0]) + 25) for y in range(int(at[1]) - 25, int(at[1]) + 25)]
            much = sum(d for *_, d in dark)
            assert much, "the point is not where the close-up's box says"
            where = {"tile": name, "x": sum(x * d for x, _, d in dark) / much / pix.width, "y": sum(y * d for _, y, d in dark) / much / pix.height}
            back = on_page(where, boxes)
            off = [abs(back[0] * w - p.x) * MM * SCALE, abs(back[1] * h - p.y) * MM * SCALE]
            assert max(off) < (3 if "whole" not in name else 6), f"{name}: {off} mm of building"
            seen.add((i, "whole" in name))
    assert seen == {(i, k) for i in range(len(POINTS)) for k in (True, False)}


def test_close_ups_cover_the_part_and_overlap():
    got = starts(0.1, 0.9, 0.3)
    assert got[0] == 0.1 and got[-1] + 0.3 == pytest.approx(0.9)
    assert all(b - a <= 0.3 * 0.86 + 1e-9 for a, b in zip(got, got[1:]))
    assert len(starts(0, 0.88, 0.3)) == 4
    assert starts(0.1, 0.3, 0.3) == [0.1]


def test_a_small_part_is_cut_no_wider_than_it_is(tmp_path):
    boxes = cut(pymupdf.open().new_page(width=1190, height=842), "plan", [0.2, 0.3, 0.4, 0.5], 100, tmp_path)
    assert boxes["plan_r1c1.png"] == pytest.approx([0.2, 0.3, 0.4, 0.5], abs=0.001)


BOXES = {"plan_r1c1.png": [0.2, 0.1, 0.6, 0.3], "sched_1_r1c1.png": [0, 0, 1, 1]}


def test_a_place_is_turned_to_the_page_and_a_door_not_found_has_none():
    assert on_page({"tile": "plan_r1c1.png", "x": 0.5, "y": 0.25}, BOXES) == pytest.approx([0.4, 0.15])
    assert on_page({"tile": "plan_r1c1", "x": 0, "y": 1}, BOXES) == pytest.approx([0.2, 0.3])
    assert on_page(None, BOXES) is None


@pytest.mark.parametrize("where", [{"tile": "sched_1_r1c1.png", "x": .5, "y": .5}, {"tile": "plan_r9c9.png", "x": .5, "y": .5}, {"tile": "plan_r1c1.png", "x": 400, "y": .5}, {"tile": "plan_r1c1.png", "x": .5, "y": -.1}])
def test_a_place_on_no_close_up_of_the_plan_is_refused(where):
    with pytest.raises(ValueError, match="no close-up"):
        on_page(where, BOXES)


def door(**new):
    return {"tag": "Z1", "widths": [{"mm": 555, "is": "leaf"}], "pair": False, "leaf_is": "single", "where": {"tile": "plan_r1c1.png", "x": 0.5, "y": 0.5}} | new


def test_the_frozen_list_is_what_the_scorer_reads(tmp_path):
    got = checked("Here: " + json.dumps({"doors": [door(), door(tag="", where=None)], "no_size": [], "could_not_read": []}), BOXES)
    assert got["doors"][0]["centre"] == pytest.approx([0.4, 0.2]) and got["doors"][1]["centre"] is None and got["doors"][1]["tag"] is None
    (tmp_path / "Z_gf.json").write_text(json.dumps(got))
    freeze(["Z_gf"], tmp_path)
    assert frozen(tmp_path / "frozen", "Z_gf.json")["doors"] == got["doors"]
    assert hashlib.sha256((tmp_path / "frozen" / "Z_gf.json").read_bytes()).hexdigest() in (tmp_path / "frozen" / "SHA256SUMS").read_text()
    with pytest.raises(FileExistsError):
        freeze(["Z_gf"], tmp_path)


@pytest.mark.parametrize("bad", [{"widths": [{"mm": 555, "is": "door"}]}, {"widths": [{"mm": "555", "is": "leaf"}]}, {"leaf_is": "two"}])
def test_an_answer_not_in_the_form_asked_for_is_refused(bad):
    with pytest.raises(ValueError, match="no known kind"):
        checked(json.dumps({"doors": [door(**bad)], "no_size": [], "could_not_read": []}), BOXES)
