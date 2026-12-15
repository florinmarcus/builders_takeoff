"""Services counts against the scan (W1.55, ADR 0076): the house's per-room services and its symbol counts checked
with what the scan already holds. One job: compare, never count. Domain code: no file, no model, no print.

```
services_findings(key_set, house, nodes, grounds) -> [Finding(entry, text)]
  ├─ wet_rooms_unserved   every wet room the room list names (RS- room sizes, else SYM- rooms) is named by a 5.1 or
  │                       5.6 count (its room, its basis) or by a question; a wet room with none is a finding
  └─ symbol_counts        an entry whose counts cite a SYM- sheet: no more than the symbols of its own legend kinds
                          on those sheets, and no other legend kind named in its basis (two kinds merged)
```

A finding is never a refusal and never a number: it goes back to the house call as a fix turn
(`house_calls.measure_entries`, soft), and one still there after the fixes becomes a count question by code
(`house8.services_questions`). Rule 4: the check never adds a count itself.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

WET_ROOM = re.compile(r"\b(bath(room)?s?|shower( room)?|wc|w c|toilet|lavatory|en ?suite|wet room|utility|kitchen)\b")
SERVICE_GROUPS = ("5.1", "5.6")          # sanitary installations, space heating: one or more in every wet room
OTHER_KIND_MIN = 4                       # a legend kind's name shorter than this is not looked for in a basis


@dataclass(frozen=True)
class Finding:
    entry: str | None
    text: str


def norm(s) -> str:
    """Lower case, words only: 'EN-SUITE 2' and 'En suite 2' are one name."""
    t = re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()
    return re.sub(r"\ben ?suite\b", "en suite", t)


def _says(text: str, name: str) -> bool:
    return bool(name) and re.search(rf"(^|\s){re.escape(name)}(\s|$)", text) is not None


def _group(e: dict, n: dict) -> str:
    return str(n.get("group") or e.get("group") or "")


def _in_groups(e: dict, n: dict, groups: tuple[str, ...]) -> bool:
    g = _group(e, n)
    return any(g == x or g.startswith(x + ".") for x in groups)


def room_list(grounds: dict) -> list[tuple[str, str]]:
    """(sheet, room name) for every room the scan names: the room sizes step (sized rooms and the labels it did not
    size), or, with no room sizes, the rooms of the symbol counts (outside the building left out)."""
    out: list[tuple[str, str]] = []
    for k, v in sorted(grounds.items()):
        if re.fullmatch(r"RS-[^/]+", str(k)) and isinstance(v, dict) and "rooms" in v:
            out += [(k, r.get("name")) for r in v.get("rooms") or [] if isinstance(r, dict) and r.get("name")]
            out += [(k, nm) for nm in (v.get("sum") or {}).get("not_sized") or []]
    if out:
        return out
    for k, v in sorted(grounds.items()):
        if str(k).startswith("SYM-") and isinstance(v, dict):
            out += [(k, r.get("room")) for r in v.get("rooms") or [] if isinstance(r, dict) and r.get("room")
                    and norm(r.get("room")) != "external"]
    return out


def wet_rooms(grounds: dict) -> Counter:
    """How many rooms of each wet room name (normalised) the room list shows, over every sheet."""
    return Counter(norm(nm) for _, nm in room_list(grounds) if WET_ROOM.search(norm(nm)))


def wet_rooms_unserved(key_set: dict, house: dict, nodes: dict, grounds: dict) -> list[Finding]:
    """A wet room no sanitary or heating count names. Applies only where the house counts (nr) in 5.1 or 5.6: a
    house with none there has nothing to check per room. A room is named by a count's room, by its basis, or by
    any question's text (asked is answered for this check)."""
    entries = {e["id"]: e for e in key_set.get("entries") or []}
    svc = {i for i, e in entries.items() if _in_groups(e, nodes.get(e.get("node")) or {}, SERVICE_GROUPS)}
    counts = [q for q in house.get("quantities") or [] if q.get("entry") in svc and q.get("unit") == "nr"]
    wet = wet_rooms(grounds)
    if not counts or not wet:
        return []
    rooms = Counter(room for _, room in {(q.get("storey"), norm(q.get("room"))) for q in counts if q.get("room")})
    said = " | ".join([norm(q.get("basis")) for q in counts]
                      + [norm(q.get("text") or q.get("question") or q.get("q")) for q in house.get("questions") or []]
                      + [norm(r.get("question")) for r in house.get("results") or [] if r.get("question")])
    out = []
    for name, need in sorted(wet.items()):
        got = rooms.get(name, 0)
        if got < need and not _says(said, name):
            out.append(Finding(None, f"wet room {name!r}: the room list shows {need}, the sanitary and heating counts "
                                     f"(NRM 5.1, 5.6) name {got}: count what is drawn in it, naming the room, or ask "
                                     f"about it; never a count the drawings do not show"))
    return out


def _sheet_kinds(sym: dict) -> list[tuple[str, str]]:
    """(counts key, meaning) of each legend kind a symbols sheet lists."""
    return [(str(x.get("symbol") or ""), str(x.get("meaning") or "")) for x in sym.get("legend") or []
            if isinstance(x, dict) and x.get("symbol")]


def _own_kinds(e: dict, sym: dict) -> set[str]:
    """The sheet's legend kinds (counts keys) the entry's legend items name: by meaning, by short name or by the
    printed symbol, word for word once normalised."""
    mine = {norm(x.get("text")) for x in e.get("legend") or []} | \
           {norm(x.get("symbol")) for x in e.get("legend") or [] if x.get("symbol")}
    mine.discard("")
    return {k for k, m in _sheet_kinds(sym) if norm(k) in mine or norm(m) in mine}


def symbol_counts(key_set: dict, house: dict, grounds: dict) -> list[Finding]:
    """An entry with legend items whose counts cite a symbols sheet (SYM-<ref>): its total is no more than the
    symbols of its own legend kinds on the cited sheets, and its basis names no other legend kind of those sheets.
    An entry whose legend items match no kind of the sheet is left alone (nothing to compare)."""
    entries = {e["id"]: e for e in key_set.get("entries") or [] if e.get("legend")}
    by = defaultdict(list)
    for q in house.get("quantities") or []:
        if q.get("entry") in entries and isinstance(q.get("value"), (int, float)):
            cited = sorted({str(r).partition(":")[0] for r in q.get("refs") or []
                            if str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds})
            if cited:
                by[q["entry"]].append((q, cited))
    out = []
    for i, qs in sorted(by.items()):
        e = entries[i]
        sheets = sorted({s for _, c in qs for s in c})
        own = {s: _own_kinds(e, grounds[s]) for s in sheets}
        if not any(own.values()):
            continue
        total = sum(q["value"] for q, _ in qs)
        found = sum((grounds[s].get("totals") or {}).get(k, 0) or 0 for s in sheets for k in own[s])
        kinds = sorted({k for v in own.values() for k in v})
        if total > found + 1e-6:
            out.append(Finding(i, f"{i} ({e.get('node')}): counts {total:g} citing {', '.join(sheets)}; the symbols "
                                  f"scan finds {found:g} of its legend kind {kinds} there: count only its own symbols "
                                  f"(another kind counted in?), or ask"))
        own_names = {norm(k) for k in kinds} | {norm(m) for s in sheets for k, m in _sheet_kinds(grounds[s])
                                                if k in own[s]}
        basis = " | ".join(norm(q.get("basis")) for q, _ in qs)
        for nm in sorted(own_names, key=len, reverse=True):
            basis = re.sub(rf"(^|\s){re.escape(nm)}(\s|$)", " ", basis) if nm else basis
        others = sorted({k for s in sheets for k, _ in _sheet_kinds(grounds[s])
                         if k not in own[s] and len(norm(k)) >= OTHER_KIND_MIN and norm(k) not in own_names
                         and (grounds[s].get("totals") or {}).get(k) and _says(basis, norm(k))})
        if others:
            out.append(Finding(i, f"{i} ({e.get('node')}): its basis counts legend kind {others} beside its own "
                                  f"{kinds}: one entry per legend kind; count each in its own entry, or ask"))
    return out


def services_findings(key_set: dict, house: dict, nodes: dict, grounds: dict) -> list[Finding]:
    """Both checks, wet rooms first. Empty = the counts agree with the scan (or the scan holds nothing to check)."""
    return wet_rooms_unserved(key_set, house, nodes, grounds) + symbol_counts(key_set, house, grounds)


def services_problems(key_set: dict, house: dict, nodes: dict, grounds: dict) -> list[str]:
    """The findings as fix-turn text."""
    return [f.text for f in services_findings(key_set, house, nodes, grounds)]
