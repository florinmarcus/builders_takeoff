"""Scratch (W1.270): plant known mistakes in COPIES of the frozen counts. The counts themselves are never written.

    python proto/w1270/plant.py FLOORS.json OUT_DIR [NOT_FAIR.json]

FLOORS: {plan id: a floor as plant() takes it, places in metres}. Writes OUT_DIR/<plan>.json (the copy) and OUT_DIR/planted.json (kept
apart). NOT_FAIR: [[plan, kind, id], ...], drawn once, looked at, and no mistake by the counting rules: not drawn again.
Rules: requirements/briefs/W1.270.md, part A.
"""
from __future__ import annotations

import copy
import json
import math
import random
import sys
from pathlib import Path

ROOM_KINDS = ("room missing", "two rooms made one", "one room made two", "a room not there", "point in the wrong room")
DOOR_KINDS = ("door missing", "door too many", "door in the wrong wall", "wrong width")
KINDS = ROOM_KINDS + DOOR_KINDS
CLEAR, SUBTLE, MOST, APART_M, SEED = 4, 2, 8, 2.5, 1270
SMALL = {"cupboard", "shaft"}


class NoPlace(Exception):
    """This kind of mistake has no place left on this floor."""


def by_id(rows: list[dict]) -> dict[str, dict]:
    return {r["id"]: r for r in rows}


def choices(floor: dict, kind: str, subtle: bool) -> list[dict]:
    """Every place this mistake can go: {id, places, ...}. floor: rooms and doors {id, at, ...}, spots {room: [clear points in
    it]}, plain [points in the middle of plain wall], sizes [{tag, mm, is}]."""
    rooms, doors = by_id(floor["rooms"]), by_id(floor["doors"])
    inside = {i: r for i, r in rooms.items() if r["kind"] not in ("outside", "void")}
    shut = {i: r for i, r in inside.items() if not r["open_to"]}
    pairs_open = [(a, b) for a in inside for b in inside[a]["open_to"] if b in inside]
    pairs_door = [tuple(d["between"]) for d in doors.values() if len(d["between"]) == 2 and all(
        i in shut and shut[i]["kind"] == "room" and shut[i]["name"] for i in d["between"])]
    pairs = pairs_open if subtle else pairs_door + [(b, a) for a, b in pairs_door]
    spots = floor["spots"]

    def easy(d):
        return d["action"] == "swing" and not any(rooms[i]["kind"] in SMALL or rooms[i]["open_to"] for i in d["between"] if i in rooms)
    if kind == "room missing":
        pool = [r for r in inside.values() if r["open_to"] or not r["name"]] if subtle else [r for r in shut.values() if r["name"]]
        return [{"id": r["id"], "places": [r["at"]]} for r in pool]
    if kind == "two rooms made one":
        return [{"id": a, "other": b, "places": [rooms[a]["at"], rooms[b]["at"]]} for a, b in pairs]
    if kind == "one room made two":
        pool = [r for r in inside.values() if bool(r["open_to"]) == subtle and r["kind"] in ("room", "circulation")]
        return [{"id": r["id"], "to": p, "places": [r["at"], p]} for r in pool for p in spots.get(r["id"], [])]
    if kind == "a room not there":
        pool = [r for r in inside.values() if bool(r["open_to"]) == subtle and r["kind"] in ("room", "circulation")]
        return [{"id": r["id"], "to": p, "places": [p]} for r in pool for p in spots.get(r["id"], [])]
    if kind == "point in the wrong room":
        return [{"id": a, "other": b, "to": p, "places": [rooms[a]["at"], p]} for a, b in pairs for p in spots.get(b, [])]
    if kind == "door missing":
        return [{"id": d["id"], "places": [d["at"]]} for d in doors.values() if easy(d) != subtle and not d["lift_door"]]
    if kind == "door too many":
        places = [[(rooms[a]["at"][n] + rooms[b]["at"][n]) / 2 for n in (0, 1)] for a, b in pairs_open if a < b] if subtle else floor["plain"]
        far = [p for p in places if all(math.dist(p, d["at"]) > 1.2 for d in doors.values())]
        return [{"id": None, "to": p, "places": [p]} for p in far]
    if kind == "door in the wrong wall":
        return [{"id": d["id"], "to": p, "places": [d["at"], p]} for d in doors.values() if not d["lift_door"] for p in floor["plain"]
                if (1.2 <= math.dist(d["at"], p) <= 2.5) == subtle and math.dist(d["at"], p) >= 1.2]
    at = {d["tag"]: d for d in doors.values() if d["tag"]}
    return [{"id": at[s["tag"]]["id"], "size": n, "places": [at[s["tag"]]["at"]]} for n, s in enumerate(floor["sizes"])
            if s["tag"] in at and s["is"] in ("leaf", "hole")]


def put(floor: dict, kind: str, subtle: bool, c: dict, n: int, rng: random.Random) -> list[str]:
    """Change the copy; the ids an alarm may name."""
    rooms, doors = by_id(floor["rooms"]), by_id(floor["doors"])
    new = f"x{n}"
    if kind in ("room missing", "door missing"):
        rows = floor["rooms" if kind == "room missing" else "doors"]
        rows[:] = [r for r in rows if r["id"] != c["id"]]
        return []
    if kind == "two rooms made one":
        a, b = rooms[c["id"]], rooms[c["other"]]
        a["name"] = " / ".join(x["name"] for x in (a, b) if x["name"]) or None
        floor["rooms"].remove(b)
        return [a["id"]]
    if kind == "one room made two":
        floor["rooms"].append({**rooms[c["id"]], "id": new, "at": c["to"]})
        return [c["id"], new]
    if kind == "a room not there":
        floor["rooms"].append({"id": new, "at": c["to"], "name": None if subtle else "Store", "number": None, "area": None, "open_to": [],
                               "kind": "cupboard" if subtle else "room"})
        return [new]
    if kind == "point in the wrong room":
        rooms[c["id"]]["at"] = c["to"]
        return [c["id"]]
    if kind == "door too many":
        floor["doors"].append({"id": new, "at": c["to"], "tag": None, "leaves": "single", "action": "swing", "between": [], "lift_door": False})
        return [new]
    if kind == "door in the wrong wall":
        doors[c["id"]]["at"] = c["to"]
        return [c["id"]]
    size = floor["sizes"][c["size"]]
    size["mm"] += rng.choice((-50, 50)) if subtle else rng.choice((-200, 200))
    return [c["id"]]


def plant(floors: dict[str, dict], not_fair: list = (), seed: int = SEED) -> tuple[dict[str, dict], list[dict]]:
    """54 mistakes, 4 clear and 2 subtle of each kind, at most 8 a floor, no two within 2.5 m, no counted item touched twice."""
    rng = random.Random(seed)
    copies, planted = copy.deepcopy(floors), []
    skip = {tuple(x) for x in not_fair}
    jobs = [(k, s) for k in KINDS for s in [False] * CLEAR + [True] * SUBTLE]
    rng.shuffle(jobs)
    jobs.sort(key=lambda j: j[0] not in ("wrong width", "two rooms made one", "point in the wrong room", "door in the wrong wall", "door too many"))     # the kinds few floors can take, first
    for n, (kind, subtle) in enumerate(jobs, 1):
        rng = random.Random(f"{seed} {n}")                  # its own draw, so taking out one that is not fair moves few others
        order = sorted(floors, key=lambda f: (sum(p["floor"] == f for p in planted), rng.random()))
        for f in order:
            here = [p for p in planted if p["floor"] == f]
            touched = {i for p in here for i in p["touched"]}
            pool = [c for c in choices(floors[f], kind, subtle) if not {c["id"], c.get("other")} & touched and (f, kind, c["id"]) not in skip
                    and all(math.dist(a, b) >= APART_M for a in c["places"] for p in here for b in p["places"])]
            if pool and len(here) < MOST:
                item = rng.choice(sorted({str(c["id"]) for c in pool}))        # an item first, then a place: a big room is not likelier
                c = rng.choice([c for c in pool if str(c["id"]) == item])
                names = put(copies[f], kind, subtle, c, n, rng)
                planted.append({"n": n, "floor": f, "kind": kind, "subtle": subtle, "id": c["id"], "places": c["places"], "names": names,
                                "touched": [i for i in (c["id"], c.get("other")) if i]})
                break
        else:
            raise NoPlace(f"{kind}, {'subtle' if subtle else 'clear'}: no floor can take it")
    return copies, planted


if __name__ == "__main__":
    got, rows = plant(json.loads(Path(sys.argv[1]).read_text()), json.loads(Path(sys.argv[3]).read_text()) if sys.argv[3:] else ())
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, one in got.items():
        (out / f"{name}.json").write_text(json.dumps(one, indent=1))
    (out / "planted.json").write_text(json.dumps(rows, indent=1))
    print(len(rows), "planted:", {f: sum(r["floor"] == f for r in rows) for f in got})
