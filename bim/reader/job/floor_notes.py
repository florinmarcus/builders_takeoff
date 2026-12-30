"""Printed notes that name building materials, cut into pieces with ids, and the layers made of them again (design:
architecture/design/build-ups.md). Code finds and copies; what a piece is, the AI says by id.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from bim.bimmodel.build_up_rules import SIZE_MM
from bim.bimmodel.elements import Basis, Layer, Value

WORDS: dict[str, list[str]] = {k: v for k, v in json.loads((Path(__file__).parent / "floor_words.json").read_text()).items() if k != "_doc"}
MATERIAL = {k: re.compile("|".join(rf"\b{re.escape(w)}" for w in v), re.IGNORECASE) for k, v in WORDS.items()}
GAP = 0.9                     # of a line's height: no more than this between two lines of a paragraph
PARAGRAPH = 2.0               # the same, between two paragraphs of one note, which start at one left edge
SAME_SIZE = 0.12              # two lines of a note are of one size, within this share
OVER = 0.5                    # and stand over one another by this share of the shorter
BULLET = re.compile(r"[·•\-–▪●*o]")
CUT = re.compile(r"(?<=[a-z)]\.)\s+(?=[A-Z\d])|(?<=;)\s*|\s+(?=\+)|(?<!^)(?<![xX×@/~<>-])(?<![xX×@~-]\s)(?<![\d.,/])(?=\b\d+(?:\.\d+)?\s*(?i:mm)\b)")
JOIN = re.compile(r"\s+(?=(?:(?:laid|fixed|screwed|bedded)\s+)?(?:on|onto|over|with|and|to receive)\s)|\s+(?=&\s)", re.IGNORECASE)
NOT_THICK = re.compile(r"\s*(?:thick\s+)?(?:(?:c/c|c/s|c\.c|crs|ctrs|centres|centers|wide|long|dia|diameter|laps?|lapped|upstands?|o/a)(?![a-z])|ø"
                       r"|high(?![a-z])(?!\s+(?:performance|density|strength|compressive|quality|grade|impact)\b)|(?:(?:dia\.?|diameter|heating|ufh|wet)\s+){0,3}pipes?\b)", re.IGNORECASE)
APART = re.compile(r"[,;()]|\.\s|\b(?:on|onto|to|of|in|into|over|under|above|below|between|by|with|within|and|or|for|from|at|than|where|if)\b", re.IGNORECASE)
BESIDE_WORDS = 6              # between a size and its material word: only words that describe it
PAIR = re.compile(r"(?:[x×]|\d\s*(?:mm)?\s*(?:-|–|/|&|and|to|or))\s*$", re.IGNORECASE)          # what stands before the second of a pair
SPACED = re.compile(r"(?:[@~]|\bat|\bevery|\blap(?:ped)?(?: by)?)\s*$", re.IGNORECASE)
AFTER = re.compile(r"\s*(?:[x×]|(?:-|–|/|&|and|to|or)\s*\d)", re.IGNORECASE)
LABEL_LINES = 5               # a longer one is a note of its own, not a label
PIECES = ("heading", "layer", "more", "other")


@dataclass(frozen=True)
class Line:
    """One printed line: mm on the page as displayed, y down. `size`: the height of its letters."""
    text: str
    box: tuple[float, float, float, float]
    size: float


@dataclass(frozen=True)
class Note:
    lines: tuple[Line, ...]

    @property
    def box(self) -> tuple[float, float, float, float]:
        b = [x.box for x in self.lines]
        return min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)

    @property
    def words(self) -> str:
        return " ".join(x.text for x in self.lines)

    @property
    def pieces(self) -> list[str]:
        return [q for x in self.lines for p in CUT.split(x.text) if p.strip() for q in _joined(p.strip())]


@dataclass(frozen=True)
class Printed:
    """One build-up as a note prints it: the words over it, and its layers in order."""
    heading: str
    layers: tuple[Layer, ...]


def _joined(words: str) -> list[str]:
    """Words that name two materials or more are cut before the word that joins them, where each side names one."""
    for m in JOIN.finditer(words):
        a, b = words[:m.start()], words[m.end():]
        if materials(a) and materials(b) - materials(a):
            return [a, *_joined(b)]
    return [words]


def materials(words: str) -> set[str]:
    return {k for k, r in MATERIAL.items() if r.search(words)}


def grouped(lines: Sequence[Line]) -> list[Note]:
    """Lines that stand close under one another, of one size, are one note. A bullet is no line."""
    rest = sorted((x for x in lines if not BULLET.fullmatch(x.text)), key=lambda x: (x.box[1], x.box[0]))
    groups: list[list[Line]] = []
    for x in rest:
        near = [(x.box[1] - g[-1].box[3], i) for i, g in enumerate(groups) if _under(g[-1], x)]
        if near:
            groups[min(near, key=lambda n: abs(n[0]))[1]].append(x)
        else:
            groups.append([x])
    return [Note(tuple(g)) for g in groups]


def _under(a: Line, b: Line) -> bool:
    if abs(a.size - b.size) > SAME_SIZE * max(a.size, b.size) or b.box[1] <= a.box[1] + 0.3 * a.size or b.box[1] - a.box[3] > GAP * a.size:
        return False
    over = min(a.box[2], b.box[2]) - max(a.box[0], b.box[0])
    return over >= OVER * min(a.box[2] - a.box[0], b.box[2] - b.box[0])


def notes(lines: Sequence[Line]) -> list[Note]:
    """The notes of a page to be asked about (`offered`)."""
    return [n for n in all_notes(lines) if offered(n)]


def offered(n: Note) -> bool:
    """Two known materials, or two sizes in mm. The word list only helps to offer a note: one it does not know is offered for its sizes, and the rest are counted (`unasked`)."""
    return len(materials(n.words)) >= 2 or len(SIZE_MM.findall(n.words)) >= 2


def unasked(n: Note) -> str | None:
    """How a note that is not offered is counted, None when it has no material and no size."""
    if offered(n):
        return None
    return "one known material" if materials(n.words) else "a size, no known material" if SIZE_MM.search(n.words) else None


def all_notes(lines: Sequence[Line]) -> list[Note]:
    """Every note of a page. Paragraphs in one column, a blank line between them, are one note."""
    out: list[Note] = []
    for n in sorted(grouped(lines), key=lambda n: (n.box[1], n.box[0])):
        home = next((i for i, o in enumerate(out) if _goes_on(o, n)), None)
        if home is None:
            out.append(n)
        else:
            out[home] = Note((*out[home].lines, *n.lines))
    return out


def _goes_on(a: Note, b: Note) -> bool:
    s = max(a.lines[-1].size, b.lines[0].size)
    return (abs(a.lines[-1].size - b.lines[0].size) <= SAME_SIZE * s and abs(a.box[0] - b.box[0]) <= s and 0 <= b.box[1] - a.box[3] <= PARAGRAPH * s)


def beside(note: Note, lines: Sequence[Line], most: int = 30, reach: float = 70.0) -> list[Note]:
    """The labels nearest over and round a note, not its own: one may name it, others may be layers printed apart from it."""
    x0, y0, x1, y1 = note.box
    labels = grouped([x for x in lines if x not in set(note.lines)])

    def off(x: Note) -> float:
        dx = max(x0 - x.box[2], x.box[0] - x1, 0)
        dy = max(y0 - x.box[3], x.box[1] - y1, 0)
        return (dx * dx + dy * dy) ** 0.5
    near = sorted((off(x), i) for i, x in enumerate(labels) if len(x.lines) <= LABEL_LINES and re.search(r"[A-Za-z]{3}", x.words))
    return [labels[i] for d, i in near[:most] if d <= reach]


def thickness(words: str) -> float | None:
    """The one plain size in mm that the words print, metres, where it stands beside a material word. None: no such size, or more than one."""
    found = _plain_sizes(words)
    return float(found[0][1]) / 1000 if len(found) == 1 and _beside(words, found[0]) else None


def size_apart(words: str) -> bool:
    """Whether the one plain size of a layer stands away from every material word: nobody knows what it is the size of."""
    found = _plain_sizes(words)
    return len(found) == 1 and not _beside(words, found[0])


def _beside(words: str, size: re.Match[str]) -> bool:
    for r in MATERIAL.values():
        for m in r.finditer(words):
            gap = words[size.end():m.start()] if m.start() >= size.end() else words[m.end():size.start()]
            if not APART.search(gap) and len(re.findall(r"[^\W\d_]{2,}", gap)) <= BESIDE_WORDS:
                return True
    return False


def _plain_sizes(words: str) -> list[re.Match[str]]:
    """The sizes in mm that may be a thickness; one of a pair or a range counts as two, so that none is taken."""
    found = []
    for m in SIZE_MM.finditer(words):
        before, after = words[:m.start()], words[m.end():]
        if NOT_THICK.match(after):
            continue                                              # a spacing, a width, a pipe: no thickness, and none lost
        if PAIR.search(before) or AFTER.match(after):
            return [m, m]                                         # one of a pair or a range
        if SPACED.search(before):
            continue
        if float(m[1]) > 0:
            found.append(m)
    return found


def printed(pieces: Mapping[str, str], said: Mapping[str, str]) -> list[Printed]:
    """The build-ups of one note, off what the AI says of each piece: a heading after a layer starts the next one."""
    out: list[Printed] = []
    heading: list[str] = []
    layers: list[list[str]] = []

    def close() -> None:
        if layers:
            out.append(Printed(" ".join(heading), tuple(layer(" ".join(x)) for x in layers)))
            heading.clear()
            layers.clear()
    last = ""
    for i, words in pieces.items():
        what = said[i]
        if what == "heading":
            close()
            heading.append(words)
        elif what == "layer":
            layers.append([words])
        elif what == "more" and last == "heading":
            heading.append(words)
            continue
        elif what == "more" and layers and last != "other":
            layers[-1].append(words)
        last = last if what == "more" else what
    close()
    return out


def refused(pieces: Mapping[str, str], said: Mapping[str, str]) -> str | None:
    """A piece cannot go on from nothing, nor from what is no layer and no heading."""
    order = [said[i] for i in pieces if i in said]
    ids = [i for i in pieces if i in said]
    if order and order[0] == "more":
        return f"{ids[0]} goes on from nothing"
    return next((f"{ids[n + 1]} goes on from {ids[n]}, which is 'other'" for n, (a, b) in enumerate(pairwise(order)) if (a, b) == ("other", "more")), None)


def layer(words: str) -> Layer:
    t = thickness(words)
    return Layer(words, None if t is None else Value(t, Basis.DIMENSIONED))
