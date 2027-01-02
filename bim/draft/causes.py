"""What is in doubt, each cause once, and what hangs on it (design: architecture/design/draft.md, "Questions"). It reads the list's doubts and adds none.
The amounts say how much of the list a question can change. They are no quantities of the take-off."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from bim.joblist import lines as li
from bim.joblist.doubts import KINDS, Doubt
from bim.joblist.questions import ASKED

SECOND = KINDS["second"].text.format("")  # what stands before the words of a doubt that only the second reading has
LIKE = re.compile(r" \(Number (\d+) like this\.\)$")          # `held.Held.lost`: the same thing found again
SHORT = {                                 # each kind in few words, as a line says it. {0}, {1}: what the case adds, see `EACH`
    "level": "no storey height, so walls are missing", "status": "all new work or not", "some_there": "which part is there already", "new_by_you": "the old plan says that some of it stands", "finish": "which finishes", "type": "which wall type", "stair": "a space taken for a stair, a lift or a void is left out",
    "said_walls": "skirting and walls of a space whose floor a person gave are not measured", "said_ceiling": "nobody said whether a space whose floor a person gave has a ceiling",
    "said_part": "a part of the space above was given as floor, and all of it is off this ceiling", "said_open": "some of this space is open to the floor above, and nobody said whether the floor given lies there",
    "nearly": "the outline of this floor is only nearly right, by your answer", "no_floor": "some of it has no floor, by your answer",
    "round_it": "some of its floor is open, and nobody said where",
    "under_it": "some of the floor above is open, and nobody said where",
    "open_plan": "more than one name in one open space", "no_name": "a room with no name read.{0}", "words": "printed here and not used: {0}", "screen": "a glass screen, not measured",
    "no_effect": "something given that we could not use",
    "scrap": "a very small space, left out", "side": "one side of the room is a line our code drew", "joined": "no wall is drawn between two spaces", "stair_beside": "the stair may run on into it",
    "stair_in": "a stair is not taken off", "stair_off": "{0} m2 is taken as stair, assumed", "stair_more": "{0} m2 is taken as stair, assumed; more may be here, not taken off, {1}", "no_stair": "no stair was found, so none is taken off", "lift_in": "a lift is not taken off", "void_in": "a void is not taken off", "walked": "our reading took it for a {0}, and it is counted as a room, as {1}",
    "hole_lost": "the sheet prints {0} where we hold no room", "floor_hole": "a hole in the floor is not taken off", "open_above": "the floor above may be open", "ceiling_hole": "a hole in the ceiling is not taken off",
    "all_hole": "its floor is all hole", "all_open": "the floor above is all open", "ceiling": "the ceiling is taken as flat", "slopes": "the ceiling slopes or steps, which adds to it", "drop": "{0} m is printed to the ceiling, and a drop or a slope is seen",
    "two_parts": "the sheet prints {0} m2 for this open space, and its two parts measure {1} m2 together", "at_hole": "about {0} m of it is beside a hole in the floor",
    "at_screen": "{0} m of glass screen is left out", "units": "it runs on behind kitchen units", "windows_in": "windows are not taken off, so it is too large", "room_lost": "a room was found and could not be held", "no_rooms": "no room is held on this storey",
    "space": "about {0} m2 between walls is in no room", "unfilled": "rooms and walls are not shown to fill the storey",
    "no_ring": "the outside walls do not all meet", "ring_bodies": "the outside walls touch all round, and not end to end",
    "runs_in": "outside walls run on into the house, and that stretch is in no length", "end_lost": "a wall ends with nothing drawn at its end", "beside": "a shut space beside the house is taken as outside", "faces_out": "a part of these inside walls may be outside wall", "roof_behind": "some side walls may have the roof space behind them", "open_end": "a wall ends with nothing drawn to close it", "not_new": "a wall {0} m thick", "wall_head": "inside walls are taken to stop at the ceiling",
    "doors_in": "doors or open ways of no known size are still in it: too large",
    "walls_go_on": "the inside walls do not stop at the ceiling, by your answer",
    "wall_wait": "some inside walls wait for a height", "wall_side": "a height on one side of a wall only", "wall_two": "an inside wall beside two ceiling heights or a slope", "wall_door": "a door taller than the ceiling beside its wall", "inside_wall_lost": "a wall was found and could not be held", "outside_wall_lost": "an outside wall was found and could not be held",
    "reader": "our reading was not sure here", "room_right": "our reading was not sure of the room", "size_walls": "you were asked about something else here, and not about the wall",
    "size_inside": "you were asked about something else here, and not about the wall",
    "two_doors": "one door, or two side by side: {0}", "two_wide": "two doors by your answer, and how wide each is was not read",
    "door": "a door to check: {0}", "schedule": "sizes the door schedule leaves in doubt", "way": "an open way to check: {0}", "window": "a window to check: {0}",
    "no_height": "the height of a window was not read", "window_lost": "there may be a window we do not count",
    "opening_lost": "there may be a window or an outside door we do not count", "openings_asked": "a question about the windows and outside doors", "windows_asked": "a question about the windows",
    "no_width": "the width of a door was not read",
    "inside_door_lost": "there may be an inside door we do not count", "outside_door_lost": "there may be an outside door we do not count", "door_lost": "there may be a door we do not count",
    "one_space": "spaces that are one by your answer", "slope_said": "the ceiling slopes or steps, by your answer", "door_out": "a door left out by your answer", "wall_out": "a wall left out by your answer", "lift_door": "a lift's door is not counted",
    "lone_door": "a door is drawn and no wall is held there", "lone_door_out": "a door left out by your answer", "screen_door": "a screen's or a shower's door is not counted",
    "door_said": "a door by your answer", "lone_wide": "a door by your answer, and how wide it is was read off the drawing alone",
    "door_in_front": "a door is drawn in front of another: the same, or a second one", "door_before_way": "a door is drawn in front of an opening held with no door",
    "ask skirting": "which rooms have skirting", "ask apart": "whether this room counts", "ask split": "one room or two", "ask parted": "where one room ends and the next starts", "ask ceiling": "whether the ceiling is flat",
    "differ": "our two readings are apart", "second": "a point the first reading does not have", "only_second": "only the second reading found something here", "looked": "seen by a look at the marked plans",
}
STILL_IN = tuple(SHORT[k] for k in ("doors_in", "windows_in"))           # what makes an area of walls too large
LEAD = re.compile("(?:our second reading only: )?(?:" + "|".join(re.escape(w.partition("{")[0]) for w in SHORT.values() if ": {" in w) + ")")
EACH = {k for k, words in SHORT.items() if "{" in words}      # one question a kind, whose lines each say their own case, in full
LISTED = {k for k, kind in KINDS.items() if "{}" in kind.text and k not in EACH and not k.startswith("ask ")}      # one question a kind, whose cases stand at the question, each with a number the lines name
HEAD = {"nearly": "You said that the outline of a floor is nearly right, and what is wrong there. We measured it as it stands.",
        "unfilled": "The rooms and walls held on a storey are not shown to fill it. Is a room or a wall missing, or held twice?", "no_effect": "Some of what we were given could not be used.",
        "runs_in": "Outside walls run on into the house. Each such stretch is an inside wall: it is in no length and no area here. Measure it on the plan."}


@dataclass(frozen=True)
class Cause:
    """One question: its words in full, once."""
    number: int                           # from 1, the one with most hanging on it first
    text: str
    short: str
    who: tuple[str, ...]                  # `doubts.KINDS`: who can answer it
    storeys: tuple[str, ...]
    refs: tuple[str, ...]                 # the lines whose number it can change
    alone: int                            # those with no other question that can change them
    amount: Mapping[str, float]           # of those lines, by unit; what a total holds is not counted again
    named: tuple[str, ...]                # the lines that only name it, and the entries of "not measured"
    cases: Mapping[Doubt, int]            # `LISTED`, with more than one: the number of each doubt's case at the question
    answer: str = ""                      # what a person said, where we only wrote it down: no question any more, and what it can change stays in doubt
    did: str = ""                         # and what we did with it
    doubts: tuple[Doubt, ...] = ()        # all that it asks about, for whoever shows where (`bim/viewer/`); no word of the workbook is made from them

    @property
    def name(self) -> str:
        return f"{'A' if self.answer else 'Q'}{self.number}"

    @property
    def order(self) -> tuple[bool, int]:
        """The questions, then the answers."""
        return bool(self.answer), self.number


def parts(d: Doubt) -> tuple[str, bool, int]:
    """The words of a doubt without what our code put round them; whether only the second reading has it; and its count among its like."""
    words = d.text.removeprefix(SECOND) if d.kind == "second" else d.text
    n = LIKE.search(words)
    return LIKE.sub("", words), d.kind == "second" and d.text.startswith(SECOND), int(n[1]) if n else 1


def _fits(d: Doubt) -> tuple[str, ...] | None:
    """What stands where its kind's words leave room. None: it has other words."""
    m = re.fullmatch("(.*)".join(map(re.escape, KINDS[d.asks].text.split("{}"))), parts(d)[0], re.DOTALL)
    return m.groups() if m else None


def _case(d: Doubt) -> tuple[str, ...] | None:
    """The same, for a kind whose lines each say their own case."""
    return _fits(d) if d.asks in EACH else None


def key(d: Doubt) -> str:
    """What makes two doubts one question. One that was answered, with an answer we only wrote down, is no question: it goes with those that have the same answer."""
    return _asks(d) + (f"|{d.answer}" if d.is_kept else "")


def _asks(d: Doubt) -> str:
    return f"kind {d.asks}" if d.waits is None and (d.asks in LISTED or _case(d) is not None) else parts(d)[0]


def asked_as(d: Doubt) -> str:
    """What an answered doubt was about: the question it was put as and its case; or, of what an answer took out, that."""
    said = ASKED[d.asks][0] if d.asks in ASKED else ""
    if d.kind in ("one_space", "slope_said") or not said:
        return said or parts(d)[0]
    case = _fits(d)
    return said if case == () else f"{said} {_own(d)}"


def short(d: Doubt) -> str:
    """The doubt as its line says it, beside the question's number."""
    case, (_, second, n) = _case(d), parts(d)
    words = SHORT[d.asks].format(*case) if case is not None else "see the question" if d.asks in EACH else SHORT.get(d.asks, "see the question")
    return ("our second reading only: " if second and d.asks not in LISTED else "") + words.rstrip(".") + (f" (number {n} like this)" if n > 1 and d.asks not in LISTED else "")


def together(said: Iterable[str]) -> str:
    """What one line says of one question. Cases that begin alike say their beginning once: "a door to check: two tags; no swing"."""
    by: dict[str, list[str]] = {}
    for words in said:
        lead = LEAD.match(words)
        by.setdefault(lead[0] if lead else words, []).append(words[lead.end():] if lead else "")
    return "; ".join(lead + "; ".join(rest) for lead, rest in by.items())


def moving(x: li.Line) -> tuple[Doubt, ...]:
    """The open doubts that can change its number. A total has its lines' too."""
    return tuple(d for d in (*x.doubts, *x.own) if d.moves(x.item))


def naming(x: li.Line) -> tuple[Doubt, ...]:
    """Those that stand on it and cannot change it. On a total: only its own."""
    return tuple(d for d in (x.own if x.what == li.TOTAL else x.doubts) if not d.settled and not d.moves(x.item))


def causes(lines: Sequence[tuple[str, li.Line]], entries: Sequence[tuple[str, Sequence[Doubt]]], nowhere: Iterable[Doubt]) -> dict[str, Cause]:
    """Every question by its key, numbered. `lines` and `entries`: what stands in the draft, and what is not measured, by ref; `nowhere`: the doubts on neither."""
    nowhere, on, named, of = list(dict.fromkeys(nowhere)), {}, {}, {}
    for ref, x in lines:
        moves = {key(d) for d in moving(x)}
        for k in moves:
            on.setdefault(k, []).append((ref, x, len(moves) == 1))
        for k in {key(d) for d in naming(x)} - moves:
            named.setdefault(k, []).append(ref)
    for ref, doubts in entries:
        for k in {key(d) for d in doubts}:
            named.setdefault(k, []).append(ref)
    for d in (*(d for _, x in lines for d in (*moving(x), *naming(x))), *(d for _, doubts in entries for d in doubts), *nowhere):
        of.setdefault(key(d), {})[d] = None
    whole: dict[str, float] = {}
    for _, x in lines:
        if x.what != li.TOTAL:
            whole[x.item] = whole.get(x.item, 0.0) + x.quantity
    held = {k: _amounts(k, [x for _, x, _ in on.get(k, ())]) for k in of}
    share = {k: sum(much / whole[item] for item, (_, much) in by.items() if whole.get(item)) for k, by in held.items()}
    order = sorted(of, key=lambda k: (-round(share[k], 6), -len(on.get(k, ())), -len(named.get(k, ()))))         # a stable sort: else as the list has them
    out = {}
    many = {True: 0, False: 0}
    for k in order:
        first = next(iter(of[k]))
        many[first.is_kept] = n = many[first.is_kept] + 1
        name = f"{'A' if first.is_kept else 'Q'}{n}"
        amount: dict[str, float] = {}
        for unit, much in held[k].values():
            amount[unit] = amount.get(unit, 0.0) + much
        cases = _cases(of[k]) if first.asks in LISTED else {}
        out[k] = Cause(n, _words(name, tuple(of[k]), cases, [d for d in nowhere if key(d) == k]), _name(tuple(of[k])),
                       tuple(dict.fromkeys(KINDS[d.asks].who for d in of[k])), tuple(dict.fromkeys(d.storey for d in of[k])), tuple(ref for ref, *_ in on.get(k, ())),
                       sum(only for *_, only in on.get(k, ())), amount, tuple(named.get(k, ())), cases, first.answer if first.is_kept else "", first.did if first.is_kept else "", tuple(of[k]))
    return out


SIZES = ("space", "stair_off", "stair_more", "at_hole", "at_screen")           # two places of one size are two sizes, never one


def _name(of: Sequence[Doubt]) -> str:
    """Its few words. A case at their end is left out, as it may be long; one in the middle is a number or a name: each different one
    stands there, and a size that is left out once for each place (`SIZES`)."""
    words = re.sub(r"[ :.,]*\{\d\}\.?$", "", SHORT.get(of[0].asks, "see the question"))
    cases, by_space = [c for d in dict.fromkeys(of) if (c := _fits(d))], of[0].asks == "two_parts"
    cases = list(dict.fromkeys(cases)) if by_space else cases                # both parts of one space say the same of it

    def said(m: re.Match) -> str:
        each = [c[int(m[1])] for c in cases]
        return " and ".join(each if by_space or of[0].asks in SIZES else dict.fromkeys(each)) or "some"
    return re.sub(r"\{(\d)\}", said, words)


def _cases(of: Iterable[Doubt]) -> dict[Doubt, int]:
    """The number of each doubt's case. The same words on one storey are one case. None are numbered when all are one."""
    at: dict[tuple, int] = {}
    out = {d: at.setdefault((d.storey, *parts(d)[:2]), len(at) + 1) for d in of}
    return out if len(at) > 1 else {}


def _words(name: str, of: Sequence[Doubt], cases: Mapping[Doubt, int], nowhere: Sequence[Doubt]) -> str:
    """The question in full, with its cases, or with those of them that no line says."""
    if cases:
        by: dict[int, list[Doubt]] = {}
        for d, case in cases.items():
            by.setdefault(case, []).append(d)
        return "\n".join((HEAD.get(of[0].asks) or ASKED[of[0].asks][0], *(f"{name}.{case} {same[0].storey}{', our second reading only' if parts(same[0])[1] else ''}: {_like(same, _own(same[0]))}" for case, same in by.items())))
    if _case(of[0]) is not None and of[0].asks in EACH:
        return " ".join((ASKED[of[0].asks][0], "Each line says its own case.", *(f"On no line: {d.storey}, {short(d)}." for d in nowhere)))
    return (SECOND if all(parts(d)[1] for d in of) else "") + _like(of, parts(of[0])[0])


def _own(d: Doubt) -> str:
    """What the case adds, where the kind's words are said before it."""
    case = _fits(d)
    return case[0] if case and len(case) == 1 and case[0] else parts(d)[0]


def _like(of: Sequence[Doubt], words: str) -> str:
    most = max(parts(d)[2] for d in of)
    return words + (f" ({most} like this.)" if most > 1 else "")


def _amounts(k: str, lines: Sequence[li.Line]) -> dict[str, tuple[str, float]]:
    """Of each item, its unit and how much of it the question can change. A total that has the question as its own stands for all its lines; any other total holds only what its lines say."""
    of = {item: [x for x in lines if x.item == item] for item in dict.fromkeys(x.item for x in lines)}
    return {item: (here[0].unit, sum(_hangs(k, [x for x in here if x.is_finish is f]) for f in (False, True))) for item, here in of.items()}


def _hangs(k: str, here: Sequence[li.Line]) -> float:
    """How much of these lines of one item, which share their totals, the question can change."""
    whole = {x.storey: x for x in here if x.what == li.TOTAL and k in {key(d) for d in x.own if d.moves(x.item)}}
    house = whole.get(li.HOUSE)
    parts_ = [x for x in here if x.what != li.TOTAL and (x.apart or not (house or x.storey in whole))]
    return sum(x.quantity for x in (*([house] if house else whole.values()), *parts_))


__all__ = ["EACH", "LISTED", "SHORT", "STILL_IN", "Cause", "asked_as", "causes", "key", "moving", "naming", "parts", "short", "together"]
