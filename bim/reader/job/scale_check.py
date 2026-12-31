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
from typing import TYPE_CHECKING

from bim.reader.job.extent import extent, groups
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

if TYPE_CHECKING:
    from bim.reader.job.doors import Line, Pt, Swing

SAME = 0.01                             # two scales this near are one: a sheet 1.3% off its printed scale is 2.6% wrong in m2
APART = 0.045                           # and dimensions that say one this far off speak for another; the usual ones lie 20% apart or more
NEAR = 0.015                            # lengths this near a usual scale are tried at it too
SHRUNK = 0.10                           # a sheet printed or saved a little off its scale: up to this much
AGREE, AGREE_MM = 0.01, 0.15            # a dimension fits a scale by this share of its line, or this much paper
PAIR, PAIR_M, PAIR_MM = 2, 2.0, 20.0     # so many lengths pick among the printed scales alone, each this long in the building and on paper,
BESIDE_MM = 15.0                         # and in the drawing's box or this near it
MARKS, AHEAD = 3, 2.0                   # so many dimensions of two lengths or more, and so many times the next scale's
MANY, SIZES, MOST, CLOSE = 8, 4, 0.8, 0.05                               # so many lengths, of so many sizes, this part of all those read, this near the printed scale: used as measured
HEAD_MM = 5.0                           # an arrow head may hide this much of a dimension's line, the same on every one
ROUND_MM = 30.0                         # a drawing's dimensions and title stand this near its box
BAR = 3                                 # numbers on a scale bar, from 0
BAR_MM = 15.0
BAR_OFF, BAR_OFF_MM = 0.02, 1.0         # a number stands this near its place on the bar: its middle is not its mark
BAR_NEAR = 0.035                        # and the bar, read by those middles, this near a usual scale
BAR_BY_MM, BAR_DEEP_MM = 5.0, 10.0      # a bar's drawn marks stand this near its numbers, and are no taller
BAR_ONE_MM = 0.4                        # the two sides of a thin mark are one mark
PASTED = 0.5                            # pictures over this share of a drawing, holding more of its marks than its lines do: a pasted picture
LEAF_M = (0.6, 1.0)                     # a door leaf, a person's width
GOES_ON = (0.06, 0.1, 0.15)             # a round corner's sides run on from both ends of its curve, looked at these parts of its radius away,
NEAR_IT = 0.03                          # with ink this near; a door's leaf is not so thick
LEAF_OFF = 0.15                         # a leaf runs from the hinge to an end of the curve, each end this part of the radius off
LEAVES, LEAF_TIMES = 3, 3               # so many leaves at half or twice the scale, and so many times those at it, rule it out
HOUSE_M = (3.0, 60.0)                   # the longest side of a floor, a roof, a section or an elevation
HIGH_M = 20.0                           # a section or an elevation, its ground and its dimensions with it, is no higher
BAR_ONLY = "by the bar only"
NOT_PROVED = "nothing in the drawing proves it, neither its printed lengths nor a scale bar measured on its marks"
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
    leaves: Callable[[float], tuple[int, int]] = lambda scale: (0, 0)  # the door leaves of a person's width, were this the scale; and with them the round corners as big
    two: str = ""                       # two drawings of two scales stand here: the scales, by two long dimensions each
    far: float | None = None            # what a bar away from the drawing says on a sheet of several scales: no proof, only a doubt beside a person's answer
    person: float | None = None         # the scale a person gave: doors are a doubt beside it, never against it
    exact: bool = True                  # measured on drawn marks; a bar read by the middles of its numbers is not
    off: tuple[float, str] | None = None                              # the sheet is a little off the scales it prints: this many times, and what says so
    many: int = 0                       # so many of the drawing's own lengths agree on `scale` that it is used though the sheet prints another near it
    beside: bool = False                # the lengths that say `scale` stand round the box, not in it: they may be the next drawing's
    lengths: tuple[DimensionMark, ...] = ()                           # those in the box or the drawing's own extent; one may stand here twice, as measured in each

    def denies(self, scale: float) -> str:
        """Why the drawing cannot be at this scale, or nothing. A person's scale is denied by a size no house has, never by its doors."""
        return self._size(scale) if self.person and _same(scale, self.person) else self.doubts(scale)

    def doubts(self, scale: float) -> str:
        """What a house's size and its doors say against this scale, whoever gave it."""
        return self._size(scale) or self._doors(scale)

    def far_says(self, scale: float) -> str:
        return f"a scale bar away from the drawing says 1:{self.far:g}" if self.far and not _same(scale, self.far) else ""

    def true(self, scale: float) -> float:
        """What a scale the sheet prints is on it, by its dimensions."""
        return round(scale * self.off[0], 1) if self.off else scale

    def fit_only(self, scale: float, other: float) -> str:
        """Which of the drawing's own lengths fit this scale and not the other one."""
        fit = [*{m.text.id: m.text.text for m in self.lengths if _fits(m, [scale]) and not _fits(m, [other])}.values()]
        return f"{len(fit)} of this drawing's own {'fits' if len(fit) == 1 else 'fit'} 1:{scale:g} ({', '.join(fit[:3])})" if fit else ""

    def off_says(self, scale: float) -> str:
        """What the rest of the sheet says against a scale it prints, and which of the drawing's own lengths speak for that scale: too few to prove it."""
        if not self.off:
            return ""
        mine = self.fit_only(scale, self.true(scale))
        return f"{self.off[1]} 1:{self.true(scale):g}, not 1:{scale:g}{', though ' * bool(mine)}{mine}"

    def _size(self, scale: float) -> str:
        if self.long is not None and not HOUSE_M[0] <= self.long * scale / 1000 <= HOUSE_M[1]:
            return f"at 1:{scale:g} it would be {self.long * scale / 1000:.1f} m long"
        if self.high is not None and self.high * scale / 1000 > HIGH_M:
            return f"at 1:{scale:g} it would be {self.high * scale / 1000:.1f} m high"
        return ""

    def _doors(self, scale: float) -> str:
        """What the doors say; and round furniture, which tells no scale, but takes no doubt away either where nothing proves this one."""
        for some in (0, 1) if not (self.scale and self.own and self.exact and _same(self.scale, scale)) else (0,):
            here = self.leaves(scale)[some]
            for other, words in ((scale / 2, "twice"), (scale * 2, "half")):
                if (n := self.leaves(other)[some]) >= max(LEAVES, LEAF_TIMES * here):
                    return NOT_PROVED if some else f"at 1:{scale:g} its {n} doors would be {words} as wide as a door"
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
    one = len({p.scale for p in printed}) == 1
    if not (proof.against or proof.pasted):
        if not (proof.scale and proof.own and proof.exact):   # nothing in the drawing measures its scale: what the rest of its sheet says of it
            proof = replace(proof, off=_off(sheet, may_be | ({float(proof.scale)} if proof.scale and proof.exact else set()), one, lambda: groups(pdf, page)))
        if box and proof.beside and not any(_same(proof.scale, at) for at in may_be):              # off the printed scale: is it the drawing's own that say so?
            whole = extent(pdf, page, box)
            wide = prove(whole, box)
            if wide.many and _same(wide.scale, proof.scale):
                proof, looked = replace(proof, many=wide.many, lengths=wide.lengths), whole
        if proof.many and box:                                # those just outside the box may be the drawing's own as well: enough to stop, not to prove
            found, as_drawn = _lengths(_round(sheet, box, ROUND_MM))
            beside = {m.text.id: m for _, m in (*as_drawn, *found)}                            # between its arrow heads first, as in `proof_of`
            proof = replace(proof, lengths=(*proof.lengths, *beside.values()))                 # one measured in the box and round it: either may stop
        on_marks = [bar for bar, marked in _bars(sheet) if marked] if proof.many else []
        if not any(_same(bar, proof.scale) for bar in on_marks) or not all(_bar_allows(bar, proof.scale, may_be) for bar in on_marks):
            proof = replace(proof, many=0)                    # lengths alone may be those of a detail in the box: a bar measured on its marks has to say the same
    return replace(decide(printed, papers, sheet.box[2:], proof, looked, told, pick, sure), looked=looked)


def _bar_allows(bar: float, scale: float, may_be: Collection[float]) -> bool:
    """Whether a bar measured on its marks lets the sheet be a little off as `scale` says: it is off as much itself, or belongs to no printed scale."""
    if not may_be:                                            # nothing is printed that the sheet could be off
        return True
    said, prints = (min(may_be, key=lambda s: abs(x / s - 1)) for x in (bar, scale))
    return abs(bar / said - 1) > SHRUNK or _same(bar / said, scale / prints)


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
    doubt = "; but ".join(d for d in ("" if proof.scale and proof.sure and _same(proof.scale, person) else proof.doubts(person), proof.far_says(person), _off_beside(proof, person, printed, papers, page_mm)) if d)
    if got.scale is not None:
        by = "" if got.known != "stated" else f"{pick} picked in the settings, " if pick else "given by the settings, " if doubt else ""
        return replace(got, how=by + got.how + (f"; but {doubt}" if doubt else ""), known="given" if by else got.known)
    if not sure:
        return replace(got, how=f'{got.how} If you are sure of 1:{person:g}, add "scale_sure": true to the settings')
    voices = [_Voice(p, papers, page_mm) for p in printed]
    against = [proof.against, f"{proof.by} {'say' if proof.sure else 'says'} 1:{proof.scale:g}" if proof.scale else "", f"the sheet has {_said(voices)}" if voices else "",
               *dict.fromkeys(v.other for v in voices), doubt]
    return DrawingScale(int(person) if person == int(person) else person, "given by a person who is sure, not checked; " + "; ".join(a for a in against if a), "given", tuple(printed))


def _off_beside(proof: Proof, person: float, printed: Sequence[Printed], papers: Sequence[str], page_mm: tuple[float, float]) -> str:
    """The doubt of a sheet off its scale beside a person's answer, unless they gave the scale it is truly at."""
    may_be = {at for p in printed for at in _Voice(p, papers, page_mm).may_be()}
    return proof.off_says(person) if any(_same(person, at) for at in (*may_be, *filter(None, [proof.scale]))) else ""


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
    said = told or proof.person
    if not said and (measured := _as_measured(voices, proof)):
        return answer(*measured)
    if proof.off and said and not proof.denies(said) and (at := next((s for v in voices for s in sorted(v.may_be()) if _same(proof.true(s), said)), None)):
        return answer(said, f"given by the settings; the sheet has {_said(voices)}, and {proof.off_says(at)}", "given")
    if proof.scale is None or not proof.exact and any(_same(at, proof.scale) for v in voices for at in v.may_be()):
        got = answer(*_not_proved(voices, printed, papers, proof, told, box is None))
    else:
        got = answer(*(_proved if proof.exact else _by_numbers)(voices, bool(own), printed, proof, told))
    only = {v.here for v in voices}
    at = got.scale or (next(iter(only)) if len(only) == 1 and not proof.scale else None)              # used, or the one printed scale and something speaks against it too
    if proof.off and at and not said:
        has, also = f"The sheet has {_said(voices)}" if voices else f"{proof.by} says 1:{at:g}", proof.denies(at)
        return answer(None, f"{has}, but {proof.off_says(at)}{', and ' * bool(also)}{also}. Which one is it? Give it as \"scale\" in the settings ({proof.true(at):g}, or {at:g})", "none")
    return got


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
        mine = next((x for v in voices for at in sorted(v.may_be()) if (x := proof.fit_only(at, s))), "") if proof.sure else ""
        also = "; ".join(x for x in (f"though {mine}" if mine else "", proof.doubts(s) if proof.sure else "") if x)
        near = sorted({float(v.here or v.raw) for v in voices}, key=lambda x: abs(s / x - 1))
        one_word = f" ({s:g}, or {' or '.join(f'{x:g}' for x in near)})"
        stay = ", and to stay with the printed one against them, add \"scale_sure\": true to the settings" if proof.sure else ""
        return None, f"{'The drawing' if own else 'The sheet'} has {said}, but {proof.by} {say} 1:{s:g}{', ' * bool(also)}{also}. Which one is it? Give it as \"scale\" in the settings{one_word}{stay}", "none"
    if standard(s, SAME):
        return s, f"no scale printed, 1:{s:g} by {proof.by}{lone}", known
    return None, f"No scale is printed, and {proof.by} {say} 1:{s:g}, which is no usual scale. Is it? Then give \"scale\": {s:g} in the settings", "none"


def _as_measured(voices, proof) -> tuple[float, str, str] | None:
    """The scale that many of the drawing's own printed lengths and a scale bar on its marks agree on, where the sheet prints one that is a little off
    it: used, and said. Not where its doors, its size, a bar or one of its own lengths speak against it. Another drawing's lengths never give a scale."""
    s = proof.scale
    if not proof.many or proof.doubts(s) or len({v.here for v in voices}) > 1:              # of several printed scales nobody knows which one the drawing is a little off
        return None
    for v in voices:
        for at in sorted(v.may_be()):
            if not _same(s, at) and abs(s / at - 1) <= CLOSE and not proof.fit_only(at, s):
                here = f", which is 1:{at:g} on this page" if at != v.raw else ""
                return s, (f"1:{s:g} by {proof.many} printed dimensions; the sheet prints 1:{v.raw}{here}. {proof.many} printed sizes say 1:{s:g}, so we measure at 1:{s:g}"
                           "; if another drawing stands in the box, they may be that one's"), "checked"
    return None


def _by_numbers(voices, own, printed, proof, told) -> tuple[float | None, str, str]:
    """A bar whose marks were not found, and no printed scale agrees: the middles of its numbers may stop the run, never prove a scale."""
    said = told or proof.person
    if said and _same(said, proof.scale) and not proof.denies(said):
        return said, f"given by the settings; {proof.by} says about the same, not checked" + (f"; the sheet has {_said(voices)}" if voices else ""), "given"
    if voices or said:
        return _proved(voices, own, printed, proof, told)
    return None, f"No scale is printed, and {proof.by} says about 1:{proof.scale:g}, which proves nothing. What is its scale? Give it as \"scale\" in the settings", "none"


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
    size += f"; {proof.by} says about 1:{proof.scale:g}, and that proves nothing" if proof.scale else ""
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

def proof_of(sheet: LevelSheet, box: Box | None, several: bool, leaves: Callable[[float], tuple[int, int]] | None = None, kind: str = FLOOR,
             may_be: Collection[float] = (), drawn: Box | None = None) -> Proof:
    """What the drawing in `box` proves. `several`: the sheet prints more than one scale, so a bar away from the drawing says nothing of it.
    `may_be`: what the printed scales are on this page; two lengths may pick among them. `drawn`: the box a person drew,
    where `box` is the drawing's own extent: two lengths alone have to run beside it, one each way, as they may still be the next drawing's."""
    near = _cut_to(sheet, box) if box else sheet
    found, as_drawn = _lengths(near)
    beside = False                                            # those that prove it stand round the box, and may be the next drawing's
    dims = _most(found) or _most(as_drawn) or (_by_two(found, may_be, drawn) if several else None)     # its own first: those round it may be the next drawing's
    if dims is None and box and not drawn:
        by_round = by_dimensions(_round(sheet, box, ROUND_MM), box)
        beside = by_round is not None
        dims = by_round or (_by_two(_lengths(_round(sheet, box, BESIDE_MM))[0], may_be, box) if several else None)
    under = _cut_to(sheet, (*box[:3], box[3] + ROUND_MM)) if box else None
    bar, marked = _one(_bars(under)) if under else (None, True)
    away, away_marked = (None, True) if bar or dims else _one(_bars(sheet))
    away, far = (None, away) if several else (away, None)
    ends = [p for s in near.segments for p in (s.a, s.b)]
    wide, high = [max(p[i] for p in ends) - min(p[i] for p in ends) for i in (0, 1)] if box and ends else (None, None)
    weak = {"long": max(wide, high) if wide is not None and kind in (FLOOR, ROOF, *UPRIGHT) else None, "high": high if kind in UPRIGHT else None,
            "leaves": leaves or (lambda scale: (0, 0)), "far": far, "two": _two(found, may_be) if several else "",
            "lengths": tuple({m.text.id: m for _, m in (*as_drawn, *found)}.values()) if box else ()}
    if dims and bar and not (_same(dims[0], bar) or not marked and abs(bar / dims[0] - 1) <= BAR_NEAR):
        return Proof(against=f"{dims[1]} say 1:{dims[0]:g}, its scale bar says 1:{bar:g}", either=(dims[0], bar), **weak)
    if dims:
        many = next((got[1] for of in (found, as_drawn) if (got := _many(of)) and _same(got[0], dims[0])), 0) if box and not beside else 0
        return Proof(dims[0], dims[1] + (" and the scale bar" if bar and marked else ""), many=many, beside=beside, **weak)
    exact = marked if bar else away_marked
    return Proof(bar or away, "" if not (bar or away) else "the scale bar" if exact else "the scale bar, read by its numbers alone,", sure=False, own=bar is not None, exact=exact, **weak)


def _one(bars: Sequence[tuple[float, bool]]) -> tuple[float | None, bool]:
    """The scale all the bars say, and whether it was measured on drawn marks. One read by its numbers has to agree too, as near as those can say."""
    first = next((b for b in bars if b[1]), bars[0] if bars else (None, True))
    return first if all(_same(b, first[0]) or not marked and first[1] and abs(b / first[0] - 1) <= BAR_NEAR for b, marked in bars) else (None, True)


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
    got = _agreed([(m.metres * 1000, m.hi - m.lo) for m in marks], [rounding(m.text.text) * 1000 for m in marks])
    return got and (standard(got[0], SAME) or round(got[0], 1), f"{got[1]} printed dimensions")


def _agreed(read: Sequence[tuple[float, float]], rough: Sequence[float]) -> tuple[float, int] | None:
    """The scale most lengths (printed, on paper) agree on, and how many. A usual one where they are as many for it, or lie on it all together;
    else the one measured, not rounded: a sheet may be a little off its scale."""
    votes = {r: [(v, n) for (v, n), off in zip(read, rough, strict=True) if abs(v / r - n) <= max(AGREE * n, AGREE_MM, off / r)]
             for v, n in read for r in {standard(v / n, NEAR) or v / n, v / n}}
    if not votes:
        return None
    best = max(votes, key=lambda r: (len(votes[r]), r in SCALES, -r))
    fit = votes[best]
    short, less = _with_heads(read)
    if len(less) > len(fit) or len(less) == len(fit) and best not in SCALES and standard(best, NEAR) and _heads_fit_better(short, less, fit):
        by_line = _by_line(less)                              # many lengths tell a sheet off its scale from its arrow heads
        return (float(short) if len(less) < MANY or not by_line or _same(by_line, short) else by_line), len(less)
    rest = max((len(f) for r, f in votes.items() if abs(r / best - 1) > APART), default=0)
    if len(fit) < MARKS or len({v for v, _ in fit}) < 2 or len(fit) < AHEAD * rest:
        return None
    if best in SCALES:
        by_line = _by_line(fit)
        return (best if len(fit) < MANY or not by_line or _same(by_line, best) else by_line), len(fit)
    true = sum(v for v, _ in fit) / sum(n for _, n in fit)      # the long ones weigh most: they are measured best
    return true, len(fit)


def _many(found: Sequence[tuple[int, DimensionMark]]) -> tuple[float, int] | None:
    """The scale that nearly all of many lengths agree on, and how many: enough to measure at it though the sheet prints another. They run both ways,
    say the same along and up, as a page pulled one way has no one scale, and are not all short by one piece, their arrow heads."""
    got = _most(found)
    fit = [(axis, m) for axis, m in found if got and abs(m.metres * 1000 / got[0] - (m.hi - m.lo)) <= AGREE * (m.hi - m.lo)]
    if len(fit) < MANY or len({m.metres for _, m in fit}) < SIZES or len(fit) < MOST * len(found) or len({axis for axis, _ in fit}) < 2:
        return None
    along, up = (sum(m.metres * 1000 for a, m in fit if a == axis) / sum(m.hi - m.lo for a, m in fit if a == axis) for axis in (ACROSS, UP))
    by_line = _by_line([(m.metres * 1000, m.hi - m.lo) for _, m in fit])
    return (got[0], len(fit)) if _same(along, up) and by_line and _same(by_line, got[0]) else None


def _by_line(read: Sequence[tuple[float, float]]) -> float | None:
    """The scale by how much longer the longer lengths are drawn: what every line lacks alike, its arrow heads, takes nothing from it."""
    v0, n0 = (sum(x[i] for x in read) / len(read) for i in (0, 1))
    grows = sum((v - v0) * (n - n0) for v, n in read)
    return sum((v - v0) ** 2 for v, _ in read) / grows if grows > 0 else None


def _heads_fit_better(short: int, less: Sequence[tuple[float, float]], fit: Sequence[tuple[float, float]]) -> bool:
    """Whether lines short by one same piece explain the lengths better than a sheet off its scale does."""
    pieces, true = [v / short - n for v, n in less], sum(v for v, _ in fit) / sum(n for _, n in fit)
    return (max(pieces) - min(pieces)) / 2 <= max(abs(v / true - n) for v, n in fit)


def _off(sheet: LevelSheet, may_be: Collection[float], one: bool, drawings: Callable[[], Sequence[Box]]) -> tuple[float, str] | None:
    """How far the sheet is off the scales it prints, and what says so: 0.987 for a 1:100 that is 1:98.7. A page printed or saved a little too big or
    too small is so all over: its dimensions speak together, a plan at 1:50 with one at 1:100; where they fit the scales printed, or say nothing, each of
    the `drawings` on it by its own, as one drawing that is off puts the others in doubt; and a bar measured on its marks.
    `one`: the sheet prints one scale, so lengths far off it are asked as well."""
    def nearest(ratio: float, within: float = SHRUNK) -> float | None:
        s = min(may_be, key=lambda s: abs(ratio / s - 1), default=None)
        return s if s and abs(ratio / s - 1) <= within else None
    def agreed(found, within: float = SHRUNK) -> tuple[float, int] | None:
        near = [(m, s) for _, m in found if (s := nearest(m.metres * 1000 / (m.hi - m.lo), within))]
        return _agreed([(m.metres * 1000 / s, m.hi - m.lo) for m, s in near], [rounding(m.text.text) * 1000 / s for m, s in near])
    lengths = _lengths(sheet)
    got = next((got for of, within in [(of, SHRUNK) for of in lengths] + [(of, float("inf")) for of in lengths if one] if (got := agreed(of, within))), None)
    if got and not _same(got[0], 1):
        return got[0], f"{got[1]} printed dimensions on the sheet say it is"
    if any(sum(bool(s := nearest(r := m.metres * 1000 / (m.hi - m.lo))) and not _same(r, s) for _, m in of) >= MARKS for of in lengths):          # else no drawing can be off
        for box in drawings():
            for of in lengths:
                if (got := agreed([(axis, m) for axis, m in of if _stands_in(box, axis, m)])) and not _same(got[0], 1):
                    return got[0], f"{got[1]} printed dimensions of the drawing round {(box[0] + box[2]) / 2:.0f}, {(box[1] + box[3]) / 2:.0f} mm say it is"
    bar, marked = _one(_bars(sheet))
    if bar and marked and (s := nearest(bar)) and not _same(bar, s):
        return bar / s, "a scale bar on the sheet says it is"
    return None


def _stands_in(box: Box, axis: int, m: DimensionMark) -> bool:
    x, y = m.text.centre
    return box[0] <= x <= box[2] and box[1] <= y <= box[3] and box[axis] - 1 <= m.lo and m.hi <= box[axis + 2] + 1        # the groups are read in cells of 1 mm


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
    """The scale of each bar: numbers in a row from 0, each at its drawn mark, or as far along as it says."""
    return [ratio for ratio, _ in _bars(sheet)]


def _bars(sheet: LevelSheet) -> list[tuple[float, bool]]:
    """Each bar's scale, and whether it was measured on its drawn marks."""
    rows: dict[int, list[tuple[TextItem, float]]] = {}
    for t in sheet.texts:
        digits = t.text.lower().removesuffix("metres").removesuffix("mm").removesuffix("m").strip()
        if not t.turned and digits.replace(".", "", 1).isdecimal():
            rows.setdefault(round(t.centre[1]), []).append((t, float(digits)))
    out: dict[int, tuple[float, bool]] = {}                   # by its 0: a bar's numbers may be read in two rows
    for y, row in sorted(rows.items()):
        row = sorted(row + rows.get(y + 1, []), key=lambda r: (r[0].centre[0], r[1]))
        for i, (first, zero) in enumerate(row):
            if zero == 0 and (got := _bar(sheet, row[i:])) and (got[1] or first.id not in out):
                out[first.id] = got
    return list(out.values())


def _bar(sheet: LevelSheet, row: Sequence[tuple[TextItem, float]]) -> tuple[float, bool] | None:
    """A bar whose 0 is the first of the row: its scale on its drawn marks; where they are not found, by the middles of its numbers."""
    runs = [on for k in range(len(row), BAR - 1, -1) if (on := row[:k])[-1][0].centre[0] - on[0][0].centre[0] >= BAR_MM and all(b[1] > a[1] for a, b in pairwise(on))]
    for on in runs:
        if (long := _marked(sheet, on)) and (ratio := _ratio(on[-1][1], long)) >= 9:
            return float(standard(ratio, SAME) or round(ratio, 1)), True
    for on in runs:                                           # the longest run of numbers that stand as far along as they say
        at = [t.centre[0] - on[0][0].centre[0] for t, _ in on]
        if any(abs(x - v * at[-1] / on[-1][1]) > max(BAR_OFF * at[-1], BAR_OFF_MM) for x, (_, v) in zip(at, on, strict=True)):
            continue
        ratio = _ratio(on[-1][1], at[-1])
        return (float(standard(ratio, BAR_NEAR) or round(ratio, 1)), False) if ratio >= 9 else None
    return None


def _ratio(last: float, long: float) -> float:
    """The scale of a bar that says `last`, metres or mm, and is `long` mm on paper."""
    return last * (1 if last >= 500 else 1000) / long


def _marked(sheet: LevelSheet, on: Sequence[tuple[TextItem, float]]) -> float | None:
    """How long the bar is from its 0 to its last number, paper mm, between drawn marks: one for each number, as far along as it says, and no
    further from it than a number written beside its mark. None: no such marks, or some that fit two scales, as in hatching."""
    (first, _), (end, last) = on[0], on[-1]
    slack = [(t.box[2] - t.box[0]) / 2 + t.height for t, _ in on]
    top, foot = min(t.box[1] for t, _ in on) - BAR_BY_MM, max(t.box[3] for t, _ in on) + BAR_BY_MM
    ways = []
    for marks in _marks_by_level(sheet, (first.centre[0] - slack[0], top, end.centre[0] + slack[-1], foot)):
        for a in (m for m in marks if abs(m - first.centre[0]) <= slack[0]):
            for b in (m for m in marks if abs(m - end.centre[0]) <= slack[-1] and m - a >= BAR_MM):
                at = [a + (b - a) * v / last for _, v in on]
                if all(abs(x - t.centre[0]) <= far and any(abs(m - x) <= AGREE_MM for m in marks) for x, (t, _), far in zip(at, on, slack, strict=True)):
                    ways.append(b - a)
    return median(ways) if ways and _same(max(ways), min(ways)) else None


def _marks_by_level(sheet: LevelSheet, within: Box) -> list[list[float]]:
    """The places of the drawn marks near a bar's numbers, for each level a bar may lie at: short upright lines, the sides of its blocks, and the
    ends of the lines it is drawn in."""
    x0, y0, x1, y1 = within
    upright, level = [], []
    for s in sheet.segments:
        (ax, ay), (bx, by) = s.a, s.b
        if max(ay, by) < y0 or min(ay, by) > y1 or max(ax, bx) < x0 or min(ax, bx) > x1:
            continue
        if abs(ax - bx) <= AGREE_MM < abs(ay - by) <= BAR_DEEP_MM:
            upright.append(((ax + bx) / 2, min(ay, by), max(ay, by)))
        elif abs(ay - by) <= AGREE_MM < abs(ax - bx):
            level.append(((ay + by) / 2, ax, bx))
    out = {}
    for y in sorted({round(y, 1) for y, *_ in level} | {round((lo + hi) / 2, 1) for _, lo, hi in upright}):
        at = sorted([x for x, lo, hi in upright if lo - AGREE_MM <= y <= hi + AGREE_MM] + [x for h, *ends in level if abs(h - y) <= AGREE_MM for x in ends])
        marks: list[list[float]] = []
        for x in at:
            if x0 <= x <= x1:
                if marks and x - marks[-1][0] <= BAR_ONE_MM:
                    marks[-1].append(x)
                else:
                    marks.append([x])
        out[tuple((m[0] + m[-1]) / 2 for m in marks)] = None
    return [list(m) for m in out if len(m) >= BAR]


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


def _leaves(pdf: Path | str, page: int, box: Box | None) -> Callable[[float], tuple[int, int]]:
    """How many door leaves of a person's width the drawing has, were it at a scale; and how many with the round corners that look like one.
    The page's curves are read when first asked."""
    sheet: list = []

    @cache
    def leaves(scale: float) -> tuple[int, int]:
        from bim.reader.job.door_sheet import read_door_sheet
        from bim.reader.job.doors import swings
        if not sheet:
            x0, y0, x1, y1 = box or (0, 0, float("inf"), float("inf"))
            whole = read_door_sheet(Path(pdf), page)
            sheet.append(replace(whole, drawn=tuple(s for s in whole.drawn if all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in s))))
        lines = sheet[0].lines(scale)
        found = [s for s in swings(lines) if LEAF_M[0] <= s.radius <= LEAF_M[1]]
        return (sum(not c for c in _round_corners(found, lines)), len(found)) if found else (0, 0)
    return leaves


def _round_corners(found: Sequence[Swing], lines: Sequence[Line]) -> list[bool]:
    """Which of the curves are round corners, as of a sofa: the sides run on from both ends of the curve, and no leaf runs from its middle to an end
    of it. A door's curve ends at the tip of its leaf."""
    import numpy as np
    a, b = (np.array([s[i] for s in lines]) for i in (0, 1))
    d = b - a
    long = np.hypot(*d.T)

    def ink(p: Pt, near: float) -> bool:
        t = np.clip(((p - a) * d).sum(1) / np.maximum(long, 1e-9) ** 2, 0, 1)
        return bool((np.hypot(*(a + d * t[:, None] - p).T) <= near).any())

    def runs_on(s: Swing, end: Pt, before: Pt) -> bool:
        out = np.subtract(end, s.hinge) / s.radius
        way = np.array([-out[1], out[0]])                     # along the circle at its end, away from the curve
        way = way if way @ np.subtract(end, before) > 0 else -way
        return all(ink(np.array(end) + way * s.radius * part, NEAR_IT * s.radius) for part in GOES_ON)

    def leaf(s: Swing) -> bool:
        off = LEAF_OFF * s.radius
        return any(bool(((np.hypot(*(p - s.hinge).T) <= off) & (np.hypot(*(q - e).T) <= off)).any()) for p, q in ((a, b), (b, a)) for e in s.ends)
    return [runs_on(s, s.curve[0], s.curve[1]) and runs_on(s, s.curve[-1], s.curve[-2]) and not leaf(s) for s in found]


__all__ = ["DrawingScale", "Proof", "by_dimensions", "decide", "drawing_scale", "proof_of", "proved", "scale_bars"]
