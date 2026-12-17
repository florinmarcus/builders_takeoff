"""Metamorphic: the Duplex ground floor drawn hatched, filled and as two lines gives the same external walls
(design: architecture/design/bim-reader.md, tests (b) and (c)). Red first. The style is drawn by `bim.firm_sheet`,
apart from the drawing reader; the score's rules are the frozen ones (bim.md, "The score").
"""
import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STOREY = "Level 1"
STYLES = ("hatch", "fill", "two-line")


@pytest.fixture(scope="module")
def scored(duplex, tmp_path_factory):  # noqa: F811
    pymupdf = pytest.importorskip("pymupdf")
    from bim.firm_sheet import MM_PER_M, firm_sheet
    from bim.reader.offer import read_storey
    from bim.reference import external_walls
    from bim.score import original_axes, our_axes, score
    orig = original_axes([(w.guid, list(w.outline)) for w in external_walls(duplex, STOREY)])
    out = {}
    for style in STYLES:
        sheet = firm_sheet(duplex, STOREY, style=style)
        d = tmp_path_factory.mktemp(style)
        (d / "sheet.pdf").write_bytes(pymupdf.open(stream=sheet.svg, filetype="svg").convert_to_pdf())
        read = read_storey(d / "sheet.pdf", STOREY, d / "trace.jsonl", run=f"duplex-{style}")
        shift = (-sheet.origin[0] / MM_PER_M, sheet.origin[1] / MM_PER_M)
        out[style] = (read, score(our_axes(list(read.model.walls.values()), shift), orig))
    return out


@pytest.mark.parametrize("style", STYLES)
def test_each_style_scores_all_within_10(scored, style):
    read, s = scored[style]
    assert read.closed, style
    assert s.headline["paired"] == 4 and s.headline["within_10"] == 4, (style, s.headline)
    assert s.missed == [] and s.invented == []


def test_the_styles_give_the_same_walls(scored):
    lengths = {st: sorted(round(p.length_ours, 3) for p in scored[st][1].pairs) for st in STYLES}
    thick = {st: sorted(round(p.thickness_ours, 3) for p in scored[st][1].pairs) for st in STYLES}
    assert lengths["hatch"] == lengths["fill"] == lengths["two-line"]
    assert thick["hatch"] == thick["fill"] == thick["two-line"]
