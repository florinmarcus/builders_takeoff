"""The core (L1, closed) on hand-made Band objects, no drawing (design: bim-reader.md, "Layers"): every core change
starts with a failing test here."""
from bim.reader.core.corners import meet
from bim.reader.core.resolver import Band, External, Ring, centre_of, largest_group, walk


def band(i, u, t0, t1, s0, s1):
    w = (-u[1], u[0])
    return Band(f"B{i}", u, w, t0, t1, s0, s1, frozenset({"hand"}), (f"c{i}",))


def box():
    """A 10 x 8 m box of 0.3 m walls, butt joints, in sheet metres (y up)."""
    return [band(1, (1.0, 0.0), 0.0, 0.3, 0.0, 10.0),        # south: t is y
            band(2, (1.0, 0.0), 7.7, 8.0, 0.0, 10.0),        # north
            band(3, (0.0, 1.0), -0.3, 0.0, 0.3, 7.7),        # west: w = (-1, 0), t = -x
            band(4, (0.0, 1.0), -10.0, -9.7, 0.3, 7.7)]      # east


def test_the_outer_ring_finds_the_outer_face_of_every_wall_of_a_box():
    bands = box()
    ring, c = Ring(bands), centre_of(bands)
    faces = {b.id: ring.outer_face(b, c) for b in bands}
    assert faces == {"B1": (0.0, 0.3), "B2": (8.0, 7.7), "B3": (0.0, -0.3), "B4": (-10.0, -9.7)}


def test_the_walk_goes_round_a_box_and_closes():
    bands = box()
    ring, c = Ring(bands), centre_of(bands)
    ext = [External(b, *ring.outer_face(b, c)) for b in bands]
    order, closed, rest = walk(ext)
    assert closed and rest == [] and len(order) == 4 and order[0].band.id == "B1"


def test_a_far_small_group_is_not_the_building():
    bands = box() + [band(9, (1.0, 0.0), 30.0, 30.2, 0.0, 1.0)]
    assert {b.id for b in largest_group(bands)} == {"B1", "B2", "B3", "B4"}


def test_two_face_lines_meet_at_a_corner_and_parallel_lines_do_not():
    assert meet((0.0, 0.0), (1.0, 0.0), (5.0, -3.0), (0.0, 1.0)) == (5.0, 0.0)
    assert meet((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 0.0)) is None
