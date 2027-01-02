"""The look at the texts, a process of its own, once a reading (W1.337): the AI says by id what each text on the plan is the name of.
`names.py` reads the answer (design: architecture/design/reader-rooms.md).

    python -m bim.reader.floor.look_names CONFIG.json RUN_DIR [--model VERSION]          # from the repo's own folder

It goes before the first build.py, and writes names.json.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from bim import faults
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, wrong
from bim.reader.floor.pictures import tiles
from bim.reader.floor.texts import page_texts
from bim.reader.job.room_names import HOME, NONE, ROOM, UNSURE, Text, asked

PROMPT = PROMPTS / "room_text.v1.md"
SAYS = (ROOM, HOME, NONE, UNSURE)


def listed(texts: Sequence[tuple[str, Text]]) -> str:
    """Each text with its id, its words, where its middle stands and which style it is written in."""
    styles = {s: f"S{i}" for i, s in enumerate(dict.fromkeys(t.style for _, t in texts), 1)}
    return "\n".join(f"- {i} {json.dumps(t.text, ensure_ascii=False)} at ({(t.box[0] + t.box[2]) * 5:.0f}, {(t.box[1] + t.box[3]) * 5:.0f}), "
                     f"{styles[t.style]}" for i, t in texts)


def refused(got: dict, texts: Sequence[tuple[str, Text]]) -> str | None:
    """Why the answer is refused, or None: a word for every text."""
    return wrong(got.get("T", {}), (i for i, _ in texts), set(SAYS))


def main(config: Path, run: Path, model: str) -> None:
    cfg = json.loads(config.read_text(encoding="utf-8"))
    (run / "pictures0").mkdir(exist_ok=True)                  # the plain drawing: no id of ours may cover a text
    tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], run / "pictures0")
    texts = asked(page_texts(cfg["plan"]), tuple(cfg["plan_box_mm"]))
    question = PROMPT.read_text(encoding="utf-8") + listed(texts)
    got = ask(run, question, model, "name_words", lambda x: refused(x, texts), PROMPT.name, shape={"T?": {"*": str}})["T"] if texts else {}
    names = [{"id": i, "text": t.text, "box": t.box, "said": got[i]} for i, t in texts]
    (run / "names.json").write_text(json.dumps(names, indent=1), encoding="utf-8")
    print(f"{len(texts)} texts asked about: { {w: list(got.values()).count(w) for w in SAYS} }")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    a = ap.parse_args()
    with faults.command():
        main(a.config, a.run, a.model)
