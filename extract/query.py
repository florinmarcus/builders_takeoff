"""query(job, node) at any stage (ADR 0057, architecture/design/dictionary/query.md). Plain code, no model.

```
keyset.json (FROZEN): listed / question / not_on_job ──┐
house8 house.json: per entry measured / question,     ─┼─► query(node, [building, storey, room, layer])
                   quantities with sources            ─┤      -> outcome, total summed up from measured_at
draft lines on the node (optional)                    ─┘         (rooms to storey, storeys to building), sources,
                                                                  questions; the draft total must equal it
```

The key set never holds `measured`: the house's own file does, and this joins the two (M1).

    python -m extract.query KEYSET HOUSE NODE [--building B1] [--storey gf] [--room R] [--layer L]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def query(ks: dict, house: dict | None, node: str, building: str | None = None, storey: str | None = None,
          room: str | None = None, layer: str | None = None, lines: list[dict] | None = None) -> dict:
    """The node's state on this job. `lines`: draft lines ({id, node, quantity}) to tie to the house total."""
    ents = [e for e in ks.get("entries") or [] if e.get("node") == node
            and (building is None or building in (e.get("buildings") or []))]
    if not ents:
        return {"node": node, "outcome": "not_listed", "total": None, "reason": "the key set has no entry on it"}
    out = {"node": node, "entries": [e["id"] for e in ents], "unit": ents[0].get("unit")}
    listed = [e for e in ents if e.get("outcome") == "listed"]
    if not listed:
        e = ents[0]
        out |= {"outcome": e.get("outcome"), "total": None,
                "reason": e.get("reason") or e.get("page") or (e.get("type") or {}).get("page")}
        out["questions"] = [q for q in ks.get("questions") or [] if q.get("entry") in out["entries"]]
        return out
    ids = {e["id"] for e in listed}
    res = {r["entry"]: r for r in (house or {}).get("results") or [] if r.get("entry") in ids}
    qs = [q for q in (house or {}).get("quantities") or [] if q.get("entry") in ids
          and (building is None or q.get("building") == building)
          and (storey is None or q.get("storey") == storey)
          and (room is None or q.get("room") == room)
          and (layer is None or q.get("layer") == layer)
          and isinstance(q.get("value"), (int, float))]
    outcomes = {r.get("outcome") for r in res.values()}
    out["outcome"] = "listed"
    out["result"] = ("measured" if "measured" in outcomes else "question" if outcomes else "no_result")
    by_storey, by_room, by_building = defaultdict(float), defaultdict(float), defaultdict(float)
    for q in qs:
        by_building[q.get("building")] += q["value"]
        by_storey[(q.get("building"), q.get("storey"))] += q["value"]
        if q.get("room"):
            by_room[(q.get("building"), q.get("storey"), q.get("room"))] += q["value"]
    out["total"] = round(sum(q["value"] for q in qs), 4) if out["result"] == "measured" else None
    out["by_building"] = {b: round(v, 4) for b, v in by_building.items()}
    out["by_storey"] = {f"{b}/{s}": round(v, 4) for (b, s), v in by_storey.items()}
    if by_room:
        out["by_room"] = {f"{b}/{s}/{r}": round(v, 4) for (b, s, r), v in by_room.items()}
    out["sources"] = [{"id": q["id"], "value": q["value"], "refs": q.get("refs"), "basis": q.get("basis")} for q in qs]
    out["questions"] = ([q for q in ks.get("questions") or [] if q.get("entry") in ids]
                        + [q for q in (house or {}).get("questions") or [] if q.get("entry") in ids])
    if lines is not None:
        mine = [ln for ln in lines if node in str(ln.get("node") or "").split("+")]
        dt = round(sum(float(ln.get("quantity") or 0) for ln in mine), 4)
        out["lines"] = [ln.get("id") for ln in mine]
        out["draft_total"] = dt
        out["agrees"] = out["total"] is not None and abs(dt - out["total"]) <= 1e-6 * max(1.0, abs(out["total"]))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.query", description=__doc__.splitlines()[0])
    ap.add_argument("keyset", type=Path)
    ap.add_argument("house", type=Path)
    ap.add_argument("node")
    for k in ("building", "storey", "room", "layer"):
        ap.add_argument(f"--{k}")
    a = ap.parse_args(argv)
    ks = json.loads(a.keyset.read_text(encoding="utf-8"))
    house = json.loads(a.house.read_text(encoding="utf-8")) if a.house else None
    print(json.dumps(query(ks, house, a.node, a.building, a.storey, a.room, a.layer), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
