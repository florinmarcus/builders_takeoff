"""What the papers say the job is (design: architecture/design/run.md, "What the job is"): the words of every page, taken out of the PDFs, and two blind looks of the AI at those that may speak of it."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pymupdf

from bim import faults
from bim.reader.floor.ask import AI, NotRead, answered_by, ask, one_object, said
from bim.reader.job import schedule_sheets as sheets
from bim.run.gates import Page
from bim.run.job import FACTS, OLD, Found, found, no_answer, refused
from bim.run.papers import Box, Offer, Seen, Text, listed, offer

PROMPT = Path(__file__).parent / "prompts" / "what_is_the_job.v3.md"          # a prompt changed is a new version, never an edit
PT = 72 / 25.4
NAME = "builders-takeoff what the job is"          # of the folder for passing files
DAY_S = 24 * 3600
LOOKS = ("look_1", "look_2")
SCALE = re.compile(r"\b1\s?:\s?(?:5|10|20|25|50|75|100|125|200|250|500|1000|1250|2500)\b")
PAPER_LETTERS = 1500                      # a guess: with this many letters a page that names a scale in passing is still a paper, if it holds little line work
OURS = {"S", "D", "facts", "old", *FACTS, *OLD}          # all that an answer may hold, but for the ids
SHAPE = {"S": {"*": [str]}, "D": {"*": {"facts": [str], "old": str}}}          # of an answer, as `refused` counts on it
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


def _named(folder: Path) -> str:
    return f"{NAME} {hashlib.sha256(str(folder.resolve()).encode()).hexdigest()[:10]} "


def own_folder(folder: Path) -> Path:
    """Where the papers' words and their picture pass through, outside the run's folder: a new one for each start, its owner's alone, as another start of the same job may be at work beside it."""
    return Path(tempfile.mkdtemp(prefix=_named(folder)))


def clear_old(folder: Path) -> None:
    """Takes away the passing folders of this job that a killed run left: those older than a day, as a younger one may be a live run's. What it may not touch it passes over."""
    try:
        for p in Path(tempfile.gettempdir()).glob(f"{_named(folder)}*"):
            if p.is_dir() and not p.is_symlink() and time.time() - p.stat().st_mtime > DAY_S:
                shutil.rmtree(p, ignore_errors=True)
    except OSError:                                           # a folder nobody may list, or one that went meanwhile: no reason to stop a run
        pass


def is_own(p: Path, folder: Path) -> bool:
    """Whether a path is a passing folder of this job: nothing else is ever taken away."""
    return p.parent == Path(tempfile.gettempdir()) and p.name.startswith(_named(folder))


def what_job(folder: Path, pages: Sequence[Page], at: Path, through: Path, model: str | None = None) -> Found:
    """`at`: where the two answers are kept, by ids alone. An answer that is there is not asked for again. `through`: this start's own passing folder."""
    offered = offer(seen(folder, pages))
    if not offered.lines:
        return found(offered, ())
    at.mkdir(parents=True, exist_ok=True)
    try:
        with ThreadPoolExecutor(len(LOOKS)) as pool:
            looks = list(pool.map(lambda name: _look(at / f"{name}.json", offered, model or AI, through / name), LOOKS))
    except faults.Refused as e:                               # refused twice, or no answer: a person says it without us
        # its words may quote what the AI copied from a paper, and no word of a paper stays in the run: kind, type and line alone
        faults.log_told(faults.Told(faults.REFUSED, type(e).__name__, line=faults.line(e)), faults.RUN, recovered="a person says what the job is")
        print(f"What the job is could not be read off the papers: {e}", flush=True)
        return no_answer(offered)
    return found(offered, looks)


def _look(done: Path, offered: Offer, model: str, at: Path) -> dict:
    """One blind look, in a passing folder (`at`) that holds the lines and nothing else. What is kept in `done` is ids and words of our own lists: papers name people, so no word of theirs stays."""
    lines = listed(offered.lines)
    by = {"prompt": PROMPT.name, "model": model, "lines": hashlib.sha256(lines.encode()).hexdigest()}
    if done.exists() and (had := json.loads(done.read_text(encoding="utf-8")))["by"] == by:
        return had["said"]
    at.mkdir(parents=True)
    try:
        (at / "lines.txt").write_text(lines, encoding="utf-8")                  # what a PDF prints may hold any letter, and Windows would write its own code page
        got = ask(at, PROMPT.read_text(encoding="utf-8"), model, "job", lambda x: refused(x, offered.lines), PROMPT.name,
                  done.with_suffix("") / "job", shape=SHAPE)
    finally:
        if raw := [bare(p.read_text(encoding="utf-8")) for p in (at / "job_refused_raw.json", at / "job_raw.json") if p.exists()]:
            _save(done.with_name(f"{done.stem}_raw.json"), {"by": by, "answers": raw})
        shutil.rmtree(at, ignore_errors=True)
    kept = {"S": {i: list(of) for i, of in got["S"].items()},                  # nothing else it may have said
            "D": {i: {"facts": list(x["facts"]), "old": x["old"]} for i, x in got["D"].items()}}
    _save(done, {"by": by, "said": kept})
    return kept


def _save(to: Path, what: dict) -> None:
    """Whole or not at all."""
    (new := to.with_name(f"{to.stem} {os.getpid()}.new")).write_text(json.dumps(what, indent=1), encoding="utf-8")
    new.replace(to)


def bare(printed: str) -> dict:
    """The AI's answer as it came, refused or not, without a word that is not ours: a paper names people, and the AI may copy from it.
    What is left out is told by its length."""
    by = answered_by(printed)
    try:
        text = said(printed, 0)
        return {"answered_by": by, "letters": len(text), "answer": _bare(one_object(text))}
    except NotRead:
        return {"answered_by": by, "letters": len(printed), "answer": "[no answer that can be read]"}


def _bare(x: object) -> object:
    if isinstance(x, dict):
        return {k if _is_ours(k) else f"[a name of {len(k)} letters left out, {n}]": _bare(v) for n, (k, v) in enumerate(x.items(), 1)}
    if isinstance(x, list):
        return [_bare(v) for v in x]
    if x is None or isinstance(x, bool) or isinstance(x, str) and _is_ours(x):
        return x
    return f"[{len(str(x))} letters left out]"


def _is_ours(word: str) -> bool:
    return word in OURS or re.fullmatch(r"[SD]\d{1,5}", word) is not None


__all__ = ["bare", "clear_old", "is_own", "own_folder", "seen", "what_job"]
