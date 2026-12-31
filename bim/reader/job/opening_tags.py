"""The tags a plan prints, seen without a schedule, and which place each stands at. A printed word is part of one tag only; what does not fit is
said, never dropped (design: architecture/design/bim-reader-job.md, "Windows and outside doors").
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.reader.job.doors import Host
from bim.reader.job.openings import Place, beside

WORDS = json.loads((Path(__file__).parent / "opening_words.json").read_text(encoding="utf-8"))
MARK = re.compile(r"\d{0,2}[A-Z]{1,4}\d{1,3}[A-Z]?")          # its letters and numbers, the signs left out
PRINTED = re.compile(r"[A-Z0-9]+(?:[ ._/-]{1,3}[A-Z0-9]+)*")
GAP = 0.8                     # the parts of one tag on a line stand this near, in heights of its letters,
UNDER = 1.5                   # and one over the other this near
ALIKE = 1.5                   # in letters of nearly one height
REACH_M = 1.5                 # a tag stands this near the wall of its place
ALONG_M = 0.1                 # and beside it, or past its end by no more than this
OUT_M = 8.0                   # a tag on a dimension line stands straight out from its place, this far at most
ECHO_M = 0.5                  # a second print of a tag in line with its own place, or past its end by this, says the same
CLOSE_M = 0.2                 # two places nearly as near: whose tag it is is not told
NEAR_M = 0.6                  # a word about its status stands this near a tag


@dataclass(frozen=True)
class Printed:
    """A word of a page. `box`: x0, y0, x1, y1 as read, along its own line and down from it, paper mm: turned words can be compared too.
    `at`: its middle on the page as displayed. `way`: how it is turned, in quarters."""
    text: str
    box: tuple[float, float, float, float]
    at: Pt
    way: int = 0

    @property
    def high(self) -> float:
        return self.box[3] - self.box[1]


@dataclass(frozen=True)
class Tag:
    mark: str                             # as printed
    at: Pt

    @property
    def key(self) -> str:
        return key(self.mark)


@dataclass(frozen=True)
class Given:
    given: dict[str, str]                 # place: tag id
    doubts: dict[str, str]                # place: why it has none
    no_place: dict[str, str]              # tag id: why it stands at none
    far: dict[str, str] = field(default_factory=dict)            # place: why the tag it has may be another's
    again: dict[str, str] = field(default_factory=dict)          # tag id: the place whose tag it prints a second time


def key(mark: str) -> str:
    """Capital letters and digits. Q07 is Q-07; "1 Q-07" is not "Q-07"."""
    return re.sub(r"[^A-Z0-9]", "", mark.upper())


def _standing(words: Sequence[Printed]) -> tuple[Callable[[int], list[int]], Callable[[int], int | None]]:
    """Of a word: those near its line, and the one that follows on it."""
    rows: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, w in enumerate(words):
        rows[w.way, round(w.box[1] / 5)].append(i)

    def near(w: Printed) -> list[int]:
        r = round(w.box[1] / 5)
        return [i for d in (-1, 0, 1, 2) for i in rows.get((w.way, r + d), ())]

    def after(i: int) -> int | None:
        """The word that follows on the line."""
        w = words[i]
        here = [(words[j].box[0] - w.box[2], j) for j in near(w) if j != i and _alike(w, words[j]) and -0.3 * w.high <= words[j].box[0] - w.box[2] <= GAP * w.high
                and abs(words[j].box[1] + words[j].box[3] - w.box[1] - w.box[3]) < 0.6 * w.high]
        return min(here)[1] if here else None
    return near, after


def tags_on(words: Sequence[Printed]) -> list[Tag]:
    """Every code of letters and a number on the page: one word, up to three beside each other, or letters over a number. The longest first,
    and no word twice."""
    near, after = _standing(words)

    def below(i: int) -> int | None:
        w = words[i]
        here = [(words[j].box[1] - w.box[3], j) for j in near(w) if j != i and _alike(w, words[j]) and -0.5 * w.high <= words[j].box[1] - w.box[3] <= UNDER * w.high
                and abs(words[j].box[0] + words[j].box[2] - w.box[0] - w.box[2]) < w.high]
        return min(here)[1] if here else None
    ways: list[tuple[tuple[int, ...], str]] = []
    for i in range(len(words)):
        line = [i]
        while len(line) < 3 and (n := after(line[-1])) is not None and n not in line:
            line.append(n)
        for n in range(1, len(line) + 1):
            parts = [words[j].text.strip("()[],:;") for j in line[:n]]
            if _parts(parts):
                ways.append((tuple(line[:n]), " ".join(parts)))
        if re.fullmatch(r"\d{0,2}[A-Z]{1,4}[.-]?", words[i].text) and (j := below(i)) is not None and re.fullmatch(r"\d{1,3}[A-Z]?", words[j].text):
            ways.append(((i, j), f"{words[i].text} {words[j].text}"))
    used: set[int] = set()
    out = []
    for ids, mark in sorted(ways, key=lambda w: (-len(w[0]), w[0])):
        if not used & set(ids):
            used |= set(ids)
            at = [words[i].at for i in ids]
            out.append((ids[0], Tag(mark, (sum(p[0] for p in at) / len(at), sum(p[1] for p in at) / len(at)))))
    return [t for _, t in sorted(out, key=lambda x: x[0])]


def _parts(parts: Sequence[str]) -> bool:
    """They make one tag: a figure, letters, a number, parted only where letters and figures meet."""
    text = " ".join(parts)
    if not PRINTED.fullmatch(text) or not MARK.fullmatch(key(text)):
        return False
    return all(a[-1:].isdigit() != b[:1].isdigit() for a, b in pairwise(parts)) and (len(parts) == 1 or parts[-1][-1:].isdigit())


def _alike(a: Printed, b: Printed) -> bool:
    return a.high / ALIKE <= b.high <= a.high * ALIKE


def apart(made: Sequence[tuple[str, tuple[str, ...], Place]], at: Mapping[str, Place], tags: Mapping[str, Tag], walls: Mapping[str, Host]) -> list[tuple[str, tuple[str, ...], Place]]:
    """The openings, each cut at its slivers when every stretch between them has a tag of its own beside it: then the slivers are piers. With fewer tags it
    stays one: a door's leaves have one tag between them."""
    out = []
    for kind, ids, p in made:
        runs: list[list[str]] = []                                  # stretches with no sliver between them
        for i in ids:
            if runs and at[i].start - at[runs[-1][-1]].end < 1e-6:
                runs[-1].append(i)
            else:
                runs.append([i])
        spans = [Place(p.wall, at[r[0]].start, at[r[-1]].end) for r in runs]
        near = [[n for n, s in enumerate(spans) if (d := beside(t.at, walls[p.wall], s))[0] <= ALONG_M and d[1] <= REACH_M] for t in tags.values()]
        if len(runs) > 1 and {x[0] for x in near if len(x) == 1} == set(range(len(runs))):
            out += [(kind, tuple(r), s) for r, s in zip(runs, spans, strict=True)]
        else:
            out.append((kind, ids, p))
    return out


def give(tags: Mapping[str, Tag], stand: Mapping[str, Place], walls: Mapping[str, Host]) -> Given:
    """Each place's tag. First the tags beside a place, each to the nearest; then, for a place with none, a tag at no place that stands straight
    out from it and from no nearer place: that one may be another opening's, in a wall not held, so it is said. A second print of a tag, in line with its place, is no second opening."""
    def seen(t: Tag, within: float, along: float) -> list[tuple[float, str]]:
        """The places this tag is beside, nearest first."""
        far = [(*beside(t.at, walls[p.wall], p), i) for i, p in stand.items()]
        return sorted((off, i) for past, off, i in far if past <= along and off <= within)
    at: dict[str, list[str]] = defaultdict(list)
    doubts: dict[str, str] = {}
    left: dict[str, str] = {}
    between: set[str] = set()                                       # as near to two places: given to neither
    for n, t in tags.items():
        near = seen(t, REACH_M, ALONG_M)
        if not near:
            left[n] = "no opening was found where it stands"
        elif len(near) > 1 and near[1][0] - near[0][0] < CLOSE_M:
            left[n] = "it stands as near to two openings"
            between.add(n)
            for _, i in near[:2]:
                doubts[i] = f"tag {t.mark} stands as near to another opening"
        else:
            at[near[0][1]].append(n)
    given: dict[str, str] = {}
    for i, here in at.items():
        marks = {tags[n].key: n for n in reversed(here)}
        if len(marks) == 1:
            given[i] = here[0]
            doubts.pop(i, None)
        else:
            doubts[i] = f"tags {' and '.join(sorted(tags[n].mark for n in marks.values()))} both stand at it"
            left |= {n: "another tag stands at the same opening" for n in here}
    def held() -> set[str]:
        return {tags[n].key for n in given.values()}
    out: dict[str, list[str]] = defaultdict(list)
    far: dict[str, str] = {}
    for n in left:
        if n not in between and tags[n].key not in held() and (line := seen(tags[n], OUT_M, 0.0)) and line[0][1] not in given and line[0][1] not in at:
            out[line[0][1]].append(n)
    for i, here in out.items():
        if len({tags[n].key for n in here}) == 1:
            given[i] = here[0]
            far[i] = f"tag {tags[here[0]].mark} stands more than {REACH_M} m out: is it this opening's, or one's across from it?"
            del left[here[0]]
            doubts.pop(i, None)
    again: dict[str, str] = {}
    for n in list(left):
        for i, m in given.items():
            w = walls[stand[i].wall]
            past, off = beside(tags[n].at, w, stand[i])
            if tags[m].key == tags[n].key and past <= ECHO_M and off <= OUT_M and _side(tags[n].at, w) == _side(tags[m].at, w):
                again[n] = i
                del left[n]
                break
    return Given(given, {i: w for i, w in doubts.items() if i not in given}, left, far, again)


def _side(p: Pt, w: Host) -> int:
    """Which side of the wall a point stands on: 1 or -1, 0 in its body."""
    (a, b), n = w.axis, g.length(w.axis)
    off = g.cross(g.sub(b, a), g.sub(p, a)) / n
    return 0 if abs(off) <= g.distance_to_line(w.face_a[0], w.face_b) / 2 else 1 if off > 0 else -1


def status_words(words: Sequence[Printed]) -> list[tuple[str, Pt]]:
    """The words about status a page prints, those that stand together read together ("blocked up"), on one line or over its end. Each phrase as printed,
    at the middle of each of its words."""
    near, after = _standing(words)
    follows = {i: after(i) for i in range(len(words))}
    firsts = sorted(set(follows) - set(follows.values()))
    lines: dict[int, list[int]] = {}
    for i in firsts:
        line = [i]
        while (n := follows[line[-1]]) is not None and n not in line:
            line.append(n)
        lines[i] = line

    def under(i: int) -> list[int]:
        """The line right under the one that starts with this word."""
        a, end = words[i], words[lines[i][-1]].box[2]
        here = [(words[j].box[1] - a.box[3], j) for j in near(a) if j != i and j in lines and _alike(a, words[j]) and -0.5 * a.high <= words[j].box[1] - a.box[3] <= UNDER * a.high
                and words[j].box[0] < end and words[lines[j][-1]].box[2] > a.box[0]]
        return lines[min(here)[1]] if here else []
    seen: dict[tuple[int, ...], None] = {}
    for i, line in lines.items():
        for ids in (line, [*line, *under(i)]):
            text, of = "", []                                       # the letters, and whose word each is
            for j in ids:
                part = _flat(words[j].text) + " "
                text, of = text + part, [*of, *[j] * len(part)]
            seen |= {tuple(dict.fromkeys(of[m.start():m.end()])): None for w in WORDS["status"] for m in re.finditer(w, text)}
    return [(" ".join(words[j].text for j in ids), words[i].at) for ids in seen for i in ids]


def status_of(at: Pt, words: Sequence[tuple[str, Pt]]) -> str:
    """The words about its status printed by a tag or in an opening; "" for none. Places in metres."""
    return "; ".join(dict.fromkeys(t for t, p in words if status_in(t) and abs(p[0] - at[0]) <= NEAR_M and abs(p[1] - at[1]) <= NEAR_M))


def status_in(text: str) -> bool:
    return any(re.search(w, _flat(text)) for w in WORDS["status"])


def _flat(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def on_two_storeys(storeys: Mapping[str, Sequence[str]]) -> dict[str, list[str]]:
    """The marks given to openings on more than one storey's plan, by their key, with the storeys."""
    out: dict[str, list[str]] = defaultdict(list)
    for name, marks in storeys.items():
        for k in {key(m) for m in marks}:
            out[k].append(name)
    return {k: v for k, v in sorted(out.items()) if len(v) > 1}


def on_no_plan(unseen: Iterable[Sequence[str]], seen: Iterable[Sequence[str]]) -> list[str]:
    """The marks of the schedule's rows that no storey's plan shows, as printed. Storey by storey: the rows it did not see, and the marks it saw."""
    here = {key(m) for marks in seen for m in marks}
    out: dict[str, str] = {}
    for marks in unseen:
        for m in marks:
            if key(m) not in here:
                out.setdefault(key(m), m)
    return sorted(out.values())


__all__ = ["WORDS", "Given", "Printed", "Tag", "apart", "give", "key", "on_no_plan", "on_two_storeys", "status_in", "status_of", "status_words", "tags_on"]
