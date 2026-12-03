"""Source confirmed, by retrieval (W1.16, ADR 0017 decision 6; ADR 0007 item 4). Plain code, no model.

For each cited line: open each cited drawing page (the main drawing and every `also`), take its text, and look for
the figures and labels the line cites in "how measured". Result per line:

- found:     at least one cited item is on the cited pages, and at least half of them are (MIN_SHARE).
- not found: there is text, and too few cited items are on it.
- no text:   a cited page has no text layer (scanned) or could not be read. The judge covers these later.
- no figure: "how measured" cites nothing we can look for (no figure, no quoted label). Not counted in the share.

Figures: numbers in "how measured" that are not the line's own quantity, not a result after '=', and not a small
whole number (a count or a divisor, under 10). A cited 6.528 (metres) matches 6528 on the drawing (millimetres);
the match allows for the rounding of the cited figure. Labels: text in quotes, matched without regard to case.
Derived figures (2.333 from 1.65 x root 2) are never on a drawing; that is why half, not all, is enough.
"""
from __future__ import annotations

import re
from pathlib import Path

from .pdftext import Pdf, PdfError

MIN_SHARE = 0.5
STATUSES = ("found", "not found", "no text", "no figure")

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
                except (OSError, PdfError):
                    self._pdf[file] = None
            pdf = self._pdf[file]
            try:
                self._text[key] = pdf.page_text(page) if pdf else None
            except (PdfError, ValueError, IndexError, KeyError, TypeError, RecursionError):
                self._text[key] = None
        return self._text[key]


def check_line(line: dict, drawings: dict[str, dict], pages: Pages) -> dict:
    """One line's result: status, and how many cited items were looked for and found (no firm text kept)."""
    src = line.get("source", {})
    cites = [(src.get("drawing"), src.get("page"))] + [(a.get("drawing"), a.get("page")) for a in src.get("also", [])]
    cites = [(d, p) for d, p in cites if d]
    figs, labels = cited_items(src.get("how_measured", ""), line.get("quantity"))
    out = {"ref": line.get("ref"), "figures": len(figs), "labels": len(labels), "found_items": 0}
    if not cites:
        return out | {"status": "no figure", "why": "no drawing cited"}
    if not figs and not labels:
        return out | {"status": "no figure", "why": "nothing to look for in how measured"}
    texts = []
    for d, p in cites:
        file = drawings.get(d, {}).get("file")
        t = pages.text(file, p) if file and isinstance(p, int) else None
        if not t or not t.strip():
            return out | {"status": "no text", "why": f"{d} page {p}: " + ("no text layer" if t == "" else
                                                                            "cannot read the file or page")}
        texts.append(t)
    joined = "\n".join(texts)
    nums = _page_numbers(joined)
    found = sum(figure_on_page(f, nums) for f in figs) + sum(label_on_page(lb, joined) for lb in labels)
    total = len(figs) + len(labels)
    status = "found" if found >= 1 and found / total >= MIN_SHARE else "not found"
    return out | {"found_items": found, "status": status}


def check_review(review: dict, folder: Path | str) -> dict:
    """Every line in the review file (removed lines too: v1 is what step 1 cited). Counts by status and the share."""
    drawings = {d["id"]: d for d in review.get("header", {}).get("drawings", [])}
    pages = Pages(Path(folder))
    lines = [ln for s in review.get("sections", []) for ln in s.get("lines", [])]
    results = [check_line(ln, drawings, pages) for ln in lines]
    counts = {s: sum(r["status"] == s for r in results) for s in STATUSES}
    n = counts["found"] + counts["not found"]
    return {"lines": results, "counts": counts, "n": n,
            "share_found": round(counts["found"] / n, 4) if n else None}
