"""Every way a printed size can be unsure, for a window, an outside door and an inside door: the whole table of architecture/design/bim-reader-job.md, "When a
printed size is unsure" (W1.446), not examples of it. Each sheet is a drawn table read by the readers themselves; what is expected is worked out here from what was
printed, not by the code under test. Invented sizes."""
from __future__ import annotations

from collections import Counter
from functools import cache
from itertools import product

import pytest

from bim.reader.job import door_schedule as ds
from bim.reader.job.door_tags import printed_size
from bim.reader.job.opening_schedule import read_rows, settle
from bim.reader.job.schedule_sheets import Sheet, by_file, other_sizes, pick, pick_door
from tests.test_outside_openings import table

# ---- what one sheet prints -----------------------------------------------------------------------------------------

STATES = ("known", "doubt word", "word not known", "heading not known", "not read", "a line under its row")          # of the words beside its size


def printed(heading: str, size: str, state: str) -> tuple[str, str, list[list[str]]]:
    """(the heading, the cell, more rows) of one column in this state."""
    return {"known": (heading, size, []), "doubt word": (heading, f"{size} TBC", []), "word not known": (heading, f"{size} nib", []), "heading not known": (f"{heading} nib", size, []),
            "not read": (heading, f"{size.split()[0]} by site", []), "a line under its row": (heading, size, [["", "870 x 1990"]])}[state]


# kind: (heading, size) columns, all in the sheet's state; every one of them is within 15% of the width drawn but "far"
OPENING = {"the hole": [("Structural opening", "1110 x 2130")], "another hole": [("Structural opening", "1200 x 2130")], "a hole far off": [("Structural opening", "1500 x 2130")],
           "two holes": [("Structural opening", "1110 x 2130"), ("S.O. size", "1500 x 2130")], "two holes that fit": [("Structural opening", "1110 x 2130"), ("S.O. size", "1200 x 2130")],
           "a frame that goes in": [("Frame size", "1090 x 2110")], "a frame that does not": [("Frame size", "1100 x 2450")], "a leaf": [("Leaf size", "1000 x 2050")],
           "of nothing said": [("Size", "1110 x 2130")], "its hole and frame": [("Structural opening", "1110 x 2130"), ("Frame size", "1090 x 2110")],
           "its width alone": [("S.O. width", "1110")]}
DOOR = {"the leaf": [("Leaf size", "826 x 2040")], "another leaf": [("Leaf size", "900 x 2040")], "a leaf far off": [("Leaf size", "1500 x 2040")],
        "two leaves": [("Leaf size", "826 x 2040"), ("Door leaf size", "900 x 2040")], "its hole": [("Structural opening size", "926 x 2100")],
        "its leaf and hole": [("Leaf size", "826 x 2040"), ("Structural opening size", "926 x 2100")], "its width alone": [("Leaf width", "826")]}
ALONE = ("nothing", "twice", "a sill")                                 # what has no state: no size; the tag twice, with two sizes; one side of something else
HOLES = ("Structural opening", "Structural opening size", "S.O. size", "S.O. width")


def _all(kinds: dict) -> list[tuple[str, str]]:
    return [*product(kinds, STATES), *((k, "known") for k in ALONE)]


@cache
def page(what: tuple[str, str], inside: bool):
    kind, state = what
    kinds = DOOR if inside else OPENING
    first = next(iter(kinds.values()))[0]
    if kind == "nothing":
        rows = [["Door ref", first[0]], ["Q-01", ""]]
    elif kind == "twice":
        rows = [["Door ref", first[0]], ["Q-01", first[1]], ["Q-01", "1500 x 2130"]]
    elif kind == "a sill":
        rows = [["Door ref", first[0], "Sill height"], ["Q-01", "", "900"]]
    else:
        columns = [printed(h, s, state) for h, s in kinds[kind]]
        rows = [["Door ref", *(c[0] for c in columns)], ["Q-01", *(c[1] for c in columns)], *([[*columns[0][2][0], *([""] * (len(columns) - 1))]] if columns[0][2] else [])]
    words, rules = table(rows)
    return ([*words, ("Door", (1, -4, 5, -2)), ("schedule", (6, -4, 14, -2))] if inside else words), rules


def sizes(what: tuple[str, str], inside: bool) -> list[tuple[str, float, float]]:
    """The sizes a person reads there: (of the hole or not, width, height)."""
    kind, state = what
    if kind in ALONE or state == "not read":
        return []
    if kind == "its width alone" and (state in ("doubt word", "word not known") or (state == "heading not known" and not inside)):
        return []                                                       # one side is read only when it stands alone in its cell, under words we know
    return [("hole" if h in HOLES else "own", *(int(x) / 1000 for x in s.split(" x ")), *([] if " x " in s else [None])) for h, s in (DOOR if inside else OPENING)[kind]]


def card_sizes(what: tuple[str, str]) -> list[tuple[str, float, float | None]]:
    """A card is read by the reader for windows, which takes no side under a heading it does not know."""
    return [] if what == ("its width alone", "heading not known") else sizes(what, True)


def full(each) -> list:
    """Without a width that another size has too, with its height."""
    return sorted({x for x in each if x[1] is not None or not any(y[0] == x[0] and y[1] is not None for y in each)}, key=str)


def unsure(what: tuple[str, str]) -> bool:
    return what[1] != "known"


# ---- a window or an outside door: one path for both -----------------------------------------------------------------

def goes_in(a, hole):
    return all(x is None or h is None or -0.01 <= h - x <= 0.2 for x, h in zip(a[1:], hole[1:], strict=True))


def expected(sheets, drawn) -> tuple[str, float | None, float | None]:
    """(held, held asked or asked; the width; the height)"""
    if any(k == "twice" for k, _ in sheets):
        return "asked", None, None
    seen = []
    for s in sheets:                                                    # a sheet that names the hole says its other sizes are of other things
        here = sizes(s, False)
        seen += [x for x in here if x[0] == "hole"] or here
    holes = [x for x in seen if x[0] == "hole"]
    seen = [x for x in seen if x[0] == "hole" or s_bare(sheets, x) or not any(goes_in(x, h) for h in holes)]
    each = full({x[1:] for x in seen})
    fit = [x for x in each if drawn and drawn[0] * 0.85 <= x[0] <= drawn[1] * 1.15]
    if len(each) != 1 and len(fit) != 1:
        return "asked", None, None
    width, high = held = each[0] if len(each) == 1 else fit[0]
    named = [x for x in seen if x[0] == "hole" and x[1] == width]
    if named and not any(x[2] == high for x in named):
        high = None                                                     # the hole's width, and a height that is not said to be the hole's
    more = any(x[2] is not None for s in sheets for x in sizes(s, False)) or any(k == "a sill" for k, _ in sheets)
    sure = named and not any(map(unsure, sheets)) and (not drawn or held in fit) and not (high is None and more)          # another height is printed: whose?
    return "held" if sure else "held, asked", width, high


def s_bare(sheets, x) -> bool:
    """Its heading says nothing of what it is of, so it may be the hole's: it is no frame that goes in."""
    return any(k == "of nothing said" and x in sizes((k, st), False) for k, st in sheets)


@pytest.mark.parametrize("drawn", [(1.10, 1.12), (3.0, 3.1), None], ids=["the drawing fits", "it fits none", "nothing drawn"])
def test_a_window_or_an_outside_door_whatever_two_sheets_print(drawn):
    ways = _all(OPENING)
    names = ("a.pdf", "b.pdf")
    read = {(w, n): Sheet(n, 1, read_rows([page(w, False)])) for w in ways for n in names}
    wrong, seen = [], Counter()
    for sheets in [*((w,) for w in ways), *product(ways, repeat=2)]:
        got = pick("Q01", [read[w, n] for w, n in zip(sheets, names, strict=False)], drawn, "outside")
        size = settle(got.row, drawn)
        how = "asked" if size.width is None else "held" if size.sure and not got.why else "held, asked"
        says = " ".join((got.why, got.how, *size.doubts))
        seen[how] += 1
        if (how, size.width, size.height) != expected(sheets, drawn):
            wrong.append((sheets, how, size.width, size.height, expected(sheets, drawn), says))
        elif how == "held, asked" and len(sheets) == 2:                 # each sheet in doubt is named
            wrong += [(sheets, f"{n} is not named", says) for w, n in zip(sheets, names, strict=True) if unsure(w) and f"{n}, page 1" not in says]
        elif how == "asked" and not says:
            wrong.append((sheets, "no question"))
    assert not wrong, (len(wrong), wrong[:8])
    assert all(seen[h] for h in ("held, asked", "asked"))


# ---- an inside door ---------------------------------------------------------------------------------------------------

def door_row(what):
    """The door schedule's own reading; a heading with a word it does not know is taken as the AI has said it."""
    return ds.read_pages([page(what, True)], {ds._plain(f"{h} nib"): "leaf" if "eaf" in h else "hole" for h, _ in (*DOOR["its leaf and hole"], *DOOR["two leaves"], *DOOR["its width alone"])}, choose=False)


def chosen(row):
    return row.hole_w, row.hole_h, row.leaves, row.rooms, row.fire


def door_result(schedules, cards, drawn):
    files, _ = by_file({n: door_row(w) for w, n in zip(schedules, ("a.pdf", "b.pdf"), strict=False)})
    wide = (drawn, None) if drawn else (None, 1.0)
    if not any("Q-01" in x for x in files.values()):
        return "asked", None, "Q-01 is in no schedule", ds.Row("Q-01", (), None, None, (), "not told", "not said", "in no schedule")
    row, how = pick_door("Q-01", files, 1, *wide)
    size = printed_size(row, 1, *wide)
    other = other_sizes("Q-01", row, [Sheet(f"card{n}.pdf", 1, read_rows([page(w, True)])) for n, w in enumerate(cards)], *wide)
    says = [*size.doubts, *([other] if other else [])]
    width = size.leaf_w if size.leaf_w is not None else size.hole_w
    return "asked" if width is None else "held, asked" if says else "held", width, " ".join((*says, how)), row


def own(what) -> list[tuple[str, float, float]]:
    """What a door schedule gives: two columns that differ give none."""
    return [] if what[0] == "two leaves" else sizes(what, True)


def door_expected(schedules, drawn):
    """A door schedule's row is sure only when every cell of it is read, a sill's too (W1.259)."""
    if any(k == "twice" for k, _ in schedules):
        how, width = "asked", None
    else:
        lines = [{x[0]: x[1:] for x in own(s)} for s in schedules]
        used = [x.get("own", x.get("hole")) if drawn else x.get("hole", x.get("own")) for x in lines if x]
        each = full(used)
        fit = [x for x in each if abs(x[0] - (drawn or 1.0)) <= 0.15 * (drawn or 1.0)]
        chosen = each if len(each) == 1 else fit if len(fit) == 1 else []
        rows = [x for x, u in zip([x for x in lines if x], used, strict=True) if u[0] in [x[0] for x in chosen]]
        clean = not any(unsure(s) or s[0] in ("two leaves", "a sill") for s in schedules) and chosen == fit and all(x == rows[0] for x in rows)
        how, width = ("asked", None) if not chosen else ("held" if clean else "held, asked", (rows[0].get("own") or rows[0]["hole"])[0] if all(x == rows[0] for x in rows) else ...)
    return how, width


@pytest.mark.parametrize("drawn", [0.83, 3.0, None], ids=["the leaf drawn fits", "it fits none", "no leaf drawn: the break in the wall"])
def test_an_inside_door_whatever_two_door_schedules_print(drawn):
    ways = _all(DOOR)
    wrong = []
    for schedules in [*((w,) for w in ways), *product(ways, repeat=2)]:
        got, want = door_result(schedules, (), drawn), door_expected(schedules, drawn)
        if got[0] != want[0] or want[1] not in (..., got[1]):
            wrong.append((schedules, got[:3], want))
        elif got[0] == "held, asked" and len(schedules) == 2 and schedules[0] != schedules[1]:
            wrong += [(schedules, f"{n} is not named", got[2]) for w, n in zip(schedules, ("a.pdf", "b.pdf"), strict=True) if unsure(w) and n not in got[2]]
        if len(schedules) == 2:                                          # the order of the files chooses nothing, whatever is held
            wrong += [(schedules, "the order chose")] if chosen(door_result(schedules[::-1], (), drawn)[3]) != chosen(got[3]) else []
        if len(schedules) == 2 and got[0] == "asked":                    # nobody chose
            wrong += [(schedules, "a size is held", got[3])] if (got[3].leaves, got[3].hole_w, got[3].hole_h) != ((), None, None) else []
    assert not wrong, (len(wrong), wrong[:8])


@pytest.mark.parametrize("drawn", [0.83, 3.0, None], ids=["the leaf drawn fits", "it fits none", "no leaf drawn: the break in the wall"])
def test_an_inside_door_with_a_card_whatever_both_print(drawn):
    """The card gives no size. It asks when its size may be this door's and differs or is in doubt, or when its size is not read."""
    wrong = []
    for schedule, card in product(_all(DOOR), repeat=2):
        alone, got = door_result((schedule,), (), drawn), door_result((schedule,), (card,), drawn)
        least, most = (drawn, drawn + 0.2) if drawn else (1.0, 1.0)
        here = card_sizes(card)
        here = [x for x in here if x[0] == "hole"] or here
        may = not here or any(least * 0.85 <= x[1] <= most * 1.15 for x in here)
        if got[1] != alone[1]:
            wrong.append((schedule, card, "the card changed the size", alone[1], got[1]))
        doubted = unsure(card) or card[0] == "twice"
        if doubted and may and "card0.pdf" not in got[2]:
            wrong.append((schedule, card, "its doubt is lost", got[2]))
        if doubted and may and got[0] == "held":
            wrong.append((schedule, card, "held as sure"))
        if not doubted and alone[0] != "asked":
            told = own(schedule)
            other = any(not any(x[0] == t[0] and x[1] == t[1] and None in (x[2], t[2], None if x[2] == t[2] else 0) for t in told) if any(x[0] == t[0] for t in told) else not any(goes_in(*((x, t) if t[0] == "hole" else (t, x))) for t in told)
                        for x in here if least * 0.85 <= x[1] <= most * 1.15)
            if ("card0.pdf" in got[2]) != other:
                wrong.append((schedule, card, "another size, and no question" if other else "a question on one size", got[2]))
    assert not wrong, (len(wrong), wrong[:8])
