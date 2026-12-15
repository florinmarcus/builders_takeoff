"""Tests only: stamp a synthetic golden folder as an approved drawings-only set (ADR 0073), every line kept.

Real sets come from `python -m evals.drawn_set` and Florin's `approve`. Synthetic cases hold no firm lines a drawing
does not show, so the marker says nothing was removed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evals import drawn_set as DS


def mark(golden: Path, jobs: list[str] | None = None) -> Path:
    golden = Path(golden)
    m = json.loads((golden / DS.MARKER).read_text()) if (golden / DS.MARKER).exists() else {"adr": DS.ADR, "jobs": {}}
    for d in sorted(p for p in golden.iterdir() if p.is_dir() and (jobs is None or p.name in jobs)):
        f = next((d / n for n in ("takeoff.csv", "takeoff.xlsx") if (d / n).exists()), None)
        if f is None:
            continue
        (d / DS.LOG_FILE).write_text("[]\n")
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        m["jobs"][d.name] = {"takeoff": f.name, "takeoff_sha256": sha(f), "log_sha256": sha(d / DS.LOG_FILE)}
    m["approved"] = None
    (golden / DS.MARKER).write_text(json.dumps(m))
    DS.approve(golden, "test")
    return golden
