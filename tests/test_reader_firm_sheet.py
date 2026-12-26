"""The drawing reader on the firm-style sheet, into the BIM model validator (design: architecture/design/bim-reader.md,
"From a firm-style sheet into the BIM model validator"). Red first.

Input: the public Duplex model (pinned; tests/test_bim_plans.py), its Level 1 drawn by `bim.firm_sheet` and printed to
a vector PDF by PyMuPDF. No AI.
"""
import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STOREY = "Level 1"


@pytest.fixture(scope="module")
def sheet_pdf(duplex, tmp_path_factory):  # noqa: F811
    pymupdf = pytest.importorskip("pymupdf")
    from bim.firm_sheet import firm_sheet
    svg = firm_sheet(duplex, STOREY).svg
    path = tmp_path_factory.mktemp("firm") / "sheet.pdf"
    path.write_bytes(pymupdf.open(stream=svg, filetype="svg").convert_to_pdf())
    return path


@pytest.fixture(scope="module")
def read(sheet_pdf, tmp_path_factory):
    from bim.reader.offer import read_storey
    trace = tmp_path_factory.mktemp("trace") / "trace.jsonl"
    return read_storey(sheet_pdf, STOREY, trace, run="duplex-l1"), trace


def test_four_external_candidates_all_accepted_in_round_1(read):
    result, _ = read
    assert len(result.outcomes) == 4
    assert [o.candidate for o in result.outcomes] == ["C1", "C2", "C3", "C4"]
    assert all(o.id is not None and o.rounds == 1 for o in result.outcomes)
    assert all(w.external for w in result.model.walls.values())


def test_wall_thickness_is_420_mm(read):
    result, _ = read
    for w in result.model.walls.values():
        assert w.thickness == pytest.approx(0.42, abs=0.010)


def test_the_storey_closes_with_the_right_footprint(read):
    result, _ = read
    assert result.closed
    assert result.model.footprint_area(STOREY) == pytest.approx(8.38 * 17.38, rel=0.01)


def test_four_dimension_strings_accepted(read):
    result, _ = read
    dims = result.model.dimensions
    assert len(dims) == 4
    assert sorted(round(d.overall.number, 3) for d in dims.values()) == [8.8, 8.8, 17.8, 17.8]
    assert all(d.overall.basis.value == "dimensioned" for d in dims.values())


def test_every_wall_has_its_printed_length(read):
    result, _ = read
    for w in result.model.walls.values():
        assert w.printed_length is not None and w.printed_length.basis.value == "calculated"
        assert w.printed_length.number == pytest.approx(w.length, rel=0.01)
    assert sorted(round(w.length, 2) for w in result.model.walls.values()) == [8.38, 8.38, 17.38, 17.38]


def test_every_number_has_a_basis_and_a_source(read):
    result, _ = read
    for w in result.model.walls.values():
        assert w.basis.value == "scaled"
        assert w.source.page == 1 and "1:50" in w.source.how and w.source.drawing


def test_only_the_storey_height_is_asked_on_a_clean_sheet(read):
    # a plan gives no level marks: the storey is added with its floor level and height missing, under one question
    # (bim-model.md, "Storeys and wall heights"); nothing else is asked
    result, _ = read
    assert [(q.cause, q.elements) for q in result.model.questions.values()] == [("storey height not read", (STOREY,))]
    s = result.model.storeys[STOREY]
    assert s.height.number is None and s.height.basis.value == "missing"


def test_the_trace_has_every_step(read):
    import json
    _, trace = read
    steps = [json.loads(x)["step"] for x in trace.read_text().splitlines()]
    assert steps[0] == "read"
    assert steps.count("candidate") == 4 and steps.count("offer") == 4
    assert steps.count("dimensions") == 4 and steps[-1] == "close"


def test_two_runs_give_the_same_trace(sheet_pdf, read, tmp_path):
    from bim.reader.offer import read_storey
    _, trace = read
    again = tmp_path / "again.jsonl"
    read_storey(sheet_pdf, STOREY, again, run="duplex-l1")
    assert again.read_bytes() == trace.read_bytes()
