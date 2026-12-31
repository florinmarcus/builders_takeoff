"""What the papers say the job is (design: architecture/design/run.md, "What the job is"): the words of every page, taken out of the PDFs, and two blind looks of the AI at those that may speak of it."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.reader.floor.ask import ask
from bim.reader.job import schedule_sheets as sheets
from bim.run.gates import Page
from bim.run.job import Found, found, no_answer, refused
from bim.run.papers import Box, Offer, Seen, Text, listed, offer

PROMPT = Path(__file__).parent / "prompts" / "what_is_the_job.v2.md"          # a prompt changed is a new version, never an edit
PT = 72 / 25.4
NAME = "builders-takeoff what the job is"          # of the folder for passing files
MODEL, LOOKS = "opus", ("look_1", "look_2")
SCALE = re.compile(r"\b1\s?:\s?(?:5|10|20|25|50|75|100|125|200|250|500|1000|1250|2500)\b")
PAPER_LETTERS = 1500                      # a guess: with this many letters a page that names a scale in passing is still a paper, if it holds little line work
LINES = 300                               # a guess: drawn pieces on a page of a paper: a form's boxes, a letterhead; a plan has more


def seen(folder: Path, pages: Sequence[Page]) -> list[Seen]:
    out, words = [], []
    for file in dict.fromkeys(p.file for p in pages):
        with pymupdf.open(folder / file) as pdf:
            for p in (p for p in pages if p.file == file):
                printed = [(w[4], tuple(round(v, 1) for v in pymupdf.Rect(w[:4]) * pdf[p.page - 1].rotation_matrix), w[5], w[6]) for w in pdf[p.page - 1].get_text("words")]
                out.append(_seen(pdf[p.page - 1], p, printed))
                words.append(sheets.Page(p.file, p.page, tuple((text, tuple(v / PT for v in box)) for text, box, *_ in printed), ()))
    priced = sheets.left_out(words)                           # the schedule finder's rule, as it stands
    return [replace(x, is_priced=(x.page.file, x.page.page) in priced) for x in out]


def _seen(page: pymupdf.Page, p: Page, printed: Sequence[tuple[str, Box, int, int]]) -> Seen:
    """`printed`: each word with its box, the block it stands in and its line there."""
    blocks: dict[int, list] = {}
    for text, box, block, line in printed:
        for word in text.split():                             # a hard space may stand inside one, and words are counted by their spaces later
            blocks.setdefault(block, []).append((word, (line, box)))
    texts = tuple(Text(" ".join(t for t, _ in of), tuple(at for _, at in of)) for of in blocks.values())
    letters = sum(len(t.words) for t in texts)
    scale = any(SCALE.search(t.words) for t in texts)
    return Seen(p, texts, not texts or (scale and letters < PAPER_LETTERS) or sum(len(d["items"]) for d in page.get_cdrawings()) > LINES)


def passing(folder: Path) -> Path:
    """Where the papers' words and their picture pass through, outside the run's folder: always the same place for a job, so that a run that was killed leaves nothing the next start does not take away. Its owner's alone."""
    at = Path(tempfile.gettempdir()) / f"{NAME} {hashlib.sha256(str(folder.resolve()).encode()).hexdigest()[:10]}"
    at.mkdir(mode=0o700, exist_ok=True)
    at.chmod(0o700)                                           # one that was there: refused by the machine where it is another person's
    return at


def what_job(folder: Path, pages: Sequence[Page], at: Path, model: str | None = None) -> Found:
    """`at`: where the two answers are kept, by ids alone. An answer that is there is not asked for again."""
    offered = offer(seen(folder, pages))
    if not offered.lines:
        return found(offered, ())
    at.mkdir(parents=True, exist_ok=True)
    through = passing(folder)
    for name in LOOKS:                                        # of a run that was killed
        shutil.rmtree(through / name, ignore_errors=True)
    try:
        with ThreadPoolExecutor(len(LOOKS)) as pool:
            looks = list(pool.map(lambda name: _look(at / f"{name}.json", offered, model or MODEL, through / name), LOOKS))
    except SystemExit as e:                                   # refused twice, or no answer: a person says it without us
        print(f"What the job is could not be read off the papers: {e}", flush=True)
        return no_answer(offered)
    return found(offered, looks)


def _look(done: Path, offered: Offer, model: str, at: Path) -> dict:
    """One blind look, in a passing folder (`at`) that holds the lines and nothing else. What is kept in `done` is ids and words of our own lists: papers name people, so no word of theirs stays."""
    lines = listed(offered.lines)
    by = {"prompt": PROMPT.name, "model": model, "lines": hashlib.sha256(lines.encode()).hexdigest()}
    if done.exists() and (had := json.loads(done.read_text()))["by"] == by:
        return had["said"]
    at.mkdir(parents=True)
    try:
        (at / "lines.txt").write_text(lines, encoding="utf-8")                  # what a PDF prints may hold any letter, and Windows would write its own code page
        got = ask(at, PROMPT.read_text(encoding="utf-8"), model, "job", lambda x: refused(x, offered.lines))
    finally:
        shutil.rmtree(at, ignore_errors=True)
    said = {"S": {i: list(of) for i, of in got["S"].items()}, "D": {i: {"facts": list(x["facts"]), "old": x["old"]} for i, x in got["D"].items()}}              # nothing else it may have said
    (new := done.with_suffix(".new")).write_text(json.dumps({"by": by, "said": said}, indent=1))
    new.replace(done)                                         # whole or not at all
    return said


__all__ = ["NAME", "passing", "seen", "what_job"]
