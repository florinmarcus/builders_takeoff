"""Is a change to the drawing reader better, worse, or not told apart from noise? (W1.269; design:
architecture/design/evals.md, "Comparing two versions of the drawing reader"; why: ADR 0118.)

Plain code, no model. It never reads a firm's take-off: only saved scores of our own reader against our own counts.

    python -m evals.reader_compare --before READING [READING ...] --after READING [READING ...]
                                   [--rooms sure|found] [--doors found|sure|width]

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
BETTER, WORSE, UNCLEAR, TOO_FEW = "better", "worse", "no clear change", "too few jobs to tell"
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

    @property
    def worse(self) -> bool:
        """ADR 0036: the loss is significant, and larger than the side's own noise."""
        return self.lost > self.won and self.p < ALPHA and self.lost > (self.noise_before or 0)


@dataclass(frozen=True)
class Units:
    """The same items counted by floor or by job: how many units there are, and how many got better or worse."""
    count: int
    better: int
    worse: int
    ranges: dict[str, paired.Range] | None

    @property
    def p(self) -> float:
        return paired.binom_p(self.worse, self.better)


@dataclass(frozen=True)
class Result:
    piece: str
    all: Tally
    by_job: dict[str, Tally]
    floors: Units
    jobs: Units
    by_reading: tuple[tuple[int, int], ...]                            # (lost, won), reading i against reading i
    part_read: int                                                     # floors not read in every reading
    verdict: str
    why: str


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


def units(items: Sequence[Item], unit: Callable[[Item], tuple]) -> Units:
    groups: dict[tuple, list[Item]] = {}
    for i in items:
        if i.scored:
            groups.setdefault(unit(i), []).append(i)
    net = [sum(i.won for i in g) - sum(i.lost for i in g) for g in groups.values()]
    drawn = [(len(g), sum(rate(i.before) for i in g), sum(rate(i.after) for i in g)) for _, g in sorted(groups.items())]
    return Units(len(groups), sum(n > 0 for n in net), sum(n < 0 for n in net), paired.bootstrap(drawn))


def judge(everything: Tally, by_job: dict[str, Tally], jobs: Units) -> tuple[str, str]:
    """(verdict, why). Worse is easy to say and better is hard: the test over items is too hopeful, so it may stop a
    change and never prove one."""
    t = everything
    if t.new_wrong:
        return WORSE, f"{t.new_wrong} new wrong with no flag"
    if bad := [j for j, x in by_job.items() if x.worse]:
        return WORSE, f"{', '.join(bad)} lost more than its own noise, p under {ALPHA} over items"
    if t.lost > t.won and t.p < ALPHA:
        return WORSE, f"more lost than won over all items, p under {ALPHA}"
    if jobs.worse > jobs.better and jobs.p < ALPHA:
        return WORSE, f"more jobs worse than better, p under {ALPHA}"
    if not t.lost and not t.won:
        return UNCLEAR, "no item is won or lost"
    if paired.least_p(jobs.count) >= ALPHA:
        return TOO_FEW, f"with {jobs.count} jobs no result can reach p under {ALPHA}"
    if jobs.better > jobs.worse and jobs.p < ALPHA and jobs.ranges and jobs.ranges["change"][0] > 1e-9:
        return BETTER, f"by job p under {ALPHA}, and the range by job is above zero"
    return UNCLEAR, "by job it is not told apart from chance"


def result(piece: str, items: Sequence[Item]) -> Result:
    everything = tally(items)
    by_job = {j: tally([i for i in items if i.job == j]) for j in sorted({i.job for i in items})}
    jobs = units(items, lambda i: (i.job,))
    by_reading = []
    for n in range(len(items[0].before)):
        moved = Counter((i.before[n], i.after[n]) for i in items if i.scored)
        by_reading.append((moved[True, False], moved[False, True]))
    return Result(piece, everything, by_job, units(items, lambda i: (i.job, i.floor)), jobs, tuple(by_reading),
                  len({(i.job, i.floor) for i in items if i.readings < len(i.before)}), *judge(everything, by_job, jobs))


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


def _range(r: paired.Range, sign: str = "") -> str:
    return f"{100 * r[0]:{sign}.1f}% to {100 * r[1]:{sign}.1f}%"


def _units_line(name: str, u: Units) -> str:
    line = (f"- By {name}: {u.better} better, {u.worse} worse, {u.count - u.better - u.worse} unmoved of {u.count}; sign test "
            f"p = {u.p:.3g}. The smallest p {_count(u.count, name)} can give is {paired.least_p(u.count):.3g}, if every one moves "
            "the same way.")
    if u.ranges is None:
        return line + f" No range: it needs two {name}s or more."
    r = u.ranges
    return line + (f" 95% range, whole {name}s drawn: change {_range(r['change'], '+')}; pass rate before {_range(r['before'])}, "
                   f"after {_range(r['after'])}.")


def kept_words(r: Result) -> str | None:
    """What a change kept without "better" must say (ADR 0033 point 3)."""
    if r.verdict in (BETTER, WORSE) or r.all.won <= r.all.lost:
        return None
    return f"not proved on more than {_count(r.floors.better, 'floor')} of {_count(r.jobs.better, 'job')}"


def to_text(results: Sequence[Result]) -> str:
    out = []
    for r in results:
        t = r.all
        out += [f"## {r.piece}: {r.verdict}", "", f"Why: {r.why}.", "",
                "| Job | Items | Passed before | Passed after | Lost | Won | Noise before | Noise after | McNemar p over items, too "
                "hopeful | Wrong with no flag, before | after | new |", "|" + "---|" * 12]
        for name, x in [*r.by_job.items(), ("all", t)]:
            out.append(f"| {name} | {x.items} | {_slash(x.passed_before)} | {_slash(x.passed_after)} | {x.lost} | {x.won} | "
                       f"{_noise(x.noise_before)} | {_noise(x.noise_after)} | {x.p:.3g} | {x.wrong_before} | {x.wrong_after} | "
                       f"{x.new_wrong} |")
        out += ["", _units_line("floor", r.floors), _units_line("job", r.jobs)]
        if len(r.by_reading) > 1:
            out.append("- Reading by reading, lost / won: " + ", ".join(
                f"{n}: {lost} / {won}" for n, (lost, won) in enumerate(r.by_reading, 1)) + ".")
        else:
            out.append("- One reading a side: noise is not measured (ADR 0036 asks for two).")
        if r.part_read:
            out.append(f"- {_count(r.part_read, 'floor')} not read in every reading: counted on the readings made.")
        if words := kept_words(r):
            out.append(f"- Kept all the same, because it fixes a known, named failure and harms nothing (ADR 0033 point 3)? "
                       f"Then the result says: \"{words}\".")
        out.append("")
    out += ["Lost and won count an item only when every reading of a side agrees on it. Noise: items that flip between the readings "
            "of one side. Wrong with no flag is added up over the readings.",
            "The p over items is too hopeful: items on one floor are not independent. It may say worse, never better.",
            "What this cannot do: known floors are not blind, and many looks at the same floors make a small p easy to hit by "
            "luck. A fresh job is the real proof."]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.reader_compare", description=__doc__.split("\n")[0])
    ap.add_argument("--before", required=True, nargs="+", metavar="READING", help="one folder, quoted pattern or file a reading")
    ap.add_argument("--after", required=True, nargs="+", metavar="READING", help="the same readings with the change, same order")
    ap.add_argument("--rooms", choices=S.ROOM_QUESTIONS, default="sure", help="what counts as a pass for a room (default sure)")
    ap.add_argument("--doors", choices=S.DOOR_QUESTIONS, default="found", help="what counts as a pass for a door (default found)")
    a = ap.parse_args(argv)
    try:
        sides = [[S.read(r, a.rooms, a.doors) for r in side] for side in (a.before, a.after)]
        results = compare(*sides)
    except (BadScores, OSError) as e:
        print(f"cannot compare: {e}", file=sys.stderr)
        return 2
    print(f"A pass: rooms {a.rooms}, doors {a.doors}.\n\n{to_text(results)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
