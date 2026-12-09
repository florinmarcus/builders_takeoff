"""The room finder (W1.34 probe) on real golden sheets. Opt-in: pytest -m golden -s.

Tuning sheet: F-009 first floor (the ruler case). Holdout: tests/fixtures/rooms, frozen before the first run.
Drawings stay outside git, found by sha256 (rule 1); case files hold numbers only (ADR 0034).
Pass marks set before the holdout run: median error 2% or less, and 90% of spans within 5%.
"""
import json
import statistics
from pathlib import Path

import pytest

pytest.importorskip("cv2")
pytest.importorskip("pymupdf")
from extract import rooms, ruler  # noqa: E402

pytestmark = pytest.mark.golden
FIX = Path(__file__).parent / "fixtures"


def score(case_file: Path) -> list[tuple[str, float, float | None]]:
    c = json.loads(case_file.read_text(encoding="utf-8"))
    pdf = ruler.find_drawing(c["job"], c["sha256"])
    if pdf is None:
        pytest.fail(f"{case_file.name}: drawing not found under {ruler.drawings_root(c['job'])}")
    return [(s["id"], s["answer_m"], rooms.span(pdf, c["page"], c["scale"], s["along"], s["at_mm"], s["from_mm"],
                                                 s["to_mm"]))
            for s in c["spans"] if s["answer_m"]]


def check(rows):
    errs = [abs(got - ans) / ans if got else 1.0 for _, ans, got in rows]
    for (sid, ans, got), e in zip(rows, errs):
        print(f"{sid}: answer {ans}, room finder {got}, error {100 * e:.1f}%")
    within = sum(e <= 0.05 for e in errs)
    print(f"{len(rows)} spans, median error {100 * statistics.median(errs):.1f}%, within 5%: {within}")
    assert statistics.median(errs) <= 0.02 and within >= 0.9 * len(rows)


def test_room_finder_on_the_tuning_sheet():
    check(score(FIX / "ruler" / "F-009-ff.json"))


def test_room_finder_on_the_frozen_holdout():
    rows = []
    for f in sorted((FIX / "rooms").glob("*.json")):
        rows += score(f)
    check(rows)
