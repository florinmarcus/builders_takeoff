"""What the printed words say about ONE number: a limit, another thing's height, or a ceiling's (design: architecture/design/heights.md,
"Whose words are they"). A number has the words of its own part of the text. Words that may be another number's can deny it, never clear it."""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import pairwise

from bim.reader.job.heights.printed import CEILING_WORD, NUMBER, UNIT, PrintedNumber

FLOOR = r"(?:floors?|flr|fl|f\.?f\.?l|storeys?)(?![a-z])\.?"                      # with its full stop: "F.F.L."
LEVEL = r"(?:\s+(?:levels?|lvl|finish)(?![a-z])\.?)?"                           # "floor level", "floor finish"
CEILING = r"(?:ceil|clg|f\.?c\.?l)"
STOREY = r"(?:ground|first|second|third|gf|ff|sf|level(?:\s*\d+)?)(?:\s+floor)?"
FLOOR_TO_FLOOR = (rf"\b{FLOOR}{LEVEL}[\s-]*to[\s-]+(?:(?!{CEILING})\w[\w/.]*\s+){{0,3}}{FLOOR}"                                          # "floor level to first floor level"
                  rf"|\b(floors?|flr|fl|f\.?f\.?l)(?![a-z])\.?{LEVEL}\s*[-–/]\s*(?:finished\s+)?\1(?![a-z])\.?(?!{LEVEL}(?:\s*to\b|[-–/]{CEILING}))"      # "FFL - FFL", not "ground floor - floor to ceiling"
                  rf"|\b{STOREY}{LEVEL}\s*(?:to|[-–])\s*(?:next\s+)?{STOREY}\b|\bstorey\s+height\b|\bf\s?[2/]\s?f\b")
OTHER_THING = re.compile(r"\brise\b|\bjoists?\b|\brafters?\b|\bpurlins?\b|\bbeams?\b|\btruss(?:es)?\b|\bs\.?s\.?l\b|\bt\.?o\.?s\b|\bslabs?\b|\bhead(?:s|room)?\b|\b(?:wall\s?)?plates?\b|\bridges?\b|\beaves\b|\bparapets?\b"
                         rf"|\b[sc]ills?\b|\blintels?\b|{FLOOR_TO_FLOOR}", re.IGNORECASE)      # a height with such a word is not floor to ceiling
ANOTHER_HEIGHT = re.compile(FLOOR_TO_FLOOR, re.IGNORECASE)
A_FLOOR = re.compile(r"\b(?:s\.?)?f\.?(?:f\.?)?l\b|\bfinished\s+floors?\b|\bfloor\s+(?:level|lvl)s?\b", re.IGNORECASE)      # the level of a floor is no ceiling's
A_STOREY = re.compile(r"\b(?:floors?|flr)\b|\blevel\s*\d{1,2}(?![\d.])", re.IGNORECASE)      # "First floor 2.700": in the level's own text only, for a storey's name stands beside anything
UNDER = (r"(?<![a-z])(?:under\s?side|u\s?/\s?s|u\.s\.)\s*(?:of\s+)?(?:(?:the|new|proposed|finished|next|upper|main|flat|pitched|first|second|third|1st|2nd|3rd)\s+)*"
         r"(?:floors?|roof|storey)(?![a-z])(?!\s*-?\s*(?:lights?|windows?|hatch(?:es)?)(?![a-z]))")
CEILINGS_LEVEL = re.compile(rf"{CEILING_WORD.pattern}|(?<![a-z])soffits?(?![a-z])|{UNDER}", re.IGNORECASE)      # what the top of a room is called, where a level is asked for
NAMES_NOTHING = re.compile(r"(?<![a-z])(?:levels?|lvl|aod|a\.o\.d|datum|height|ht|mm|m|at|approx)(?![a-z])\.?", re.IGNORECASE)      # in "Level +2.400m AOD" no word says of what
LAYERS_HANG_FROM = re.compile(rf"{CEILINGS_LEVEL.pattern}|\bs?\.?{FLOOR}|\bs\.?s\.?l\b\.?|\bt\.?o\.?s\b\.?|\b(?:slabs?|joists?|rafters?|truss(?:es)?|purlins?|roof|screed)\b", re.IGNORECASE)      # what a lining, a board or a joist zone is taken off
KNOWN = (r"(?<![a-z])(?:under\s?side|u\s?/\s?s|u\.s\.|of|the|to|structural|concrete|timber|finished|suspended|plasterboard|new|proposed|existing|ground|first|second|third|1st|2nd|3rd|next|upper|main|flat|pitched|over|above|ceilings?|floors?|flr|storeys?|roof)(?![a-z])\.?")
KNOWN_CEILING = re.compile(KNOWN, re.IGNORECASE)              # what may stand with the ceiling's word; any other word may make it another thing: "roof upstand", "duct soffit"
KNOWN_LAYERS = re.compile(rf"{KNOWN}|(?<![a-z])top(?![a-z])", re.IGNORECASE)      # "top of concrete slab"
HERE = "#"                                                   # where the number itself stands among its own words
BEFORE_NUMBER = rf"(?=\s*[\d{HERE}])"
LIMIT = (r"(?:(?<![a-z])(?:min(?:imum)?|max(?:imum)?|at\s+(?:least|most)|(?:less|more|lower|higher|greater|smaller)\s+than|(?:not|no)\s+(?:under|over|below|above)|exceed(?:s|ing)?"
         rf"|(?:or|and)\s+(?:more|less|greater|over|above|under|below|higher|lower)|var(?:y|ies|ying|iable)|up\s*to{BEFORE_NUMBER})(?![a-z])\.?|[<>≤≥]")
A_LIMIT = re.compile(LIMIT + rf"|(?<![a-z])(?:over|under|above|below){BEFORE_NUMBER})", re.IGNORECASE)
A_LAYERS_LIMIT = re.compile(LIMIT + ")", re.IGNORECASE)      # "board over 200mm joists" says where the board is
PLUS = re.compile(r"\s?\+(?!\s?\d)")                         # "2300+"
MINUTES = re.compile(r"(?<![\w.,])(?:15|30|45|60|90|120|180|240)\s?-?\s?min(?:ute)?s?\b\.?", re.IGNORECASE)      # a fire rating is no limit
APART = re.compile(r"[,;()\[\]\n|&]|\s/\s|\.\s|\b(?:and|with)\b", re.IGNORECASE)      # between two numbers: where the words of one end
SOFT = (r"(?:\s|[~≈±]|(?<=[a-z])\.|(?<![a-z])(?:min(?:imum)?|max(?:imum)?|at\s+(?:least|most)|approx(?:imate(?:ly)?)?|circa|ca?|about|around|roughly|nom(?:inal(?:ly)?)?|say|some|an?|the|of"
        r"|ris(?:es?|ing)|fall(?:s|ing)|slop(?:es?|ing)|rak(?:es?|ing)|reduc(?:es?|ing)|increas(?:es?|ing)|var(?:y|ies|ying)|down|high)(?![a-z]))*")      # words that part nothing: "2400 to max 2700" is a range too
RANGE = re.compile(rf"{SOFT}(?:[-–/~]|\.{{2,}}|…|(?:up\s*)?to|or){SOFT}", re.IGNORECASE)
RISES = re.compile(rf"(?<![a-z])(?<!up)(?<!up\s)to(?![a-z]){SOFT}$", re.IGNORECASE)      # "2400 at eaves to 2700"
RISES_UP = re.compile(rf"(?<![a-z])up\s*to(?![a-z]){SOFT}$", re.IGNORECASE)              # "2400 at eaves up to 2700", but not "ceiling 2400, headroom up to 2000"
AND = re.compile(rf"(?<![a-z])and(?![a-z]){SOFT}$", re.IGNORECASE)
LOW_END = re.compile(rf"\d\.\d(?={SOFT}(?:[-–/~]|\.{{2,}}|…|to\b|or\b|and\b|up\s*to\b){SOFT}\d|[^\d;\n]*\bto\b{SOFT}\d)|\d(?=\s*(?:to|or|and|up\s*to)\s+\d)", re.IGNORECASE)      # "2.4 to 2.7m": its unit stands at the other end
LENGTH = re.compile(r"\d{3,5}(?:\.\d)?|\d{1,2},\d{3}|\d{1,3}\.\d{2,3}")
SAME_NUMBER_M = 0.0006                                       # half a millimetre, printed as 2412.5


@dataclass
class _Number:
    metres: tuple[float, ...]      # what it may be: 2400 is 2.4 m
    start: int
    end: int                       # its unit is in it
    own: str = ""
    doubtful: str = ""             # between two numbers, and nothing says whose
    limited: bool = False          # a limit touches it, or it is one end of a range

    def is_(self, metres: float) -> bool:
        return any(abs(v - abs(metres)) < SAME_NUMBER_M for v in self.metres)


def limited(x: PrintedNumber) -> str:
    """Why the number is a limit and no measurement, or "". A layer's thickness has only its own part of the note to go by."""
    if x.kind == "N":
        return _a_limit(x.text) if any(_limit_in(n, A_LAYERS_LIMIT) for n in _named(x.text, x.metres, A_LAYERS_LIMIT)) else ""
    if _limited_in(x.text, x.metres):
        return _a_limit(x.text)
    return next((_a_limit(b) for b in x.beside if not _numbers(b, A_LIMIT) and _loose(b)), "")


def denied(x: PrintedNumber, level: bool = False) -> str:
    """Why the words say the number is no ceiling's, or "". `level`: a ceiling's level is asked for, so a floor's will not do."""
    if why := limited(x):
        return why
    ceiling = CEILINGS_LEVEL if level else CEILING_WORD
    said = _said(x.text, x.metres, ceiling)
    if said == "ceiling":
        return ""
    if said == "another" or _names_another(x.text, level) or (level and A_STOREY.search(x.text)):
        return _another(x.text)
    if ceiling.search(x.text):
        return f"the ceiling its text names may be another number's: {x.text!r}"
    if rival := next((b for b in x.beside if ANOTHER_HEIGHT.search(b) and _is_about(b, x.metres)), ""):      # with a ceiling's label too: nobody can say which is its own
        return _another(rival)
    if _said_beside(x, ceiling):
        return ""
    return next((_another(b) for b in x.beside if _names_another(b, level) or A_LIMIT.search(_no_minutes(b))), "")


def names_ceiling(x: PrintedNumber) -> bool:
    """Do words say this level is a ceiling's? Its own; or, where they name nothing, those beside it. For one that is not `denied`."""
    return _only_says(x, CEILINGS_LEVEL, KNOWN_CEILING)


def names_what_layers_hang_from(x: PrintedNumber) -> bool:
    """The same where printed layers are taken off the level: a floor, a slab, a roof or its timbers."""
    return _only_says(x, LAYERS_HANG_FROM, KNOWN_LAYERS)


def _only_says(x: PrintedNumber, thing: re.Pattern, known: re.Pattern) -> bool:
    """The level's words name the thing, and every other word of them is one we know. Where they name nothing, every text beside it that names something has to say so: nobody can say which of two is its label."""
    def says(text: str) -> bool:
        own = [n.own.replace(HERE, " ") for n in _named(text, x.metres, A_LIMIT)]
        return all(thing.search(w) and not _letters(thing.sub(" ", known.sub(" ", w))) for w in own)
    if _letters(x.text):
        return says(x.text)
    labels = [b for b in x.beside if _is_about(b, x.metres) and _letters(b)]
    return bool(labels) and all(says(b) and not _limited_in(b, x.metres) for b in labels)


def _letters(words: str) -> bool:
    return bool(re.search(r"[a-z]", NAMES_NOTHING.sub(" ", words), re.IGNORECASE))


def _said_beside(x: PrintedNumber, ceiling: re.Pattern) -> bool:
    return any(_is_about(b, x.metres) and not _limited_in(b, x.metres) and _said(b, x.metres, ceiling) == "ceiling" for b in x.beside)


def _a_limit(words: str) -> str:
    return f"the words of it, or beside it, say it is a limit or a range, not a measured height: {words!r}"


def _another(words: str) -> str:
    return f"the words of it, or beside it, say it is not floor to ceiling: {words!r}"


def _names_another(words: str, level: bool) -> bool:
    return bool(OTHER_THING.search(words) or (level and A_FLOOR.search(words)))


def _said(text: str, metres: float, ceiling: re.Pattern) -> str:
    """"another", "ceiling" or "": what the words of this number say it is the height of. Where it stands twice, one place that denies is enough."""
    found = _named(text, metres, A_LIMIT)
    if any(OTHER_THING.search(n.own.replace(HERE, " ")) or OTHER_THING.search(n.doubtful) for n in found):
        return "another"
    return "ceiling" if any(ceiling.search(n.own) for n in found) else ""


def _limited_in(text: str, metres: float) -> bool:
    """A limit in its own words, or one elsewhere in the text that is tied to no number and no other thing: a heading, "Minimum heights: ..."."""
    mine = _named(text, metres, A_LIMIT)
    return any(_limit_in(n, A_LIMIT) for n in mine) or any(_loose(n.own) for n in _numbers(text, A_LIMIT) if not n.is_(metres))


def _limit_in(n: _Number, limit: re.Pattern) -> bool:
    return n.limited or bool(limit.search(n.own) or limit.search(n.doubtful))


def _loose(words: str) -> bool:
    return bool(A_LIMIT.search(_no_minutes(words))) and not OTHER_THING.search(words)


def _is_about(text: str, metres: float) -> bool:
    """Words with a number of their own are that number's."""
    numbers = _numbers(text, A_LIMIT)
    return not numbers or any(n.is_(metres) for n in numbers)


def _no_minutes(text: str) -> str:
    return MINUTES.sub(lambda m: " " * len(m[0]), text)


def _named(text: str, metres: float, limit: re.Pattern) -> list[_Number]:
    """The number with its words, once for each place it stands in the text. Not found there: every word is its own."""
    return [n for n in _numbers(text, limit) if n.is_(metres)] or [_Number((metres,), 0, 0, own=_no_minutes(text))]


def _numbers(text: str, limit: re.Pattern) -> list[_Number]:
    """Every length of a text, with the words that are its own and those in doubt."""
    text = _no_minutes(text)
    out = [_Number(m, a, b) for m, a, b in _lengths(text)]
    if not out:
        return out
    lead, tail = text[:out[0].start], text[out[-1].end:]
    out[0].own, out[-1].limited = lead + HERE, bool(PLUS.match(tail))
    for a, b in pairwise(out):
        _divide(a, b, text[a.end:b.start], limit, bool(re.search(r"\w", lead)), bool(re.search(r"\w", tail)))
    touch = re.match(rf"\s*(?:{limit.pattern})", tail, re.IGNORECASE)
    out[-1].limited |= bool(touch)
    out[-1].own += " " + (tail[touch.end():] if touch else tail)
    if touch := re.search(rf"(?:{limit.pattern})\s*{HERE}$", lead + HERE, re.IGNORECASE):      # it is this number's, and no heading for the others
        out[0].limited, out[0].own = True, out[0].own[:touch.start()] + out[0].own[len(lead):]
    return out


def _lengths(text: str) -> list[tuple[tuple[float, ...], int, int]]:
    out = []
    for m in NUMBER.finditer(text):
        unit = UNIT.match(text, m.end())
        low = LOW_END.match(text, m.start())
        if LENGTH.fullmatch(m[0]) or (low and low[0] == m[0]) or (unit and re.fullmatch(r"\d+(?:\.\d+)?", m[0])):
            n = float(m[0].replace(",", ""))
            out.append(((n, n / 1000), m.start(), unit.end() if unit else m.end()))
    return out


def _divide(a: _Number, b: _Number, gap: str, limit: re.Pattern, lead: bool, tail: bool) -> None:
    """Whose are the words between two numbers? The two ends of a range are limits both. Else a limit is the number's that it touches; then a comma or its like parts them; without one, a text that starts
    with a number has its words after each number, and one that ends with a number before it. But what they deny there, they deny for both."""
    joined = (RANGE.fullmatch(gap) or RISES.search(gap) or (RISES_UP.search(gap) and not APART.search(gap))
              or (AND.search(gap) and re.search(rf"\bbetween{SOFT}{HERE}", a.own, re.IGNORECASE)))
    if joined and not set(a.metres) & set(b.metres):
        a.limited = b.limited = True
        return
    a.limited |= bool(PLUS.match(gap) and gap.strip() != "+")
    after, before = (re.match(rf"\s*(?:{limit.pattern})", gap, re.IGNORECASE), re.search(rf"(?:{limit.pattern})\s*{HERE}$", gap + HERE, re.IGNORECASE))
    a.limited |= bool(after)
    b.limited |= bool(before)
    start, end = after.end() if after else 0, before.start() if before else len(gap)
    words = gap[start:end] if start < end else ""
    held = [m.span() for m in OTHER_THING.finditer(words)]      # "F.F.L. to F.F.L." is one phrase: its full stops part nothing
    if parts := [m for m in APART.finditer(words) if not any(lo <= m.start() < hi for lo, hi in held)]:
        mine, doubt, others = words[:parts[0].start()], words[parts[0].end():parts[-1].start()], words[parts[-1].end():]
    else:
        mine, doubt, others = words if tail and not lead else "", words, words if lead and not tail else ""
    a.own += " " + mine
    b.own = others + HERE
    a.doubtful += " " + doubt
    b.doubtful = doubt
