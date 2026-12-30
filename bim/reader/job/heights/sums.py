"""A height from the ids the AI picked: code reads each number and does the sum, or says why the pick cannot be what it says
(design: architecture/design/heights.md, "The sums, and two looks")."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from bim.bimmodel import Basis
from bim.bimmodel.room_rules import ROOM_H_M
from bim.reader.job.heights.labels import LAYERS, LEVELS, ONE, WAYS
from bim.reader.job.heights.own_words import (
    denied,
    limited,
    names_ceiling,
    names_what_layers_hang_from,
)
from bim.reader.job.heights.printed import CEILING_WORD, PrintedNumber

FLOOR_TO_FLOOR_M = (2.0, 6.0)                         # storey-height: bim-model.md


@dataclass(frozen=True)
class Sum:
    metres: float | None                              # None: refused
    basis: Basis
    how: str                                          # the printed words of each number in it
    sheet: str
    page: int
    refused: str = ""
    start: PrintedNumber | None = None                # what a sum starts from; None: one printed number
    rival: float | None = None                        # what it would be, where only its words refuse it and they name a ceiling: it still speaks against another height
    doubt: str = ""                                   # why it is no sure height, though nothing refuses it


def work_out(k: Mapping, numbers: Mapping[str, PrintedNumber]) -> Sum:
    """The floor to ceiling height a pick gives."""
    first, less = numbers[k["id"]], [numbers[i] for i in k.get("less", [])]
    got = _sum(first, less, _refused(k["is"], first, less), ROOM_H_M)
    if got.metres is not None and first.kind == "L" and (wanting := _no_word_for(k["is"], first)):
        low = next(x for x in less if x.kind == "L")
        return replace(got, doubt=f"{got.metres:.3f} m is assumed: it is {first.text!r} less {low.text!r} ({first.sheet}, page {first.page}){wanting}")
    if got.metres is not None or not (k["is"] == LAYERS or any(CEILING_WORD.search(w) for w in (first.text, *first.beside))):
        return got
    by_words = got.refused in (denied(first, level=k["is"] == LEVELS), *map(limited, (first, *less)))
    return replace(got, rival=_sum(first, less, "", ROOM_H_M).metres if by_words else None)


def _no_word_for(way: str, top: PrintedNumber) -> str:
    """What the words of the upper level do not say, or "": they have to say it is the top of the room."""
    if way == LEVELS:
        return "" if names_ceiling(top) else ", and no word says the first is a ceiling's level"
    return "" if names_what_layers_hang_from(top) else " and the layers under it, and no word says the first is a floor, a slab or a roof they hang from"


def floor_to_floor(k: Mapping, numbers: Mapping[str, PrintedNumber]) -> Sum:
    first, less = numbers[k["id"]], [numbers[i] for i in k.get("less", [])]
    levels = first.kind == "L"
    wrong = "" if ([x.kind for x in less] == ["L"] if levels else not less and first.kind in "VT") else "floor to floor is one height, or a level less a level"
    return _sum(first, less, wrong or _cannot_add(first, less), FLOOR_TO_FLOOR_M)


def level(i: str, numbers: Mapping[str, PrintedNumber]) -> Sum:
    x = numbers[i]
    refused = f"{x.text!r} is not a level" if x.kind != "L" else limited(x)
    return Sum(None if refused else x.metres, Basis.DIMENSIONED, _words(x), x.sheet, x.page, refused)


def _refused(way: str, first: PrintedNumber, less: list[PrintedNumber]) -> str:
    if way not in WAYS:
        raise ValueError(f"{way!r} is not one of the ways to a height")
    kinds = [x.kind for x in less]
    if len({(x.id) for x in (first, *less)}) <= len(less):
        return "one number stands in it twice"
    if first.kind == "N":
        return f"{first.text!r} is a thickness, not a height"
    if way == ONE:
        if less:
            return "floor to ceiling is one number, with nothing less"
        if first.kind == "L":
            return f"{first.text!r} is a level, not a height"
        return denied(first)
    if way == LEVELS:
        return "it takes a level less a level" if first.kind != "L" or kinds != ["L"] else denied(first, level=True) or _cannot_add(first, less)
    if way == LAYERS:
        if (first.kind == "L") != ("L" in kinds) or kinds.count("L") > 1:
            return "a level takes a level off it, and a height takes none"
        if not [x for x in kinds if x != "L"]:
            return "it has nothing less than a height"
    return _cannot_add(first, less)


def _cannot_add(first: PrintedNumber, less: list[PrintedNumber]) -> str:
    """No sum has a limit in it. And levels of two drawings may go by two datums."""
    if why := next(filter(None, map(limited, (first, *less))), ""):
        return why
    there = {(x.sheet, x.page) for x in (first, *less) if x.kind == "L"}
    return "a level less a level of two sheets" if len(there) > 1 else ""


def _words(x: PrintedNumber) -> str:
    own = next((w for w in x.beside if CEILING_WORD.search(w)), "") if x.kind == "V" else ""
    return f"'{x.text}'" + (f" '{own}'" if own else "")


def _sum(first: PrintedNumber, less: list[PrintedNumber], refused: str, limits: tuple[float, float]) -> Sum:
    metres = round(first.metres - sum(x.metres for x in less), 4)
    how = _words(first) + "".join(f" less {x.metres:g} ({_words(x)}" + (f", {x.sheet}, page {x.page}" if (x.sheet, x.page) != (first.sheet, first.page) else "") + ")" for x in less)
    if not refused and not limits[0] <= metres <= limits[1]:
        refused = f"{metres:.3f} m is not {limits[0]} to {limits[1]} m"
    return Sum(None if refused else metres, Basis.CALCULATED if less else Basis.DIMENSIONED, how, first.sheet, first.page, refused, first if less else None)
