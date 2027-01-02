"""Which words of a job's pages the AI is given, to say what the job is (design: architecture/design/run.md, "What the job is"). It chooses and numbers; it says nothing of what the job is."""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bim.run.gates import Page

WORDS = {k: [re.compile(w, re.IGNORECASE) for w in v] for k, v in json.loads((Path(__file__).parent / "job_words.json").read_text(encoding="utf-8")).items() if k != "_doc"}
MOST_LETTERS = 60_000                     # a guess: of papers, what one look takes in; the rest is counted and told
MOST_DRAWN = 150                          # a guess: different words on drawings; as above
END = re.compile(r"(?<=[.;!?])(?<!\bNo\.)(?<!\bSt\.)(?<!\bMr\.)(?<!\bDr\.)\s+(?=[A-Z0-9\"“(])")


TITLE = 8                                 # a guess: the title of a drawing is a line of no more words
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Text:
    """Words that stand together on a page. `each`: for every one of them, the line it stands on and its box, in points of the page as it is shown."""
    words: str
    each: tuple[tuple[int, Box], ...]

    @property
    def boxes(self) -> tuple[Box, ...]:
        """A box round them for each line, so that nothing beside them is taken in."""
        lines: dict[int, list[Box]] = {}
        for n, b in self.each:
            lines.setdefault(n, []).append(b)
        return tuple((min(b[0] for b in of), min(b[1] for b in of), max(b[2] for b in of), max(b[3] for b in of)) for of in lines.values())


@dataclass(frozen=True)
class Seen:
    """One page as code reads it. A page with no words is a picture."""
    page: Page
    texts: tuple[Text, ...]
    is_drawing: bool
    is_priced: bool = False               # it prints a price: never read here


@dataclass(frozen=True)
class Line:
    """One numbered piece of words, copied off a page: S1 on a paper, D1 on a drawing. `at`: each page that prints it, with its boxes; the first is the one shown."""
    id: str
    words: str
    at: tuple[tuple[Page, tuple[Box, ...]], ...]

    @property
    def is_drawn(self) -> bool:
        return self.id.startswith("D")


@dataclass(frozen=True)
class Offer:
    """What the AI is given. `unread`: the pages that speak of the job and did not fit; `blank`: those with no words, a scan; `priced`: those left out for a price."""
    lines: tuple[Line, ...] = ()
    unread: int = 0
    blank: int = 0
    priced: int = 0
    titled_new: frozenset[Page] = frozenset()          # the drawings with a title of a new plan, elevation or section on them
    new_floor: frozenset[Page] = frozenset()           # those of them where it is a floor plan
    drawn: tuple[Page, ...] = ()          # the drawings with a title of any plan, elevation or section on them, in their order


def sentences(texts: Sequence[Text]) -> list[Text]:
    out = []
    for t in texts:
        left = list(t.each)
        for s in filter(None, END.split(t.words)):
            n = len(s.split())
            out.append(Text(s, tuple(left[:n])))
            left = left[n:]
    return out


def _titles(t: Text, of_kind: str) -> list[str]:
    """Its lines that are the title of a plan, elevation or section, a new one (`new`) or any (`drawn`): the whole line is one, and starts with a capital. The name of a job, a note that points to another sheet, or the rest of a sentence, is none."""
    lines: dict[int, list[str]] = {}
    for word, (n, _) in zip(t.words.split(), t.each, strict=True):
        lines.setdefault(n, []).append(word)
    return [x for of in lines.values() if len(of) <= TITLE and of[0][0].isupper() and any(w.fullmatch(x := " ".join(of)) for w in WORDS[of_kind])]


def _drawn(pages: Sequence[Seen]) -> tuple[Page, ...]:
    return tuple(x.page for x in pages if x.is_drawing and any(_titles(t, "drawn") for t in x.texts))


def speaks(words: str, of: str) -> bool:
    return any(w.search(words) for w in WORDS[of])


def offer(every: Sequence[Seen]) -> Offer:
    pages = [x for x in every if not x.is_priced]
    papers = [x for x in pages if not x.is_drawing and any(speaks(t.words, "job") for t in x.texts)]
    nth = {id(x): sum(y.page.file == x.page.file for y in papers[:n]) for n, x in enumerate(papers)}
    kept, long = set(), 0
    for x in sorted(papers, key=lambda x: nth[id(x)]):        # the first such page of each file, then the second: what a job is stands at the front
        long += sum(len(t.words) for t in x.texts)
        if long > MOST_LETTERS:
            break
        kept.add(x.page)
    said = [(s.words, ((x.page, s.boxes),)) for x in papers if x.page in kept for s in sentences(x.texts)]
    drawn: dict[str, list] = {}
    for x in (x for x in pages if x.is_drawing):
        name = x.page.file.rsplit("/", 1)[-1].rsplit(".", 1)[0].replace("_", " ")
        for words, boxes in [*([(f"(its file is called) {name}", ())] if speaks(name, "old") else []), *((s.words, s.boxes) for s in sentences(x.texts) if speaks(s.words, "old") or speaks(s.words, "job"))]:
            drawn.setdefault(words, []).append((x.page, boxes))
    new = {x.page: titles for x in pages if x.is_drawing and (titles := [w for t in x.texts for w in _titles(t, "new")])}
    shown = list(drawn.items())[:MOST_DRAWN]
    return Offer((*(Line(f"S{n}", w, at) for n, (w, at) in enumerate(said, 1)), *(Line(f"D{n}", w, tuple(at)) for n, (w, at) in enumerate(shown, 1))),
                 len(papers) - len(kept) + len({p for _, at in list(drawn.items())[MOST_DRAWN:] for p, _ in at}), sum(not x.texts for x in pages), len(every) - len(pages),
                 frozenset(new), frozenset(p for p, titles in new.items() if any(speaks(w, "new floor") for w in titles)),
                 _drawn(pages))


def listed(lines: Sequence[Line]) -> str:
    """The numbered lines as the AI reads them: the papers page by page, in full, then the words on the drawings."""
    out, last = [], None
    for x in lines:
        page = x.at[0][0]
        if x.is_drawn:
            if last != "drawings":
                out, last = [*out, "", "== WORDS ON THE DRAWINGS"], "drawings"
        elif page != last:
            out, last = [*out, "", f"== PAPER: {page.file}, page {page.page}"], page
        out.append(f"{x.id} {x.words}")
    return "\n".join(out).strip() + "\n"


__all__ = ["Box", "Line", "Offer", "Seen", "Text", "listed", "offer", "sentences", "speaks"]
