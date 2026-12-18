"""The isolation gates for drawing habits (design: testing.md, "The isolation gates"; bim-reader.md, "Layers").

Leave-one-out: for each habit H and every bench sheet that does not draw H's flavour, H.detect is None, and the
stage hashes (candidates, bands, externals) with H registered equal those with H removed. Two benches: tiny sheets
drawn by code as vectors (every push, no PDF), and the Duplex in every style, both media, its flavours (marked
`bim`: needs PyMuPDF and IfcOpenShell).
"""
import ast
from pathlib import Path

import pytest

from bim.reader.candidates import Drawing, style_profile
from bim.reader.habits import REGISTRY, SEAMS
from bim.reader.scale import scale_of
from bim.reader.sheet_pixels import BLANK
from bim.reader.wall_faces import candidates_of
from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)
from tests.test_finders import BOX, STYLES, L, clutter, outline_of, vectors
from tests.test_reader_causes import (
    dashed_pattern,
    long_lines_at_the_pattern_weight,
    window_frames_drawn_as_lines,
    windows_drawn_in_several_lines,
    windows_in_the_south_wall,
)
from tests.test_reader_variants import turn_of, turned

ROOT = Path(__file__).resolve().parents[1]


def firm_flavours() -> tuple[str, ...]:
    """bim/firm_sheet.py FLAVOURS, read without importing it (it needs IfcOpenShell, not in the default suite)."""
    tree = ast.parse((ROOT / "bim" / "firm_sheet.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "FLAVOURS" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("no FLAVOURS in bim/firm_sheet.py")


def test_the_registry_is_one_file_per_habit_each_answering_a_flavour():
    ids = [h.id for h in REGISTRY]
    assert len(ids) == len(set(ids))
    flavours = firm_flavours()
    for h in REGISTRY:
        assert h.flavour in flavours, (h.id, h.flavour)
        assert h.seam in SEAMS and set(h.media) <= {"vector", "picture"} and h.media
        assert (ROOT / "bim" / "reader" / "habits" / f"{h.id}.py").exists(), h.id


def test_habits_never_import_each_other_and_import_only_down():
    habits = ROOT / "bim" / "reader" / "habits"
    names = {p.stem for p in habits.glob("*.py")} - {"__init__"}
    for p in habits.glob("*.py"):
        if p.stem == "__init__":
            continue
        for node in ast.walk(ast.parse(p.read_text())):
            mods = [node.module] if isinstance(node, ast.ImportFrom) and node.module else (
                [a.name for a in node.names] if isinstance(node, ast.Import) else [])
            for m in mods:
                assert not any(m == f"bim.reader.habits.{n}" for n in names), (p.name, m)
                assert not m.startswith(("bim.reader.offer", "bim.reader.expert", "bim.reader.wall_faces")), (p.name, m)


# ---- the tiny bench: drawn by code, every push ---------------------------------------------------------------------

def _pattern(style):
    return vectors(BOX, style, extra_segments=dashed_pattern() + long_lines_at_the_pattern_weight())


def _clutter(style):
    segs, outs = clutter()
    return vectors(BOX, style, extra_segments=segs, extra_outlines=outs)


TINY = {   # name: (the flavours it draws, the sheet in a style)
    "box": ((), lambda st: vectors(BOX, st)),
    "l": ((), lambda st: vectors(L, st)),
    "box-turned-45": ((), lambda st: turned(vectors(BOX, st), 45.0)),
    "box-with-clutter": ((), _clutter),
    "box-with-clean-windows": ((), windows_in_the_south_wall),
    "box-under-a-dashed-pattern": (("floor_pattern",), _pattern),
    "box-with-window-frames-as-lines": (("frame_lines",), window_frames_drawn_as_lines),
    "box-with-windows-in-several-lines": (("glass_lines",), windows_drawn_in_several_lines),
}


def _given(name):
    if name == "l":
        return outline_of(L)
    if name == "box-turned-45":
        return outline_of(BOX, turn_of(45.0))
    return outline_of(BOX)


def drawing_of(vec, pixels=BLANK) -> Drawing:
    scale = scale_of(vec.texts)[0]
    return Drawing(vec, scale, style_profile(vec, scale), pixels)


def without(h):
    return tuple(x for x in REGISTRY if x is not h)


def _tiny_cases():
    return [pytest.param(h, name, st, id=f"{h.id}-{name}-{st}")
            for h in REGISTRY for name, (fl, _) in TINY.items() if h.flavour not in fl for st in STYLES]


@pytest.mark.parametrize(("habit", "name", "style"), _tiny_cases())
def test_leave_one_out_on_the_tiny_bench(habit, name, style):
    vec, given = TINY[name][1](style), _given(name)
    got = candidates_of(vec, "00", outline=given)
    assert habit.id not in {e.habit for e in got.habits}       # where the runner calls it, after the habits before it
    assert got.hashes == candidates_of(vec, "00", habits=without(habit), outline=given).hashes


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("name", list(TINY))
def test_the_tiny_bench_gives_the_same_hashes_twice(name, style):
    vec, given = TINY[name][1](style), _given(name)
    got = candidates_of(vec, "00", outline=given)
    assert got.problem is None and got.candidates            # not idle: the outline gives walls to hash
    assert got.hashes == candidates_of(vec, "00", outline=given).hashes


# ---- the Duplex bench: every style, both media, its flavours (bim) -------------------------------------------------

MEDIA = ("vector", "picture")
_SHEETS: dict = {}


def _flavour_sets():
    fl = firm_flavours()
    return [(), *((f,) for f in fl), ("floor_pattern", "site_line")]


def _duplex_sheet(model, style, flavours, medium, tmp_path_factory):
    key = (style, flavours, medium)
    if key not in _SHEETS:
        from bim.firm_sheet import firm_sheet
        from bim.printer import print_pdf
        from bim.reader.sheet_pixels import read_pixels
        from bim.reader.sheet_vectors import read_vectors
        pdf = tmp_path_factory.mktemp("bench") / "page.pdf"
        from bim.reader.outline import BuildingOutline
        sheet = firm_sheet(model, "Level 1", style=style, flavours=flavours)
        pdf.write_bytes(print_pdf(sheet.svg, medium))
        vec = read_vectors(pdf)
        _SHEETS[key] = (vec, read_pixels(pdf, scale=scale_of(vec.texts)[0]), BuildingOutline(sheet.outline()))
    return _SHEETS[key]


def _duplex_cases():
    return [pytest.param(h, st, fl, md, id=f"{h.id}-{st}-{'+'.join(fl) or 'plain'}-{md}", marks=pytest.mark.bim)
            for h in REGISTRY for md in MEDIA for st in STYLES for fl in _flavour_sets() if h.flavour not in fl]


@pytest.mark.parametrize(("habit", "style", "flavours", "medium"), _duplex_cases())
def test_leave_one_out_on_the_duplex_bench(duplex, habit, style, flavours, medium, tmp_path_factory):  # noqa: F811
    pytest.importorskip("pymupdf")
    vec, pixels, given = _duplex_sheet(duplex, style, flavours, medium, tmp_path_factory)
    got = candidates_of(vec, "Level 1", pixels=pixels, outline=given)
    assert habit.id not in {e.habit for e in got.habits}       # where the runner calls it, after the habits before it
    assert got.hashes == candidates_of(vec, "Level 1", pixels=pixels, habits=without(habit), outline=given).hashes


def test_the_registry_order_is_checked():
    from bim.reader.habit_runner import check_order

    class H:
        def __init__(self, id, seam, after=()):
            self.id, self.seam, self.after = id, seam, after
    check_order([H("a", "A"), H("b", "B", ("a",))])
    with pytest.raises(ValueError, match="not earlier"):
        check_order([H("b", "B", ("a",)), H("a", "B")])
    with pytest.raises(ValueError, match="seam order"):
        check_order([H("b", "B"), H("a", "A")])
