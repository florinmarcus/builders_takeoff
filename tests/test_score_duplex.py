"""The full circle, step 1, scored: the Duplex ground floor drawn as a firm would, printed, read by the drawing
reader into our BIM model through the BIM model validator, and scored against the original (design: bim.md,
"The score", frozen 17 Dec 2026). The test states the target (D12); a miss is the result to report (D14).
"""
import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STOREY = "Level 1"


@pytest.fixture(scope="module")
def scored(duplex, tmp_path_factory):  # noqa: F811
    pymupdf = pytest.importorskip("pymupdf")
    from bim.firm_sheet import MM_PER_M, firm_sheet
    from bim.reader.offer import read_storey
    from bim.reference import external_walls
    from bim.score import original_axes, our_axes, score
    sheet = firm_sheet(duplex, STOREY)
    d = tmp_path_factory.mktemp("circle")
    (d / "sheet.pdf").write_bytes(pymupdf.open(stream=sheet.svg, filetype="svg").convert_to_pdf())
    read = read_storey(d / "sheet.pdf", STOREY, d / "trace.jsonl", run="duplex-l1", outline=sheet.given())
    shift = (-sheet.origin[0] / MM_PER_M, sheet.origin[1] / MM_PER_M)
    ours = our_axes([w for w in read.model.walls.values() if w.storey == STOREY], shift)
    orig = original_axes([(w.guid, list(w.outline)) for w in external_walls(duplex, STOREY)])
    return score(ours, orig)


def test_every_original_wall_is_paired(scored):
    assert scored.headline["original"] == 4
    assert scored.missed == [] and scored.invented == []


def test_every_pair_is_within_10_percent(scored):
    assert scored.headline["within_10"] == 4
    assert scored.headline["measured_wrong"] == 0
