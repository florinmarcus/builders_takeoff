"""The scale of one drawing on a sheet, proved on its own lines before it is used. Plain code, no AI.
Design: architecture/design/bim-reader-job.md, "The scale of every drawing".

What is printed, and what the settings say, are voices. A strong witness (printed dimensions, a scale bar) picks among them or speaks against
them; a weak one (door leaves, the size of a house) only rules out a scale that no person gave. A person's answer is used with what speaks
against it written beside it; where that is strong, only after they were asked once more (`sure`).
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, replace
from functools import cache
from itertools import pairwise
from pathlib import Path
from statistics import median

from bim.reader.job.extent import extent
from bim.reader.job.level_finders.dimensions import (
    DimensionMark,
    dimension_marks,
    ends_and_lines,
)
from bim.reader.job.level_finders.numbers import length_in, rounding, size_in
from bim.reader.job.level_finders.runs import ACROSS, UP
from bim.reader.job.level_sheet import Box, LevelSheet, TextItem, read_level_sheet
from bim.reader.scale import (
    SCALES,
    Printed,
    on_paper,
    paper_name,
    paper_sizes,
    printed_scales,
    standard,
)
from bim.reader.sheet_vectors import SheetVectors

SAME = 0.015                            # two scales this near are one; the usual ones lie 20% apart or more
AGREE, AGREE_MM = 0.01, 0.15            # a dimension fits a scale by this share of its line, or this much paper
PAIR, PAIR_M, PAIR_MM = 2, 2.0, 20.0     # so many lengths pick among the printed scales alone, each this long in the building and on paper,
BESIDE_MM = 15.0                         # and in the drawing's box or this near it
MARKS, AHEAD = 3, 2.0                   # so many dimensions of two lengths or more, and so many times the next scale's
HEAD_MM = 5.0                           # an arrow head may hide this much of a dimension's line, the same on every one
ROUND_MM = 30.0                         # a drawing's dimensions and title stand this near its box
BAR = 3                                 # numbers on a scale bar, from 0
BAR_MM = 15.0
BAR_OFF, BAR_OFF_MM = 0.02, 1.0         # a number stands this near its place on the bar: its middle is not its mark
BAR_NEAR = 0.035                        # and the bar this near a usual scale
PASTED = 0.5                            # pictures over this share of a drawing, holding more of its marks than its lines do: a pasted picture
LEAF_M = (0.6, 1.0)                     # a door leaf, a person's width
LEAVES, LEAF_TIMES = 3, 3               # so many leaves at half or twice the scale, and so many times those at it, rule it out
HOUSE_M = (3.0, 60.0)                   # the longest side of a floor, a roof, a section or an elevation
HIGH_M = 20.0                           # a section or an elevation, its ground and its dimensions with it, is no higher
BAR_ONLY = "by the bar only"
FLOOR, ROOF, UPRIGHT = "floor plan", "roof plan", ("section", "elevation")


@dataclass(frozen=True)
class Proof:
    """What the drawing's own lines say: `scale` None where no strong witness speaks. `long`, `high`: its longest side and its height, paper mm."""
    scale: float | None = None
    by: str = ""
    sure: bool = True                   # by dimensions; a bar may belong to another drawing
    own: bool = True                    # the witness stands in the drawing or just under it; a title block's bar does not
    pasted: bool = False                # the drawing is a picture: no line of its own to prove it by
    against: str = ""                   # two strong witnesses that do not agree, and
    either: tuple[float, ...] = ()      # the scale each of them gives
    long: float | None = None
    high: float | None = None
    leaves: Callable[[float], int] = lambda scale: 0                  # the door leaves of a person's width, were this the scale
    two: str = ""                       # two drawings of two scales stand here: the scales, by two long dimensions each
    far: float | None = None            # what a bar away from the drawing says on a sheet of several scales: no proof, only a doubt beside a person's answer
    person: float | None = None         # the scale a person gave: doors are a doubt beside it, never against it

    def denies(self, scale: float) -> str:
        """Why the drawing cannot be at this scale, or nothing. A person's scale is denied by a size no house has, never by its doors."""
        return self._size(scale) if self.person and _same(scale, self.person) else self.doubts(scale)

    def doubts(self, scale: float) -> str:
        """What a house's size and its doors say against this scale, whoever gave it."""
        return self._size(scale) or self._doors(scale)

    def far_says(self, scale: float) -> str:
        return f"a scale bar away from the drawing says 1:{self.far:g}" if self.far and not _same(scale, self.far) else ""

    def _size(self, scale: float) -> str:
        if self.long is not None and not HOUSE_M[0] <= self.long * scale / 1000 <= HOUSE_M[1]:
            return f"at 1:{scale:g} it would be {self.long * scale / 1000:.1f} m long"
        if self.high is not None and self.high * scale / 1000 > HIGH_M:
            return f"at 1:{scale:g} it would be {self.high * scale / 1000:.1f} m high"
        return ""

    def _doors(self, scale: float) -> str:
        for other, words in ((scale / 2, "twice"), (scale * 2, "half")):
            if (n := self.leaves(other)) >= max(LEAVES, LEAF_TIMES * self.leaves(scale)):
                return f"at 1:{scale:g} its {n} doors would be {words} as wide as a door"
        return ""


@dataclass(frozen=True)
class DrawingScale:
    """`scale` None: `how` is the question. In `how`, words after "; " are what a person must know of a scale that is used."""
    scale: float | None
    how: str
    known: str                          # checked, by the bar only, stated, given, none: the design page's table
    printed: tuple[Printed, ...] = ()
    looked: Box | None = None           # the box that was looked at for it, paper mm: the one drawn, or the drawing's own extent


def drawing_scale(pdf: Path | str, page: int = 0, box: Box | None = None, told: float | None = None, pick: str | None = None,
                  kind: str = FLOOR, sure: bool = False) -> DrawingScale:
    """The scale of the drawing in `box` (paper mm, the page as displayed; None: the page holds one drawing). `told`: the scale the settings give.
    `pick`: the id of the printed scale somebody says is this drawing's. `kind`: what it is, as the drawing list says; doors and a house's size speak by it.
    `sure`: a person has seen what speaks against the scale they gave, and stays with it.
    Where the lines in `box` do not prove a scale, the drawing's own extent is looked at in its place (`looked`)."""
    sheet = read_level_sheet(Path(pdf), page, None, None, "")
    printed = printed_scales(_lines(sheet.texts))
    papers = paper_sizes([t.text for t in sheet.texts])
    may_be = {at for p in printed for at in _Voice(p, papers, sheet.box[2:]).may_be()}

    leaves = _leaves(pdf, page, box) if kind == FLOOR else None

    def prove(at: Box | None, drawn: Box | None = None) -> Proof:
        return proof_of(sheet, at, len({p.scale for p in printed}) > 1, leaves, kind, may_be, drawn)

    proof, looked = prove(box), box
    two = _two_titles(sheet, box, printed, papers) or proof.two if box else ""
    if box and not two and not (proof.against or proof.scale and proof.own) and (whole := extent(pdf, page, box)) != box:
        wide = prove(whole, box)
        two = _two_titles(sheet, whole, printed, papers) or wide.two
        if not two or not (told or pick):                     # a person has said which of the two it is: their own box is the drawing
            proof, looked = wide, whole
    if two and not (told or pick):
        return DrawingScale(None, f"The box, or what is drawn close to it, holds drawings of two scales: {two}. The sheet prints {_listed(printed)}. "
                            "Which one is this drawing's? Give its id as \"scale_id\" in the settings", "none", tuple(printed), looked)
    if (proof.scale is None or not proof.sure) and not proof.against and _pasted(pdf, page, looked or sheet.box):
        proof = Proof(pasted=True)                            # its few lines are not the drawing: neither its size nor its doors
    return replace(decide(printed, papers, sheet.box[2:], proof, looked, told, pick, sure), looked=looked)


def proved(vec: SheetVectors, pdf: Path | str, page: int = 0) -> SheetVectors:
    """The page's vectors with its scale: for a page read whole, as one drawing."""
    got = drawing_scale(pdf, page)
    return replace(vec, scale=(got.scale, got.how))


# ---- the decision ----------------------------------------------------------------------------------------------------------------------------

def decide(printed: Sequence[Printed], papers: Sequence[str], page_mm: tuple[float, float], proof: Proof, box: Box | None = None,
           told: float | None = None, pick: str | None = None, sure: bool = False) -> DrawingScale:
    """One drawing's scale from every voice, or one question. A person's answer (`told`, `pick`) wins over the doors; what else speaks against
    it, a size no house has with it, is asked once more, and `sure` ends that."""
    person = told or next((_picked(_Voice(p, papers, page_mm), proof) for p in printed if p.id == pick), None)
    if not person:
        return _weigh(printed, papers, page_mm, proof, box, told, pick)
    proof = replace(proof, person=person)
    got = _weigh(printed, papers, page_mm, proof, box, told, pick)
    doubt = "; but ".join(d for d in ("" if proof.scale and proof.sure and _same(proof.scale, person) else proof.doubts(person), proof.far_says(person)) if d)
    if got.scale is not None:
        by = "" if got.known != "stated" else f"{pick} picked in the settings, " if pick else "given by the settings, " if doubt else ""
        return replace(got, how=by + got.how + (f"; but {doubt}" if doubt else ""), known="given" if by else got.known)
    if not sure:
        return replace(got, how=f'{got.how} If you are sure of 1:{person:g}, add "scale_sure": true to the settings')
    voices = [_Voice(p, papers, page_mm) for p in printed]
    against = [proof.against, f"{proof.by} {'say' if proof.sure else 'says'} 1:{proof.scale:g}" if proof.scale else "", f"the sheet has {_said(voices)}" if voices else "",
               *dict.fromkeys(v.other for v in voices), doubt]
    return DrawingScale(int(person) if person == int(person) else person, "given by a person who is sure, not checked; " + "; ".join(a for a in against if a), "given", tuple(printed))


def _picked(voice: _Voice, proof: Proof) -> float | None:
    """What a picked id says here: a person picks the words, not a number, so a strong witness says which paper they hold for."""
    strong = (proof.scale, *proof.either)
    return next((at for at in sorted(voice.may_be()) if any(s and _same(at, s) for s in strong)), voice.here)


def _weigh(printed, papers, page_mm, proof, box, told, pick) -> DrawingScale:
    def answer(scale, how, known):
        return DrawingScale(int(scale) if scale and scale == int(scale) else scale, how, known, tuple(printed))

    if pick is not None and pick not in {p.id for p in printed}:
        return answer(None, f"The settings pick scale {pick}, and the sheet prints {_listed(printed)}. Which one is it?", "none")
    own = [p for p in printed if p.id == pick] if pick else _own(printed, box)
    voices = [_Voice(p, papers, page_mm) for p in own or printed]
    if proof.against:
        if proof.person and any(_same(proof.person, s) for s in proof.either) and not proof.denies(proof.person):
            return answer(proof.person, f"given by the settings; the drawing does not agree with itself, not checked: {proof.against}", "given")
        return answer(None, f"The drawing does not agree with itself: {proof.against}. What is its scale? Give it as \"scale\" in the settings", "none")
    if proof.pasted and (box or told):                        # a page read whole may be a scan, its words and its walls one picture
        return answer(*_pasted_in(voices, told or proof.person))
    if proof.scale is not None:
        return answer(*_proved(voices, bool(own), printed, proof, told))
    return answer(*_not_proved(voices, printed, papers, proof, told, box is None))


class _Voice:
    """A printed scale on this page: `here` is what it is on this page's paper, None where that cannot be worked out."""

    def __init__(self, p: Printed, papers: Sequence[str], page_mm: tuple[float, float]) -> None:
        paper = p.paper or (papers[0] if len(papers) == 1 else None)
        self.raw, self.paper, self.sized = p.scale, paper, paper is not None
        self.here = on_paper(p.scale, paper, page_mm) if paper else float(p.scale)
        self.other = f"the scale is printed for {paper} paper, and this page is {paper_name(page_mm)}" if self.here != p.scale else ""

    def may_be(self) -> set[float]:
        return {float(self.raw)} | ({float(self.here)} if self.here else set())


def _pasted_in(voices, told) -> tuple[float | None, str, str]:
    """A picture may stand at any scale on its sheet: only somebody who measured it can say."""
    said = _said(voices) if voices else "no scale printed"
    if not told:
        return None, f"The drawing is a pasted picture, and may stand at another scale than its sheet's: {said}. What is its scale? Give it as \"scale\" in the settings", "none"
    return told, f"given by the settings; a pasted picture, not checked by any dimension; {said}", "given"


def _proved(voices, own, printed, proof, told) -> tuple[float | None, str, str]:
    s, said, told = proof.scale, _said(voices), told or proof.person
    if not proof.sure and (why := proof.denies(s)):           # a bar may be the title block's, and the drawing at another scale
        if told and not proof.doubts(told):
            return told, f"given by the settings; {proof.by} says 1:{s:g}, but {why}; not checked by any dimension", "given"
        return None, f"{proof.by} says 1:{s:g}, but {why}. What is the drawing's scale? Give it as \"scale\" in the settings", "none"
    say = "says" if not proof.sure else "say"
    known, checked = ("checked", f"checked: 1:{s:g} by {proof.by}") if proof.own else (BAR_ONLY, f"1:{s:g} by {proof.by}")
    lone = "" if proof.own else "; by the scale bar only: it stands away from the drawing, not checked by any dimension"
    if told and not _same(told, s):
        if not proof.sure and not proof.denies(told) and (any(_same(told, at) for v in voices for at in v.may_be()) or not voices and not proof.own):
            return told, f"given by the settings; a scale bar {'by' if proof.own else 'away from'} the drawing says 1:{s:g}, not checked by any dimension" + (f"; the sheet has {said}" if voices else ""), "given"
        return None, f"The settings say 1:{told:g}, and {proof.by} {say} 1:{s:g}. Which one is it?", "none"
    for v in voices:
        for at in sorted(v.may_be()):
            if _same(at, s):
                other = f"; {v.other}" if at != v.raw else ""
                return at, f"printed 1:{v.raw}, {checked}{other}{lone}", known
    if told:
        return told, f"given by the settings, {checked}" + (f"; the sheet has {said}" if voices else "") + lone, known
    if voices:
        return None, f"{'The drawing' if own else 'The sheet'} has {said}, but {proof.by} {say} 1:{s:g}. Which one is it? Give it as \"scale\" in the settings", "none"
    if standard(s, SAME):
        return s, f"no scale printed, 1:{s:g} by {proof.by}{lone}", known
    return None, f"No scale is printed, and {proof.by} {say} 1:{s:g}, which is no usual scale. Is it? Then give \"scale\": {s:g} in the settings", "none"


def _not_proved(voices, printed, papers, proof, told, whole) -> tuple[float | None, str, str]:
    here = {}                                                 # each scale it could be: the voice
    for v in sorted(voices, key=lambda v: v.other != ""):     # the one printed for this paper first
        here.setdefault(v.here, v)
    said = _said(voices)
    if told:
        if why := proof.denies(told):
            return None, f"The settings say 1:{told:g}, but {why}. What is its scale?", "none"
        if not voices:
            return told, "given by the settings; no scale printed, not checked: no printed dimension or scale bar", "given"
        for s, v in here.items():
            if s is None or _same(s, told):
                if not v.other and len(here) == 1:
                    break                                     # the settings only say again what is printed
                return told, f"{said}; measured at 1:{told:g} by the settings, not checked by any dimension" + (f": {v.other}" if v.other else ""), "given"
        else:
            if all(proof.denies(s) for s in here) and not proof.doubts(told):
                return told, f"given by the settings, not checked by any dimension; {said}, but {proof.denies(next(iter(here)))}", "given"
            why = "".join(f" ({v.other}; that makes it 1:{s:g})" for s, v in here.items() if v.other)
            return None, f"The settings say 1:{told:g}, the sheet has {said}{why}. Which one is it?", "none"
    if not voices:
        return None, "no scale printed, and no dimension or scale bar to measure one by. Give it as \"scale\" in the settings", "none"
    if len(here) > 1:                                         # a weak witness never picks
        return None, f"several scales printed: {_listed(printed)}. Which one is this drawing's? Give its id as \"scale_id\" in the settings", "none"
    (scale, v), = here.items()
    if scale and (why := proof.denies(scale)):
        return None, f"The sheet has {said}, but {why}. What is its scale? Give it as \"scale\" in the settings", "none"
    if v.other:
        ask = f"That makes it 1:{scale:g}. Is it? Then give \"scale\": {scale:g} in the settings" if scale else "The page's own scale cannot be worked out. Give it as \"scale\" in the settings"
        return None, f"{said}: {v.other}. {ask}, or give the {v.paper} sheet.", "none"
    paper = "" if v.sized else f"; paper size not checked: {' and '.join(papers) or 'none'} printed"
    size = ", nor by the size of a house: the page is read whole" if whole else ""
    if proof.pasted:
        return scale, f"printed 1:{scale:g}{paper}; the drawing is a picture, not checked by any dimension or scale bar{size}", "stated"
    return scale, f"printed 1:{scale:g}{paper}; not checked by any dimension or scale bar{size}", "stated"


def _own(printed: Sequence[Printed], box: Box | None) -> list[Printed]:
    """The scales printed beside a title in the drawing's box, else just under it."""
    if box is None:
        return []
    x0, y0, x1, y1 = box
    printed = [p for p in printed if p.titled]
    inside = [p for p in printed if x0 <= p.at[0] <= x1 and y0 <= p.at[1] <= y1]
    return inside or [p for p in printed if x0 <= p.at[0] <= x1 and y1 < p.at[1] <= y1 + ROUND_MM]


def _said(voices) -> str:
    return "printed " + " and ".join(dict.fromkeys(f"1:{v.raw}" + (f" @ {v.paper}" if v.sized else "") for v in voices))


def _listed(printed: Sequence[Printed]) -> str:
    return ", ".join(f"{p.id} {p} at {p.at[0]:.0f}, {p.at[1]:.0f} mm" for p in printed) or "none"


def _two_titles(sheet: LevelSheet, box: Box, printed: Sequence[Printed], papers: Sequence[str]) -> str:
    """The scales the titles in the box give, where they give two; or nothing."""
    titled = {_Voice(p, papers, sheet.box[2:]).here for p in printed if p.titled and box[0] <= p.at[0] <= box[2] and box[1] <= p.at[1] <= box[3]} - {None}
    return " and ".join(f"1:{s:g}" for s in sorted(titled)) + " by their titles" if len(titled) > 1 else ""


def _same(a: float, b: float) -> bool:
    return abs(a / b - 1) <= SAME


# ---- the witnesses ---------------------------------------------------------------------------------------------------------------------------

def proof_of(sheet: LevelSheet, box: Box | None, several: bool, leaves: Callable[[float], int] | None = None, kind: str = FLOOR,
             may_be: Collection[float] = (), drawn: Box | None = None) -> Proof:
    """What the drawing in `box` proves. `several`: the sheet prints more than one scale, so a bar away from the drawing says nothing of it.
    `may_be`: what the printed scales are on this page; two lengths may pick among them. `drawn`: the box a person drew,
    where `box` is the drawing's own extent: two lengths alone have to run beside it, one each way, as they may still be the next drawing's."""
    near = _cut_to(sheet, box) if box else sheet
    found, as_drawn = _lengths(near)
    dims = _most(found) or _most(as_drawn) or (_by_two(found, may_be, drawn) if several else None)     # its own first: those round it may be the next drawing's
    if dims is None and box and not drawn:
        dims = by_dimensions(_round(sheet, box, ROUND_MM), box) or (_by_two(_lengths(_round(sheet, box, BESIDE_MM))[0], may_be, box) if several else None)
    under = _cut_to(sheet, (*box[:3], box[3] + ROUND_MM)) if box else None
    bar = _one(scale_bars(under)) if under else None
    away = None if bar or dims else _one(scale_bars(sheet))
    away, far = (None, away) if several else (away, None)
    ends = [p for s in near.segments for p in (s.a, s.b)]
    wide, high = [max(p[i] for p in ends) - min(p[i] for p in ends) for i in (0, 1)] if box and ends else (None, None)
    weak = {"long": max(wide, high) if wide is not None and kind in (FLOOR, ROOF, *UPRIGHT) else None, "high": high if kind in UPRIGHT else None,
            "leaves": leaves or (lambda scale: 0), "far": far, "two": _two(found, may_be) if several else ""}
    if dims and bar and not _same(dims[0], bar):
        return Proof(against=f"{dims[1]} say 1:{dims[0]:g}, its scale bar says 1:{bar:g}", either=(dims[0], bar), **weak)
    if dims:
        return Proof(dims[0], dims[1] + (" and the scale bar" if bar else ""), **weak)
    return Proof(bar or away, "the scale bar" if bar or away else "", sure=False, own=bar is not None, **weak)


def _one(bars: Sequence[float]) -> float | None:
    return bars[0] if bars and all(_same(b, bars[0]) for b in bars) else None


def _pasted(pdf: Path | str, page: int, box: Box) -> bool:
    """The drawing in the box is a picture put on the sheet: pictures lie over most of it, and hold more of its marks than its lines do."""
    import pymupdf

    from bim.reader.not_supported import marks
    pg, mm = pymupdf.open(pdf)[page], 72 / 25.4
    on = [pymupdf.Rect(m["bbox"]) * pg.rotation_matrix / mm for m in pg.get_image_info()]
    n, (x0, y0, x1, y1) = 40, box                             # a scan may come in strips: count the spots of the box that a picture covers
    spots = [(x0 + (i + 0.5) * (x1 - x0) / n, y0 + (j + 0.5) * (y1 - y0) / n) for i in range(n) for j in range(n)] if on else []
    if sum(any(r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1 for r in on) for x, y in spots) <= PASTED * n * n:
        return False
    pictures, lines = marks(pdf, page, box)
    return pictures > lines


def by_dimensions(sheet: LevelSheet, box: Box | None = None) -> tuple[float, str] | None:
    """The scale at which most printed dimensions fit the lines they lie along, and how many. `box`: only those that run beside it.
    Measured between arrow heads first; where that proves nothing, along the lines as they are drawn."""
    found, as_drawn = _lengths(sheet)
    return _most(_beside(found, box)) or _most(_beside(as_drawn, box))


def _most(found: Sequence[tuple[int, DimensionMark]]) -> tuple[float, str] | None:
    marks = [m for _, m in found]
    read, rough = [(m.metres * 1000, m.hi - m.lo) for m in marks], [rounding(m.text.text) * 1000 for m in marks]
    votes = {r: [(v, n) for (v, n), off in zip(read, rough, strict=True) if abs(v / r - n) <= max(AGREE * n, AGREE_MM, off / r)]
             for r in {standard(v / n, SAME) or v / n for v, n in read}}
    if not votes:
        return None
    best = max(votes, key=lambda r: (len(votes[r]), standard(r, SAME) is not None, -r))
    short, less = _with_heads(read)
    if len(less) > len(votes[best]):
        return float(short), f"{len(less)} printed dimensions"
    rest = max((len(f) for r, f in votes.items() if abs(r / best - 1) > 3 * SAME), default=0)
    if len(votes[best]) < MARKS or len({v for v, _ in votes[best]}) < 2 or len(votes[best]) < AHEAD * rest:
        return None
    return standard(best, SAME) or round(median(v / n for v, n in votes[best]), 1), f"{len(votes[best])} printed dimensions"


def _by_two(found: Sequence[tuple[int, DimensionMark]], may_be: Collection[float], box: Box | None = None) -> tuple[float, str] | None:
    """The one printed scale that two long lengths agree on, where none speaks for another. `box`: only those that run beside it, and one must run
    each way, as they may be the next drawing's."""
    got = _pair(_beside(found, box), may_be, each_way=box is not None)
    return (got[0], f"{got[1]} printed dimensions alone") if got else None


def _two(found: Sequence[tuple[int, DimensionMark]], may_be: Collection[float]) -> str:
    """The printed scales that two long lengths each prove, where there are two such; or nothing. Short ones fit another scale by chance."""
    says: dict[float, set[float]] = {}
    for _, m in found:
        if _long(m) and len(fit := _fits(m, may_be)) == 1:
            says.setdefault(fit[0], set()).add(m.metres)
    several = sorted(s for s, lengths in says.items() if len(lengths) >= PAIR)
    return " and ".join(f"1:{s:g}" for s in several) + " by their dimensions" if len(several) > 1 else ""


def _round(sheet: LevelSheet, box: Box, by: float) -> LevelSheet:
    return _cut_to(sheet, (box[0] - by, box[1] - by, box[2] + by, box[3] + by))


def _pair(found: Sequence[tuple[int, DimensionMark]], may_be: Collection[float], each_way: bool) -> tuple[float, int] | None:
    """The printed scale the long lengths agree on, and how many. Any length, short ones too, that fits another one alone speaks against it."""
    says: dict[float, dict[float, int]] = {}                  # a printed scale: the long lengths that fit it alone, and the way each runs
    for axis, m in found:
        if len(fit := _fits(m, may_be)) == 1:
            says.setdefault(fit[0], {}).update({m.metres: axis} if _long(m) else {})
    if len(says) != 1:
        return None
    (s, agree), = says.items()
    return (s, len(agree)) if len(agree) >= PAIR and (not each_way or len(set(agree.values())) == 2) else None


def _fits(m: DimensionMark, may_be: Collection[float]) -> list[float]:
    """The scales at which this length is as long as its line."""
    v, n = m.metres * 1000, m.hi - m.lo
    return [s for s in may_be if abs(v / s - n) <= max(AGREE * n, AGREE_MM, rounding(m.text.text) * 1000 / s)]


def _long(m: DimensionMark) -> bool:
    return m.metres >= PAIR_M and m.hi - m.lo >= PAIR_MM


def _lengths(sheet: LevelSheet) -> tuple[list[tuple[int, DimensionMark]], list[tuple[int, DimensionMark]]]:
    """Every printed dimension with the way it runs: measured between arrow heads, and along the lines as they are drawn.
    A length to 0.1 m counts from `PAIR_M` on: a shorter one is too rough."""
    drawn = {axis: ends_and_lines(sheet, axis) for axis in (ACROSS, UP)} if any(length_in(t.text) for t in sheet.texts) else {}
    found, as_drawn = ([(axis, m) for axis in drawn for m in dimension_marks(sheet, axis, length_in, by_heads, drawn[axis])
                        if m.metres > 0 and (size_in(m.text.text) is not None or m.metres >= PAIR_M)] for by_heads in (True, False))
    return found, as_drawn


def _beside(found: Sequence[tuple[int, DimensionMark]], box: Box | None) -> list[tuple[int, DimensionMark]]:
    """Those that run beside the box; every one where there is none."""
    return [(axis, m) for axis, m in found if box is None or min(m.hi, box[axis + 2]) - max(m.lo, box[axis]) >= (m.hi - m.lo) / 2]


def _with_heads(read: Sequence[tuple[float, float]]) -> tuple[int, list[tuple[float, float]]]:
    """The usual scale at which most dimensions are short by one same piece, their arrow heads. At any other scale a longer one is short by more."""
    best: tuple[int, list[tuple[float, float]]] = (0, [])
    for s in sorted(SCALES):
        for v0, n0 in read:
            piece = v0 / s - n0
            if not AGREE_MM < piece <= HEAD_MM:
                continue
            fit = [(v, n) for v, n in read if abs(v / s - n - piece) <= AGREE_MM]
            if len(fit) > max(len(best[1]), MARKS, len(read) / 2) and max(n for _, n in fit) >= 1.4 * min(n for _, n in fit):
                best = s, fit
    return best


def scale_bars(sheet: LevelSheet) -> list[float]:
    """The scale of each bar: numbers in a row from 0, each as far along as it says."""
    rows: dict[int, list[tuple[float, float]]] = {}
    for t in sheet.texts:
        digits = t.text.lower().removesuffix("metres").removesuffix("mm").removesuffix("m").strip()
        if not t.turned and digits.replace(".", "", 1).isdecimal():
            rows.setdefault(round(t.centre[1]), []).append((t.centre[0], float(digits)))
    out = []
    for y, row in sorted(rows.items()):
        row = sorted(row + rows.get(y + 1, []))
        for i, (x0, zero) in enumerate(row):
            if zero == 0 and (ratio := _bar([(x - x0, v) for x, v in row[i + 1:]])):
                out.append(ratio)
    return out


def _bar(on: list[tuple[float, float]]) -> float | None:
    """The longest run of numbers that stand as far along as they say, and its scale."""
    for k in range(len(on), BAR - 2, -1):
        far, last = on[k - 1]
        if last == 0 or far < BAR_MM or any(abs(x - v * far / last) > max(BAR_OFF * far, BAR_OFF_MM) for x, v in on[:k]) or any(b[1] <= a[1] for a, b in pairwise(on[:k])):
            continue
        ratio = last * (1 if last >= 500 else 1000) / far
        return float(standard(ratio, BAR_NEAR) or round(ratio, 1)) if ratio >= 9 else None
    return None


def _cut_to(sheet: LevelSheet, box: Box) -> LevelSheet:
    """The sheet's lines, words and marks that stand in the box."""
    def inside(p, slack=0.5):
        return box[0] - slack <= p[0] <= box[2] + slack and box[1] - slack <= p[1] <= box[3] + slack
    return replace(sheet, box=box, texts=tuple(t for t in sheet.texts if inside(t.centre)), blobs=tuple(b for b in sheet.blobs if inside(b.tip)),
                   segments=tuple(s for s in sheet.segments if inside(s.a) and inside(s.b)))


def _lines(texts: Sequence[TextItem]) -> list[tuple[str, tuple[float, float]]]:
    """The sheet's lines of text, a line cut in pieces put together again: "1:" and "100 @ A3"."""
    out: list[tuple[str, tuple[float, float]]] = []
    for turned in (False, True):
        a, o = (1, 0) if turned else (0, 1)
        end = None
        for t in sorted((t for t in texts if t.turned == turned), key=lambda t: (round(t.centre[o]), t.box[a])):
            if end and abs(t.centre[o] - end.centre[o]) <= 0.3 * t.height and -0.5 * t.height <= t.box[a] - end.box[a + 2] <= t.height:
                out[-1] = f"{out[-1][0]} {t.text}", out[-1][1]
            else:
                out.append((t.text, t.centre))
            end = t
    return out


def _leaves(pdf: Path | str, page: int, box: Box | None) -> Callable[[float], int]:
    """How many door leaves of a person's width the drawing has, were it at a scale. The page's curves are read when first asked."""
    sheet: list = []

    @cache
    def leaves(scale: float) -> int:
        from bim.reader.job.door_sheet import read_door_sheet
        from bim.reader.job.doors import swings
        if not sheet:
            x0, y0, x1, y1 = box or (0, 0, float("inf"), float("inf"))
            whole = read_door_sheet(Path(pdf), page)
            sheet.append(replace(whole, drawn=tuple(s for s in whole.drawn if all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in s))))
        return sum(LEAF_M[0] <= s.radius <= LEAF_M[1] for s in swings(sheet[0].lines(scale)))
    return leaves


__all__ = ["DrawingScale", "Proof", "by_dimensions", "decide", "drawing_scale", "proof_of", "proved", "scale_bars"]
