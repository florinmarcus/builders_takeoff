"""Staircases into the BIM model and the table of doubts (W1.352; design: architecture/design/quantities.md, "Staircases")."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, Source, StaircaseIn, Value
from bim.joblist import staircases as sc
from bim.joblist.doubts import text

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading


def hold_staircases(h: Held, readings: Sequence[Reading]) -> None:
    """Every staircase the plans give, and a question for each run in none. No stairs handed over for any storey: nothing."""
    without = [r.storey for r in readings if r.stair_runs is None]
    if len(without) == len(readings):
        return
    if without:
        raise ValueError(f"stairs were handed over for some storeys and not for {', '.join(without)}: a staircase is read from two plans")
    got = sc.join([r.stair_runs for r in readings])
    seen: dict[int, int] = {}
    for p in got.pairs:
        on: dict[tuple[str, str], list[str]] = {}             # those alike share their questions
        for _ in range(p.count):
            seen[p.floor] = seen.get(p.floor, 0) + 1
            now, asks = _hold(h, readings, got.plans, p, seen[p.floor])
            for ask in asks:
                on.setdefault(ask, []).append(now)
        for (kind, said), about in on.items():
            h.note(readings[p.floor].storey, kind, about=about, said=said)
    for k, group, n in got.over:
        for i in group[:n]:
            x = got.plans[k][i]
            words = f"{f'{x.width:.2f} m wide' if x.width else 'width not measured'}, {x.treads} tread lines", _why(x, len(group))
            h.stair_alone.append((readings[k].storey, x.box, words))
            h.lost(readings[k].storey, "stair_alone", *words, at=x.middle)


def _why(x: sc.Run, alike: int) -> str:
    """Why a run is in no staircase."""
    if not x.sure:
        return "nothing shows for sure that these steps are a stair: they may be some at a door or a pool"
    if not x.counts:
        return "it was not measured, so we cannot say which stair of the next plan it is"
    return f"{alike} alike are drawn on this plan, more than the plans beside it explain" if alike > 1 else "no stair on the plan above or below fits it"


def _hold(h: Held, readings: Sequence[Reading], plans: Sequence[Sequence[sc.Run]], p: sc.Pair, n: int) -> tuple[str, list[tuple[str, str]]]:
    """One staircase held: its id, and what is asked about it, by kind."""
    low, up = readings[p.floor], readings[p.floor + 1]
    a, b, st = [plans[p.floor][i] for i in p.low], [plans[p.floor + 1][j] for j in p.up], low.storey
    several, asks = len(a) > 1 or len(b) > 1, []

    def ask(kind: str, *words: object) -> str:
        asks.append((kind, said := text(kind, *words)))
        return h.question(said, st)
    question = None
    if several:
        question = ask("stair_which", len(a), st, len(b), up.storey, p.count)
    elif p.how == "left":
        question = ask("stair_left", f"{a[0].width:.2f} m wide with a going of {a[0].going * 1000:.0f} mm on {st}, {b[0].width:.2f} m with {b[0].going * 1000:.0f} mm on {up.storey}")
    if not several and (runs := [x for x in (*a, *b) if x.goes_on and not x.numbers]):
        two = ask("stair_runs", f"{runs[0].width:.2f} m wide, {runs[0].treads} tread lines")
        question = question or two
    sure = [x.width for x in (*b, *a) if x.outline_sure]
    if not sure:
        width = Value(b[0].width, Basis.ASSUMED, ask("stair_width", f"{b[0].width:.2f} m, and we are sure of it on neither plan"))
    elif max(sure) - min(sure) > sc.WIDTH_M + sc.EPS:
        width = Value(sure[0], Basis.ASSUMED, ask("stair_width", f"{sure[0]:.2f} m on the plan of {up.storey if b[0].outline_sure else st}, and {sure[-1]:.2f} m on the other"))
    else:
        width = Value(sure[0], Basis.SCALED)
    drawn = max(min(x.treads for x in a), min(x.treads for x in b))
    steps, words = _steps(a, b, p, drawn)
    turn = {(False, False): "straight", (True, False): "with a landing", (False, True): "with winders", (True, True): "with a landing and winders"}[any(x.landings for x in (*a, *b)), any(x.winders for x in (*a, *b))]
    level = [r.floor_level for r in (h.model.storeys[st], h.model.storeys[up.storey])]
    if steps.basis is not Basis.DIMENSIONED or any(x.number is None or x.basis is Basis.ASSUMED for x in level):
        asked = ask("stair_steps", words)
        steps = steps if steps.basis is Basis.DIMENSIONED else Value(steps.number, steps.basis, asked)
    if p.split:
        levels = sorted({v for x in (*a, *b) for v in x.levels})
        ask("stair_split", f"The plans print these levels: {', '.join(_level(v) for v in levels)} m." if levels else "We read no level there.")
    ask("stair_rail")
    s = StaircaseIn(st, up.storey, width, Value(b[0].going, Basis.SCALED), steps, max(x.flights for x in (*a, *b)), turn, _source(low), Basis.ASSUMED if question else Basis.CALCULATED, question,
                    () if several else ((st, f"run {p.low[0] + 1}"), (up.storey, f"run {p.up[0] + 1}")), drawn, _source(up))
    got = h.model.add_staircase(s)
    if (now := h.answer(got, st, f"staircase {n}")) is None:
        words = f"{b[0].width:.2f} m wide, {drawn} tread lines", got.message.rstrip(".")
        h.stair_alone.append((st, a[0].box, words))
        h.lost(st, "stair_alone", *words, at=a[0].middle)
        return "", []
    h.stair_at[now] = (*((st, x.box) for x in a), *((up.storey, x.box) for x in b))
    return now, asks


def _steps(a: Sequence[sc.Run], b: Sequence[sc.Run], p: sc.Pair, drawn: int) -> tuple[Value, str]:
    """How many steps, and what is asked about them. Printed numbers from 1 to the top, which the upper plan `b` draws; else the lines, where both plans draw as many
    within one, with the same turns: about; else not known."""
    numbers, tops, most = {n for x in (*a, *b) for n in x.numbers}, {max(x.numbers, default=0) for x in b}, max(x.treads for x in (*a, *b))
    if p.split:
        return Value(None, Basis.MISSING), "Its step numbers run on through a floor, so how many are its own is not known, nor the rise."
    if top := max(numbers, default=0):
        if min(numbers) == 1 and tops == {top} and most <= top + 1:
            return Value(top, Basis.DIMENSIONED), f"{top} are numbered on the plans. The rise is not known: no level is held for one of its two floors, or only a guess."
        return Value(None, Basis.MISSING), f"The plans print numbers up to {top}, and nothing shows that they run from the foot to the top: {most} lines are drawn on one plan. The rise is not known."
    treads, turns = [x.treads for x in (*a, *b)], {(x.winders, bool(x.landings)) for x in (*a, *b)}
    if max(treads) - min(treads) <= 1 and len(turns) == 1:
        return Value(max(treads), Basis.ASSUMED), f"We count about {max(treads)} by the lines drawn; no number is printed, and two plans may differ by one. The rise is not known."
    return Value(None, Basis.MISSING), f"No plan shows the whole of it: the most drawn on one is {drawn} lines. The rise is not known."


def _level(v: float) -> str:
    """As printed: two decimals, or the third where it has one."""
    return f"{v:.3f}"[:-1] if f"{v:.3f}".endswith("0") else f"{v:.3f}"


def _source(r: Reading) -> Source:
    return Source(r.sheet, r.page, "the stair's tread lines, named by the AI and measured by code")


__all__ = ["hold_staircases"]
