"""Room names, areas and sizes as a sheet prints them, and its own room list. Plain text and places in paper mm, no drawing file
(design: architecture/design/bim-reader-job.md, "Room names, areas and sizes"). `asked` gives the texts the AI is asked about, by id; what it said goes
into `room_names`, which with no answer decides alone.
Every number is the page's own text. An area code cannot tie to a name or to a row of the room list is given back with an id.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from bim.bimmodel.room_rules import AREA_PCT, PRINT_MOST

WORDS = json.loads((Path(__file__).parent / "room_words.json").read_text())
PARTS = re.compile(r"\s*(?:[/&+,\n]|\band\b|\bwith\b)\s*", re.IGNORECASE)          # two names of one space: "Landing / void"
ASIDE = re.compile(r"\b(?:under|over|above|below|beside|to)\b", re.IGNORECASE)              # what stands after it is another space: "Void over kitchen" is a void, "Store under stairs" a store
ELSEWHERE = re.compile(r"\b(?:above|below|beneath|over)\W*$", re.IGNORECASE)              # a name that ends so is of a room on another floor: "Dining below"
UPPER = re.compile(r"\b(?:double|triple)[- ]height\b|\bupper part of\b", re.IGNORECASE)              # the room of the floor below, seen from this one
NO_FLOOR = re.compile(r"\b(?:voids?|lifts?|elevators?|hoists?|hoistways?|shafts?|light[- ]?wells?)\b|\bopen[- ](?:to|over|below)\b", re.IGNORECASE)          # not the stair's own words
OVERHEAD = re.compile(r"\babove\W*$", re.IGNORECASE)              # "Void above", "Open to above": here there is floor
OPEN = re.compile(r"open$", re.IGNORECASE)          # what is left of "Open to below" and "Open over hall"
LEADING = 0.7                 # lines of one label: the white between them is at most this part of the taller line
ALIGN = 0.9                   # and they share their middle or their left edge within this part of it
ROW = 0.5                     # texts of one row of a list overlap by this part of the lower one
COLUMN_MM = 1.5               # the cells of one column start, or end, this close to each other
LIST_ROWS = 3                 # fewer rows with an area are no room list
LONGEST = 6                   # words in a room's name, at most
SIZE_M = (0.3, 60.0)
ROOM, HOME, NONE, UNSURE = "room", "home or storey", "no room name", "cannot tell"       # what the AI may say of a text

NUMBER = re.compile(r"[A-Z]{0,2}\d{1,3}(?:\.[A-Z0-9]{1,3}){1,3}")
SHORT = re.compile(r"[A-Z]{0,3}[.\-]?\d{1,4}[A-Z]?(?:[.\-][A-Z0-9]{1,3})*")      # a room's number in a list; on the plan only if listed
AREA = re.compile(r"(?<![\w.,/+\-])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(?:m\s?²|m\s?2(?!\d)|sq\.?\s?m(?:et(?:er|re)s?)?\b\.?|sqm\b)",
                  re.IGNORECASE)
AREA_SAID = re.compile(r"\bfloor\s+area\b|\barea\s*[:=]|^\W*area\W*$|\b(?:approx\.?|approximately)\b|[:=()\[\]~]",
                       re.IGNORECASE)                # words that label the number; "area" alone may be the name's: Dining Area.
INTERNAL = re.compile(r"\b(?:gia|nia|(?:gross|net)\s+internal(?:\s+(?:floor\s+)?area)?)\b", re.IGNORECASE)      # a home's or a storey's area: alone with its number it is no room's
AREA_SEEN = re.compile(r"\d\s*(?:m\s?²|m\s?2(?!\d)|sq\.?\s?m(?:et(?:er|re)s?)?\b|sqm\b)", re.IGNORECASE)     # an area, read or not
AREA_WHOLE = re.compile(r"[\d.,]*" + AREA_SEEN.pattern, re.IGNORECASE)          # the same with all its figures, to take out of a name
STRENGTH = re.compile(r"\d+\.\d+N")        # 7.3N, a block's strength
SCALE = re.compile(r"(?<![\d:])1\s*:\s*\d{1,4}(?!\d)|\bscale\b|\bnts\b", re.IGNORECASE)
# the shape of a word that is no part of a name: a tag (letters stuck to a number), a number, a level or a measure
TAG = re.compile(r"[^\W\d]{0,3}[.\-]?\d+[^\s]*|[+\-±]\S*\d\S*")
MEASURE = re.compile(r"(?<!\w)\d+(?:\.\d+)?\s*(?:mm|cm|m|kn)\b|[²³%°]|[+±]\s*\d", re.IGNORECASE)
IMPERIAL = re.compile(r"[\d.,]+\s*(?:sq\.?\s?ft|ft²|ft2|sqft)\b\.?", re.IGNORECASE)
SIZE = re.compile(r"(?<![\w.,])(\d+(?:\.\d+)?)\s*(mm|m)?\s*[x×X]\s*(\d+(?:\.\d+)?)\s*(mm|m)?(?![\w.,])")


@dataclass(frozen=True)
class Text:
    """One printed line. `box`: x0, y0, x1, y1 as the reader sees the sheet; `style`: font, height, colour, anything that
    tells one kind of text from another; `turned`: written up or down the sheet."""
    text: str
    box: tuple[float, float, float, float]
    style: tuple = ()
    turned: bool = False


@dataclass(frozen=True)
class RoomName:
    name: str
    at: tuple[float, float]             # the middle of the name's own lines
    number: str | None = None           # the room's number, as printed
    area: float | None = None           # m2, as printed
    size: tuple[float, float] | None = None      # width and length, m, as printed
    area_from: str | None = None        # plan or list
    listed: float | None = None         # the room list's area, where the plan prints another
    lines: tuple[Text, ...] = field(default=(), compare=False, repr=False)       # the lines its name is printed on


@dataclass(frozen=True)
class Listed:
    number: str | None
    name: str | None
    area: float


@dataclass(frozen=True)
class Printed:
    names: tuple[RoomName, ...]
    room_list: tuple[Listed, ...]
    unsure: tuple[tuple[str, Text], ...]         # T1 ...: may be a room's name; not taken
    lone_areas: tuple[tuple[str, Text], ...]     # A1 ...: area read, no name: anywhere on the sheet
    maybe: tuple[RoomName, ...] = ()             # what the unsure texts read as: the name, with a question, of a space that prints no other
    homes: tuple[RoomName, ...] = ()             # labels of a home or a storey, with the area printed with them: they name no room
    denied: tuple[RoomName, ...] = ()            # names code alone would read, and the AI says are none


def asked(texts: Iterable[Text], plan: tuple[float, float, float, float]) -> tuple[tuple[str, Text], ...]:
    """T1 ...: every line on the plan that is words. Its shape alone leaves one out, never which words they are."""
    return tuple((f"T{i}", t) for i, t in enumerate((t for t in dict.fromkeys(texts) if _inside(t, plan) and _is_words(t)), 1))


def _is_words(t: Text) -> bool:
    left = AREA_WHOLE.sub(" ", AREA.sub(" ", SIZE.sub(" ", IMPERIAL.sub(" ", " ".join(t.text.split())))))
    words = [w for w in left.split() if re.search(r"\w", w)]
    return len(words) <= LONGEST and not SCALE.search(t.text) and not MEASURE.search(left) and any(
        len(re.findall(r"[^\W\d]", w)) >= 2 and not TAG.fullmatch(w) for w in words)


def room_names(texts: Iterable[Text], plan: tuple[float, float, float, float], said: Mapping[Text, str] | None = None) -> Printed:
    """The names printed inside the box `plan`, and the room list printed anywhere on the sheet. `said`: what the AI calls each text of `asked`;
    None: it was not asked. A text of `asked` with no word, or a word that is none of the four, raises."""
    if said is not None:
        return _as_said(list(dict.fromkeys(texts)), plan, said)
    texts = list(dict.fromkeys(texts))
    rows = _rows([t for t in texts if not _inside(t, plan)])
    listed = [row for _, row in rows]
    known = {r.number for r in listed if r.number}
    parts = [p for p in (_part(t, known) for t in texts if _inside(t, plan)) if p]
    scales = [t for t in texts if SCALE.search(t.text)]
    labels = _labels([p for p in parts if not (p.name and _ends_in_plan(p.name) and any(_beside(p.text, t) for t in scales))])
    sure = {p.text.style for label in labels if _anchored(label) for p in label if p.name}
    if not sure:                                  # no area and no number on the plan: the style most room words are written in
        votes = Counter(p.text.style for label in labels for p in label if p.name and _is_room(p.name))
        sure = {max(votes, key=lambda s: (votes[s], str(s)))} if votes else set()
    names, unsure, tied = [], [], {t for t, _ in rows}
    for label in labels:
        said = [p for p in label if p.name]
        if not said:
            continue
        name = " ".join(p.name for p in said)
        if _anchored(label) or (said[0].text.style in sure and _is_room(name)):
            names.append(_named(label, name, said))
            tied |= {p.text for p in label if p.area is not None}
        elif said[0].text.style in sure or _is_room(name):
            unsure += [p.text for p in said]
    lone = [t for t in texts if AREA_SEEN.search(t.text) and t not in tied]
    return Printed(tuple(_with_list(names, listed)), tuple(listed), tuple((f"T{i}", t) for i, t in enumerate(unsure, 1)),
                   tuple((f"A{i}", t) for i, t in enumerate(lone, 1)))


def _as_said(texts: list[Text], plan, said: Mapping[Text, str]) -> Printed:
    ids = asked(texts, plan)
    if bad := [f"{i} {said.get(t)!r}" for i, t in ids if said.get(t) not in (ROOM, HOME, NONE, UNSURE)]:
        raise ValueError(f"not one of the four words: {', '.join(bad)}")
    alone = room_names(texts, plan)                            # its room list; and what it reads that the AI denies
    # a line whose shape kept it from the AI, and code alone reads as a name ("Den 1+2"): a doubt, never a yes and never lost
    missed = [t for t in dict.fromkeys(t for n in alone.names for t in n.lines) if t not in said]
    said = {**said, **dict.fromkeys(missed, UNSURE)}
    ids = (*ids, *((f"T{i}", t) for i, t in enumerate(missed, len(ids) + 1)))
    known = {r.number for r in alone.room_list if r.number}
    parts = []
    for t in (t for t in texts if _inside(t, plan)):
        if said.get(t) in (ROOM, HOME, UNSURE):
            parts.append(_part(t, known, said[t]))
        elif (p := _part(t, known)) and not p.name:            # a number, an area or a size on a line of its own
            parts.append(p)
    got, tied = {ROOM: [], HOME: [], UNSURE: []}, {t for t, _ in _rows([t for t in texts if not _inside(t, plan)])}
    for label in _labels([p for p in parts if p]):
        if rows := [p for p in label if p.name]:
            got[rows[0].said].append(_named(label, " ".join(p.name for p in rows).strip(" /"), rows))
            tied |= {p.text for p in label if p.area is not None}
    lone = [t for t in texts if AREA_SEEN.search(t.text) and t not in tied]
    unsure = tuple((i, t) for i, t in ids if said[t] == UNSURE)
    denied = [n for n in alone.names if all(said[t] == NONE for t in n.lines)]
    return Printed(tuple(_with_list(got[ROOM], list(alone.room_list))), alone.room_list, unsure,
                   tuple((f"A{i}", t) for i, t in enumerate(lone, 1)), tuple(got[UNSURE]), tuple(got[HOME]), tuple(denied))


def fits_no_room(printed: float, space: float, floor: float, alone: bool = False) -> bool:
    """A printed area that cannot be its space's own: over PRINT_MOST times the space, or it fits all the floor's spaces together and not this one.
    `alone`: the space is the floor's only one."""
    return printed > PRINT_MOST * space or (not alone and printed > space * (1 + AREA_PCT / 100) and abs(floor - printed) <= printed * AREA_PCT / 100)


def area_to_check(who: Sequence[RoomName]) -> tuple[float, str] | None:
    """The area the sheet gives for a space that holds these rooms, m2, and where it comes from. None when one of them has none."""
    own = [(n.area, "printed at the name" if n.area_from == "plan" else "from the sheet's room list") if n.area is not None
           else (n.size[0] * n.size[1], "calculated from the printed sizes") if n.size else None for n in who]
    if not own or None in own:
        return None
    if len(own) == 1:
        return own[0]
    return sum(a for a, _ in own), "summed: " + " + ".join(f"{a:g} ({how})" for a, how in own)


def rooms_among(names: Sequence[RoomName]) -> list[RoomName]:
    """The rooms these printed names stand for, when all are printed in one space. One room may be named twice: with the same
    number and area, or once more with neither. Two that say nothing to tell them apart count as two."""
    out: list[RoomName] = []
    for n in sorted(names, key=lambda n: (n.number is None, n.area is None)):
        bare = n.number is None and n.area is None
        same = [o for o in out if _key(o.name) == _key(n.name) and (
            (o.number, o.area) == (n.number, n.area) and not bare or (bare and (o.number is not None or o.area is not None)))]
        if not same:
            out.append(n)
    return out


@dataclass(frozen=True)
class _Part:
    """A line and what it says."""
    text: Text
    name: str | None = None
    number: str | None = None
    area: float | None = None
    size: tuple[float, float] | None = None
    said: str | None = None             # what the AI calls it: a room, a home or storey, or it cannot tell


def _part(t: Text, known: Collection[str] = (), said: str | None = None) -> _Part | None:
    """What one line may add to a room's label; None when it is a dimension, a tag, a level or a note. `known`: the numbers the
    sheet's room list gives, so K52 is a room's there and a door's elsewhere. `said`: the AI calls it a name, so its words are not judged here."""
    left = IMPERIAL.sub(" ", " ".join(t.text.split()))
    areas = {float(m[1].replace(",", "")) for m in AREA.finditer(left)}
    sizes = [_size(m) for m in SIZE.finditer(left)]
    if len(areas) > 1 or len(AREA_SEEN.findall(left)) > len(AREA.findall(left)):       # which one, or a number code cannot read
        if said is None:
            return None
        areas, sizes = set(), []                                                       # the name stands; its area stays a lone one
    if re.fullmatch(r"(?:floor )?area\s*[:=]", left, re.IGNORECASE):                # "Area:" on a line of its own: it only holds the label together
        return _Part(t)
    rest = SIZE.sub(" ", AREA_WHOLE.sub(" ", AREA.sub(" ", left)))
    if areas and said != HOME:                    # a home's line keeps its words, so it stays apart from a room's label
        rest = AREA_SAID.sub(" ", rest)
        rest, was = INTERNAL.sub(" ", rest), rest
        if rest != was and not re.search(r"\w", rest):
            return None                                                                # "GIA 91.5 m2": no room's, whatever it is called
    words = rest.strip(" -–/,;." if said is None else " -–,;").split()          # "Den /" over "Study": the stroke is the name's
    number = None
    for i in (0, -1):
        if words and number is None and (
                (NUMBER.fullmatch(words[i]) and not STRENGTH.fullmatch(words[i])) or (i == 0 and words[i] in known)):
            number = words.pop(i)
    name = " ".join(words).strip(" -–,;") or None
    if name and said is None and (len(words) > LONGEST or not (re.search(r"[^\W\d]{2}", name) or _is_room(name)) or _blocked(name) or re.search(r"[²³%°]", name)
                 or ((areas or sizes) and not _is_room(name))
                 or (not _is_room(name) and re.search(r"\d{2}|\d[^\W\d]|[^\W\d]\d|_", name))):
        return None
    size = sizes[0] if len(sizes) == 1 else None
    return _Part(t, name, number, next(iter(areas), None), size, said) if name or number or areas or size else None


def _size(m: re.Match) -> tuple[float, float] | None:
    """Metres with a decimal point or an m, millimetres when whole and three digits or more; else no size."""
    out = []
    unit = m[4] or m[2]
    for digits, own in ((m[1], m[2] or unit), (m[3], m[4] or unit)):
        v = float(digits)
        if own == "mm" or (own is None and "." not in digits and v >= 100):
            v /= 1000
        elif own is None and "." not in digits:
            return None
        if not SIZE_M[0] <= v <= SIZE_M[1]:
            return None
        out.append(v)
    return out[0], out[1]


def _labels(parts: list[_Part]) -> list[list[_Part]]:
    """Lines printed under one another as one label, top first."""
    frames = [_frame(p.text) for p in parts]
    order = sorted(range(len(parts)), key=lambda i: (parts[i].text.turned, frames[i][1], frames[i][0]))
    under: dict[int, int] = {}
    for i in order:
        near = [(frames[j][1] - frames[i][3], j) for j in order if j != i and j not in under.values()
                and parts[i].text.turned == parts[j].text.turned and _follows(parts[i], parts[j], frames[i], frames[j])]
        if near:
            under[i] = min(near)[1]
    chains = []
    for i in order:
        if i in under.values():
            continue
        chain = [i]
        while chain[-1] in under:
            chain.append(under[chain[-1]])
        chains.append([parts[k] for k in chain])
    first = [next(bool(p.number) for p in c if p.name or p.number) for c in chains if any(p.number for p in c)]
    number_first = 2 * sum(first) >= len(first)              # how this sheet writes its labels
    return [label for c in chains for label in _split(c, number_first)]


def _split(chain: list[_Part], number_first: bool) -> list[list[_Part]]:
    """One label for each room: a second number, or a name after the area, starts the next; and where the sheet writes the
    number first, so does a number after a name."""
    out: list[list[_Part]] = [[]]
    for p in chain:
        now = out[-1]
        numbered, named = any(q.number for q in now), any(q.name for q in now)
        measured = any(q.area is not None or q.size for q in now)
        if ((p.number and (numbered or (named and number_first)))
                or (p.name and (measured or (named and numbered and not number_first)))
                or (p.area is not None and any(q.area is not None for q in now))
                or (p.name and any(q.name and q.said != p.said for q in now))):
            out.append([])
        out[-1].append(p)
    return out


def _follows(a: _Part, b: _Part, fa, fb) -> bool:
    high = max(fa[3] - fa[1], fb[3] - fb[1])
    if not -LEADING * high <= fb[1] - fa[3] <= LEADING * high or fb[1] <= fa[1]:
        return False
    if a.name and b.name and a.text.style != b.text.style:
        return False
    return min(abs((fa[0] + fa[2]) - (fb[0] + fb[2])) / 2, abs(fa[0] - fb[0])) <= ALIGN * high


def _frame(t: Text) -> tuple[float, float, float, float]:
    """The box as the line is read: along it, then down."""
    x0, y0, x1, y1 = t.box
    return (-y1, x0, -y0, x1) if t.turned else (x0, y0, x1, y1)


def _anchored(label: list[_Part]) -> bool:
    """A number, an area or a size stands with a name."""
    return any(p.name for p in label) and any(p.number or p.area is not None or p.size for p in label)


def _named(label: list[_Part], name: str, said: list[_Part]) -> RoomName:
    boxes = [p.text.box for p in said]
    at = ((min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2, (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2)
    area = next((p.area for p in label if p.area is not None), None)
    sized = not {*_words(name)} & {*WORDS["not_sized"]}
    return RoomName(name, at, next((p.number for p in label if p.number), None), area,
                    next((p.size for p in label if p.size), None) if sized else None, "plan" if area is not None else None, lines=tuple(p.text for p in said))


def room_list(texts: Sequence[Text]) -> list[Listed]:
    """The rows of the sheet's room list: a number or a name, or both, and an area at the end of the same row."""
    return [row for _, row in _rows(texts)]


def _rows(texts: Sequence[Text]) -> list[tuple[Text, Listed]]:
    """Each row of the room list with the text its area stands in."""
    parts = [(t, _part(t), _cell(t)) for t in texts if not t.turned]
    rows = []
    for t, p, _ in parts:
        if p is None or p.area is None or p.name or p.number:
            continue
        left = sorted(((o.box[0], c) for o, _, c in parts if c and o.box[2] <= t.box[0] and _one_row(o, t)), key=lambda x: -x[0])
        k = next((k for k, (_, c) in enumerate(left) if c[1]), None)     # the name nearest the area; the number stands next to it
        named = None if k is None else left[k]
        beside = left[k + 1:k + 2] if k is not None else left[:1]
        numbered = beside[0] if beside and beside[0][1][0] else None
        row = Listed(numbered and numbered[1][0], named and named[1][1], p.area)
        if (row.name and not _blocked(row.name)) or (not row.name and row.number and NUMBER.fullmatch(row.number)):
            rows.append((t.box[2], (named or numbered)[0], t, row))
    return [(t, r) for a, b, t, r in rows if min(_in_column(a, [x[0] for x in rows]), _in_column(b, [x[1] for x in rows])) >= LIST_ROWS]


def _in_column(x: float, others: list[float]) -> int:
    return sum(abs(x - o) <= COLUMN_MM for o in others)


def _cell(t: Text) -> tuple[str | None, str | None] | None:
    s = IMPERIAL.sub(" ", " ".join(t.text.split())).strip()
    if SHORT.fullmatch(s):
        return s, None
    return (None, s) if (re.search(r"[^\W\d]{2}", s) or _is_room(s)) and not AREA.search(s) and len(s.split()) <= LONGEST + 2 else None


def _one_row(a: Text, b: Text) -> bool:
    shared = min(a.box[3], b.box[3]) - max(a.box[1], b.box[1])
    return shared >= ROW * min(a.box[3] - a.box[1], b.box[3] - b.box[1])


def _with_list(names: list[RoomName], listed: list[Listed]) -> list[RoomName]:
    """Each name with its row's area: by number, else by a name that is printed once on the plan and once in the list."""
    plan, rows = Counter(_key(n.name) for n in names), Counter(_key(r.name or "") for r in listed)
    out = []
    for n in names:
        mine = [r for r in listed if r.number == n.number] if n.number else [
            r for r in listed if r.name and _key(r.name) == _key(n.name) and plan[_key(n.name)] == rows[_key(n.name)] == 1]
        areas = {r.area for r in mine}
        if len(areas) != 1:
            out.append(n)
        elif n.area is None:
            out.append(replace(n, area=areas.pop(), area_from="list"))
        else:
            out.append(n if math.isclose(n.area, next(iter(areas))) else replace(n, listed=areas.pop()))
    return out


def _words(name: str) -> list[str]:
    return [w.strip(".,;:()[]") for w in re.split(r"[\s/&+]+", name.lower().replace("’", "'"))] + [
        w.strip(".,;:()[]") for w in name.lower().replace("’", "'").split()]


def _is_room(name: str) -> bool:
    return bool({*_words(name)} & {*WORDS["room"]}) and not _blocked(name)


def names_no_room(name: str) -> bool:
    """Whether a printed name is an opening's, a shaft's or a stair's own ("Light well", "Void over hall", "Plant riser"), and says of no part of the space what it is used
    for. Of two names one that is a room's is enough; one with no word known says nothing beside another ("Lift 1 & 2", "M&E riser"). With none known at all it may be a
    room's, if it holds a word: a number or a code is none."""
    whole = re.sub(r"\bw/c\b", "wc", name, flags=re.IGNORECASE)
    said = {_no_floor(p) for p in PARTS.split(whole) if p.strip()} - {None}
    return said == {True} if said else not re.search(r"[^\W\d]{2}", whole)


def says_no_floor(text: str) -> bool:
    """Whether a text printed in a space with no name says that there is no floor: names_no_room's rule, less what says nothing of the floor: the stair's own words
    ("UP", "13 risers"), a note ("Loft hatch", "See note below"), and what is overhead ("Void above")."""
    below = ELSEWHERE.search(text) and any(w in WORDS["room"] for w in _words(text))
    return names_no_room(text) and not OVERHEAD.search(text) and bool(below or UPPER.search(text) or NO_FLOOR.search(text))


def _no_floor(part: str) -> bool | None:
    """Of one name: whether it is of a space with no floor here; None: it has no word we know. The last word known decides, as in "Lift lobby", but for "area", which says
    nothing: "Void area". A word that is no room's settles it where that is all we know: "Flat roof". A room below or above is another space: "Dining below" is written on the
    void over it."""
    if ELSEWHERE.search(part) or UPPER.search(part):
        return True
    part = ASIDE.split(part)[0].strip() or part
    words = [w for word in _words(part) for w in ([word] if word in WORDS["room"] else word.split("-"))]          # "Light-well"; "en-suite" is one word
    known = [open_ for w in words if (open_ := w.removesuffix("s") in WORDS["no_floor"]) or (w in WORDS["room"] and w != "area")]
    return known[-1] if known else True if _blocked(part) or OPEN.match(part) else None


def _blocked(name: str) -> bool:
    words = {*_words(name)}
    return bool(words & {*WORDS["not_room"]}) or (_ends_in_plan(name) and bool(words & {*WORDS["title"]}))


def _ends_in_plan(name: str) -> bool:
    """How a drawing's title ends. "Open plan" is how a room is laid out."""
    last = SCALE.sub(" ", name.lower()).split()[-2:]
    return bool(last) and last[-1] in ("plan", "plans") and last[0] != "open"


def _beside(a: Text, b: Text) -> bool:
    """The same line, or the next one above or below it, or straight after it."""
    high = max(a.box[3] - a.box[1], b.box[3] - b.box[1])
    return all(max(a.box[k], b.box[k]) - min(a.box[k + 2], b.box[k + 2]) <= high for k in (0, 1))


def _key(name: str) -> str:
    return re.sub(r"[\W_]+", "", name.lower())


def _middle(t: Text) -> tuple[float, float]:
    return (t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2


def _inside(t: Text, box) -> bool:
    x, y = _middle(t)
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


__all__ = ["HOME", "NONE", "ROOM", "UNSURE", "Listed", "Printed", "RoomName", "Text", "area_to_check", "asked", "fits_no_room", "names_no_room", "room_list", "room_names", "rooms_among", "says_no_floor"]
