"""Every printed number of a sheet that may be a height, with an id: L a level, V an upright dimension, T any other text with such a number,
N a thickness in a note (design: architecture/design/heights.md, "The printed numbers"). Plain code, no AI."""
from __future__ import annotations

import math
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from bim.bimmodel.room_rules import ROOM_H_M
from bim.reader.job.level_finders.dimensions import dimension_marks
from bim.reader.job.level_finders.runs import ACROSS, UP
from bim.reader.job.level_sheet import Box, LevelSheet, TextItem
from bim.reader.job.levels import find_levels

CEILING_PLAN, SECTION, SAYS = "ceiling plan", "section", "says a ceiling height"      # what a sheet is, for heights
CEILING_WORD = re.compile(r"ceil|(?<![a-z])(?:clg|fcl|fch|cl|ch|c/h|c\.h\.?)(?![a-z])", re.IGNORECASE)
GLUED = re.compile(r"(?:^|[^a-z])(?:clg|fcl|fch|cl|ch|c/h)$", re.IGNORECASE)          # CH2400: a ceiling word runs into its number
NUMBER = re.compile(r"\d(?:[\d.,]*\d)?")
UNIT = re.compile(r"\s?(?:mm|m)(?![\w²³])", re.IGNORECASE)
NOT_A_LENGTH = re.compile(r"\s?(?:W/|kN|kg|%|°|sq|m\s?[2²3³]|mm\s?[2²]|[x×]\s?\d)|[-/:]\d|[A-Za-z]", re.IGNORECASE)
AFTER_BY = re.compile(r"(?:\d\s?(?:mm|m)?\s?[x×:]|\w[-/.]|[-−])\s?$|\w,$", re.IGNORECASE)
DASH = re.compile(r"(?<=[A-Za-z).])(?:\s?[-−]\s|[-−])$")                                # "CH - 2400", "CH-2400": it parts the words from the number
THICKNESS = re.compile(r"(?<![\w.,/x×])(\d{1,3}(?:\.\d)?)\s?mm(?![\w²])", re.IGNORECASE)
THICK_M = (0.002, 0.45)       # a layer of a floor or a ceiling
LONGEST = 12                  # words of a text that prints a height, at most
NAMED = 12.0                  # a tag's room name is at most this many letter heights off
BESIDE = 3.0                  # words this many letter heights from a number stand beside it
STOREY_M = 1.8                # two levels this far apart may be a floor and a ceiling


@dataclass(frozen=True)
class PrintedNumber:
    id: str                   # S2.V3: the sheet's id, and the number's own
    kind: str                 # L, V, T or N
    metres: float
    text: str                 # its text, as printed
    beside: tuple[str, ...]   # the words printed next to it, the nearest first
    sheet: str
    page: int
    box: Box
    room: str = ""            # the printed name of the room it stands in, as code sees it; "" when none is near

    def listed(self) -> str:
        """Its line in the AI's list. Two numbers of one text have the same words, so each says which it is."""
        if self.kind == "N":
            return f'- {self.id}: the {self.metres * 1000:g} mm of "{self.text}"'
        which = f"the {self.metres:g} m of " if self.kind == "T" and len(heights_in(self.text)) > 1 else ""
        return f'- {self.id}: {which}"{self.text}"' + (f", beside it: {' | '.join(self.beside)}" if self.beside else "")


def heights_in(text: str) -> list[float]:
    """The numbers of a text that may be a room's height, metres, whatever its words: a whole number is mm, a decimal is m."""
    out = []
    for m in NUMBER.finditer(text):
        before, after = text[:m.start()], text[m.end():]
        if CEILING_WORD.search(before):
            before = DASH.sub(" ", before)
        unit = UNIT.match(after)
        if (re.search(r"[A-Za-z0-9]$", before) and not GLUED.search(before)) or AFTER_BY.search(before) or (not unit and NOT_A_LENGTH.match(after)):
            continue
        n = _metres(m[0], bool(unit))
        if n is not None and ROOM_H_M[0] <= n <= ROOM_H_M[1]:
            out.append(n)
    return out


def _metres(digits: str, unit: bool) -> float | None:
    if re.fullmatch(r"\d{4}(?:\.\d)?|\d,\d{3}", digits):
        return round(float(digits.replace(",", "")) / 1000, 4)
    if re.fullmatch(r"\d\.\d{2,3}", digits) or (unit and re.fullmatch(r"\d\.\d", digits)):
        return float(digits)
    return None


def printed_numbers(sheet: LevelSheet, sheet_id: str, kind: str, rooms: Collection[str] = ()) -> list[PrintedNumber]:
    """The sheet's numbers with their ids. Off a section or a ceiling plan a text needs a ceiling word to count.
    `rooms`: the names of the house's rooms."""
    of = {t.id: t for t in sheet.texts}
    called = {plain(r) for r in rooms}
    names = [t for t in sheet.texts if plain(t.text) in called]
    spans = {m.text.id: (m.lo, m.hi) for m in dimension_marks(sheet, UP)}

    def one(name: str, letter: str, metres: float, t: TextItem) -> PrintedNumber:
        return PrintedNumber(f"{sheet_id}.{name}", letter, metres, t.text, _beside(t, sheet.texts), sheet.drawing, sheet.page, t.box, _room(t, spans.get(t.id) if letter == "V" else None, names))
    out = [one(c.id, c.kind, c.value.number, of[c.text]) for c in find_levels(sheet) if c.text is not None]
    taken = {c.text for c in find_levels(sheet)} | {m.text.id for m in dimension_marks(sheet, ACROSS)}
    may = [(t, n) for t in sheet.texts if t.id not in taken and len(t.text.split()) <= LONGEST and (kind != SAYS or CEILING_WORD.search(t.text)) for n in heights_in(t.text)]
    out += [one(f"T{i}", "T", n, t) for i, (t, n) in enumerate(may, 1)]
    if kind == SECTION:
        notes = {t.text: t for t in reversed(sheet.texts)}                 # a note printed twice counts once, the first
        layers = [(t, float(m[1]) / 1000) for t in reversed(notes.values()) for m in THICKNESS.finditer(t.text)]
        out += [one(f"N{i}", "N", round(n, 4), t) for i, (t, n) in enumerate(((t, n) for t, n in layers if THICK_M[0] <= n <= THICK_M[1]), 1)]
    return out


def plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _room(t: TextItem, span: tuple[float, float] | None, names: Sequence[TextItem]) -> str:
    """The nearest room name. An upright dimension's stands between its ends, and no farther off than it is long."""
    if span:
        near = [(abs(o.centre[0] - t.centre[0]), o.id, o.text) for o in names if span[0] <= o.centre[1] <= span[1]]
    else:
        near = [(math.dist(o.centre, t.centre), o.id, o.text) for o in names]
    away, _, name = min(near, default=(math.inf, 0, ""))
    return name if away <= (span[1] - span[0] if span else NAMED * t.height) else ""


def marks(numbers: Sequence[PrintedNumber]) -> list[tuple[Box, str]]:
    """What is drawn on the sheet: a box for each text, with the ids of all its numbers. Thicknesses are in the list only."""
    out: dict[Box, list[str]] = {}
    for x in numbers:
        if x.kind != "N":
            out.setdefault(x.box, []).append(x.id)
    return [(box, " ".join(ids)) for box, ids in out.items()]


def may_hold(numbers: Sequence[PrintedNumber]) -> bool:
    """A number that may be a room's height, or two levels as far apart as one."""
    levels = [x.metres for x in numbers if x.kind == "L"]
    return any(x.kind in "VT" and ROOM_H_M[0] <= x.metres <= ROOM_H_M[1] for x in numbers) or (len(levels) > 1 and max(levels) - min(levels) >= STOREY_M)


def _beside(t: TextItem, texts: Sequence[TextItem]) -> tuple[str, ...]:
    """The words, no number of their own alone, written the same way up and next to this text."""
    reach, near = BESIDE * t.height, []
    for o in texts:
        if o.id == t.id or o.turned != t.turned or not re.search(r"[A-Za-z]{2}", o.text):
            continue
        dx, dy = (max(o.box[k] - t.box[k + 2], t.box[k] - o.box[k + 2], 0.0) for k in (0, 1))
        if max(dx, dy) <= reach:
            near.append((dx + dy, o.id, o.text))
    return tuple(words for _, _, words in sorted(near)[:3])
