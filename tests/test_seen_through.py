"""Is an empty space inside the house? What each wall round it says (W1.491; design: architecture/design/quantities.md, "Is it inside?"). Every house is drawn here,
every size invented, and the metres are worked out by hand."""
from __future__ import annotations

import pytest

from bim.bimmodel.seen_through import round_space, spaces_between
from bim.joblist import held as h
from tests import joblist_house as d
from tests.test_joblist_not_counted import G

T = d.T


def without(a, *rooms):
    for i in rooms:
        del a["rooms"][i]
    return a


def says(a, at):
    m = h.hold([h.Reading(G, a, d.doors(), 50, "P-1")]).model
    got = round_space(spaces_between(list(m.walls.values())), m.walls.values(), m.rooms.values(), at)
    return got and tuple(round(x, 2) for x in (got.inside, got.outside, got.nothing)), bool(got and got.is_inside)


def box(name, x0, y0, x1, y1, walls):
    """A room in a box; `walls`: the wall and its face on the south, east, north and west."""
    return d.room(f"RG{name}", [name], d.loop(*((p, "wall", *w) for p, w in zip(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), walls, strict=True))), (x1 - x0) * (y1 - y0))


def wings(link_external=True):
    """Two wings, 3.0 x 4.0 m inside, and a back wall between them: a terrace of 4.0 x 3.6 m, open to the south, with a room behind each wing's wall. Outside walls 300 mm."""
    def wing(n, x):
        i, o = [(x, 0), (x + 3, 0), (x + 3, 4), (x, 4)], [(x - T, -T), (x + 3 + T, -T), (x + 3 + T, 4 + T), (x - T, 4 + T)]
        return {f"{s}{n}": d.wall((o[k], o[(k + 1) % 4]), (i[k], i[(k + 1) % 4]), True) for k, s in enumerate("SENW")}
    walls = {**wing(1, 0), **wing(2, 7.6), "B": d.wall(((3.3, 3.6), (7.3, 3.6)), ((3.3, 3.9), (7.3, 3.9)), link_external)}
    rooms = {f"R{n}": box(name, x, 0, x + 3, 4, [(f"{s}{n}", "b") for s in "SENW"]) for n, name, x in ((1, "Bedroom", 0), (2, "Study", 7.6))}
    return d.storey(walls, rooms, [("Bedroom", (1.5, 2.0)), ("Study", (9.1, 2.0))])


def strip(external):
    """The upper floor, and a line 1.0 m south of its outer wall, 9.0 m long, joined to it at both ends."""
    a = d.upper()
    a["walls"] |= {i: {**w, "id": i} for i, w in {
        "X": d.wall(((-T, -1.4), (8.3, -1.4)), ((-T, -1.3), (8.3, -1.3)), external),
        "Y": d.wall(((-T, -1.3), (-T, -T)), ((-0.2, -1.3), (-0.2, -T)), external),
        "Z": d.wall(((8.3, -1.3), (8.3, -T)), ((8.2, -1.3), (8.2, -T)), external)}.items()}
    return a


def court():
    """A house round a yard, its ring of outside walls closed: 9.0 x 6.0 m inside, the yard cut out of its north side from x = 3.0 to 6.0. An inside wall at x = 5.8 parts the east end off, and nobody holds that end."""
    ins = [(0, 0), (9, 0), (9, 6), (6, 6), (6, 3), (3, 3), (3, 6), (0, 6)]
    out = [(-T, -T), (9 + T, -T), (9 + T, 6 + T), (6 - T, 6 + T), (6 - T, 3 + T), (3 + T, 3 + T), (3 + T, 6 + T), (-T, 6 + T)]
    walls = {f"W{k}": d.wall((out[k], out[(k + 1) % 8]), (ins[k], ins[(k + 1) % 8]), True) for k in range(8)} | {"P": d.wall(((5.8, 0), (5.8, 3)), ((5.9, 0), (5.9, 3)))}
    west = d.loop(((0, 0), "wall", "W0", "b"), ((5.8, 0), "wall", "P", "a"), ((5.8, 3), "wall", "W4", "b"), ((3, 3), "wall", "W5", "b"), ((3, 6), "wall", "W6", "b"), ((0, 6), "wall", "W7", "b"))
    return d.storey(walls, {"R1": d.room("RG1", ["Lounge"], west, 26.4)}, [("Lounge", (1.5, 3.0))])


@pytest.mark.parametrize(("a", "at", "metres", "inside"), [
    pytest.param(court(), (7.5, 2.0), (3.0, 0, 15.2), True, id="a closed ring: the end inside it"),
    pytest.param(court(), (4.5, 4.5), (0, 5.1, 3.3), False, id="a closed ring: the yard outside it"),
    pytest.param(without(d.ground(), "R3"), (6.5, 3.0), (6.0, 0, 11.8), True, id="the garage of the house, not held"),
    pytest.param(without(d.ground(), "R1"), (3.0, 2.0), (10.2, 0, 11.8), True, id="the open kitchen, not held"),
    pytest.param(wings(), (5.3, 2.0), (0, 7.2, 4.6), False, id="a terrace between two wings"),
    pytest.param(wings(False), (5.3, 2.0), (4.0, 7.2, 0.6), False, id="the same, its back wall read as an inside wall"),
    pytest.param(strip(True), (4.0, -0.8), (0, 7.9, 10.9), False, id="a strip along the outer wall"),
    pytest.param(strip(False), (4.0, -0.8), (10.4, 7.9, 0.5), False, id="the same, its far line read as an inside wall"),
    pytest.param(without(d.upper(), "R1", "R2") | {"walls": {k: w for k, w in d.upper()["walls"].items() if k != "P"}}, (4.0, 3.0), (0, 0, 28.0), False, id="a garage by itself"),
    pytest.param(without(d.upper(), "R1", "R2"), (4.0, -5.0), None, False, id="nothing between walls there")])
def test_what_the_walls_round_a_space_say(a, at, metres, inside):
    assert says(a, at) == (metres, inside)


def attached_garage(*gone):
    """The upper floor with the wall between its two rooms held as an outside wall, as one drawn between a house and its garage is."""
    a = d.upper()
    a["walls"]["P"]["external"] = True
    return without(a, *gone)


@pytest.mark.parametrize(("gone", "at"), [("R2", (6.5, 3.0)), ("R1", (2.0, 3.0))])
def test_a_garage_beside_the_house_and_the_room_along_its_wall_are_missed(gone, at):
    """The known weak place of the rule (rules-register.md): a wall held as outside, with rooms on both sides."""
    (inside, outside, _), listed = says(attached_garage(gone), at)
    assert (inside, outside, listed) == (0, 6.0, False)


def test_a_wall_is_looked_through_by_stretches():
    """The outer wall runs on past the room behind it: only the stretch with the room behind says outside."""
    a = strip(True)
    del a["rooms"]["R2"]                                      # behind x = 5.1 to 8.0 is a room nobody holds
    assert says(a, (4.0, -0.8))[0] == (0, 5.0, 13.8)
