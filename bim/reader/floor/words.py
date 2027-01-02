"""words.json: what the AI called each gap (G) and each space (RG), each beside the place it was given for, so that build.py can refuse a word whose
id has moved; and the words of the round before for what has not moved (design: architecture/design/reader-walls.md, "Two looks").
Used by `look_gaps.py` and `look_rooms.py`."""
from __future__ import annotations

import json
import math
from collections.abc import Iterable, Sequence
from pathlib import Path

SAME_M = 0.05


def kept(run: Path | None, now: Sequence[dict], what: str) -> dict:
    """The words of the round before for what has not moved: of "gaps", a gap with both its ends; of "regions", a space with its middle and area."""
    if run is None:
        return {}
    old, words = [json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("gaps", "words")]

    def near(p, q):
        return p == q if p is None or q is None else math.dist(p, q) <= SAME_M

    def same(x, y):
        if what == "gaps":
            return near(x["start"], y["start"]) and near(x["end"], y["end"])
        return near(x["at"], y["at"]) and abs(x["area_m2"] - y["area_m2"]) <= 0.01 * y["area_m2"]
    said = words["G" if what == "gaps" else "RG"]
    return {x["id"]: said[y["id"]] for x in now for y in old[what] if same(x, y) and y["id"] in said}


def place_of(x: dict) -> dict:
    """Where a gap or a space of `gaps.json` is, as its word keeps it: a gap by both its ends, a space by its middle and its area."""
    return {"at": x["start"], "end": x["end"]} if "start" in x else {"at": x["at"], "area_m2": x["area_m2"]}


def _stands(w: dict, at: dict) -> bool:
    """Whether a word was given for this place: a gap either way round."""
    def near(p, q):
        return p == q if p is None or q is None else math.dist(p, q) <= SAME_M
    if "end" in at:
        return "end" in w and any(near(w["at"], a) and near(w["end"], b) for a, b in ((at["at"], at["end"]), (at["end"], at["at"])))
    return "area_m2" in w and near(w["at"], at["at"]) and abs(w["area_m2"] - at["area_m2"]) <= 0.01 * at["area_m2"]


def by_place(words: dict, of: str, now: Iterable[dict]) -> tuple[dict, list[dict]]:
    """The words of "G" or "RG" under the ids that stand at their places now (W1.558), and the others, which wait under "apart" for their place to
    come back. No word: what nobody was asked about, and a place where two different words were given."""
    said, got = [*words[of].values(), *words.get("apart", {}).get(of, ())], {}
    for x in now:
        at = place_of(x)
        here = [{**w, **at} for w in said if _stands(w, at)]
        if here and all(w == here[0] for w in here):
            got[x["id"]] = here[0]
    return got, [w for w in said if not any(_stands(w, x) for x in got.values())]


def put(run: Path, new: dict) -> None:
    """These in the run's words.json, in the place of the same of before; the others stay."""
    path = run / "words.json"
    words = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"G": {}, "RG": {}}
    path.write_text(json.dumps(words | new, indent=1), encoding="utf-8")


def tell(had: dict, asked: Sequence[dict], got: dict) -> None:
    print(f"{len(had)} kept from the round before, {len(asked)} asked")
    print(json.dumps(got, indent=0))


__all__ = ["SAME_M", "by_place", "kept", "place_of", "put", "tell"]
