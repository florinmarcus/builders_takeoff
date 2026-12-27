"""Scratch (W1.270): set a checker's alarms beside the planted mistakes. Code only. Rules: requirements/briefs/W1.270.md, part A.

An alarm: {kind, marks, tile, x, y, ...} as prompts/check_count.v1.md asks for it. A sheet: {tiles {rXcY: [px, px]}, box, px, m, id {mark: id}}:
where each close-up starts and how big it is, so a pixel becomes a place in metres.
"""
from __future__ import annotations

import math
import re

NEAR_M = 1.0
RIGHT_KIND = {
    "room missing": {"room missing"}, "two rooms made one": {"two rooms listed as one", "room missing"},
    "one room made two": {"one room listed twice", "not a room"}, "a room not there": {"not a room", "one room listed twice"},
    "point in the wrong room": {"mark in the wrong room"}, "door missing": {"door missing"}, "door too many": {"not a door"},
    "door in the wrong wall": {"door mark in the wrong place"}, "wrong width": {"wrong width"},
}


def at(alarm: dict, sheet: dict) -> list[float] | None:
    """The place an alarm points to, metres; None if it names no known close-up."""
    tile = re.search(r"r\d+c\d+", str(alarm.get("tile")))
    if not tile or tile[0] not in sheet["tiles"] or not all(isinstance(alarm.get(k), (int, float)) for k in "xy"):
        return None
    return [((o + alarm[k]) / sheet["px"] + b) * sheet["m"] for o, k, b in zip(sheet["tiles"][tile[0]], "xy", sheet["box"], strict=False)]


def ids(alarm: dict, sheet: dict) -> set[str]:
    return {sheet["id"][m] for m in alarm.get("marks") or [] if m in sheet["id"]}


def hits(alarm: dict, plant: dict, sheet: dict) -> bool:
    """Names the planted item, or points within 1.0 m of the planted place."""
    p = at(alarm, sheet)
    return bool(ids(alarm, sheet) & set(plant["names"])) or p is not None and any(math.dist(p, q) <= NEAR_M for q in plant["places"])


def same(a: dict, sheet_a: dict, b: dict, sheet_b: dict) -> bool:
    """Two alarms on two copies of one floor that say the same: one kind, and one item or one place."""
    p, q = at(a, sheet_a), at(b, sheet_b)
    return a["kind"] == b["kind"] and (bool(ids(a, sheet_a) & ids(b, sheet_b)) or bool(p and q) and math.dist(p, q) <= NEAR_M)


def judge(alarms: list[dict], planted: list[dict], sheet: dict, real: list[dict] = (), real_sheet: dict | None = None) -> dict:
    """{caught: [plant n], right_kind: [plant n], false: [alarm], also_real: [alarm]}. real: alarms confirmed on the count itself."""
    caught, kind, false, also = set(), set(), [], []
    for a in alarms:
        on = [p for p in planted if hits(a, p, sheet)]
        caught |= {p["n"] for p in on}
        kind |= {p["n"] for p in on if a["kind"] in RIGHT_KIND[p["kind"]]}
        if not on:
            (also if any(same(a, sheet, r, real_sheet) for r in real) else false).append(a)
    return {"caught": sorted(caught), "right_kind": sorted(kind), "false": false, "also_real": also}
