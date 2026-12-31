"""W1.500: the first step of a floor's reading, on a floor drawn here with hatched walls: every value is made up (design: architecture/design/model-calls.md)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

ROOT, PT, BOX = Path(__file__).resolve().parents[1], 72 / 25.4, [40, 40, 400, 280]


def wall(page, x0, y0, x1, y1):
    """Paper mm: its outline, and a hatch at 45 degrees."""
    def line(*at, width=0.5):
        page.draw_line([v * PT for v in at[:2]], [v * PT for v in at[2:]], width=width)
    for at in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        line(*at)
    for n in range(int((x1 - x0 + y1 - y0) / 1.5)):
        k = n * 1.5 - (y1 - y0)                               # where this line would cross the top
        a, b = max(k, 0), min(k + y1 - y0, x1 - x0)
        line(x0 + a, y0 + a - k, x0 + b, y0 + b - k, width=0.15)


@pytest.mark.parametrize("turned", [0, 180])
def test_hatched_walls_are_strips_with_ids_and_a_short_one_or_one_outside_the_box_is_none(tmp_path, turned):
    page = (pdf := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)
    for at in ((80, 70, 240, 76), (80, 170, 240, 176), (80, 200, 100, 206), (80, 10, 240, 16)):              # 8 m, 8 m, 1 m, and 8 m above the plan's box
        wall(page, *at)
    page.insert_text((120 * PT, 120 * PT), "Kitchen", fontsize=8)
    page.set_rotation(turned)
    pdf.save(tmp_path / "plan.pdf")
    (tmp_path / "new.json").write_text('{"walls": {"a": {"id": "N1", "existing": false}, "b": {"id": "N2", "existing": true}}}')
    (tmp_path / "config.json").write_text(json.dumps({"plan": str(tmp_path / "plan.pdf"), "ceilings": str(tmp_path / "plan.pdf"), "new_walls": str(tmp_path / "new.json"),
                                                      "plan_box_mm": BOX if not turned else [20, 17, 380, 257], "scale": 50, "scale_sure": True}))
    subprocess.run([sys.executable, "-m", "bim.reader.floor.find", str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, check=True, cwd=ROOT)
    got = json.loads((tmp_path / "run" / "found.json").read_text())
    assert [s["id"] for s in got["strips"]] == ["H1", "H2"] and got["scale"] == 50 and got["new_walls"] == ["N1"]
    assert all(abs(s["face_a"][0][0] - s["face_a"][1][0]) == pytest.approx(160, abs=1) for s in got["strips"])
    assert [t["text"] for t in got["texts"]] == ["Kitchen"]
    plain, shaded = (sorted((tmp_path / "run" / d).glob("plan_*.png")) for d in ("pictures", "pictures1"))
    assert [p.name for p in plain] == [p.name for p in shaded] and any(a.read_bytes() != b.read_bytes() for a, b in zip(plain, shaded, strict=True))
