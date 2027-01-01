"""The doors of our own file, out of `list.json` (W1.551; design: architecture/design/evals-by-house.md, "Doors, one by one"). Used by `net_gross.plain`."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

DOORS = {"inside": "Inside door", "outside": "Outside door"}               # by kind, the item of the list


def doors_of(got: Mapping, st: str, asked: Sequence[Mapping], lacks: Sequence[str]) -> dict:
    """Each door that a line of the floor counts, at its place: two side by side in one opening are two at one place. `asked`: the floor's open questions; `lacks`: the kinds
    that may be about a door that is not in the list."""
    out = []
    for kind, item in DOORS.items():
        for x in (x for x in got["lines"] if (x["storey"], x["item"]) == (st, item)):
            each, rest = divmod(x["quantity"], len(x["elements"]) or 1)
            if rest or not each or any(i not in got["doors"] for i in x["elements"]):
                raise ValueError(f"{st}: the doors of our list do not add up to its own lines")
            out += [{"id": i if n == 1 else f"{i}/{n}", "kind": kind, "at": list(got["doors"][i]["at"]), "asks": list(dict.fromkeys(d["kind"] for d in asked if i in d["names"]))}
                    for i in x["elements"] for n in range(1, int(each) + 1)]
    return {"doors": out, "lost_doors": [{"kind": d["kind"], "at": d["at"], "rooms": [got["rooms"][i]["loops"] for i in d["names"] if i in got["rooms"]],
                                            "openings": [list(got["doors"][i]["at"]) for i in d["names"] if i in got.get("doors", {})]} for d in asked if d["kind"] in lacks]}


__all__ = ["DOORS", "doors_of"]
