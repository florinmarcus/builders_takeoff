"""The floors' printed build-ups into the BIM model, storey by storey, with at most one question a storey's floor (design:
architecture/design/build-ups.md).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import BimModel, BuildUpIn, Refused, Source
from bim.bimmodel.build_up_rules import SIZE_MM
from bim.bimmodel.elements import Layer
from bim.reader.job.floor_notes import materials, size_apart

FLOORS = r"lower ground|basement|ground|first|second|third"
NAMED = re.compile(rf"\b(?:{FLOORS})\b(?:\s*(?:/|&|and|,)\s*\b(?:{FLOORS})\b)*(?:\s+floors?\b)", re.IGNORECASE)
STRUCTURE = {"block floor", "slab", "blinding", "hardcore", "void", "deck", "joist", "batten", "ceiling"}         # with nothing else named, a note is not the whole floor


@dataclass(frozen=True)
class Tied:
    """One printed build-up and what the AI said of it. `storeys`: none when it could not tell. `part`: the words of the part, None the whole.
    `sure`: whether the storeys and the part are both told."""
    id: str
    layers: tuple[Layer, ...]
    storeys: tuple[str, ...]
    part: str | None
    sure: bool
    source: Source
    named: str = ""                       # the printed line that names it
    apart: tuple[str, ...] = ()           # labels off its list that may be layers of it: asked about, never held

    @property
    def doubts(self) -> list[str]:
        """What is asked about it, beside which floor it is of."""
        why = []
        if sizes := [x.words for x in self.layers if size_apart(x.words)]:
            why.append("is the size a layer's thickness, or of something else: " + " | ".join(sizes) + "?")
        if self.apart:
            why.append("is each of these labels, printed apart, a layer of it: " + " | ".join(self.apart) + "?")
        if not {k for x in self.layers for k in materials(x.words)} - STRUCTURE:
            why.append("it names the structure only, what lies on it?")
        return [f"{where(self.source)}: {w}" for w in why]


def names_another(words: str, storeys: Sequence[str]) -> bool:
    """Whether printed words name floors, by ground, first and so on, and not all those given, by their own names."""
    said = {w.lower() for m in NAMED.finditer(words) for w in re.findall(FLOORS, m[0], re.IGNORECASE)}
    return bool(said) and not {s.lower() for s in storeys} <= said


def holds(a: Sequence[Layer], b: Sequence[Layer]) -> bool:
    """Whether `a` prints all that `b` does: each layer of `b` has its own in `a`, in the same order or the reverse."""
    return _in_order(a, b) or _in_order(tuple(reversed(a)), b)


def _in_order(a: Sequence[Layer], b: Sequence[Layer]) -> bool:
    rest = iter(a)
    return all(any(_same(x, y) for x in rest) for y in b)


def _same(x: Layer, y: Layer) -> bool:
    if _plain(x.words) == _plain(y.words):
        return True
    return bool(materials(x.words) & materials(y.words)) and _numbers(y.words) <= _numbers(x.words)


def _plain(words: str) -> str:
    return re.sub(r"[^a-z0-9.]+", " ", words.lower()).strip(" .")


def _numbers(words: str) -> set[float]:
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", words)} if SIZE_MM.search(words) else set()


def fullest(of: Sequence[Tied]) -> list[Tied]:
    """The build-ups no other one of the same part holds; the source of each names those it holds."""
    kept: list[Tied] = []
    for t in sorted(of, key=lambda t: -len(t.layers)):
        home = next((i for i, k in enumerate(kept) if _plain(k.part or "") == _plain(t.part or "") and holds(k.layers, t.layers)), None)
        if home is None:
            kept.append(t)
        else:
            k = kept[home]
            kept[home] = replace(k, apart=tuple(dict.fromkeys((*k.apart, *t.apart))), source=replace(k.source, how=f"{k.source.how}; {where(t.source)} says no more"))
    return kept


def where(s: Source) -> str:
    return f"{s.drawing}, page {s.page}"


def offer(m: BimModel, storeys: Sequence[str], tied: Sequence[Tied]) -> dict[str, str]:
    """Holds each build-up that is tied, and asks what is open, once a storey. The BIM model's id of each held, by its own id. A note
    of one layer is no build-up: it is not held, and is named in the question of a floor that has nothing else."""
    single, tied = [t for t in tied if len(t.layers) < 2], [t for t in tied if len(t.layers) >= 2]
    whole = {s: fullest([t for t in tied if s in t.storeys and t.part is None and t.sure]) for s in storeys}
    parts = {s: fullest([t for t in tied if s in t.storeys and (t.part is not None or not t.sure)]) for s in storeys}
    kept = [k for found in (whole, parts) for s in storeys for k in found[s]]
    loose = [t for t in fullest([t for t in tied if not t.storeys]) if not any(holds(k.layers, t.layers) for k in kept)]
    bare = [s for s in storeys if not whole[s]] or list(storeys[:1])                 # where a note nobody could tie is asked about
    asked: dict[str, str] = {}
    for s in storeys:
        why = []
        if len(whole[s]) > 1:
            why.append("the notes for it differ, which one holds: " + " or ".join(where(t.source) for t in whole[s]) + "?")
        if parts[s]:
            why.append("which rooms is each of these the floor of: " + "; ".join(f"{t.part or t.named or 'a note that names no floor'} ({where(t.source)})" for t in parts[s]) + "?")
        why += [d.removesuffix("?") for t in (*whole[s], *parts[s]) for d in t.doubts]
        if not whole[s]:
            why.append("nothing printed was found for the rest of it" if parts[s] else "nothing printed was found")
            why += [f"only one layer is printed on {where(t.source)}: what is the rest?" for t in single if s in t.storeys and not parts[s]][:1]
        if s in bare:
            why += [f"is this floor the one on {where(t.source)}, which no storey is told for?" for t in loose]
        if why:
            got = m.ask(f"what the floor is made of: {'; '.join(why)}", s, tuple(t.id for t in (*whole[s], *parts[s])) or ("floor",))
            if isinstance(got, Refused):
                raise ValueError(got.message)
            asked[s] = got.id
    held = {}
    for s in storeys:
        for t in (*whole[s], *parts[s]):
            part = None if t in whole[s] else (t.part or t.named or "not told which part")
            r = m.add_build_up(BuildUpIn((s,), t.layers, t.source, part, asked.get(s) if part or len(whole[s]) > 1 or t.doubts else None))
            if isinstance(r, Refused):
                raise ValueError(f"{t.id}: {r.message}")
            held[f"{t.id} {s}"] = r.id
    return held
