"""query(job, node) at any stage (ADR 0057, architecture/design/dictionary/query.md). Plain code, no model.

```
keyset.json (FROZEN): listed / question / not_on_job ──┐
house8 house.json: per entry measured / question,     ─┼─► query(node, [building, storey, room, layer])
                   quantities with sources            ─┤      -> outcome, total summed up from measured_at
draft lines on the node (optional)                    ─┘         (rooms to storey, storeys to building), sources,
                                                                  questions; the draft total must equal it
```

The key set never holds `measured`: the house's own file does, and this joins the two (M1).
The function lives in the public house-quantities API, `takeoff.quantities.query` (W1.34, ADR 0060); this module
keeps the name and the command line for our own tools.

    python -m extract.query KEYSET HOUSE NODE [--building B1] [--storey gf] [--room R] [--layer L]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from takeoff.quantities import query  # noqa: F401  the one implementation; the public API (ADR 0060) owns it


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
