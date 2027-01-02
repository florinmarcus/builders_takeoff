"""What the reader does not support stops the run (W1.312; architecture/design/bim-reader.md, "Built, and not supported"). Every page is drawn here; values are made up."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("numpy")

from bim import faults
from bim.reader.not_supported import NOT_SUPPORTED, NotSupported, check
from proto.w1272 import house

ROOT = Path(__file__).resolve().parents[1]
K = 72 / 25.4
A3 = (420 * K, 297 * K)
BOX = [40, 40, 300, 260]
WALLS, SCAN, WORDS = "walls in a picture", "page is a picture", "no readable words"
OUTER = [(60, 60, 260, 66), (60, 234, 260, 240), (60, 60, 66, 240), (254, 60, 260, 240)]
INNER = [(66, 140, 254, 142), (150, 66, 152, 140), (180, 142, 182, 234)]


def rect(*mm):
    return pymupdf.Rect(*(x * K for x in mm))


def plan(page, style="grey"):
    """A floor of 10 x 9 m at 1:50: its walls in solid grey, or as two thin lines, or hatched; a stair, a door swing."""
    for w in OUTER + INNER:
        page.draw_rect(rect(*w), color=(0, 0, 0), fill=(0.6, 0.6, 0.6) if style == "grey" else None, width=0.5)
        if style == "hatch":
            for i in range(int((w[2] - w[0] + w[3] - w[1]) / 2)):
                x, y = (w[0] + 2 * i, w[1]) if w[2] - w[0] > w[3] - w[1] else (w[0], w[1] + 2 * i)
                page.draw_line((x * K, y * K), (min(x + 2, w[2]) * K, min(y + 2, w[3]) * K), width=0.3)
    page.draw_line((90 * K, 140 * K), (90 * K, 124 * K), width=0.3)
    for i in range(12):
        page.draw_line(((200 + 4 * i) * K, 150 * K), ((200 + 4 * i) * K, 170 * K), width=0.3)


def sizes(page):
    """Two rows of sizes along each side, as lines over the picture."""
    for a, b in (((60, 50), (260, 50)), ((60, 45), (260, 45)), ((50, 60), (50, 240)), ((45, 60), (45, 240)), ((60, 250), (260, 250)), ((270, 60), (270, 240))):
        page.draw_line((a[0] * K, a[1] * K), (b[0] * K, b[1] * K), width=0.3)


def words(page):
    for i, t in enumerate(("GROUND FLOOR PLAN 1:50", "KITCHEN", "HALL", "LOUNGE")):
        page.insert_text(((80 + 40 * i) * K, 100 * K), t, fontsize=7)


def outlined(page):
    """Lettering drawn as lines: a K, many times."""
    for i in range(30):
        x, y = 80 + 5 * i, 100
        for a, b in (((0, 0), (0, 3)), ((0, 1.5), (2, 0)), ((0, 1.5), (2, 3))):
            page.draw_line(((x + a[0]) * K, (y + a[1]) * K), ((x + b[0]) * K, (y + b[1]) * K), width=0.2)


def photo(draw, clip, dpi=200):
    """What `draw` draws, as pixels of the part `clip` of the sheet."""
    page = pymupdf.open().new_page(width=A3[0], height=A3[1])
    draw(page)
    return page.get_pixmap(dpi=dpi, clip=clip)


def picture(page, draw, mm=(0, 0, 420, 297), tiles=1, dpi=200):
    n = (mm[2] - mm[0]) / tiles
    for i in range(tiles):
        r = rect(mm[0] + i * n, mm[1], mm[0] + (i + 1) * n, mm[3])
        page.insert_image(r, pixmap=photo(draw, r, dpi))


def colours(page):
    """Floor colours as pictures under the lines, over most of the house, and a logo."""
    for i, r in enumerate(((66, 66, 150, 140), (152, 66, 254, 140), (66, 142, 180, 234), (182, 142, 254, 234))):
        shade = ((0.85, 0.75, 0.6), (0.3, 0.35, 0.3), (0.7, 0.8, 0.9), (0.1, 0.1, 0.1))[i]
        page.insert_image(rect(*r), pixmap=photo(lambda p, r=r, shade=shade: p.draw_rect(rect(*r), fill=shade, color=shade), rect(*r)))
    page.insert_image(rect(280, 45, 295, 55), pixmap=photo(lambda p: p.draw_circle((287 * K, 50 * K), 10, fill=(0, 0, 0)), rect(280, 45, 295, 55)))


def pdf(tmp_path, *draw, name="plan.pdf", turned=0):
    doc = pymupdf.open()
    page = doc.new_page(width=A3[0], height=A3[1])
    for d in draw:
        d(page)
    page.set_rotation(turned)
    doc.save(tmp_path / name)
    return tmp_path / name


def lines(style):
    return lambda page: plan(page, style)


def stair(page):
    picture(page, lambda p: [p.draw_line(((200 + 4 * i) * K, 150 * K), ((200 + 4 * i) * K, 170 * K), width=0.5) for i in range(12)], (195, 145, 250, 175))


def stopped(path, box=BOX, page=0):
    try:
        check(path, page, box)
    except NotSupported as e:
        return e.name


def test_the_list_is_the_table_on_the_design_page():
    text = (ROOT / "architecture/design/bim-reader.md").read_text().split("### Built, and not supported")[1].split("```")[0]
    rows = [[c.strip() for c in r.strip("|").split("|")] for r in text.splitlines() if r.startswith("|")][2:]
    assert {r[2].strip("`"): (r[0], r[3]) for r in rows if r[1] == "not supported"} == NOT_SUPPORTED
    assert {r[1] for r in rows} == {"built", "not supported"}


def test_every_parking_row_named_is_open():
    text = (ROOT / "requirements/parking-lot.md").read_text()
    assert all(re.search(rf"^\| {p} \| (ship|next|later) \|", text, re.MULTILINE) for _, p in NOT_SUPPORTED.values())


def test_only_a_name_from_the_list_can_be_raised():
    with pytest.raises(ValueError, match="not on the list"):
        NotSupported("curved walls", "a.pdf", 1, "why")
    e = NotSupported(WORDS, Path("/far/away/a.pdf"), 3, "none at all")
    assert all(x in str(e) for x in ("no words that code can read", "a.pdf", "page 3", "none at all", "P271")) and "/far" not in str(e)


@pytest.mark.parametrize("style", ["grey", "thin", "hatch"])
def test_walls_in_a_picture_stop_whatever_lies_over_them(tmp_path, style):
    assert stopped(pdf(tmp_path, lambda p: picture(p, lines(style), tiles=7), sizes, words)) == WALLS


def test_walls_in_a_picture_with_floor_colours_in_it_stop(tmp_path):
    """A grey floor beside grey walls: a mark is darker than what is round it, not just dark."""
    def both(page):
        page.draw_rect(rect(66, 66, 254, 234), fill=(0.7, 0.7, 0.7), color=(0.7, 0.7, 0.7))
        for w in OUTER + INNER:
            page.draw_rect(rect(*w), color=(0, 0, 0), fill=(0.2, 0.2, 0.2))
    assert stopped(pdf(tmp_path, lambda p: picture(p, both), sizes, words)) == WALLS


@pytest.mark.parametrize("also", [(), (words,)])
def test_a_full_scan_stops_with_or_without_words_laid_over_it(tmp_path, also):
    assert stopped(pdf(tmp_path, lambda p: picture(p, plan), *also)) == SCAN


@pytest.mark.parametrize("style", ["grey", "thin", "hatch"])
def test_a_line_plan_with_colours_a_logo_and_a_stair_as_pictures_passes(tmp_path, style):
    assert stopped(pdf(tmp_path, colours, stair, lines(style), words)) is None


def test_a_line_plan_with_no_picture_passes(tmp_path):
    assert stopped(pdf(tmp_path, plan, words)) is None


def test_a_picture_beside_the_plan_does_not_count(tmp_path):
    def beside(page):
        for i in range(120):
            page.draw_line(((310 + i % 60) * K, 40 * K), ((310 + (i * 7) % 60) * K, 280 * K), width=0.5)
    path = pdf(tmp_path, lambda p: picture(p, beside, (305, 35, 380, 285)), lines("thin"), words)
    assert stopped(path) is None and stopped(path, [305, 35, 380, 285]) == WALLS


def test_a_turned_page_is_judged_in_the_box_as_it_is_shown(tmp_path):
    """Turned a quarter, the box is given on the sheet as displayed: x' = 297 - y, y' = x."""
    path = pdf(tmp_path, lambda p: picture(p, plan, (0, 0, 300, 297)), sizes, words, lambda p: p.draw_rect(rect(330, 60, 400, 200)), turned=90)
    assert stopped(path, [37, 40, 257, 300]) == WALLS and stopped(path, [37, 310, 257, 410]) is None


def test_lettering_as_outlines_and_an_empty_page_have_no_words(tmp_path):
    assert stopped(pdf(tmp_path, plan, outlined)) == WORDS
    assert stopped(pdf(tmp_path)) == WORDS


def test_the_first_step_stops_in_plain_words_and_writes_nothing(tmp_path):
    path = pdf(tmp_path, lambda p: picture(p, plan), sizes, words)
    (tmp_path / "new.json").write_text('{"types": {}, "walls": {}}')
    (tmp_path / "config.json").write_text(json.dumps({"plan": str(path), "ceilings": str(path), "new_walls": str(tmp_path / "new.json"), "plan_box_mm": BOX, "scale": 50}))
    done = subprocess.run([sys.executable, "-m", "bim.reader.floor.find", str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, text=True, check=False, cwd=ROOT)
    assert done.returncode != 0 and "Traceback" not in done.stderr and not (tmp_path / "run").exists()
    assert all(x in done.stderr for x in ("Stopped, nothing measured", "the plan's walls are a picture", "plan.pdf, page 1", "P219"))


def test_one_storey_not_supported_means_no_list_and_the_same_words(tmp_path):
    """The second storey has no reading: its first step stopped. The list says why, not that a file is missing."""
    good, bad = pdf(tmp_path, plan, words, name="good.pdf"), pdf(tmp_path, lambda p: picture(p, plan), sizes, words, name="bad.pdf")
    storeys = [{"name": n, "plan": str(f), "box_mm": BOX, "scale": 50, "readings": [[str(tmp_path / n / "answers.json"), str(tmp_path / n / "doors.json")]] * 2} for n, f in (("Ground", good), ("First", bad))]
    (tmp_path / "house.json").write_text(json.dumps({"job": "drawn", "sheet": "P-1", "page": 1, "storeys": storeys}))
    with pytest.raises(NotSupported) as e:
        check(bad, 0, BOX)
    with pytest.raises(faults.Unreadable) as told:
        house.main(tmp_path / "house.json", tmp_path / "list")
    assert str(told.value) == f"Stopped, no list made. {e.value}" and not (tmp_path / "list").exists()
