"""The scales a sheet prints, each with its id, its place and its own paper size. Plain code on words, no AI.
Flow doc: architecture/design/bim-reader.md; which one is a drawing's, and its proof: bim-reader-job.md, "The scale of every drawing", and
`bim/reader/job/scale_check.py`.

What is printed is what somebody says. It is never a drawing's scale by itself (AGENTS.md rule 4).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

Pt = tuple[float, float]

SCALES = {1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 200, 250, 500, 1000, 1250, 2500}
PAPER_MM = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
SAME_PAPER = 0.05                       # of each side: room for a trim or crop marks; the next A size is 41% bigger
LABEL_MM = 40.0                         # a title block's "Scale" stands this near its "1/50"

NUMBER = r"(\d{1,2},\d{3}|\d{1,4})"
COLON = re.compile(rf"(?<![\d.:/])1\s*:\s*{NUMBER}(?![\d:]|[.,]\d|\s*[ap]\.?m\b)", re.IGNORECASE)
OTHER = re.compile(rf"(?<![\d.:/\-])1\s*[/\-]\s*{NUMBER}(?![\d:]|[.,/\-]\d)")          # "1/50", "1-50": a scale only where the sheet says it is one
MORE = re.compile(rf"\s*(?:/|,|&|\+|\band\b|\bor\b)\s*{NUMBER}(?![\d:]|[.,/]\d)", re.IGNORECASE)      # "1:50/100"
SAYS = re.compile(r"\bscales?\b", re.IGNORECASE)
LABEL = re.compile(r"(?:drawing\s+|dwg\s+)?scales?\b[^\d]*(?:A[0-4]\W*)?", re.IGNORECASE)
FALL = re.compile(r"\b(?:cross)?falls?\b|\bgradients?\b|\bslop(?:e|es|ing)\b|\bramps?\b|\bpitch(?:ed)?\b", re.IGNORECASE)
TITLE = re.compile(r"\b(?:plans?|sections?|elevations?|scales?)\b", re.IGNORECASE)
TITLE_MM = 12.0                         # a drawing's title stands this near its scale
AT_SIZE = re.compile(r"\(\s*(A[0-4])\s*\)|@\s*\(?\s*(?:iso\s*)?(A[0-4])(?![\w-])|\b(?:at|on)\s+(A[0-4])(?![\w-])|(?<=[/,&])\s*(A[0-4])(?![\w-])", re.IGNORECASE)
SIZE_BOX = r"(?:(?:sheet|paper|page|original)\s+size\s*:?|\bsize\s*:)"
PAPER_RE = re.compile(rf"(?:@|\b(?:scales?|1\s*[:/]\s*\d{{1,4}})\s*:?\s*(?:at|on)\b|{SIZE_BOX})[\s(]*(A[0-4])(?![\w-]|[./]\d)|(?<![\w-])(A[0-4])\s+(?:sheet|paper)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Printed:
    """One scale as printed: "1:50 @ A1 / 1:100 @ A3" is two, each with its paper."""
    id: str
    scale: int
    paper: str | None
    at: Pt                              # paper mm, the page as displayed
    titled: bool = True                 # beside the name of a drawing, a paper or the word "scale"; False: a bare "1:100", which may be a fall

    def __str__(self) -> str:
        return f"1:{self.scale}" + (f" @ {self.paper}" if self.paper else "")


def printed_scales(words: Sequence[tuple[str, Pt]]) -> list[Printed]:
    """Every scale in the sheet's lines of text, each line with its middle. Not a date, a fraction, a time or a fall."""
    labels = [at for t, at in words if LABEL.fullmatch(t.strip())]
    titles = [at for t, at in words if TITLE.search(t)]
    out: list[Printed] = []
    for text, at in words:
        said = bool(SAYS.search(text) or AT_SIZE.search(text)) or any(abs(at[0] - x) <= LABEL_MM and abs(at[1] - y) <= LABEL_MM / 2 for x, y in labels)
        if FALL.search(text) and not SAYS.search(text):
            continue
        found = _in_line(text, said)
        papers = [next(filter(None, m.groups())).upper() for m in AT_SIZE.finditer(text)]
        if len(papers) != len(found):
            papers = papers * len(found) if len(papers) == 1 else [None] * len(found)
        titled = bool(AT_SIZE.search(text)) or any(abs(at[0] - x) <= LABEL_MM and abs(at[1] - y) <= TITLE_MM for x, y in titles)
        out += [Printed(f"S{len(out) + i}", s, p, at, titled) for i, (s, p) in enumerate(zip(found, papers, strict=True), 1)]
    return out


def _in_line(text: str, said: bool) -> list[int]:
    got: dict[int, int] = {}                                  # where it stands in the line: the scale
    for rule in (COLON, OTHER) if said else (COLON,):
        for m in rule.finditer(text):
            got[m.start()], end = _number(m), m.end()
            while said and (more := MORE.match(text, end)):
                got[more.start(1)], end = _number(more), more.end()
    return [got[k] for k in sorted(got) if got[k] in SCALES]


def _number(m: re.Match) -> int:
    return int(m.group(1).replace(",", ""))


def scale_of(texts: Sequence[str]) -> tuple[int | None, str]:
    """The one scale the words print, or None and why. For words alone, with no page to prove it on: `scale_check.drawing_scale` where there is one."""
    found = sorted({p.scale for p in printed_scales([(t, (0.0, 0.0)) for t in texts])})
    if len(found) == 1:
        return found[0], f"printed 1:{found[0]}"
    return None, f"several scales printed: {found}" if found else "no scale printed"


def paper_sizes(texts: Sequence[str]) -> list[str]:
    """The paper sizes the sheet prints: beside a scale or a size word, or alone on a line where the sheet has a "size:" box."""
    boxed = any(re.fullmatch(SIZE_BOX, t.strip(), re.IGNORECASE) for t in texts)
    return sorted({(a or b).upper() for a, b in PAPER_RE.findall(" ".join(texts))} | ({t.strip() for t in texts} & set(PAPER_MM) if boxed else set()))


def on_paper(scale: float, paper: str, page_mm: tuple[float, float]) -> float | None:
    """What a scale printed for `paper` is on this page: itself where the page is that size, else worked out. None: the page has another shape."""
    long, short = [p / q for p, q in zip(PAPER_MM[paper], sorted(page_mm, reverse=True), strict=True)]
    if max(abs(long - 1), abs(short - 1)) <= SAME_PAPER:
        return scale
    if abs(long / short - 1) > SAME_PAPER:
        return None
    return standard(scale * (long + short) / 2, 0.02) or round(scale * (long + short) / 2, 1)


def standard(ratio: float, within: float) -> int | None:
    """The usual scale this near the ratio."""
    best = min(SCALES, key=lambda s: abs(ratio / s - 1))
    return best if abs(ratio / best - 1) <= within else None


def paper_name(page_mm: tuple[float, float]) -> str:
    sides = sorted(page_mm, reverse=True)
    name = next((f"{n}, " for n, s in PAPER_MM.items() if all(abs(a / b - 1) <= SAME_PAPER for a, b in zip(s, sides, strict=True))), "")
    return "{}{:.0f} x {:.0f} mm".format(name, *sides)
