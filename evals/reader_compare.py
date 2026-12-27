"""Is a change to the drawing reader better, worse, or not told apart from noise? (W1.269; design:
architecture/design/evals.md, "Comparing two versions of the drawing reader"; the standard: evals-standard.md; why: ADR 0118.)

Plain code, no model. It never reads a firm's take-off: only saved scores of our own reader against our own counts.

    python -m evals.reader_compare --before READING [READING ...] --after READING [READING ...]
                                   [--change TEXT] [--unseen] [--rooms sure|found] [--doors found|sure|width]

One argument is one reading of every floor: a folder with its score.json and door_score.json files at any depth, a quoted
pattern ('BASE/*/r1'), or a .json file, a list of {piece, job, floor, item, passed, wrong}. Reading 1 before is held
against reading 1 after, and so on.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from evals import paired
from evals import reader_scores as S
from evals.reader_scores import BadScores, Record

ALPHA = 0.05
BETTER, WORSE, NOT_PROVEN = "better", "worse", "not proven"
KNOWN = "better on known floors: helps us decide, not proof"
Passes = tuple[bool | None, ...]                                       # one a reading; None: reading not made, or item not scored


@dataclass(frozen=True)
class Item:
    """One counted item on both sides."""
    piece: str
    job: str
    floor: str
    item: str
    scored: bool
    before: Passes
    after: Passes
    wrong_before: int
    wrong_after: int
    readings: int                                                      # readings made of its floor, the same on both sides

    @property
    def lost(self) -> bool:
        return settled(self.before) is True and settled(self.after) is False

    @property
    def won(self) -> bool:
        return settled(self.before) is False and settled(self.after) is True


@dataclass(frozen=True)
class Tally:
    """Items of one job, one piece, or all."""
    items: int
    passed_before: tuple[int, ...]                                     # one a reading
    passed_after: tuple[int, ...]
    lost: int
    won: int
    noise_before: int | None                                           # None: one reading, noise not measured
    noise_after: int | None
    wrong_before: int
    wrong_after: int
    new_wrong: int

    @property
    def p(self) -> float:
        return paired.binom_p(self.lost, self.won)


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
    part_read: int                                                     # floors not read in every reading
    verdict: str
    why: str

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
        scored = {r.passed is not None for r in a + b if r}
        if len(scored) > 1:
            raise BadScores(f"{' '.join(key)}: scored in one reading and not in another")
        items.append(Item(*key, scored.pop(), tuple(r and r.passed for r in a), tuple(r and r.passed for r in b),
                          sum(r.wrong for r in a if r), sum(r.wrong for r in b if r),
                          sum(r is not None for r in a)))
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


def tally(items: Sequence[Item]) -> Tally:
    scored = [i for i in items if i.scored]
    readings = range(max((len(i.before) for i in items), default=0))

    def noise(side: Callable[[Item], Passes]) -> int | None:
        if not any(sum(p is not None for p in side(i)) > 1 for i in scored):
            return None
        return sum(settled(side(i)) is None for i in scored)
    return Tally(len(scored), tuple(sum(i.before[n] is True for i in scored) for n in readings),
                 tuple(sum(i.after[n] is True for i in scored) for n in readings),
                 sum(i.lost for i in scored), sum(i.won for i in scored), noise(lambda i: i.before), noise(lambda i: i.after),
                 sum(i.wrong_before for i in items), sum(i.wrong_after for i in items),
                 sum(max(0, i.wrong_after - i.wrong_before) for i in items))


def rate(passes: Passes) -> float:
    """The share of its readings that pass an item."""
    made = [p for p in passes if p is not None]
    return sum(made) / len(made)


def units(tallies: Sequence[Tally]) -> Units:
    net = [t.won - t.lost for t in tallies if t.items]
    return Units(len(net), sum(n > 0 for n in net), sum(n < 0 for n in net))


def gain(items: Sequence[Item]) -> tuple[float, paired.Range | None]:
    """The change in the pass rate, and its margin over redraws of whole jobs, then whole floors."""
    floors: dict[str, dict[str, list[Item]]] = {}
    for i in items:
        if i.scored:
            floors.setdefault(i.job, {}).setdefault(i.floor, []).append(i)
    jobs = [[(len(f), sum(rate(i.before) for i in f), sum(rate(i.after) for i in f)) for f in job.values()] for job in floors.values()]
    n, before, after = (sum(column) for column in zip((0, 0, 0), *(f for job in jobs for f in job)))
    return (after - before) / n if n else 0.0, paired.margin(jobs)


def clear(margin: paired.Range | None) -> int:
    """1: the whole margin is above 0. -1: below. 0: it holds 0, or there is none."""
    if margin is None:
        return 0
    return 1 if margin[0] > 1e-9 else -1 if margin[1] < -1e-9 else 0


def judge(t: Tally, by_job: dict[str, Tally], margin: paired.Range | None) -> tuple[str, str]:
    """(verdict, why)."""
    against = [w for w, true in ((f"{t.new_wrong} new wrong with no flag", t.new_wrong),
                                 (f"p under {ALPHA} against it", t.lost > t.won and t.p < ALPHA),
                                 ("the whole margin is below 0", clear(margin) < 0)) if true]
    if against:
        return WORSE, "; ".join(against)
    if not t.won and not t.lost:
        return NOT_PROVEN, "no item is won or lost"
    jobs, won_on = sum(x.items > 0 for x in by_job.values()), sum(x.won > 0 for x in by_job.values())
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
    change, margin = gain(items)
    by_reading = []
    for n in range(len(items[0].before)):
        moved = Counter((i.before[n], i.after[n]) for i in items if i.scored)
        by_reading.append((moved[False, True], moved[True, False]))
    return Result(piece, everything, by_job, by_floor, units(list(by_floor.values())), units(list(by_job.values())), change, margin,
                  tuple(by_reading), len({(i.job, i.floor) for i in items if i.readings < len(i.before)}),
                  *judge(everything, by_job, margin))


def compare(before: Sequence[Sequence[Record]], after: Sequence[Sequence[Record]]) -> list[Result]:
    """One result for each piece, then all together when there is more than one. A piece that is worse makes the whole worse."""
    items = pair(before, after)
    if not items:
        raise BadScores("no item to compare")
    pieces = sorted({i.piece for i in items})
    out = [result(p, [i for i in items if i.piece == p]) for p in pieces]
    if len(out) > 1:
        whole = result("together", items)
        if bad := [r.piece for r in out if r.verdict == WORSE]:
            whole = Result(**{**vars(whole), "verdict": WORSE, "why": f"worse for {', '.join(bad)}"})
        out.append(whole)
    return out


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _slash(numbers: Sequence[int]) -> str:
    return " / ".join(map(str, numbers))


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
        out.append(f"{_count(r.part_read, 'floor')} not read in every reading: counted on the readings made.")
    return out


def to_text(results: Sequence[Result], change: str = "", unseen: bool = False) -> str:
    """The report, in the order of the template in evals-standard.md."""
    out = [f"Change: {change or 'not stated (--change)'}", ""]
    for r in results:
        t = r.all
        spread = "none, one floor only" if r.margin is None else f"{100 * r.margin[0]:+.1f} to {100 * r.margin[1]:+.1f} points"
        out += [f"## {r.piece}: {words(r, unseen)}", "",
                f"- Inputs: {t.items} {'items' if r.piece == 'together' else r.piece} on "
                f"{_count(r.floors.count, 'floor')} of {_count(r.jobs.count, 'job')}, {'unseen' if unseen else 'seen before'}, "
                f"{_count(len(r.by_reading), 'reading')} a side.",
                f"- b (only new passes) {t.won}, c (only old passes) {t.lost}, McNemar p = {_p(t.p)}.",
                f"- Gain: {100 * r.gain:+.1f} points in the pass rate; 95% margin {spread} (whole jobs redrawn, then floors).",
                f"- Flips between readings: before {_noise(t.noise_before)}, after {_noise(t.noise_after)}. Each reading alone, b / c: "
                + ", ".join(f"{n}: {won} / {lost}" for n, (won, lost) in enumerate(r.by_reading, 1)) + ".",
                f"- Wrong with no flag, added up over the readings: before {t.wrong_before}, after {t.wrong_after}, new {t.new_wrong}.",
                "- Where it got worse: " + ("; ".join(harmed(r)) or "nowhere") + ".",
                f"- For information: {_units_line('floor', r.floors)}; {_units_line('job', r.jobs)}.",
                *(f"- Careful: {w}" for w in warnings(r)),
                f"- Verdict: **{words(r, unseen)}**." + (f" ({r.why}.)" if r.verdict == BETTER else "")]
        if said := kept_words(r):
            out.append(f"- Kept all the same, because it fixes a known, named fault and harms nothing (ADR 0033 point 3)? Then say: "
                       f"\"not proven; {said}\".")
        out += ["", "| Job | Items | Passed before | Passed after | b | c | Flips before | Flips after | New wrong with no flag |",
                "|" + "---|" * 9]
        for name, x in [*r.by_job.items(), ("all", t)]:
            out.append(f"| {name} | {x.items} | {_slash(x.passed_before)} | {_slash(x.passed_after)} | {x.won} | {x.lost} | "
                       f"{_noise(x.noise_before)} | {_noise(x.noise_after)} | {x.new_wrong} |")
        out.append("")
    out += ["b and c count an item only when every reading of a side agrees on it. p treats items as if they did not depend on each "
            "other; items on one floor do.",
            "What this cannot do: known floors are not blind, many looks at the same floors make a small p easy to hit by luck, and the "
            "count it is held against was made by an AI. A job never seen is the real proof."]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.reader_compare", description=__doc__.split("\n")[0])
    ap.add_argument("--before", required=True, nargs="+", metavar="READING", help="one folder, quoted pattern or file a reading")
    ap.add_argument("--after", required=True, nargs="+", metavar="READING", help="the same readings with the change, same order")
    ap.add_argument("--change", default="", help="the change, in a few words, for the report")
    ap.add_argument("--unseen", action="store_true", help="only when no version of the reader has read these jobs before")
    ap.add_argument("--rooms", choices=S.ROOM_QUESTIONS, default="sure", help="what counts as a pass for a room (default sure)")
    ap.add_argument("--doors", choices=S.DOOR_QUESTIONS, default="found", help="what counts as a pass for a door (default found)")
    a = ap.parse_args(argv)
    try:
        sides = [[S.read(r, a.rooms, a.doors) for r in side] for side in (a.before, a.after)]
        results = compare(*sides)
    except (BadScores, OSError) as e:
        print(f"cannot compare: {e}", file=sys.stderr)
        return 2
    print(f"A pass: rooms {a.rooms}, doors {a.doors}.\n\n{to_text(results, a.change, a.unseen)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
