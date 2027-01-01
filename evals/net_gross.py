"""The table by house: how far our floor areas are off, net and gross, and how much of that the draft warned of (W1.551; design: architecture/design/evals.md,
"The table by house"). It compares two plain files and measures nothing; the only part of the product it reads is the table of questions, `KINDS`.

    uv run python -m evals.net_gross MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

With both sides it gives the verdict: better, worse or not proven. `--saved`: the answers of the AI were played back, so one reading a side is enough. What is printed
holds house ids, floors by number and m2."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

Pt = tuple[float, float]
FLOOR = "Floor area"                      # as the list calls it (`bim/joblist/doubts.py`)
TRUTH, OURS = "w1475-truth-1", "w1551-ours-1"
TOUCHES, COVERS = 0.10, 0.50              # less of a space of ours on a room than this only touches it; a room covered by this much is in that space's row
SMALL, SMALL_M2 = 0.05, 1.0               # a row off by no more than this share, and by less than this, is small: not silent, and not warned of
STILL_M2 = 0.1                            # of saved answers, less than this on a house is no move
EPS = 1e-6
# Questions that would stand there even if our number were right (the architect, ticket 482): put on every job or floor, or about scope and taste. Every kind that
# begins with "ask " is one too. `ring_bodies` is about the lengths outside; `no_stair` names no place
SAYS_NOTHING = ("level", "status", "some_there", "finish", "type", "units", "ceiling", "wall_head", "ring_bodies", "no_stair")
TOTAL = "All rooms listed"


class Stopped(ValueError):
    """The sums do not close, or a file holds what this tool does not know. No table is better than a wrong one."""


@dataclass
class Sums:
    """Of one floor, one house or all, in m2."""
    true: float = 0.0
    ours: float = 0.0
    over: float = 0.0
    under: float = 0.0
    missed: float = 0.0
    warned: float = 0.0
    small: float = 0.0
    silent: float = 0.0
    aside: float = 0.0                    # ours on ground that nobody measured: in no sum
    joined: int = 0                       # rows where true rooms are run together
    asked_though_right: int = 0           # rows that are right, or off by a little, with a question that warns

    @property
    def net(self) -> float:
        return self.over - self.under - self.missed

    @property
    def gross(self) -> float:
        return self.over + self.under + self.missed

    def __add__(self, x: Sums) -> Sums:
        return Sums(*(getattr(self, f.name) + getattr(x, f.name) for f in fields(Sums)))


@dataclass
class Floor(Sums):
    house: str = ""
    name: str = ""


# ---- a question that warns ---------------------------------------------------------------------------------------------------------------------------

def warns(kind: str, missing: bool) -> bool:
    """Whether an open question of this kind is a warning about a floor area: of a room we hold, that it may be too large or too small; or, `missing`, that one is not
    in it."""
    from bim.joblist.doubts import KINDS                      # our own table: the one thing of the product that this tool knows
    if kind not in KINDS:
        raise Stopped(f"{kind!r} is no kind of question that `KINDS` has: whether it warns is not known")
    k = KINDS[kind]
    return FLOOR in (k.adds if missing else k.changes) and k.guess and kind not in SAYS_NOTHING and not kind.startswith("ask ")


# ---- one floor ---------------------------------------------------------------------------------------------------------------------------------------

def _area(shapes: Sequence, wanted: Callable[[tuple[bool, ...]], bool] = all) -> float:
    """The area that lies in the shapes as `wanted` says; with none, in all of them."""
    from bim.bimmodel import geometry
    return geometry.area_where(shapes, wanted)[0]


def _shape(x: Mapping) -> list[list[Pt]]:
    return [[tuple(p) for p in loop] for loop in (x["outline_mm"], *x.get("holes_mm", ()))]


def _floor(house: str, name: str, spaces: Sequence[Mapping], got: Mapping) -> Floor:
    out, rooms = Floor(house=house, name=name), {x["id"]: x for x in spaces if x["kind"] == "floor"}
    lines = {x["id"]: x for x in got.get("lines", ())}
    for what, of, n in (("measure", spaces, {x["id"] for x in spaces}), ("list", got.get("lines", ()), lines)):
        if len(n) < len(of):
            raise Stopped(f"{house}, {name}: an id stands twice in the {what}")
    true, mine = ({i: _shape(x) for i, x in of.items()} for of in (rooms, lines))
    nobody = [_shape(x) for x in spaces if x["kind"] == "not_measured"]
    m2 = {}
    for i, x in lines.items():
        aside = _on_no_ground(mine[i], nobody, [*true.values()]) * x["m2"]
        m2[i], out.aside = x["m2"] - aside, out.aside + aside
    warned = {i: any([warns(k, False) for k in x["asks"]]) for i, x in lines.items()}            # a list: every kind is looked at, so none that is not known slips by
    missed = []
    for of_ours, of_true in _rows(mine, true):
        a, b = sum(m2[i] for i in of_ours), sum(rooms[i]["m2"] for i in of_true)
        out.true, out.ours, off = out.true + b, out.ours + a, abs(a - b)
        if not of_ours:
            out.missed += b
            missed.append((b, true[of_true[0]]))
            continue
        out.over, out.under, out.joined = out.over + max(a - b, 0.0), out.under + max(b - a, 0.0), out.joined + (len(of_true) > 1)
        small, told = off <= SMALL * b + EPS and off < SMALL_M2, any(warned[i] for i in of_ours)
        out.asked_though_right += small and told
        part = "warned" if told else "small" if small else "silent"
        setattr(out, part, getattr(out, part) + off)
    told = _told(missed, got)
    out.warned, out.silent = out.warned + told, out.silent + out.missed - told
    _closes(out, sum(x["m2"] for x in rooms.values()), sum(x["m2"] for x in lines.values()))
    return out


def _on_no_ground(shape: Sequence, nobody: Sequence, true: Sequence) -> float:
    """What share of a space of ours lies on ground that nobody measured, and on no measured room."""
    if not nobody:
        return 0.0
    n = 1 + len(nobody)
    return _area([shape, *nobody, *true], lambda on: on[0] and any(on[1:n]) and not any(on[n:])) / _area([shape])


def _is_in(p: Sequence[float], shape: Sequence) -> bool:
    from bim.bimmodel import geometry
    return geometry.point_in(tuple(p), shape)


def _rows(mine: Mapping[str, Sequence], true: Mapping[str, Sequence]) -> Iterator[tuple[list[str], list[str]]]:
    """Which of ours stand beside which true rooms, by place alone. A space of ours goes to the one room it shares most with; a room covered by half joins the space
    that covers it; what hangs together is one row."""
    shared = {(i, j): _area([a, b]) for i, a in mine.items() for j, b in true.items()}
    with_ = {("ours", i): {("ours", i)} for i in mine} | {("true", j): {("true", j)} for j in true}

    def join(i: str, j: str) -> None:
        both = with_["ours", i] | with_["true", j]
        with_.update(dict.fromkeys(both, both))
    for i, a in mine.items():
        if true and shared[i, j := max(true, key=lambda j: shared[i, j])] >= TOUCHES * _area([a]) - EPS:
            join(i, j)
    for j, b in true.items():
        if mine and shared[i := max(mine, key=lambda i: shared[i, j]), j] >= COVERS * _area([b]) - EPS:
            join(i, j)
    for row in {id(x): x for x in with_.values()}.values():
        yield tuple(sorted(i for side, i in row if side == which) for which in ("ours", "true"))


def _told(missed: Sequence[tuple[float, Sequence]], got: Mapping) -> float:
    """How much of the missed rooms the draft speaks of: all of the floor where it says that it was not measured; a room where it names a space as not counted there, or
    asks about a place in it; and of the others as much as an amount it gives with no place."""
    places = [p for p in got.get("points", ()) if warns(p["kind"], True)]
    amount = sum(x["m2"] for x in got.get("amounts", ()) if warns(x["kind"], True))
    if got.get("told"):
        return sum(m2 for m2, _ in missed)
    named = [_shape(x) for x in got.get("left_out", ())]
    here = [m2 for m2, at in missed if any(_area([x, at]) >= COVERS * _area([at]) - EPS for x in named) or any(_is_in(p["at_mm"], at) for p in places)]
    return sum(here) + min(amount, sum(m2 for m2, _ in missed) - sum(here))


def _closes(x: Floor, true: float, ours: float) -> None:
    for what, a, b in (("the rows and the measure", x.true, true), ("the rows and our list", x.ours + x.aside, ours), ("net", x.net, x.ours - x.true),
                       ("warned, small and silent, and the gross", x.warned + x.small + x.silent, x.gross)):
        if abs(a - b) > 1e-4:
            raise Stopped(f"{x.house}, {x.name}: {what} do not add up: {a:.3f} and {b:.3f}")


def score(measure: Mapping, ours: Mapping) -> list[Floor]:
    """Each floor of the measure, beside what we have of it. One we do not have is missed whole."""
    for x, form in ((measure, TRUTH), (ours, OURS)):
        if x.get("form") != form or "houses" not in x:
            raise Stopped(f"a file is in the form {x.get('form')!r}, and {form!r} is read here")
        for house, h in x["houses"].items():
            if twice := {f["floor"] for n, f in enumerate(h["floors"]) if f["floor"] in {y["floor"] for y in h["floors"][:n]}}:
                raise Stopped(f"{house}: a floor stands twice in a file: {', '.join(sorted(twice))}")
    if more := set(ours["houses"]) - set(measure["houses"]):
        raise Stopped(f"the measure has no house {', '.join(sorted(more))}")
    out = []
    for house, h in measure["houses"].items():
        mine = {f["floor"]: f for f in ours["houses"].get(house, {"floors": ()})["floors"]}
        if more := set(mine) - {f["floor"] for f in h["floors"]}:
            raise Stopped(f"{house}: the measure has no floor {', '.join(sorted(more))}")
        out += [_floor(house, f["floor"], f["spaces"], mine.get(f["floor"], {})) for f in h["floors"]]
    return out


def by_house(floors: Sequence[Floor]) -> dict[str, Sums]:
    out: dict[str, Sums] = {}
    for x in floors:
        out[x.house] = out.get(x.house, Sums()) + x
    return out


# ---- better, worse, or not proven --------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    word: str
    why: str
    noise: dict[str, float] = field(default_factory=dict)


def verdict(old: Sequence[Mapping[str, Sums]], new: Sequence[Mapping[str, Sums]], saved: bool) -> Verdict:
    """By the table "Is a change better?" of architecture/design/evals-standard.md. A side is its readings, each by house; of two the mean counts, and the larger
    difference between two of one side is the noise."""
    if not saved and min(len(old), len(new)) < 2:
        return Verdict("not proven", "fresh answers need two readings a side")

    def of(side: Sequence[Mapping[str, Sums]], house: str | None, what: str) -> list[float]:
        return [sum(getattr(x, what) for h, x in r.items() if house in (None, h)) for r in side]

    def moved(house: str | None, what: str) -> tuple[float, float]:
        a, b = of(old, house, what), of(new, house, what)
        return sum(b) / len(b) - sum(a) / len(a), max([STILL_M2, *([] if saved else [max(x) - min(x) for x in (a, b)])])
    every = {h: moved(h, "gross") for h in old[0]}
    noise = {h: n for h, (_, n) in every.items()}
    up, down = [h for h, (x, n) in every.items() if x > n + EPS], [h for h, (x, n) in every.items() if x < -n - EPS]
    quiet = [h for h in old[0] if (x := moved(h, "silent"))[0] > x[1] + EPS]
    all_, still = moved(None, "gross")
    named = "".join(f"; {h} got worse by {every[h][0]:.1f} m2" for h in up)
    if all_ > still + EPS or quiet:
        silent = f"the silent part went up on {', '.join(quiet)}" if quiet else ""
        return Verdict("worse", "; ".join(x for x in (f"all together up by {all_:.1f} m2" if all_ > still + EPS else "", silent) if x) + named, noise)
    if all_ < -still - EPS and len(down) >= 2 and not up:
        return Verdict("better", f"all together down by {-all_:.1f} m2, on {len(down)} houses", noise)
    why = "nothing moved" if not up and not down else "some houses down and others up" if up and down else "one house only" if len(down) == 1 else "all together it did not go down by more than the noise"
    return Verdict("not proven", why + named, noise)


# ---- out of our own list -----------------------------------------------------------------------------------------------------------------------------

MISSING = ("space", "unfilled", "room_lost")                  # the questions whose words give an amount that may be missing
ABOUT = re.compile(r"[Aa]bout ([\d.]+) m2")
GAP = re.compile(r"([\d.]+) m2 inside the outside walls, ([\d.]+) m2 held")
AS_READ = re.compile(r"([\d.]+) m2 as read")


def plain(got: Mapping, scales: Mapping[str, float], asked_at: Mapping[str, Sequence[Mapping]], told: Mapping[str, str] | None = None) -> list[dict]:
    """The floors of our file, out of `list.json`. `scales`: every floor of the house. `asked_at`: by floor, `floor_check.asks` of its saved reading, as the list does not say
    where a space in no room lies. `told`: why a floor was not measured, as the draft says it."""
    return [_plain(got, st, scale, asked_at.get(st, ()), (told or {}).get(st, "")) for st, scale in scales.items()]


def _plain(got: Mapping, st: str, scale: float, asked_at: Sequence[Mapping], told: str) -> dict:
    def mm(loop: Sequence[Sequence[float]]) -> list[list[float]]:
        return [[round(x * 1000 / scale, 3) + 0.0, round(-y * 1000 / scale, 3) + 0.0] for x, y in loop]

    def line(x: Mapping) -> dict:
        i, *cut = x["elements"]
        outline, *inner = got["rooms"][i]["loops"]
        asks = [q["id"] for q in got["questions"] if q["id"] in x["asked"] and i in q["elements"] and set(q["says"]) & set(x["questions"])]
        return {"id": i, "m2": x["quantity"], "outline_mm": mm(outline), "holes_mm": [mm(h) for h in (*inner, *(got["holes"][h]["outline"] for h in cut))], "asks": asks}
    lines = [x for x in got["lines"] if (x["storey"], x["item"]) == (st, FLOOR)]
    rooms, total = [x for x in lines if x["what"] != TOTAL and not x["apart"]], sum(x["quantity"] for x in lines if x["what"] == TOTAL)
    if lines and abs(sum(x["quantity"] for x in rooms) - total) > 0.005:
        raise Stopped(f"{st}: the rooms of our list do not add up to its own total")
    if done := [q["id"] for q in got["questions"] if q["id"] in MISSING and st in q["storeys"] and any(q.get("answers", ()))]:
        raise Stopped(f"{st}: a question of the kind {done[0]} is answered, and the list does not say whether that settled it. Make the list with no answers")
    counted, points, amounts = {x["elements"][0] for x in rooms}, [], []
    for kind, says in ((q["id"], s) for q in got["questions"] if st in q["storeys"] for s in q["says"]):
        if kind == "space" and (size := ABOUT.search(says)):
            at = [a["at"] for a in asked_at if a.get("at") and a.get("area") is not None and f"{a['area']:.1f}" == f"{float(size[1]):.1f}"]
            points += [{"kind": kind, "at_mm": mm([p])[0]} for p in at]
            amounts += [] if at else [{"kind": kind, "m2": float(size[1])}]
        elif kind == "unfilled" and (gap := GAP.search(says)):
            amounts.append({"kind": kind, "m2": max(float(gap[1]) - float(gap[2]), 0.0)})
        elif kind == "room_lost" and (size := AS_READ.search(says)):
            amounts.append({"kind": kind, "m2": float(size[1])})
    left = [{"id": i, "outline_mm": mm(r["loops"][0])} for i, r in got["rooms"].items() if r["storey"] == st and i not in counted]
    told = told or ("no room is held there" if any(q["id"] == "no_rooms" and st in q["storeys"] for q in got["questions"]) else "")
    return {"floor": st, "lines": [line(x) for x in rooms], "left_out": left, "points": points, "amounts": amounts, **({"told": told} if told else {})}


# ---- what is printed ---------------------------------------------------------------------------------------------------------------------------------

def _mean(side: Sequence[Mapping[str, Sums]]) -> dict[str, Sums]:
    return {h: replace(Sums(), **{f.name: sum(getattr(r[h], f.name) for r in side) / len(side) for f in fields(Sums)}) for h in side[0]}


def table(title: str, houses: Mapping[str, Sums]) -> list[str]:
    def m2(x: float, of: float, sign: str = "") -> str:
        return f"{x:{sign}.1f} ({f'{100 * x / of:{sign}.0f}%' if of else 'no true m2'})"
    out = [f"{title}: floor of rooms, m2", "| House | True | Ours | NET | GROSS | over | under | missed | warned of | small | SILENT |", "|" + "---|" * 11]
    for name, x in (*houses.items(), ("all", sum(houses.values(), Sums()))):
        out.append(f"| {name} | {x.true:.1f} | {x.ours:.1f} | {m2(x.net, x.true, '+')} | {m2(x.gross, x.true)} | " + " | ".join(f"{v:.1f}" for v in (x.over, x.under, x.missed, x.warned, x.small))
                   + f" | {m2(x.silent, x.true)} |")
    x = sum(houses.values(), Sums())
    return [*out, f"Beside it: {x.joined:g} rows with true rooms run together; {x.asked_though_right:g} rows that are right or nearly so, and asked about; {x.aside:.1f} m2 of ours on ground nobody measured."]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Net and gross by house, and what of it the draft warned of.")
    ap.add_argument("measure", type=Path)
    ap.add_argument("--new", type=Path, nargs="+", required=True)
    ap.add_argument("--old", type=Path, nargs="+", default=[])
    ap.add_argument("--saved", action="store_true", help="the AI's answers were played back: no reading differs from another")
    a = ap.parse_args(argv)
    measure = json.loads(a.measure.read_text(encoding="utf-8"))
    try:
        old, new = ([by_house(score(measure, json.loads(p.read_text(encoding="utf-8")))) for p in side] for side in (a.old, a.new))
    except Stopped as e:
        raise SystemExit(f"Stopped: {e}") from e
    for title, side in (("Old", old), ("New" if old else "Ours", new)):
        if side:
            print("\n".join(table(title + (f", the mean of {len(side)} readings" if len(side) > 1 else ""), _mean(side))) + "\n")
    if old:
        got = verdict(old, new, a.saved)
        print(f"Verdict on the floor of rooms: {got.word}. {got.why[0].upper()}{got.why[1:]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
