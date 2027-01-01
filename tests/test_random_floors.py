"""W1.553: floors drawn at random, with walls beside, on and across each other, doubled and very short. None may stop the reading. W1.563: on each, the spaces and the walls
add up."""
import pytest

pytest.importorskip("pymupdf")

from tests.random_floors import BOXED, SWAPPED, stops

STOPPED = {67: "a found strip with a face of no length", 15: "a trace with one", 290: "a strip that runs along the side it would be cut at", 2392: "the same, cut far off any sheet, and never ended",
           1338: "a trace one of whose faces ends at the wall it runs into", 557: "the same, in the second settling", 10711: "the same, cut at its first end and then at its second",
           1208: "a refused wall whose faces lie on one line, and cross", 2130: "the same, all four corners on that line", 12501: "an outside wall that a corner leaves no length",
           30692: "the same, in the look at the ring", 21600: "an outside wall whose end is cut along the next one's face"}


@pytest.mark.parametrize("seed", STOPPED, ids=lambda n: str(n))
def test_a_floor_that_stopped_is_read(seed):
    why, got = stops(seed)
    assert why is None, STOPPED[seed]
    assert got["rooms"] or got["floor_check"]["asks"]                # a room, or a question where the space does not close


@pytest.mark.parametrize("first", [0, SWAPPED, BOXED])
def test_forty_floors_at_random_are_read_and_their_spaces_and_walls_add_up(first):
    assert {n: why for n in range(first, first + 40) if (why := stops(n, sums=True)[0])} == {}


def test_a_strip_cut_far_off_any_sheet_is_named_as_not_measured():
    got = [(x["id"], x["rule"], x["message"]) for x in stops(2392)[1]["not_held"] if x["rule"] == "not measured"]
    assert ("X2", "not measured", "it runs along a wall already held, and cut there it came out over a km long on the sheet") in got


def test_a_side_that_one_face_of_a_wall_runs_along_is_no_end_for_it():
    from bim.reader.floor.lines import at_faces
    body = [(0, 0), (10, 0), (10, 3), (0, 3)]
    assert list(at_faces(((2, 6), (5, 3.1)), ((2, 3.1), (5, 3.1)), (5, 3.1), [body])) == []
