"""The look at the spaces, a process of its own: the AI says by id what each space is and which printed height its ceiling has; ids and words only,
never a number (design: architecture/design/reader-rooms.md).

    python -m bim.reader.floor.look_rooms CONFIG.json RUN_DIR [--model VERSION] [--before RUN_DIR]          # from the repo's own folder

It goes after the build.py that follows `look_gaps.py`, and build.py runs once more after it. Writes its words into words.json. `--before`: after a
look again (W1.242), a space that has not moved keeps the word it had, and only the others are asked about.
"""
from __future__ import annotations

import argparse
import json
import re
from collections.abc import Sequence
from pathlib import Path

import pymupdf

from bim import faults
from bim.reader.floor import words
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, fits, wrong
from bim.reader.floor.pictures import units
from bim.reader.floor.texts import text_lines

PROMPT = PROMPTS / "rooms.v1.md"
SHAPE = {"RG?": {"*": dict}}


def heights(ceilings: str) -> list[dict]:
    """The heights printed on the ceiling plan: V1 ..., the page's own numbers, and where, in % of the sheet."""
    page = pymupdf.open(ceilings)[0]
    w, h = page.rect.width * 25.4 / 72, page.rect.height * 25.4 / 72
    out = []
    for t in text_lines(page):
        m = re.search(r"\+\s*(\d{4})$", t["text"])
        if m:
            b = t["box"]
            out.append({"id": f"V{len(out) + 1}", "mm": int(m[1]), "at_percent": [round(50 * (b[0] + b[2]) / w),
                                                                                  round(50 * (b[1] + b[3]) / h)]})
    return out


def listed(spaces: Sequence[dict], of: Sequence[dict], k: float) -> str:
    """Each space with its id and a point in it, and each height (`of`) with its id and its place. `k`: metres in a paper mm."""
    return "Spaces: " + ", ".join(f"{x['id']} at {units(x['at'], k)}" for x in spaces) + \
        "\nHeights on ceilings.png (place in % of the sheet from its top left): " + ", ".join(
            f"{v['id']} +{v['mm']} at {v['at_percent']}" for v in of)


def refused(got: dict, spaces: Sequence[dict]) -> str | None:
    """Why the answer is refused, or None: every space asked about, and no other."""
    if not fits(got, SHAPE):                                 # the ids alone may be right, each with a bare word
        return "not in the shape asked for"
    return wrong(got.get("RG", {}), (x["id"] for x in spaces))


def main(config: Path, run: Path, model: str, before: Path | None) -> None:
    spaces = json.loads((run / "gaps.json").read_text(encoding="utf-8"))["regions"]
    k = json.loads((run / "found.json").read_text(encoding="utf-8"))["scale"] / 1000
    had = words.kept(before, spaces, "regions")
    new = [x for x in spaces if x["id"] not in had]
    vs = heights(json.loads(config.read_text(encoding="utf-8"))["ceilings"])
    question = PROMPT.read_text(encoding="utf-8") + listed(new, vs, k)
    got = ask(run, question, model, "room_words", lambda x: refused(x, new), PROMPT.name, shape=SHAPE)["RG"] if new else {}
    got |= had
    words.put(run, {"RG": {x["id"]: {**got[x["id"]], "at": x["at"]} for x in spaces}, "heights_mm": {v["id"]: v["mm"] for v in vs}})
    words.tell(had, new, got)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    ap.add_argument("--before", type=Path)
    a = ap.parse_args()
    with faults.command():
        main(a.config, a.run, a.model, a.before)
