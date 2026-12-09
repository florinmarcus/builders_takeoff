"""Room finder (W1.34 probe; idea from OpenConstructionERP's scan recognizer): plain code, no model.

A plan sheet is drawn as a picture; every line thinner than a wall is wiped; small leftover pieces (fixtures, text)
are dropped; door gaps are closed; each white space between walls is a room. A span across a room is measured from
the middle of one wall face line to the middle of the other.

Settings were fixed on F-009 first floor on 9 Dec 2026 and frozen before any other sheet was tried.

    python -m extract.rooms span PDF PAGE SCALE ALONG AT_MM FROM_MM TO_MM
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import pymupdf

DPI = 200
PX_PER_MM = DPI / 25.4
THIN_PX = 3            # ink thinner than this (paper pixels at 200 dpi) is not a wall
LEFTOVER_M = 0.6       # wall pieces whose long side is shorter than this (real metres) are dropped
DOOR_M = 1.4           # gaps up to this (real metres) along a wall line are closed


@lru_cache(maxsize=4)
def _masks(pdf: str, page: int, scale: int):
    pg = pymupdf.open(pdf)[page]
    pix = pg.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY)
    g = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    _, ink = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    walls = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (THIN_PX, THIN_PX)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(walls, 8)
    keep = np.zeros(n, bool)
    keep[1:] = np.maximum(st[1:, cv2.CC_STAT_WIDTH], st[1:, cv2.CC_STAT_HEIGHT]) >= LEFTOVER_M * 1000 / scale * PX_PER_MM
    walls = np.where(keep[lab], 255, 0).astype(np.uint8)
    door = max(1, round(DOOR_M * 1000 / scale * PX_PER_MM))
    closed = cv2.morphologyEx(walls, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (door, 1)))
    closed = cv2.morphologyEx(closed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (1, door)))
    return ink, closed


def span(pdf: Path, page: int, scale: int, along: str, at_mm: float, from_mm: float, to_mm: float) -> float | None:
    """Metres across the room that holds the middle of a rough span. None when the middle sits on a wall."""
    ink, closed = _masks(str(pdf), page, scale)
    mid = (from_mm + to_mm) / 2 * PX_PER_MM
    at = at_mm * PX_PER_MM
    x, y = (int(mid), int(at)) if along == "x" else (int(at), int(mid))
    if closed[y, x]:
        return None
    line = closed[y, :] if along == "x" else closed[:, x]
    raw = ink[y, :] if along == "x" else ink[:, x]
    p = x if along == "x" else y
    a = p
    while a > 0 and not line[a - 1]:
        a -= 1
    b = p
    while b < len(line) - 1 and not line[b + 1]:
        b += 1
    if a == 0 or b == len(line) - 1:
        return None     # ran to the page edge: no room closed off here
    a2 = a - 1
    while a2 > 0 and raw[a2 - 1]:
        a2 -= 1
    b2 = b + 1
    while b2 < len(raw) - 1 and raw[b2 + 1]:
        b2 += 1
    face_a = (a2 + a - 1) / 2 if raw[a - 1] else a - 0.5
    face_b = (b + 1 + b2) / 2 if raw[b + 1] else b + 0.5
    return round((face_b - face_a) / PX_PER_MM * scale / 1000, 3)


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    if len(a) == 8 and a[0] == "span":
        print(span(Path(a[1]), int(a[2]), int(a[3]), a[4], float(a[5]), float(a[6]), float(a[7])))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
