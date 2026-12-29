"""The shape of the AI's answer for one storey, and why one is refused (design: architecture/design/heights.md, "What the AI says")."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

ONE, LEVELS, LAYERS = "floor to ceiling", "ceiling level less floor level", "height less thicknesses"
WAYS = (ONE, LEVELS, LAYERS)
FLAT, SLOPES, NO_CEILING, CANNOT_TELL = "flat", "sloping or stepped", "none", "cannot tell"
CEILINGS = (FLAT, SLOPES, NO_CEILING, CANNOT_TELL)


def fault(said: dict, numbers: Collection[str], rooms: Iterable[str]) -> str | None:
    """Why the answer is refused, or None. Ids and words only: a number is no id, so it is refused with the ids it is not among."""
    shape = {"heights": dict, "rooms": dict, "storey": dict, "rest_of_storey": str}
    if wrong := [k for k, kind in shape.items() if not isinstance(said.get(k), kind)]:
        return f"missing or not the shape asked for: {', '.join(wrong)}"
    ks, out = said["heights"], []

    def known(i: object, what: Collection[str], where: str) -> None:
        if not isinstance(i, str) or i not in what:
            out.append(f"{where}: {i!r} is no id given")

    def ids(x: object, where: str, empty: bool = False) -> None:
        if not isinstance(x, Mapping) or not isinstance(x.get("less", []), list):
            out.append(f"{where}: not the shape asked for")
        elif x.get("id") or not empty:
            for i in (x.get("id"), *x.get("less", [])):
                known(i, numbers, where)
    for name, k in ks.items():
        ids(k, name)
        if isinstance(k, Mapping) and k.get("is") not in WAYS:
            out.append(f"{name}: {k.get('is')!r} is not one of the words")
    want = set(rooms)
    out += [f"room {i} is not answered" for i in sorted(want - set(said["rooms"]))]
    for i, r in said["rooms"].items():
        known(i, want, "rooms")
        if not isinstance(r, Mapping) or r.get("ceiling") not in CEILINGS:
            out.append(f"{i}: {r.get('ceiling') if isinstance(r, Mapping) else r!r} is not one of the words")
        elif not isinstance(r.get("against", []), list):
            out.append(f"{i}, against: not a list")
        elif not isinstance(r.get("height"), str):
            out.append(f"{i}, height: neither a K nor \"\"")
        elif r["height"]:
            for k in (r["height"], *r.get("against", [])):
                known(k, ks, i)
            if r["ceiling"] != FLAT:
                out.append(f"{i}: a height for a ceiling that is not flat")
    if said["rest_of_storey"]:
        known(said["rest_of_storey"], ks, "rest_of_storey")
    if said["storey"].get("floor"):
        known(said["storey"]["floor"], numbers, "storey, floor")
    ids(said["storey"].get("floor_to_floor") or {}, "storey, floor to floor", empty=True)          # "" when nothing is above
    return "; ".join(out) or None
