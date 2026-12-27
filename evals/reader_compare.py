"""Is a change to the drawing reader better, worse, or not told apart from noise? (W1.269, W1.273; design:
architecture/design/evals.md, "Comparing two versions of the drawing reader"; the standard: evals-standard.md; why: ADR 0118,
ADR 0120.)

Plain code, no model. It never reads a firm's take-off: only saved scores of our own reader against our own counts.

    python -m evals.reader_compare --before READING [READING ...] --after READING [READING ...]
                                   [--change TEXT] [--try N] [--missing-because TEXT] [--unseen]
                                   [--rooms sure|found] [--doors found|sure|width]

One argument is one reading of every floor: a folder with its score.json and door_score.json files at any depth, a quoted
pattern ('BASE/*/r1'), or a .json file, a list of {piece, job, floor, item, passed, wrong, sure, found, checked}. Reading 1 before is held
against reading 1 after, and so on.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from evals import paired
from evals import reader_scores as S
from evals.reader_scores import BadScores, Record, floor_name

ALPHA = 0.05
BETTER, WORSE, NOT_PROVEN = "better", "worse", "not proven"
KNOWN = "better on known floors: helps us decide, not proof"
FLOORS = Path(__file__).with_name("reader_floors.json")
Passes = tuple[bool | None, ...]                                       # one a reading; None: reading not made, or item not scored
Known = Mapping[str, Mapping[str, Sequence[int]]]                      # piece, job: the counted items of each floor
Counts = tuple[int | None, ...]                                        # one a reading; None: not read


@dataclass(frozen=True)
class Item:
    """One counted item on both sides: its record in each reading, None where the reading was not made."""
    piece: str
    job: str
    floor: str
    item: str
    old: tuple[Record | None, ...]
    new: tuple[Record | None, ...]

    @property
    def scored(self) -> bool:
        return any(r.passed is not None for r in self.old if r)

    @property
    def counted(self) -> bool:
        return any(r.counted for r in self.old if r)

    @property
    def before(self) -> Passes:
        return _passes(self.old)

    @property
    def after(self) -> Passes:
        return _passes(self.new)

    @property
    def readings(self) -> int:
        """Readings made of its floor, the same on both sides."""
        return sum(r is not None for r in self.old)

    @property
    def new_wrong(self) -> int:
        """Wrong with no flag in every reading after, beyond the most that any reading before has."""
        return max(0, min(_wrong(self.new)) - max(_wrong(self.old)))

    @property
    def cured(self) -> bool:
        """Wrong with no flag in every reading before, and in none after. Fewer is not cured."""
        return min(_wrong(self.old)) > 0 == max(_wrong(self.new))

    @property
    def fewer(self) -> bool:
        return sum(_wrong(self.new)) < sum(_wrong(self.old)) and not self.cured

    def sure(self, side: Sequence[Record | None]) -> bool | None:
        """Sure in every reading, in none, or None: in some, or not told."""
        return settled(tuple(None if r is None or not r.counted or r.sure is None else r.sure and not r.wrong for r in side))

    @property
    def look(self) -> bool:
        """More wrong with no flag in some reading than in the same reading before, and not all of it counted as new."""
        return max(b - a for a, b in zip(_wrong(self.old), _wrong(self.new))) > self.new_wrong

    @property
    def lost(self) -> bool:
        return settled(self.before) is True and settled(self.after) is False

    @property
    def won(self) -> bool:
        return self.cured or (settled(self.before) is False and settled(self.after) is True)


def _passes(side: Sequence[Record | None]) -> Passes:
    """An item wrong with no flag is no pass, whatever the question."""
    return tuple(None if r is None or r.passed is None else r.passed and not r.wrong for r in side)


def _wrong(side: Sequence[Record | None]) -> list[int]:
    return [r.wrong for r in side if r]


def total(counts: Counts | None) -> int:
    return sum(n or 0 for n in counts or ())


@dataclass(frozen=True)
class State:
    """One side of a floor, a job or a piece, one number a reading. None: the records do not say."""
    sure: Counts | None
    asked: Counts | None                                               # found, not sure, and not wrong with no flag
    found: Counts | None
    wrong: Counts
    checked: Counts | None                                             # claims with no flag that could be checked


@dataclass(frozen=True)
class Tally:
    """Items of one floor, one job, or all of a piece."""
    items: int                                                         # scored
    counted: int                                                       # of the count, scored or not: what the list of floors holds
    passed_before: Counts
    passed_after: Counts
    lost: int
    won: int
    noise_before: int | None                                           # None: one reading, noise not measured
    noise_after: int | None
    before: State
    after: State
    new_wrong: int
    new_wrong_once: int                                                # of these, on floors read once a side
    cured: int                                                         # items
    sure_lost: int                                                     # items sure in every reading before, in none after
    sure_won: int

    @property
    def wrong_before(self) -> int:
        return total(self.before.wrong)

    @property
    def wrong_after(self) -> int:
        return total(self.after.wrong)

    @property
    def p(self) -> float:
        return paired.binom_p(self.lost, self.won)

    @property
    def sure_falls(self) -> bool:
        """By item, so that as many newly sure do not hide it; or fewer in all, when no item falls in every reading."""
        if self.before.sure is None or self.after.sure is None:
            return False                                               # not told
        return self.sure_lost > 0 or total(self.after.sure) < total(self.before.sure)


@dataclass(frozen=True)
class Units:
    """The same items counted by floor or by job: how many units there are, and how many got better or worse."""
    count: int
    better: int
    worse: int

    @property
    def p(self) -> float:
        return paired.binom_p(self.worse, self.better)


@dataclass(frozen=True)
class Result:
    piece: str
    all: Tally
    by_job: dict[str, Tally]
    by_floor: dict[tuple[str, str], Tally]
    floors: Units
    jobs: Units
    gain: float                                                        # the change in the pass rate
    margin: paired.Range | None
    by_reading: tuple[tuple[int, int], ...]                            # (won, lost), reading i against reading i
    made: dict[tuple[str, str], int]                                   # readings made of each floor, a side
    nothing_passes: tuple[str, ...]                                       # nothing passes on either side: not in the gain or its margin
    look: tuple[Item, ...]                                             # wrong with no flag, not in every reading
    fewer: tuple[Item, ...]                                            # wrong with no flag less often than before, and not cured
    verdict: str
    why: str

    @property
    def part_read(self) -> int:
        """Floors not read in every reading."""
        return sum(n < len(self.by_reading) for n in self.made.values())

    @property
    def few_jobs(self) -> bool:
        """The margin leaves 0 though the jobs, one by one, do not say so: with few jobs it does that too easily."""
        return clear(self.margin) != 0 and self.jobs.p >= ALPHA


def settled(passes: Passes) -> bool | None:
    """ADR 0036: passed when every reading passes it, missed when every reading misses it, else None (noise)."""
    made = {p for p in passes if p is not None}
    return made.pop() if len(made) == 1 else None


def pair(before: Sequence[Sequence[Record]], after: Sequence[Sequence[Record]]) -> list[Item]:
    """Every item with its readings on both sides. An item, floor or reading on one side only stops the run."""
    if len(before) != len(after) or not before:
        raise BadScores(f"{len(before)} readings before, {len(after)} after: give the same number, one or more")
    sides = [[_by_key(r) for r in side] for side in (before, after)]
    for i, (a, b) in enumerate(zip(*sides), 1):
        _same(set(a), set(b), f"reading {i}, on one side only")
    on_floor = [_by_floor(r) for r in sides[0]]
    for i, floors in enumerate(on_floor, 1):
        for floor, keys in floors.items():
            first = next(f[floor] for f in on_floor if floor in f)
            _same(first, keys, f"reading {i}, not the items of the first reading of that floor")
    items = []
    for key in sorted(set().union(*sides[0])):
        a, b = ([r.get(key) for r in side] for side in sides)
        if len({r.passed is not None for r in a + b if r}) > 1:
            raise BadScores(f"{' '.join(key)}: scored in one reading and not in another")
        items.append(Item(*key, tuple(a), tuple(b)))
    return items


def _by_key(reading: Sequence[Record]) -> dict[tuple, Record]:
    out: dict[tuple, Record] = {}
    for r in reading:
        key = (r.piece, r.job, r.floor, r.item)
        if key in out:
            raise BadScores(f"{' '.join(key)}: twice in one reading. Give each reading its own folder or pattern")
        out[key] = r
    return out


def _by_floor(reading: dict[tuple, Record]) -> dict[tuple, set]:
    out: dict[tuple, set] = {}
    for key in reading:
        out.setdefault(key[:3], set()).add(key)
    return out


def _same(a: set, b: set, what: str) -> None:
    if a != b:
        odd = sorted(a ^ b)
        more = f" and {len(odd) - 5} more" if len(odd) > 5 else ""
        raise BadScores(f"{what}: " + "; ".join(" ".join(k) for k in odd[:5]) + more)


def state(side: Sequence[Sequence[Record | None]]) -> State:
    """`side`: each item's records, one a reading. A wrong one with no flag is not sure, and not a question."""
    readings = [[r for r in reading if r] for reading in zip(*side)]
    rows = [[r for r in reading if r.counted] for reading in readings]
    told = any(rows) and all(r.sure is not None and r.found is not None for reading in rows for r in reading)
    checks = [r.checked for reading in readings for r in reading]

    def count(test: Callable[[Record], bool]) -> Counts | None:
        return tuple(sum(test(r) for r in reading) if reading else None for reading in rows) if told else None
    return State(count(lambda r: r.sure and not r.wrong), count(lambda r: r.found and not r.sure and not r.wrong), count(lambda r: r.found),
                 tuple(sum(r.wrong for r in reading) if reading else None for reading in readings),
                 None if None in checks else tuple(sum(r.checked for r in reading) if reading else None for reading in readings))


def tally(items: Sequence[Item]) -> Tally:
    scored = [i for i in items if i.scored]

    def noise(side: Callable[[Item], Passes]) -> int | None:
        if not any(sum(p is not None for p in side(i)) > 1 for i in scored):
            return None
        return sum(settled(side(i)) is None for i in scored)

    def passed(side: Callable[[Item], Passes]) -> Counts:
        return tuple(sum(side(i)[n] is True for i in scored) if any(i.old[n] for i in items) else None
                     for n in range(max((len(i.old) for i in items), default=0)))
    return Tally(len(scored), sum(i.counted for i in items), passed(lambda i: i.before), passed(lambda i: i.after),
                 sum(i.lost for i in items), sum(i.won for i in items), noise(lambda i: i.before), noise(lambda i: i.after),
                 state([i.old for i in items]), state([i.new for i in items]), sum(i.new_wrong for i in items),
                 sum(i.new_wrong for i in items if i.readings == 1), sum(i.cured for i in items),
                 sum(i.sure(i.old) is True and i.sure(i.new) is False for i in items),
                 sum(i.sure(i.old) is False and i.sure(i.new) is True for i in items))


def rate(passes: Passes) -> float:
    """The share of its readings that pass an item."""
    made = [p for p in passes if p is not None]
    return sum(made) / len(made)


def units(tallies: Sequence[Tally]) -> Units:
    net = [t.won - t.lost for t in tallies if t.items or t.won]
    return Units(len(net), sum(n > 0 for n in net), sum(n < 0 for n in net))


def moved(item: Item) -> tuple[float, float]:
    """What an item adds to the pass rate before and after. A cured one is gained whole, a question or not."""
    return (0.0, 1.0) if item.cured else (rate(item.before), rate(item.after))


def gain(items: Sequence[Item]) -> tuple[float, paired.Range | None, tuple[str, ...]]:
    """The change in the pass rate, its margin over redraws of whole jobs, then whole floors, and the jobs left out of both: where
    nothing passes on either side a change cannot show, and the job would only pull the margin to 0."""
    floors: dict[str, dict[str, list[tuple[float, float]]]] = {}
    for i in items:
        if i.scored or i.cured:
            floors.setdefault(i.job, {}).setdefault(i.floor, []).append(moved(i))
    silent = tuple(sorted(j for j, job in floors.items() if not any(a or b for f in job.values() for a, b in f)))
    jobs = [[(len(f), sum(a for a, _ in f), sum(b for _, b in f)) for f in job.values()] for j, job in floors.items() if j not in silent]
    n, before, after = (sum(column) for column in zip((0, 0, 0), *(f for job in jobs for f in job)))
    return (after - before) / n if n else 0.0, paired.margin(jobs), silent


def clear(margin: paired.Range | None) -> int:
    """1: the whole margin is above 0. -1: below. 0: it holds 0, or there is none."""
    if margin is None:
        return 0
    return 1 if margin[0] > 1e-9 else -1 if margin[1] < -1e-9 else 0


def judge(t: Tally, by_job: dict[str, Tally], margin: paired.Range | None) -> tuple[str, str]:
    """(verdict, why)."""
    once = f" ({t.new_wrong_once} on a floor with one reading a side, where any new one counts)" if t.new_wrong_once else ""
    against = [w for w, true in ((f"{t.new_wrong} new wrong with no flag{once}", t.new_wrong),
                                 (f"p under {ALPHA} against it", t.lost > t.won and t.p < ALPHA),
                                 ("the whole margin is below 0", clear(margin) < 0)) if true]
    if against:
        return WORSE, "; ".join(against)
    if not t.won and not t.lost:
        return NOT_PROVEN, "no item is won or lost"
    jobs, won_on = sum(x.items > 0 or x.won > 0 for x in by_job.values()), sum(x.won > 0 for x in by_job.values())
    missing = [w for w, true in ((f"too few jobs: {jobs}", jobs < 2),
                                 ("one job only", jobs > 1 and won_on == 1),
                                 ("nothing won", not won_on),
                                 (f"p is not under {ALPHA} for it", not (t.won > t.lost and t.p < ALPHA)),
                                 ("no margin from one floor", margin is None),
                                 ("the margin holds 0", margin is not None and clear(margin) == 0)) if true]
    if missing:
        return NOT_PROVEN, "; ".join(missing)
    return BETTER, f"p under {ALPHA}, the whole margin above 0, items won on {won_on} jobs"


def result(piece: str, items: Sequence[Item]) -> Result:
    everything = tally(items)
    by_job = {j: tally([i for i in items if i.job == j]) for j in sorted({i.job for i in items})}
    by_floor = {f: tally([i for i in items if (i.job, i.floor) == f]) for f in sorted({(i.job, i.floor) for i in items})}
    change, margin, silent = gain(items)
    by_reading = []
    for n in range(len(items[0].old)):
        went = Counter((i.before[n], i.after[n]) for i in items if i.scored)
        by_reading.append((went[False, True], went[True, False]))
    return Result(piece, everything, by_job, by_floor, units(list(by_floor.values())), units(list(by_job.values())), change, margin,
                  tuple(by_reading), {(i.job, i.floor): i.readings for i in items},
                  silent, tuple(i for i in items if i.look), tuple(i for i in items if i.fewer), *judge(everything, by_job, margin))


def known_floors() -> dict[str, dict[str, list[int]]]:
    """The committed list: the counted items of every floor the reader has been scored on, by piece and job."""
    data = json.loads(FLOORS.read_text(encoding="utf-8"))
    return {piece: data[piece] for piece in ("rooms", "doors")}


def missing(r: Result, known: Known) -> tuple[dict[str, list[int]], list[tuple[str, str]]]:
    """(the listed floors that are not here, as item counts by job; the floors here that are not listed). The list has no floor
    names, so floors are matched within their job by how many items they hold: a floor short of an item is not the listed one."""
    left = {job: Counter(counts) for job, counts in known.get(r.piece, {}).items()}
    odd = []
    for (job, floor), t in r.by_floor.items():
        if not t.counted:
            continue
        if left.get(job, Counter())[t.counted] > 0:
            left[job][t.counted] -= 1
        else:
            odd.append((job, floor))
    return {job: sorted(c.elements()) for job, c in left.items() if +c}, odd


def any_missing(results: Sequence[Result], known: Known) -> bool:
    """A listed floor of any piece is not here: a piece with no scores at all is every floor of it missing."""
    here = {r.piece: r for r in results}
    return any(piece not in here or missing(here[piece], known)[0] for piece in known)


def once(r: Result, known: Known) -> list[str]:
    """The listed floors with no second reading."""
    if not known.get(r.piece):
        return []
    odd = missing(r, known)[1]
    return [floor_name(*where) for where, t in r.by_floor.items() if t.counted and where not in odd and r.made[where] < 2]


def compare(before: Sequence[Sequence[Record]], after: Sequence[Sequence[Record]], known: Known | None = None,
            because: str = "") -> list[Result]:
    """One result for each piece, and none for all together: rooms that gain would hide doors that lose. With the list of known floors
    no piece is better while a listed floor is missing, or has no second reading, with no reason given."""
    items = pair(before, after)
    if not items:
        raise BadScores("no item to compare")
    out = [result(p, [i for i in items if i.piece == p]) for p in sorted({i.piece for i in items})]
    if known is None or because.strip():
        return out
    gap = "are missing" if any_missing(out, known) else "have no second reading" if any(once(r, known) for r in out) else ""
    if not gap:
        return out
    return [replace(r, verdict=NOT_PROVEN, why=f"listed floors {gap} and no reason is given (--missing-because)")
            if r.verdict == BETTER else r for r in out]


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _slash(numbers: Sequence[int | None]) -> str:
    return " / ".join("-" if n is None else str(n) for n in numbers)


def _noise(n: int | None) -> str:
    return "not measured" if n is None else str(n)


def _p(p: float) -> str:
    return f"{p:.3f}" if p >= 0.001 else f"{p:.1g}"


def _units_line(name: str, u: Units) -> str:
    return (f"by {name} {u.better} better, {u.worse} worse of {u.count}, sign test p = {_p(u.p)} "
            f"(smallest possible {_p(paired.least_p(u.count))})")


def words(r: Result, unseen: bool) -> str:
    """The verdict as it is said. On known floors "better" never stands alone."""
    if r.verdict == BETTER:
        return BETTER if unseen else KNOWN
    return f"{r.verdict}: {r.why}"


def kept_words(r: Result) -> str | None:
    """What a change kept though not proven must say (ADR 0033 point 3)."""
    if r.verdict != NOT_PROVEN or r.all.won <= r.all.lost:
        return None
    return f"not proved on more than {_count(r.floors.better, 'floor')} of {_count(r.jobs.better, 'job')}"


def harmed(r: Result) -> list[str]:
    """Every floor that lost an item or has a new one wrong with no flag."""
    return [f"{job} {floor}: {t.lost} lost, {t.won} won" + (f", {t.new_wrong} new wrong with no flag" if t.new_wrong else "")
            for (job, floor), t in r.by_floor.items() if t.lost or t.new_wrong]


def warnings(r: Result) -> list[str]:
    out = []
    if r.few_jobs:
        out.append(f"the margin leaves 0, but by job p = {_p(r.jobs.p)}. With few jobs it does that too easily: 4 of 8 jobs gaining is "
                   "enough, at p = 0.125 by job.")
    if len(r.by_reading) == 1:
        out.append("one reading a side: noise is not measured. The standard asks for two.")
    if r.part_read:
        names = ", ".join(floor_name(*where) for where, n in r.made.items() if n < len(r.by_reading))
        out.append(f"{_count(r.part_read, 'floor')} not read in every reading ({names}): counted on the readings made.")
    return out


def floors_text(results: Sequence[Result], known: Known | None, because: str = "", same: Sequence[str] = ()) -> str:
    """Printed first, always: the floors compared, the items on each, and what the list holds that is not here. None: a run on jobs the
    list does not hold. `same`: what is identical on both sides."""
    out, here = ["## Floors compared", "", *(f"- {x}" for x in same)], {r.piece: r for r in results}
    for r in results:
        floors = {floor_name(*where): t.counted for where, t in r.by_floor.items() if t.counted}
        listed = [n for counts in (known or {}).get(r.piece, {}).values() for n in counts]
        items, lack, odd = sum(floors.values()), *(missing(r, known) if listed else ({}, []))
        fit = f"{len(floors) - len(odd)} of {len(listed)} listed floors, {sum(listed) - sum(map(sum, lack.values()))} of {sum(listed)} items" if listed else (
            f"{_count(len(floors), 'floor')}, {_count(items, 'item')}")
        out.append(f"- {r.piece}: {fit}. " + ", ".join(f"{floor} {n}" for floor, n in floors.items()) + ".")
        if lack:
            out.append(f"- **Missing, {r.piece}:** " + "; ".join(f"{job} {', '.join(map(str, n))} items" for job, n in sorted(lack.items())) + ".")
        if odd:
            out.append(f"- Not in the list, {r.piece}: " + "; ".join(f"{floor_name(*where)} {r.by_floor[where].counted} items" for where in odd) + ".")
        if known and (names := once(r, known)):
            out.append(f"- **No second reading, {r.piece}:** {', '.join(names)}.")
        if known is not None and not listed:
            out.append(f"- No list of known floors for {r.piece}: what is missing cannot be told.")
    for piece, jobs in (known or {}).items():
        if piece not in here:
            counts = [n for c in jobs.values() for n in c]
            out.append(f"- **Missing, {piece}:** all {len(counts)} listed floors, {sum(counts)} items: {piece} are not compared.")
    if known is not None and (any_missing(results, known) or any(once(r, known) for r in results)):
        out.append(f"- Reason given: \"{because.strip()}\"." if because.strip() else
                   "- **No reason given for what is missing (--missing-because), so nothing here can be \"better\".**")
    if known is None:
        out.append("- Said to be unseen: none of these jobs is in the list of known floors.")
    return "\n".join(out)


def _checked(s: State) -> str:
    """Wrong with no flag, of the claims that could be checked, for each reading."""
    return f"{_slash(s.wrong)} of {_slash(s.checked)}"


def wrong_line(t: Tally) -> str:
    if t.before.checked is None or t.after.checked is None:
        said = f"before {_slash(t.before.wrong)}, after {_slash(t.after.wrong)}; how many could be checked is not in these records."
        nothing = ""
    else:
        said = f"before {_checked(t.before)} that could be checked, after {_checked(t.after)}."
        nothing = "" if total(t.before.checked) + total(t.after.checked) else " **Nothing could be checked: 0 says nothing.**"
    return f"- Wrong with no flag: {said} New {t.new_wrong}, cured {t.cured}.{nothing}"


def look_lines(r: Result) -> list[str]:
    """Errors with no flag that count neither for nor against."""
    return [f"- {what}: " + "; ".join(
        f"{i.job} {i.floor} {i.item} (after: {_slash(_wrong(i.new))}, before: {_slash(_wrong(i.old))})" for i in items) + "."
        for what, items in (("Look at these, wrong with no flag in some readings only", r.look),
                            ("Fewer wrong with no flag, but not none in every reading, so not won", r.fewer)) if items]


def sure_lines(r: Result) -> list[str]:
    """A line of its own when fewer are sure on any floor, whatever counts as a pass."""
    fell = [(floor_name(*where), t) for where, t in r.by_floor.items() if t.sure_falls]
    if not fell:
        return []
    return ["- **Sure falls:** " + "; ".join(
        f"{floor} {t.sure_lost} no longer sure, {t.sure_won} newly sure ({_slash(t.before.sure)} to {_slash(t.after.sure)})" for floor, t in fell)
            + (f". In all {_slash(r.all.before.sure)} to {_slash(r.all.after.sure)}." if r.all.before.sure and r.all.after.sure else ".")]


def states_table(r: Result) -> list[str]:
    """Sure, questions and found on every floor."""
    if r.all.before.sure is None or r.all.after.sure is None:
        return ["Sure, questions and found: not in these records."]
    out = ["| Floor | Counted | Sure before | Sure after | Questions before | Questions after | Found before | Found after |", "|" + "---|" * 8]
    for name, t in [*((floor_name(*where), t) for where, t in r.by_floor.items() if t.counted), ("all", r.all)]:
        cells = [_slash(x or [None]) for x in (t.before.sure, t.after.sure, t.before.asked, t.after.asked, t.before.found, t.after.found)]
        out.append(f"| {name} | {t.counted} | " + " | ".join(cells) + " |")
    return out


def to_text(results: Sequence[Result], change: str = "", unseen: bool = False, attempt: int | None = None) -> str:
    """The report, in the order of the template in evals-standard.md."""
    out = [f"Change: {change or 'not stated (--change)'}", "",
           "Try: " + ("not stated (--try). Every try on the same floors counts." if attempt is None else f"{attempt} on these floors."), ""]
    for r in results:
        t = r.all
        spread = "none, one floor only" if r.margin is None else f"{100 * r.margin[0]:+.1f} to {100 * r.margin[1]:+.1f} points"
        left_out = f" Left out of the gain and its range, nothing passes there on either side: {', '.join(r.nothing_passes)}." if r.nothing_passes else ""
        out += [f"## {r.piece}: {words(r, unseen)}", "",
                f"- Inputs: {t.items} {r.piece} on "
                f"{_count(r.floors.count, 'floor')} of {_count(r.jobs.count, 'job')}, {'unseen' if unseen else 'seen before'}, "
                f"{_count(len(r.by_reading), 'reading')} a side.",
                f"- b (only new passes) {t.won}, c (only old passes) {t.lost}, McNemar p = {_p(t.p)}.",
                f"- Gain: {100 * r.gain:+.1f} points in the pass rate; 95% margin {spread} (whole jobs redrawn, then floors).{left_out}",
                f"- Flips between readings: before {_noise(t.noise_before)}, after {_noise(t.noise_after)}. Each reading alone, b / c: "
                + ", ".join(f"{n}: {won} / {lost}" for n, (won, lost) in enumerate(r.by_reading, 1)) + ".",
                wrong_line(t), *look_lines(r), *sure_lines(r),
                "- Where it got worse: " + ("; ".join(harmed(r)) or "nowhere") + ".",
                f"- For information: {_units_line('floor', r.floors)}; {_units_line('job', r.jobs)}.",
                *(f"- Careful: {w}" for w in warnings(r)),
                f"- Verdict: **{words(r, unseen)}**." + (f" ({r.why}.)" if r.verdict == BETTER else "")]
        if said := kept_words(r):
            out.append(f"- Kept all the same, because it fixes a known, named fault and harms nothing (ADR 0033 point 3)? Then say: "
                       f"\"not proven; {said}\".")
        out += ["", *states_table(r), "",
                "| Job | Items | Passed before | Passed after | b | c | Flips before | Flips after | New wrong with no flag |", "|" + "---|" * 9]
        for name, x in [*r.by_job.items(), ("all", t)]:
            out.append(f"| {name} | {x.items} | {_slash(x.passed_before)} | {_slash(x.passed_after)} | {x.won} | {x.lost} | "
                       f"{_noise(x.noise_before)} | {_noise(x.noise_after)} | {x.new_wrong} |")
        out.append("")
    out += ["b and c count an item only when every reading of a side agrees on it; a cured item, wrong with no flag before, is in b. p treats "
            "items as if they did not depend on each other; items on one floor do.",
            "What this cannot do: known floors are not blind, many looks at the same floors make a small p easy to hit by luck, and the "
            "count it is held against was made by an AI. A job never seen is the real proof."]
    return "\n".join(out)


def _try(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("the first try is 1")
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.reader_compare", description=__doc__.split("\n")[0])
    ap.add_argument("--before", required=True, nargs="+", metavar="READING", help="one folder, quoted pattern or file a reading")
    ap.add_argument("--after", required=True, nargs="+", metavar="READING", help="the same readings with the change, same order")
    ap.add_argument("--change", default="", help="the change, in a few words, for the report")
    ap.add_argument("--try", dest="attempt", type=_try, metavar="N", help="which try on these floors this is, the first is 1")
    ap.add_argument("--missing-because", default="", metavar="TEXT", help="why listed floors are missing; without it nothing is better")
    ap.add_argument("--unseen", action="store_true", help="only when no version of the reader has read these jobs before")
    ap.add_argument("--rooms", choices=S.ROOM_QUESTIONS, default="sure", help="what counts as a pass for a room (default sure)")
    ap.add_argument("--doors", choices=S.DOOR_QUESTIONS, default="found", help="what counts as a pass for a door (default found)")
    a = ap.parse_args(argv)
    try:
        careful = [w for readings, side in ((a.before, "before"), (a.after, "after")) for w in S.apart(readings, side)]
        sides = [[S.read(r, a.rooms, a.doors) for r in side] for side in (a.before, a.after)]
        known = known_floors()
        seen = sorted({r.job for side in sides for reading in side for r in reading} & {job for jobs in known.values() for job in jobs})
        if a.unseen and seen:
            raise BadScores(f"--unseen, but the reader has read {', '.join(seen)} before")
        listed = None if a.unseen else known
        results = compare(*sides, listed, a.missing_because)
    except (BadScores, OSError) as e:
        print(f"cannot compare: {e}", file=sys.stderr)
        return 2
    print("\n".join([floors_text(results, listed, a.missing_because, S.across(a.before, a.after)), *(f"- Careful: {w}" for w in careful), "",
                     f"A pass: rooms {a.rooms}, doors {a.doors}.", "", to_text(results, a.change, a.unseen, a.attempt)]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
