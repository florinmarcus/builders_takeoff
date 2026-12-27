"""Made-up sheets for the tests of the front door: drawn here, every name and number invented."""
from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from bim.reader.job.drawing_list import read_page
from bim.reader.job.page_view import view

MM = 25.4 / 72
A3, A1 = (420, 297), (841, 594)


class Sheet:
    """One page, drawn in paper mm."""

    def __init__(self, size=A1, doc=None, grey=0.0):
        self.grey = grey
        self.doc = doc or pymupdf.open()
        self.size = size
        self.pg = self.doc.new_page(width=size[0] / MM, height=size[1] / MM)
        self.ops = []                                       # one stream for all lines: a call for each is slow

    def text(self, x, y, s, mm=3.0):
        self.pg.insert_text((x / MM, y / MM), s, fontsize=mm / MM)

    def line(self, a, b, w=0.25):
        self.ops.append(f"{w / MM:.3f} w {a[0] / MM:.2f} {(self.size[1] - a[1]) / MM:.2f} m {b[0] / MM:.2f} {(self.size[1] - b[1]) / MM:.2f} l S")

    def wall(self, x0, y0, x1, y1):
        """A hatched strip."""
        self.pg.draw_rect((x0 / MM, y0 / MM, x1 / MM, y1 / MM), color=(self.grey,) * 3, width=0.3 / MM)
        for k in range(int((x1 - x0 + y1 - y0) / 1.5)):
            d = k * 1.5
            a = (x0 + d, y0) if d <= x1 - x0 else (x1, y0 + d - (x1 - x0))
            b = (x0, y0 + d) if d <= y1 - y0 else (x0 + d - (y1 - y0), y1)
            self.line(a, b, 0.2)

    def plan(self, x, y, w, h, rooms=("Kitchen", "Hall", "Lounge"), scale=50, dims=True):
        t = 6
        for box in ((x, y, x + w, y + t), (x, y + h - t, x + w, y + h), (x, y, x + t, y + h), (x + w - t, y, x + w, y + h), (x + w / 2, y, x + w / 2 + t, y + h)):
            self.wall(*box)
        for i, r in enumerate(rooms):
            self.text(x + 12 + (i % 2) * w / 2, y + 25 + 25 * i, r)
        if dims:
            for k, parts in enumerate(((1.0,), (0.4, 0.6), (0.25, 0.35, 0.4))):
                self.dims(x, y - 14 - 8 * k, [w * p for p in parts], scale)

    def dims(self, x, y, parts, scale):
        self.line((x, y), (x + sum(parts), y), 0.1)
        for p in [0, *parts]:
            x += p
            self.line((x - 1, y + 1), (x + 1, y - 1), 0.2)
            if p:
                self.text(x - p / 2 - 4, y - 0.8, str(round(p * scale)), 2.5)

    def titled(self, x, y, s, scale="1 : 50"):
        self.text(x, y, s, 6.5)
        if scale:
            self.text(x, y + 7, scale, 4)

    def block(self, title, number="QX/300", rev="A", scale="1 : 50", size="A1"):
        w, h = self.size
        x, y = w - 100, h - 90
        for dx, dy, label, value in ((0, 0, "Title:", title), (0, 25, "Scale:", scale), (40, 25, "Size:", size), (0, 45, "Drawing No:", number), (60, 45, "Rev:", rev), (0, 65, "Drawn:", "zz")):
            self.text(x + dx, y + dy, label, 2)
            self.text(x + dx, y + dy + 5, value, 4)

    def done(self):
        xref = self.doc.get_new_xref()
        self.doc.update_object(xref, "<<>>")
        self.doc.update_stream(xref, (f"q {self.grey} G\n" + "\n".join(self.ops) + "\nQ").encode())
        self.pg.insert_text((1, 1), " ", fontsize=1)         # so that the page has a content list to add to
        self.doc.xref_set_key(self.pg.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [xref, *self.pg.get_contents()]) + "]")

    def save(self, to):
        self.done()
        self.doc.save(to)
        return to


def two_plans(tmp_path, name="a.pdf", title="Floor Plans", number="QX/300", rev="A", **more):
    s = Sheet()
    for x, t, rooms in ((60, "Ground Floor Plan", ("Kitchen", "Hall", "Lounge")), (400, "First Floor Plan", ("Bedroom", "Landing", "Bathroom"))):
        s.plan(x, 100, 240, 260, rooms, **more)
        s.titled(x, 400, t)
    s.block(title, number, rev)
    return s, tmp_path / name


def read(*files):
    pages, n = [], 1
    for f in files:
        for i in range(pymupdf.open(f).page_count):
            pages.append(read_page(len(pages) + 1, view(f, i), n))
            n += len(pages[-1].drawings)
    return pages


UP = ("Bedroom", "Landing", "Bathroom")


def one(title, number="QX/301", rev="A", own="", note="1 : 50", plan=True, size=A1, bscale="1 : 50", bsize="A1", rooms=("Kitchen", "Hall", "Lounge"), w=240, h=260, scale=50, dims=True, after=None):
    """A sheet with one plan. `title`: in the title block; `own`: printed under the drawing, "|" between two lines."""
    s = Sheet(size)
    if plan:
        s.plan(80, 100, w, h, rooms, scale=scale, dims=dims)
    lines = own.split("|") if own else []
    for k, line in enumerate(lines):
        s.text(80, 140 + h + 8 * k, line, 6.5)
    if lines and note:
        s.text(80, 140 + h + 8 * len(lines), note, 4)
    s.block(title, number, rev, bscale, bsize)
    if after:
        after(s)
    return s


def ground(number="QX/301", **more):
    return one("Ground Floor Plan", number, **more)


def first(number="QX/302", **more):
    return one("First Floor Plan", number, rooms=UP, **more)


def house_in_single_lines(grey, w):
    """The old house, in thin or grey single lines, against the new part."""
    def after(s):
        for x0, y0, x1, y1 in ((330, 100, 560, 103), (330, 357, 560, 360), (557, 100, 560, 360)):
            s.pg.draw_rect((x0 / MM, y0 / MM, x1 / MM, y1 / MM), color=(grey,) * 3, width=w / MM)
        for x, y, room in ((360, 160, "Dining Room"), (460, 160, "Study"), (430, 250, "Bedroom")):
            s.text(x, y, room)
    return after
