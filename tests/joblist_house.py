"""A small two-storey house drawn by code, in the shape a saved reading has (W1.272). Every number here is invented and worked out by hand.

Each storey: 8.0 x 6.0 m inside walls 300 mm thick, parted by a wall 100 mm thick at x = 5.0. The ground floor's west space (Kitchen + Dining Room, open)
is L-shaped: a Utility, 2.0 x 2.0 m inside walls 100 mm thick, is cut out of its north-west corner.

    Kitchen + Dining Room   5.0 x 6.0 - 2.1 x 2.1 = 25.59 m2      Utility 4.00 m2      Garage 2.9 x 6.0 = 17.40 m2
    Landing                 5.0 x 6.0 = 30.00 m2                  Bathroom 17.40 m2
"""
from __future__ import annotations

from copy import deepcopy

T, P, IN_X, IN_Y = 0.3, 5.0, 8.0, 6.0


def wall(face_a, face_b, external=False):
    return {"id": "", "external": external, "face_a": [list(p) for p in face_a], "face_b": [list(p) for p in face_b], "source": "drawn by the test"}


def ring(east=T, west=T):
    """Face b is the inside. South, east, north, west. `east`, `west`: how thick those walls are."""
    o, i = [(-west, -T), (IN_X + east, -T), (IN_X + east, IN_Y + T), (-west, IN_Y + T)], [(0, 0), (IN_X, 0), (IN_X, IN_Y), (0, IN_Y)]
    return {n: wall((o[k], o[(k + 1) % 4]), (i[k], i[(k + 1) % 4]), True) for k, n in enumerate(("S", "E", "N", "W"))}


def loop(*sides):
    """(start, kind, id, face) ...: each side runs to the next one's start."""
    return [{"from": list(p), "to": list(sides[(n + 1) % len(sides)][0]), "kind": k, "id": i, "face": f} for n, (p, k, i, f) in enumerate(sides)]


def room(region, names, outline, m2, what="room"):
    return {"region": region, "is": what, "names": names, "outline_m2": m2, "outline_basis": "calculated", "printed_m2": None, "ceiling": "not said", "loops": [outline]}


def at(x, y, scale=50):
    """A place in metres as millimetres on the paper, y down."""
    return [x * 1000 / scale, -y * 1000 / scale]


def storey(walls, rooms, names):
    return {"walls": {i: {**w, "id": i} for i, w in walls.items()}, "piers": [], "rooms": rooms, "names_read": [{"name": n, "at": at(*p)} for n, p in names],
            "unsure_texts": [], "not_held": [], "gaps": [], "questions": []}


def parting():
    return wall(((P, 0), (P, IN_Y)), ((P + 0.1, 0), (P + 0.1, IN_Y)))


def east(region, name):
    x = P + 0.1
    return room(region, [name], loop(((x, 0), "wall", "S", "b"), ((IN_X, 0), "wall", "E", "b"), ((IN_X, IN_Y), "wall", "N", "b"), ((x, IN_Y), "wall", "P", "b")), 17.4)


def ground():
    walls = {**ring(), "P": parting(), "U": wall(((2.1, 3.9), (2.1, 6.0)), ((2.0, 4.0), (2.0, 6.0))), "V": wall(((0, 3.9), (2.1, 3.9)), ((0, 4.0), (2.0, 4.0)))}
    big = room("RG1", ["Kitchen", "Dining Room"], loop(((0, 0), "wall", "S", "b"), ((P, 0), "wall", "P", "a"), ((P, IN_Y), "wall", "N", "b"), ((2.1, IN_Y), "wall", "U", "a"),
                                                       ((2.1, 3.9), "wall", "V", "a"), ((0, 3.9), "wall", "W", "b")), 25.59)
    small = room("RG2", ["Utility"], loop(((0, 4.0), "wall", "V", "b"), ((2.0, 4.0), "wall", "U", "b"), ((2.0, IN_Y), "wall", "N", "b"), ((0, IN_Y), "wall", "W", "b")), 4.0, "corridor")
    return storey(walls, {"R1": big, "R2": small, "R3": east("RG3", "Garage")}, [("Kitchen", (1.0, 2.0)), ("Dining Room", (4.0, 2.0)), ("Utility", (1.0, 5.0)), ("Garage", (6.5, 3.0))])


def open_utility():
    """The ground floor with no wall round the utility: a line of ours, G1, parts it from the big space, 26.00 + 4.00 m2, and that is asked about. No name is read in it."""
    a = ground()
    del a["walls"]["U"], a["walls"]["V"]
    a["rooms"]["R1"] = room("RG1", ["Kitchen", "Dining Room"], loop(((0, 0), "wall", "S", "b"), ((P, 0), "wall", "P", "a"), ((P, IN_Y), "wall", "N", "b"), ((2.0, IN_Y), "open", "G1", None),
                                                                      ((2.0, 4.0), "open", "G1", None), ((0, 4.0), "wall", "W", "b")), 26.0)
    a["rooms"]["R2"] = room("RG2", [], loop(((0, 4.0), "open", "G1", None), ((2.0, 4.0), "open", "G1", None), ((2.0, IN_Y), "wall", "N", "b"), ((0, IN_Y), "wall", "W", "b")), 4.0, "corridor")
    a["names_read"] = [x for x in a["names_read"] if x["name"] != "Utility"]
    a["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG2"]}]
    return a


def thick_east(thick):
    """The ground floor, its outside wall by the garage `thick` metres thick."""
    a = ground()
    a["walls"].update({i: {**w, "id": i} for i, w in ring(east=thick).items()})
    return a


def upper():
    west = room("RG1", ["Landing"], loop(((0, 0), "wall", "S", "b"), ((P, 0), "wall", "P", "a"), ((P, IN_Y), "wall", "N", "b"), ((0, IN_Y), "wall", "W", "b")), 30.0, "corridor")
    return storey({**ring(), "P": parting()}, {"R1": west, "R2": east("RG2", "Bathroom")}, [("Landing", (2.0, 3.0)), ("Bathroom", (6.5, 3.0))])


def moved(a, by):
    """The storey drawn `by` metres further east on the sheet."""
    a = copy(a)
    for w in a["walls"].values():
        for f in ("face_a", "face_b"):
            w[f] = [[x + by, y] for x, y in w[f]]
    for r in a["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop):
            e.update({k: [e[k][0] + by, e[k][1]] for k in ("from", "to")})
    for n in a["names_read"]:
        n["at"][0] += by * 1000 / 50
    return a


def door(n, wall_id, place, wide=0.9, **more):
    return {"id": f"D{n}", "kind": "door", "wall": wall_id, "at": list(place), "hole_w": [wide, "schedule"], "hole_h": [2.1, "schedule"], "leaf": "single",
            "leaf_w": [wide - 0.074, "schedule"], "leaf_h": [2.04, "schedule"], "mark": f"D{n}", "doubts": [], **more}


def doors(*inside, outside=(), loose=()):
    return {"doors": list(inside), "outside": list(outside), "loose_tags": list(loose)}


def copy(x):
    return deepcopy(x)
