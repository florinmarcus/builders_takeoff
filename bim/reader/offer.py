"""The drawing reader offers what it measured to the BIM model validator, and looks again when refused.

At most 3 rounds per candidate; still refused: unresolved, and a grouped question (one per cause and storey). Every
step is one JSON line in the run's trace. Plain code, no AI. Design: architecture/design/bim-reader.md, "From a
firm-style sheet into the BIM model validator".
"""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from bim.bimmodel import (
    Basis,
    BimModel,
    DimensionString,
    Refused,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel.elements import Result
from bim.reader.job.scale_check import proved
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors
from bim.reader.wall_faces import NO_SCALE, NO_TITLE, NO_WALLS, candidates_of

ROUNDS = 3
UNRESOLVED = "wall not resolved after 3 rounds"
NOT_CLOSED = "external walls do not close"
DIMENSIONS_REFUSED = "dimension string refused"
NO_HEIGHT = "storey height not read"
PLACES = 6                    # decimals kept in the trace

Look = Callable[[int, Refused | None], WallIn | None]


def _r(v):
    if isinstance(v, float):
        return round(v, PLACES)
    if isinstance(v, (list, tuple)):
        return [_r(x) for x in v]
    if isinstance(v, dict):
        return {k: _r(x) for k, x in v.items()}
    return v


@dataclass
class Trace:
    """One run's steps, one JSON line each."""
    run: str
    lines: list[dict] = field(default_factory=list)

    def add(self, step: str, **kw) -> None:
        self.lines.append(_r({"run": self.run, "step": step, **kw}))

    def write(self, path: Path) -> None:
        Path(path).write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in self.lines), encoding="utf-8")


@dataclass(frozen=True)
class Outcome:
    candidate: str
    id: str | None            # the accepted wall's id; None: unresolved
    rounds: int
    question: str | None


def answer_of(r: Result) -> dict:
    if r.accepted:
        return {"accepted": True, "id": r.id}
    return {"accepted": False, "rule": r.rule, "message": r.message, "numbers": dict(r.numbers),
            "nearby": list(r.nearby), "hint": r.hint}


def _value(v: Value | None) -> dict | None:
    return None if v is None else {"number": v.number, "basis": v.basis.value, "question": v.question}


def wall_input(w: WallIn) -> dict:
    return {"storey": w.storey, "face_a": w.face_a, "face_b": w.face_b, "external": w.external,
            "basis": w.basis.value, "question": w.question, "printed_length": _value(w.printed_length),
            "source": {"drawing": w.source.drawing, "page": w.source.page, "how": w.source.how}}


def _ask(model: BimModel, cause: str, storey: str, ids: tuple[str, ...], trace: Trace) -> str:
    r = model.ask(cause, storey, ids)
    if not r.accepted:                     # a programming error: causes and ids here are never blank
        raise ValueError(f"question refused: {r.message}")
    trace.add("question", question=r.id, cause=cause, storey=storey, elements=list(ids))
    return r.id


def open_storey(model: BimModel, storey: str, source: Source, trace: Trace) -> None:
    """Add the storey before its walls (bim-model.md, "Storeys and wall heights"). A plan gives no floor level or
    height: both are missing, under one question for the storey, never a default height. Already held: nothing."""
    if storey in model.storeys:
        return
    q = _ask(model, NO_HEIGHT, storey, (storey,), trace)
    r = model.add_storey(StoreyIn(storey, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), source))
    trace.add("storey", storey=storey, answer=answer_of(r), outcome="accepted" if r.accepted else "refused")
    if not r.accepted:                     # a programming error: a missing storey with its question always passes
        raise ValueError(f"storey refused: {r.message}")


def offer_wall(model: BimModel, cid: str, look: Look, trace: Trace) -> Outcome:
    """Offer candidate `cid`: `look(round, last refusal)` gives the wall to try, or None when there is no other way
    to look. Accepted: its id. Refused 3 times, or no other way: unresolved, with a grouped question."""
    refused: Refused | None = None
    storey, rounds = None, 0
    for rnd in range(1, ROUNDS + 1):
        w = look(rnd, refused)
        if w is None:
            break
        rounds, storey = rnd, w.storey
        r = model.add_wall(w)
        trace.add("offer", candidate=cid, round=rnd, input=wall_input(w), answer=answer_of(r),
                  outcome="accepted" if r.accepted else "refused")
        if r.accepted:
            return Outcome(cid, r.id, rnd, None)
        refused = r
    if storey is None:
        raise ValueError(f"{cid}: nothing to offer")
    return Outcome(cid, None, rounds, _ask(model, UNRESOLVED, storey, (cid,), trace))


def offer_dimensions(model: BimModel, did: str, d: DimensionString, trace: Trace) -> Result:
    """Offer a dimension string read as `did`; refused: a grouped question listing it (never dropped silently)."""
    r = model.add_dimensions(d)
    trace.add("dimensions", candidate=did, input={"storey": d.storey, "overall": _value(d.overall),
                                                    "chain": [_value(c) for c in d.chain]},
              answer=answer_of(r), outcome="accepted" if r.accepted else "refused")
    if not r.accepted:
        _ask(model, DIMENSIONS_REFUSED, d.storey, (did,), trace)
    return r


def close_storey(model: BimModel, storey: str, ids: tuple[str, ...], trace: Trace) -> Result:
    """Close the storey (checks 1 and 5); refused: a grouped question listing the candidates."""
    r = model.close_storey(storey)
    trace.add("close", storey=storey, answer=answer_of(r), outcome="accepted" if r.accepted else "refused")
    if not r.accepted:
        _ask(model, NOT_CLOSED, storey, ids, trace)
    return r


@dataclass
class ReadResult:
    model: BimModel
    outcomes: list[Outcome]
    dimensions: list[str]
    closed: bool
    scale: int | None


def read_storey(pdf: Path, storey: str, trace_path: Path, run: str) -> ReadResult:
    """Read one storey's external walls from a firm-style plan sheet into a new BIM model, through the BIM model
    validator. Writes the run's trace to `trace_path`."""
    model, trace = BimModel(), Trace(run)
    vec = proved(read_vectors(Path(pdf)), pdf)
    found = candidates_of(vec, storey, pixels=read_pixels(Path(pdf), scale=vec.scale[0]))   # + its pictures
    trace.add("read", page=1, lines=len(vec.segments), shapes=found.shapes, walls=found.walls,
              numbers=len(vec.numbers), scale=found.scale, scale_how=found.scale_how, title=vec.title,
              habits=[e.trace() for e in found.habits], hashes=found.hashes)
    if found.problem is not None:                 # the drawing stops: a question, never a guess
        _ask(model, found.problem, storey, ("page 1",), trace)
        trace.write(trace_path)
        return ReadResult(model, [], [], False, found.scale)
    outcomes, dims, closed = offer_found(model, found, storey, trace)
    trace.write(trace_path)
    return ReadResult(model, outcomes, dims, closed, found.scale)


def offer_found(model: BimModel, found, storey: str, trace: Trace) -> tuple[list[Outcome], list[str], bool]:
    """Add the storey, offer every candidate (look-again rounds), the dimension strings, then close the storey."""
    if found.drawing.strip():          # a drawing that stopped (no title) has no source: its close is refused
        open_storey(model, storey, Source(found.drawing, 1, "storey named on the plan; no level marks read"), trace)
    for c in found.candidates:
        trace.add("candidate", candidate=c.id, thickness=c.thickness, outer=c.outer, inner=c.inner,
                  printed_length=c.printed_length)
    outcomes = [offer_wall(model, c.id, c.look, trace) for c in found.candidates]
    dims = []
    for i, d in enumerate(found.dimensions):
        r = offer_dimensions(model, f"S{i + 1}", d, trace)
        if r.accepted:
            dims.append(r.id)
    closed = close_storey(model, storey, tuple(c.id for c in found.candidates), trace).accepted
    return outcomes, dims, closed


__all__ = ["DIMENSIONS_REFUSED", "NO_HEIGHT", "NO_SCALE", "NO_TITLE", "NO_WALLS", "Basis", "Outcome", "ReadResult",
           "Source", "Trace", "close_storey", "offer_dimensions", "offer_wall", "open_storey", "read_storey"]
