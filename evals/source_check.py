"""Source confirmed, by retrieval (W1.16, ADR 0017 decision 6; ADR 0007 item 4; used by the ADR 0018 loop).
Plain code, standard library, no model.

    check_review(review: dict, job_dir: str | Path) -> dict

For each line, open each cited drawing page (the main drawing and every `also`: the file is job_dir /
header.drawings[i].file) and look for the figures and labels the line cites in "how measured". Status per line:

- found:      at least one cited item is on the cited pages, and at least half of them are (MIN_SHARE).
- not_found:  the pages have text, and too few cited items are on it.
- no_text:    a cited page has no text layer (scanned) or cannot be read. The judge covers these later.
- no_figure:  a drawing is cited, but "how measured" holds nothing we can look for (no figure, no quoted label).
- not_cited:  no drawing is cited (provisional sums, builder lines).

share = found / (cited - no_text) = found / (found + not_found), or None when nothing could be checked. "cited"
counts the lines with a drawing and something to look for (found + not_found + no_text).

Figures: numbers in "how measured" that are not the line's own quantity, not a result after '=', and not a small
whole number (a count or a divisor, under 10). A cited 6.528 (metres) matches 6528 on the drawing (millimetres);
the match allows for the rounding of the cited figure. Labels: text in quotes, matched without regard to case.
Worked figures (2.333 from 1.65 x root 2) are never on a drawing; that is why half, not all, is enough. Each line
lists the items looked for and whether each was found, so a drafter can see which figure to fix.
"""
from __future__ import annotations

import re
from pathlib import Path

from .pdftext import Pdf, PdfError

MIN_SHARE = 0.5
STATUSES = ("found", "not_found", "no_text", "no_figure", "not_cited")

_NUM = re.compile(r"(?<![\w.])[+-]?(\d+(?:\.\d+)?)(?![\w.]*\d)")
_QUOTED = re.compile(r"[\"'‘’“”]([^\"'‘’“”]{3,80})[\"'‘’“”]")


def _value(tok: str) -> tuple[float, float]:
    """A cited token as metres, with the half-step of its last digit as the tolerance."""
    if "." in tok:
        dec = len(tok.split(".")[1])
        return float(tok), 0.5 * 10 ** -dec + 1e-9
    n = int(tok)
    if n >= 100:                                              # a whole number of 100 or more: millimetres
        return n / 1000, 0.0005 + 1e-9
    return float(n), 0.5 + 1e-9


def cited_items(how: str, quantity: float | None = None) -> tuple[list[str], list[str]]:
    """(figures, labels) a line cites in its "how measured" note."""
    labels = [m.strip() for m in _QUOTED.findall(how)]
    text = _QUOTED.sub(" ", how)
    results = {m.group(1) for m in re.finditer(r"=\s*(\d+(?:\.\d+)?)", text)}
    figs: list[str] = []
    for m in re.finditer(r"\d+(?:\.\d+)?", text):
        tok = m.group()
        if tok in results:
            continue
        if "." not in tok and int(tok) < 10:
            continue
        if quantity is not None and abs(float(tok) - quantity) < 1e-9:
            continue
        if tok not in figs:
            figs.append(tok)
    return figs, labels


def _page_numbers(text: str) -> list[float]:
    """Every number written on a page, in metres. Millimetre and metre readings of a whole number both kept."""
    out = []
    for tok in re.findall(r"\d+(?:\.\d+)?", text):
        if "." in tok:
            out.append(float(tok))
        else:
            n = int(tok)
            out += [n / 1000, float(n)]
    return out


def figure_on_page(tok: str, page_nums: list[float]) -> bool:
    v, tol = _value(tok)
    return any(abs(p - v) <= tol for p in page_nums)


def label_on_page(label: str, text: str) -> bool:
    flat = lambda s: re.sub(r"\s+", " ", s).strip().lower()
    return flat(label) in flat(text)


class Pages:
    """Page text by (file, page), read once."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._pdf: dict[str, Pdf | None] = {}
        self._text: dict[tuple[str, int], str | None] = {}

    def text(self, file: str, page: int) -> str | None:
        """The page's text; '' with no text layer; None if the file or page cannot be read."""
        key = (file, page)
        if key not in self._text:
            if file not in self._pdf:
                try:
                    self._pdf[file] = Pdf.open(self.folder / file)
                except (OSError, PdfError, ValueError, TypeError, RecursionError):
                    self._pdf[file] = None
            pdf = self._pdf[file]
            try:
                self._text[key] = pdf.page_text(page) if pdf else None
            except (PdfError, ValueError, IndexError, KeyError, TypeError, RecursionError):
                self._text[key] = None
        return self._text[key]


def check_line(line: dict, drawings: dict[str, dict], pages: Pages) -> dict:
    """One line's result: ref, main drawing and page, also, the items looked for, status (and why, if not found)."""
    src = line.get("source", {})
    also = [{"drawing": a.get("drawing"), "page": a.get("page")} for a in src.get("also", [])]
    out = {"ref": line.get("ref"), "drawing": src.get("drawing"), "page": src.get("page"), "also": also, "items": []}
    cites = [(src.get("drawing"), src.get("page"))] + [(a["drawing"], a["page"]) for a in also]
    cites = [(d, p) for d, p in cites if d]
    if not cites:
        return out | {"status": "not_cited", "why": "no drawing cited"}
    figs, labels = cited_items(src.get("how_measured", ""), line.get("quantity"))
    items = [{"item": f, "kind": "figure", "found": None} for f in figs] + \
            [{"item": lb, "kind": "label", "found": None} for lb in labels]
    out["items"] = items
    if not items:
        return out | {"status": "no_figure", "why": "nothing to look for in how measured"}
    texts = []
    for d, p in cites:
        file = drawings.get(d, {}).get("file")
        t = pages.text(file, p) if file and isinstance(p, int) else None
        if not t or not t.strip():
            why = "no text layer" if t == "" or (t is not None and not t.strip()) else "cannot read the file or page"
            if not file:
                why = "drawing not in the header"
            return out | {"status": "no_text", "why": f"{d} page {p}: {why}"}
        texts.append(t)
    joined = "\n".join(texts)
    nums = _page_numbers(joined)
    for it in items:
        it["found"] = figure_on_page(it["item"], nums) if it["kind"] == "figure" else label_on_page(it["item"], joined)
    found = sum(it["found"] for it in items)
    if found >= 1 and found / len(items) >= MIN_SHARE:
        return out | {"status": "found"}
    return out | {"status": "not_found", "why": f"{found} of {len(items)} cited items on the cited pages"}


def check_review(review: dict, job_dir: str | Path) -> dict:
    """Every line in the review file, removed lines too (v1 is what step 1 cited). See the module notes."""
    drawings = {d["id"]: d for d in review.get("header", {}).get("drawings", [])}
    pages = Pages(Path(job_dir))
    lines = [ln for s in review.get("sections", []) for ln in s.get("lines", [])]
    results = [check_line(ln, drawings, pages) for ln in lines]
    c = {s: sum(r["status"] == s for r in results) for s in STATUSES}
    cited = c["found"] + c["not_found"] + c["no_text"]
    checkable = cited - c["no_text"]
    return {"lines": results, "cited": cited, "found": c["found"], "not_found": c["not_found"],
            "no_text": c["no_text"], "no_figure": c["no_figure"], "not_cited": c["not_cited"],
            "share": round(c["found"] / checkable, 4) if checkable else None}
