"""W1.553: floors drawn at random, with walls beside, on and across each other, doubled and very short. None may stop the reading."""
import pytest

pytest.importorskip("pymupdf")

from tests.random_floors import SWAPPED, stops

STOPPED = {67: "a found strip with a face of no length", 15: "a trace with one", 290: "a strip that runs along the side it would be cut at", 2392: "the same, cut far off any sheet, and never ended",
           1338: "a trace one of whose faces ends at the wall it runs into", 557: "the same, in the second settling", 10711: "the same, cut at its first end and then at its second",
           1208: "a refused wall whose faces lie on one line, and cross", 2130: "the same, all four corners on that line", 12501: "an outside wall that a corner leaves no length",
           30692: "the same, in the look at the ring", 21600: "an outside wall whose end is cut along the next one's face"}


@pytest.mark.parametrize("seed", STOPPED, ids=lambda n: str(n))
def test_a_floor_that_stopped_is_read(seed):
    why, got = stops(seed)
    assert why is None, STOPPED[seed]
    assert got["rooms"] or got["floor_check"]["asks"]                # a room, or a question where the space does not close


@pytest.mark.parametrize("first", [0, SWAPPED])
def test_forty_floors_at_random_are_read(first):
    assert {n: why for n in range(first, first + 40) if (why := stops(n)[0])} == {}
