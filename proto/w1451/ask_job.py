"""What the papers say the job is (design: architecture/design/run.md, "What the job is"): the words of every page, taken out of the PDFs, and two blind looks of the AI at those that may speak of it."""
from __future__ import annotations

import json
import re
import shutil
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.reader.job import schedule_sheets as sheets
from bim.run.gates import Page
from bim.run.job import Found, found, no_answer, refused
from bim.run.papers import Offer, Seen, Text, listed, offer
from proto.w1232.trace_walls import ask

PROMPT = Path(__file__).parent / "prompts" / "what_is_the_job.v1.md"          # a prompt changed is a new version, never an edit
PT = 72 / 25.4
MODEL, LOOKS = "opus", ("look_1", "look_2")
SCALE = re.compile(r"\b1\s?:\s?(?:5|10|20|25|50|75|100|125|200|250|500|1000|1250|2500)\b")
PAPER_LETTERS = 1500                      # a guess: with this many letters a page that names a scale in passing is still a paper, if it holds little line work
LINES = 300                               # a guess: drawn pieces on a page of a paper: a form's boxes, a letterhead; a plan has more


def seen(folder: Path, pages: Sequence[Page]) -> list[Seen]:
    out, words = [], []
    for file in dict.fromkeys(p.file for p in pages):
        with pymupdf.open(folder / file) as pdf:
            for p in (p for p in pages if p.file == file):
                out.append(_seen(pdf[p.page - 1], p))
                words.append(sheets.Page(p.file, p.page, tuple((w[4], tuple(v / PT for v in pymupdf.Rect(w[:4]) * pdf[p.page - 1].rotation_matrix)) for w in pdf[p.page - 1].get_text("words")), ()))
    priced = sheets.left_out(words)                           # the schedule finder's rule, as it stands
    return [replace(x, is_priced=(x.page.file, x.page.page) in priced) for x in out]


def _seen(page: pymupdf.Page, p: Page) -> Seen:
    texts = tuple(Text(words, tuple(round(v, 1) for v in pymupdf.Rect(b[:4]) * page.rotation_matrix)) for b in page.get_text("blocks", sort=False) if b[6] == 0 and (words := " ".join(b[4].split())))
    letters = sum(len(t.words) for t in texts)
    scale = any(SCALE.search(t.words) for t in texts)
    return Seen(p, texts, not texts or (scale and letters < PAPER_LETTERS) or sum(len(d["items"]) for d in page.get_cdrawings()) > LINES)


def what_job(folder: Path, pages: Sequence[Page], at: Path, model: str | None = None) -> Found:
    """`at`: where the lines given and the two answers are kept. An answer that is there is not asked for again."""
    offered = offer(seen(folder, pages))
    if not offered.lines:
        return found(offered, ())
    at.mkdir(parents=True, exist_ok=True)
    try:
        with ThreadPoolExecutor(len(LOOKS)) as pool:
            looks = list(pool.map(lambda name: _look(at / name, offered, model or MODEL), LOOKS))
    except SystemExit as e:                                   # refused twice, or no answer: a person says it without us
        print(f"What the job is could not be read off the papers: {e}", flush=True)
        return no_answer(offered)
    return found(offered, looks)


def _look(at: Path, offered: Offer, model: str) -> dict:
    """One blind look, in a folder of its own that holds the lines and nothing else."""
    lines, done = listed(offered.lines), at / "answer.json"
    given, by, who = at / "lines.txt", at.parent / f"{at.name}_by.txt", f"{PROMPT.name}, {model}"
    if done.exists() and by.exists() and by.read_text() == who and given.exists() and given.read_text(encoding="utf-8") == lines:
        return json.loads(done.read_text())
    shutil.rmtree(at, ignore_errors=True)
    at.mkdir(parents=True)
    given.write_text(lines, encoding="utf-8")                  # what a PDF prints may hold any letter, and Windows would write its own code page
    got = ask(at, PROMPT.read_text(encoding="utf-8"), model, "job", lambda x: refused(x, offered.lines))
    by.write_text(who)
    (new := done.with_suffix(".new")).write_text(json.dumps(got, indent=1))
    new.replace(done)                                         # whole or not at all
    return got


__all__ = ["seen", "what_job"]
