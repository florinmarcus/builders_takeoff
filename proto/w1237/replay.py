"""Scratch (W1.237): a saved reading built again with today's code, no AI call.

    python proto/w1237/replay.py CONFIG.json OLD_RUN_DIR NEW_RUN_DIR

Copies found.json and trace.json. A word given for an old gap is used only where the very same gap is still there: both ends
within 0.05 m, either way round. Every other gap stays without a word, so it closes nothing. Writes words_kept.json with the counts.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "w1232" / "build.py"
NEAR_M = 0.05


def same(a, b) -> bool:
    if a["end"] is None or b["end"] is None:
        return a["end"] is b["end"] and math.dist(a["start"], b["start"]) <= NEAR_M
    return any(math.dist(a["start"], p) <= NEAR_M and math.dist(a["end"], q) <= NEAR_M
               for p, q in ((b["start"], b["end"]), (b["end"], b["start"])))


def build(config: Path, run: Path, log: str) -> dict:
    r = subprocess.run([sys.executable, str(BUILD), str(config), str(run)], capture_output=True, text=True, check=False)
    (run / log).write_text(r.stdout + r.stderr)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    return json.loads((run / "gaps.json").read_text())


def main(config: Path, old: Path, new: Path) -> None:
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    for n in ("found.json", "trace.json"):
        shutil.copy(old / n, new / n)
    was, said = [json.loads((old / n).read_text()) for n in ("gaps.json", "words.json")]
    gaps = build(config, new, "build1.log")["gaps"]
    words = {"G": {}, "RG": {}, "heights_mm": said.get("heights_mm", {})}
    for x in gaps:
        home = next((o for o in was["gaps"] if same(x, o) and o["id"] in said["G"]), None)
        if home:
            words["G"][x["id"]] = {**said["G"][home["id"]], "at": x["start"]}
    (new / "words.json").write_text(json.dumps(words, indent=1))
    regions = build(config, new, "build2.log")["regions"]
    for x in regions:
        home = next((o for o in was["regions"] if math.dist(o["at"], x["at"]) <= NEAR_M and o["id"] in said["RG"]), None)
        if home:
            words["RG"][x["id"]] = {**said["RG"][home["id"]], "at": x["at"]}
    (new / "words.json").write_text(json.dumps(words, indent=1))
    build(config, new, "build3.log")
    kept = {"gaps_before": len(was["gaps"]), "gaps_now": len(gaps), "with_an_end": sum(x["end"] is not None for x in gaps),
            "same_gap_word_kept": len(words["G"]), "no_word": [x["id"] for x in gaps if x["id"] not in words["G"]],
            "no_word_with_an_end": sum(x["end"] is not None and x["id"] not in words["G"] for x in gaps)}
    (new / "words_kept.json").write_text(json.dumps(kept, indent=1))
    print(new.parent.name, new.name, {**kept, "no_word": len(kept["no_word"])})


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:4]))
