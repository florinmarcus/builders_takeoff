"""The ruler (ADR 0044, W1.34) on real golden sheets. Opt-in: pytest -m golden.

The drawings stay outside git (rule 1): found by sha256 under BT_DRAWINGS/<job> or ~/bt-extract/<job>.
The case files in tests/fixtures/ruler hold ids, positions and answers as numbers only (ADR 0034).
A golden test with its drawing missing fails: it was asked for by name.
"""
import json
import statistics
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
from extract import ruler  # noqa: E402

pytestmark = pytest.mark.golden
CASES = Path(__file__).parent / "fixtures" / "ruler"


def case(name: str) -> tuple[dict, Path]:
    c = json.loads((CASES / name).read_text(encoding="utf-8"))
    pdf = ruler.find_drawing(c["job"], c["sha256"])
    if pdf is None:
        pytest.fail(f"{c['job']} drawing {c['sha256'][:12]} not found under {ruler.drawings_root(c['job'])}")
    return c, pdf


@pytest.mark.parametrize("name", ["F-009-gf.json", "F-009-ff.json"])
def test_scale_is_checked_on_the_sheet(name):
    """Stated 1:100 on A2, and the printed scale bar agrees within 2%."""
    c, pdf = case(name)
    got = ruler.scale_check(pdf, c["page"])
    assert got["stated"] == c["scale"], got
    assert got["agrees"], got


def test_scale_is_checked_on_other_jobs_bars_and_paper():
    """Bars with whole-metre labels ('0 1 2.5 5', '0 ... 10m') and '1:150@A1'; a sheet with no readable bar passes
    only by its stated paper size being the page size (W1.34)."""
    for s in json.loads((CASES / "scale.json").read_text(encoding="utf-8"))["sheets"]:
        pdf = ruler.find_drawing(s["job"], s["sha256"])
        if pdf is None:
            pytest.fail(f"{s['job']} drawing {s['sha256'][:12]} not found under {ruler.drawings_root(s['job'])}")
        got = ruler.scale_check(pdf, s["page"])
        assert got["stated"] == s["scale"] and got["agrees"] and got["by"] == s["by"], (s["job"], got)


def test_wall_finder_gets_every_answered_span():
    """Every first-floor span with an answer, wall face to wall face, within 2 cm.
    Fails today on external walls (pen shared with furniture) and spans across openings (ADR 0044)."""
    c, pdf = case("F-009-ff.json")
    misses = []
    for s in c["spans"]:
        if s["answer_m"] is None:
            continue
        got = ruler.wall_span(pdf, c["page"], s["along"], s["at_mm"], s["from_mm"], s["to_mm"], c["scale"])
        if got is None or abs(got - s["answer_m"]) > 0.02:
            misses.append(f"{s['id']} {s['room']}: got {got}, answer {s['answer_m']}")
    assert not misses, "\n".join(misses)


HOLDOUT = sorted((CASES / "holdout").glob("*.json"))


def test_wall_finder_on_the_frozen_holdout():
    """Sheets of 5 other jobs, built by code from printed dimension lines on 9 Dec before the wall finder was
    tuned, and not looked at while tuning (guards against fitting F-009). Pass marks set before the first run:
    a value given is right (within 2 cm or 1%) for 95% of values given: a wrong number is worse than none (rule 4);
    and a value is given for at least half the spans. A printed figure may measure to centre lines, not faces,
    so some misses can be the case's fault."""
    assert len(HOLDOUT) >= 5
    given = right = n = 0
    for p in HOLDOUT:
        c = json.loads(p.read_text(encoding="utf-8"))
        pdf = ruler.find_drawing(c["job"], c["sha256"])
        if pdf is None:
            pytest.fail(f"{p.name}: drawing not found under {ruler.drawings_root(c['job'])}")
        for s in c["spans"]:
            n += 1
            got = ruler.wall_span(pdf, c["page"], s["along"], s["at_mm"], s["from_mm"], s["to_mm"], c["scale"])
            if got is None:
                continue
            given += 1
            right += abs(got - s["answer_m"]) <= max(0.02, 0.01 * s["answer_m"])
    print(f"holdout: {n} spans, value given {given}, right {right}")
    assert given and right / given >= 0.95, f"right {right} of {given} given"
    assert given / n >= 0.5, f"given {given} of {n}"


def test_wall_finder_agrees_with_printed_figures_where_both_exist():
    """A check on the answer key itself: on spans with a printed figure and clean wall lines, the two agree."""
    c, pdf = case("F-009-ff.json")
    both = [s for s in c["spans"] if s["answer_m"] and "printed" in s["answer_from"] and "wall lines" in s["answer_from"]]
    assert len(both) >= 5
    errs = [abs(ruler.wall_span(pdf, c["page"], s["along"], s["at_mm"], s["from_mm"], s["to_mm"], c["scale"])
                - s["answer_m"]) for s in both]
    assert statistics.median(errs) <= 0.01 and max(errs) <= 0.02, errs
