"""What the words of a drawing's title say: kind, storey, purpose, building, part of a floor (drawing reader, a whole job, step 1).
Plain code, no AI; the words are data (`front_words.json`). Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import pairwise

from bim.reader.job.storeys import (
    CODE,
    JOIN,
    STOREY_WORDS,
    WORDS,
    Read,
    coded_floor,
    codes_only,
    flat,
    left_over,
    read_floors,
    said_twice,
    storeys_in,
)

CODED = re.compile(r"([A-Z0-9]{1,6})-([A-Z0-9]{1,6})-([A-Z0-9]{2})-(?:DR|M2|M3|SH|SK|DWG|D)-([A-Z]?)", re.IGNORECASE)      # a sheet number by ISO 19650: maker, building, level, kind of file, trade
DATE = re.compile(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b")
ONE_PART = 4                    # the rank of a plan of one flat or of one room: "type 10" there is no building
MOST_WORDS = 10                  # a longer line is a sentence, not a title
MOST_STRANGE = 4                 # words of a title that no list knows
SCALE = re.compile(r"(?<![\d.:])(?:1\s*:|(?<!/)1\s*/(?=\s*\d+(?!\d|[/.]\d)))\s*((?:\d|\d\d+(?=,000)),\d{3}(?!\d)|\d+(?:[.:]\d+)*)(?:\s*(?:@|at|on)?\s*\(?\s*(A[0-4])\b)?", re.IGNORECASE)      # all that looks like one, "1:50:20" too: `_scale` says whether it is; not "1/12/23"
SCALES = {1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 300, 500, 750, 1000, 1250, 2500}
NOT_TO_SCALE = re.compile(r"\b(?:n\.?t\.?s\.?|not to scale)(?!\w)", re.IGNORECASE)
A_LIST = rf"{CODE}(?:{JOIN}(?:(?:\1)s?\s+)?{CODE}(?!\s*of\s*\d))*"      # "1-3", "A & B", "7A to 7C"; "Plot 1 & Plot 2" is one list
BUILDING = re.compile(rf"\b(house type|plot|block|house|type|unit|building|villa|flat|apartment)s?\s+({A_LIST})")
PART = re.compile(rf"\b(part|zone|area|sector)s?\s+({A_LIST})|(?<!level )(?<!sheet )(?<!sht )\b(\d+)\s*of\s*\d+\b")
PARTLY = re.compile(r"\bpart(?:ial)?\s+(?:§|plans?\b|ga\b|layouts?\b)")      # "Ground Floor Part Plan": of a part nobody names
FLATS = ("flat", "apartment", "unit")
SHEET = re.compile(r"\b(?:sheet|sht)\s+(\d+)(?:\s*(?:of|/)\s*(\d+))?\b", re.IGNORECASE)      # no part of a building: a sheet of the set


# "<floor> plan": § stands for a floor
WITH = r"(?:floors?|level|proposed|existing|as|ga|general arrangement|setting out|partitions?|layout)"
DRAWN = r"(?:plans?|layouts?|general arrangement|ga)"
A_FLOORS_PLAN = re.compile(rf"§(?:\s+{WITH})*\s+{DRAWN}\b|§(?=\s*(?:&|and|,|/|\+)\s*(?:roof|site|block|location) {DRAWN}\b)"
                           rf"|(?:^|[-:,(/&]\s*|\band )(?:{WITH} )*{DRAWN}\s*(?:(?:of|at|the|proposed|existing|as)\b\s*|[-:,(]\s*)*§")
SPLIT = re.compile(r"\s+-\s+|\s*(?:&|\band\b|\bwith\b|\bshowing\b|[,/+;:()])\s*")
JOINED = re.compile(r"\s*(?:&|and|/|,)\s*(?:as\s+)?")
FACES = ("ceiling plan", "structure plan", "foundation plan")     # another plan of the same floor: such a word by "<floor> plan" is a doubt, a roof or a schedule is not


@dataclass(frozen=True)
class Said:
    """What one title says. An empty string: it does not say."""
    text: str
    kind: str = ""
    storeys: tuple[str, ...] = ()
    purpose: str = "general"
    rank: int = 0                  # 0: the plan to measure from, first; 9: never
    status: str = ""               # existing, proposed
    building: str = ""
    maker: str = ""                # where the building comes off the sheet's number: who drew it
    part: str = ""
    sheet: tuple[int, int] = (0, 0)              # "sheet 1 of 4"
    twice: tuple[int, str] | None = None      # a level's number and its floor, where the title says both
    also: tuple[str, ...] = ()     # what else it names: other kinds, the other status
    doubt: str = ""                # the kind it may be instead
    unknown: str = ""              # it names a level nobody knows: then no other line may say which floor it is
    unread: str = ""               # the line, where it names a building or a part that is not read in full


def plain(text: str) -> str:
    return flat(text)


def has(text: str, phrases) -> bool:
    return any(re.search(_whole(p), text) for p in phrases)


def _whole(phrase: str) -> str:
    return rf"(?<![\w&]){re.escape(phrase)}(?![\w&])"


@dataclass(frozen=True)
class Named:
    """Everything a title names, nothing chosen."""
    low: str
    floors: Read
    a_floors_plan: tuple[int, int] | None        # where "<floor> plan" stands
    kinds: tuple[str, ...]                       # in the order of the word list, outside "<floor> plan"
    purposes: tuple[tuple[str, int], ...]
    statuses: tuple[tuple[str, int, int], ...]   # and where each stands


def named(text: str) -> Named:
    low = plain(text)
    floors = read_floors(low)
    marked = _marked(low, floors)
    m = A_FLOORS_PLAN.search(marked) if "§" in marked else None
    rest = low[:m.start()] + " " * (m.end() - m.start()) + low[m.end():] if m else low
    segments = [s for s in SPLIT.split(rest) if s.strip()] if m else [low]
    kinds = tuple(k for k, ps in WORDS["kinds"] if has(rest, ps) and not (m and k == "floor plan"))
    own = [s for s in segments if not m or not any(has(s, ps) for k, ps in WORDS["kinds"] if k != "floor plan")]        # "door" in "and door schedule" is the schedule's
    purposes = tuple((p, r) for p, r, ps in WORDS["purposes"] if any(has(s, ps) for s in own) and not (m and p == "one room"))      # "Ground Floor Plan - New WC": the floor
    statuses = tuple(sorted({(s, x.start(), x.end()) for s, ps in WORDS["status"].items() for p in ps for x in re.finditer(_whole(p), low)}, key=lambda x: x[1]))
    return Named(low, floors, m.span() if m else None, kinds, purposes, statuses)


def _marked(low: str, floors: Read) -> str:
    for a, b in floors.spans:
        low = low[:a] + "§" + " " * (b - a - 1) + low[b:]
    return low


def said(text: str) -> Said:
    """Every title is read the same way, the drawing's own or the sheet's; and here alone is chosen what it is, of all it names."""
    n = named(text)
    storeys = () if n.floors.unknown else storeys_in(n.low)           # "Ground Floor and Level P1": no plan of the one we know
    kind, doubt = n.kinds[0] if n.kinds else "", ""
    if n.a_floors_plan:                                               # whatever else is named
        kind, doubt = "floor plan", next((k for k in n.kinds if k in FACES), "")
    elif storeys and kind not in ("", "floor plan") and re.search(rf"\b(?:sections?|elevations?|details?|schedules?) {DRAWN}\b", n.low):
        kind, doubt = "floor plan", kind                              # "Ground Floor Section Plan"
    elif not kind and a_level(text):
        kind = "floor plan"                                           # "GROUND FLOOR" under a plan
    purpose, rank = n.purposes[0] if n.purposes else ("general", 0)
    if doubt and rank == 0:
        purpose, rank = f"a floor plan or a {doubt}", 1
    status = _status(n)
    low = codes_only(n.low)
    houses: dict[str, list[str]] = {}
    for m in BUILDING.finditer(low) if rank != ONE_PART else ():
        houses.setdefault(m[1], []).append(m[2])
    names = [f"{noun} {', '.join(got)}" if all(got := [_items(x) for x in xs]) else "" for noun, xs in houses.items()]
    parts = [_items(m[2] or m[3]) for m in PART.finditer(low)]
    unread = left_over(low, [m.span() for m in (*BUILDING.finditer(low), *PART.finditer(low))]) if names or parts else ""
    if not all((*names, *parts)) or unread:                           # one of them is not read, or something by them
        unread = low
        names, parts = [], []
    if not parts and len(names) > 1 and next(iter(houses)) not in FLATS and list(houses)[1] in FLATS:      # "Block A - Flat 3"
        parts = [names.pop(1)]
    elif not parts and PARTLY.search(_marked(n.low, n.floors)):
        parts = ["unnamed"]
    sheet = SHEET.search(n.low)
    return Said(text, kind, storeys, purpose, rank, status, ", ".join(names), "", ", ".join(dict.fromkeys(parts)),
                (int(sheet[1]), int(sheet[2] or 0)) if sheet else (0, 0), said_twice(n.low),
                tuple(dict.fromkeys(k for k in (*n.kinds, *(s for s, *_ in n.statuses)) if k not in (kind, status, doubt, "floor plan"))), doubt, n.floors.unknown, unread)


def a_level(text: str) -> bool:
    """A floor or a level in words and nothing else: "GROUND FLOOR", "Level P1"; not "L01", which stands by any small key plan."""
    got = read_floors(low := plain(text))
    return bool(got.spans) and all(w in STOREY_WORDS or w.isdigit() for w in re.findall(r"[\w&-]+", low.replace(got.unknown, " ") if got.unknown else low))


def _items(text: str) -> str:
    """A list of names in full: "1-3" is "1, 2, 3", "A to C" is "a, b, c", "01" is "1". '' where it cannot be counted: "7a to 9c"."""
    out: list[str] = []
    for by, item in re.findall(rf"({JOIN})?(?:[a-z ]+s?\s+)??({CODE})", text):
        item = WORDS["numbers"].get(item, item).lstrip("0") or "0"
        m, was = re.fullmatch(r"(\d*)([a-z]?)", item), re.fullmatch(r"(\d*)([a-z]?)", out[-1]) if out else None
        if by.strip(", ") in ("-", "to"):
            if m and was and m[1] and was[1] and not m[2] and not was[2] and 0 < int(m[1]) - int(was[1]) < 1000:
                out += [str(n) for n in range(int(was[1]) + 1, int(m[1]))]
            elif not (m and was and m[1] == was[1] and was[2] and was[2] < m[2]):
                return ""
            else:
                out += [f"{m[1]}{chr(n)}" for n in range(ord(was[2]) + 1, ord(m[2]))]
        if "/" in by or not re.fullmatch(r"\d+[a-z]?|[a-z]\d*", item):
            return ""
        out.append(item)
    return ", ".join(dict.fromkeys(out))


def _status(n: Named) -> str:
    """The word next to the floor: "Proposed Rear Extension - Existing Ground Floor Plan" is existing. "Existing and Proposed" is the proposed one, drawn on the old."""
    names = {s for s, *_ in n.statuses}
    if len(names) < 2 or not n.floors.spans or any(JOINED.fullmatch(n.low[a[2]:b[1]]) for a, b in pairwise(n.statuses)):
        return "proposed" if "proposed" in names else next(iter(names), "")
    a, b = n.a_floors_plan or n.floors.spans[0]
    inside = [s for s in n.statuses if a <= s[1] < b]
    return min(inside or n.statuses, key=lambda s: (max(a - s[2], s[1] - b, 0), s[0] != "proposed"))[0]


def _known() -> set[str]:
    out = set(STOREY_WORDS)
    for group in ("kinds", "purposes"):
        out |= {w for row in WORDS[group] for p in row[-1] for w in p.split()}
    for ps in WORDS["status"].values():
        out |= {w for p in ps for w in p.split()}
    return out


KNOWN = _known()


def known(text: str) -> bool:
    """A name of a kind of drawing and nothing else: "Steelwork"."""
    return bool(said(text).kind) and all(w in KNOWN for w in re.findall(r"[^\W\d_]{2,}[\w&'-]*", plain(text)))


def is_title(text: str) -> bool:
    """Whether a printed line reads as a drawing's title: short, names a kind, few words that no list knows."""
    low = plain(text)
    words = re.findall(r"[^\W\d_]{2,}[\w&'-]*", low)
    if DATE.search(low) or has(_marked(low, read_floors(low)), WORDS["sentence_words"]) or not (has(low, WORDS["title_nouns"]) or set(low.split()) <= STOREY_WORDS):
        return False
    if not words or len(low.split()) > MOST_WORDS or low.endswith((",", ";")) or has(low, WORDS["level_words"]) and not has(low, ["plan", "layout"]):
        return False
    return bool(said(text).kind) and sum(w not in KNOWN for w in words) <= MOST_STRANGE


def coded(number: str) -> tuple[str, str, str, str]:
    """(building, storey, who drew it, trade) out of a sheet number that is built the ISO 19650 way, '' where it does not say."""
    m = CODED.search(number)
    if not m:
        return "", "", "", ""
    house = m[2].lower()
    return "" if house in WORDS["no_volume"] else house, coded_floor(m[3]), f"{m[1]}-{m[4]}".lower(), WORDS["trades"].get(m[4].lower(), "")


def unknown_level(number: str) -> str:
    """The level's code in such a number, where no list knows it; "ZZ" says there is none."""
    m = CODED.search(number)
    return m[3].lower() if m and not coded_floor(m[3]) and m[3].lower() not in WORDS["no_volume"] else ""


def kinds_in(text: str) -> tuple[str, ...]:
    """Every kind of drawing a title names: "Ground Floor Plan and Sections" two, "Reflected Ceiling Plan" one."""
    got = [said(s).kind if named(s).a_floors_plan else next((k for k, ps in WORDS["kinds"] if has(s, ps)), "") for s in re.split(r"\s*(?:&|\band\b|[,/+;])\s*", plain(text))]
    if named(text).a_floors_plan and "floor plan" not in got:         # "Ground Floor and Roof Plan"
        got.insert(0, "floor plan")
    return tuple(dict.fromkeys(k for k in got if k))


def joined_title(a: str, b: str) -> str:
    """Two lines, one under the other, as one title: "FIRST FLOOR" and "CEILING PLAN". '' where they are not: each names a kind of drawing, or one is no name."""
    both = f"{a} {b}"
    noun = [has(plain(s), WORDS["title_nouns"]) for s in (a, b)]
    words = [set(re.findall(r"[^\W\d_]{2,}[\w&'-]*", plain(s))) for s in (a, b)]
    status = {w for ps in WORDS["status"].values() for p in ps for w in p.split()}
    if all(words) and all(w <= KNOWN for w in words) and is_title(both) and (noun[0] != noun[1] or any(w <= status for w in words)):
        return both
    return ""


def _scale(m: re.Match) -> int:
    """The number of a scale that is used, or 0."""
    return n if re.fullmatch(r"\d+|\d+,\d{3}", m[1]) and (n := int(m[1].replace(",", ""))) in SCALES else 0


def scales_in(text: str) -> list[tuple[int, str]]:
    """Every scale printed in a text, with the paper size it is for ('1:50 @ A1'), or ''."""
    return [(n, (m[2] or "").upper()) for m in SCALE.finditer(text) if (n := _scale(m))]


def odd_scale(text: str) -> bool:
    """Whether a scale there is not read: one nobody uses ("1:30"), a code by one ("1:50/100"), or two joined that do not each name a paper size ("1:50/1:100"). No other takes its place."""
    found = list(SCALE.finditer(low := plain(text)))
    low = re.sub(r"(?<![a-z])or(?![a-z])", "/ ", codes_only(low))
    two = any(not (a[2] and b[2]) and re.fullmatch(rf"{JOIN}|\s+", low[a.end():b.start()]) for a, b in pairwise(found))
    return two or not all(map(_scale, found)) or bool(left_over(low, [m.span() for m in found]))


def only_scales(text: str) -> bool:
    """Scales and nothing else: "Scale 1:30", not "fall 1:40 to drain"."""
    return bool(SCALE.search(text)) and not re.search(r"[a-z]{2,}", re.sub(r"scales?|\b(?:at|on|or|and)\b", " ", SCALE.sub(" ", text).lower()))


__all__ = ["NOT_TO_SCALE", "WORDS", "Said", "a_level", "coded", "has", "is_title", "joined_title", "kinds_in", "known", "odd_scale", "only_scales", "plain", "said", "scales_in", "unknown_level"]
