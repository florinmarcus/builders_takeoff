"""Implied companions (W1.97, cause K32, ADR 0079 IMPLIED): a listed item plainly needs another item the drawings
never name (a site wall its footing, a buried pipe its trench). Plain code after the model, rebuild rule `implies`.

```
implies.v1.json row: parents -> companion (unless, storey, on, why)
   listed parent in building B ──► companion held in B on the parent's storeys (itself or an `unless` node;
                                   W1.120: held on another storey only is not held) ── yes ─► nothing
                                                                                   └─ no ──► entry: companion,
                                       type to_confirm, a type question "implied by eN (<parent>)", no quantity,
                                       source: the parents' sheets (type, locator, page, rows, legend; W1.110)
```

One companion entry per row and building (on the storeys not yet held), citing every parent entry that implies it. Nothing here measures: the
house measures it, or asks (rule 4).
"""
from __future__ import annotations

import json
from pathlib import Path

from extract import keyset as K
from extract.keyset_rules import _ask, _entry

TABLE = K.METHOD / "implies.v1.json"
ALL = "all"


def load(path: Path = TABLE) -> list[dict]:
    """The table's rows; each node it names must be in the dictionary (checked by `check_table`)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))["rows"]


def check_table(rows: list[dict], dic: dict) -> list[str]:
    """Problems with the table: a node not in the dictionary, a row with no reason, an id twice."""
    nodes, out, seen = K.dict_nodes(dic), [], set()
    for r in rows:
        if r["id"] in seen:
            out.append(f"{r['id']}: id twice")
        seen.add(r["id"])
        if not str(r.get("why") or "").strip():
            out.append(f"{r['id']}: no reason")
        for n in r["parents"] + [r["companion"]] + list(r.get("unless") or []) + list(r.get("on") or []):
            if n not in nodes:
                out.append(f"{r['id']}: node {n!r} is not in the dictionary")
    return out


def _live(e: dict) -> bool:
    return e.get("outcome") in ("listed", "question") and bool(e.get("node"))


def _home(parent: dict, companion_group: str, ks: dict) -> list[str]:
    """The companion's building: `site` for a site group; else the parent's own buildings, or the main building when
    the parent sits on site (a gas main implies a point inside the house)."""
    if K.SITE_GROUPS.match(companion_group):
        return ["site"]
    bs = [b for b in parent.get("buildings") or [] if b != "site"]
    if bs:
        return bs
    main = [b["id"] for b in ks.get("buildings") or [] if b["id"] != "site"]
    return main[:1]


def _storeys(row: dict, parent: dict, ks: dict, building: str) -> list[str]:
    """The parent's storeys the companion takes: `storey` fixes one (the parent must sit on it or on all); `on`
    keeps the storeys an entry on one of those nodes holds too. Empty: the row does not apply."""
    st = [s for s in parent.get("storeys") or [ALL]]
    if row.get("storey"):
        return [row["storey"]] if (row["storey"] in st or ALL in st) else []
    if row.get("on"):
        held: set[str] = set()
        for e in ks["entries"]:
            if e.get("outcome") == "listed" and e.get("node") in row["on"] and building in (e.get("buildings") or []):
                held |= set(e.get("storeys") or [ALL])
        if ALL in held:
            return st
        if ALL in st:
            return sorted(held)
        return [s for s in st if s in held]
    return st


def _parent_pages(parents: list[dict], inp: dict | None) -> list[str]:
    """W1.110 (K46): the sheets the companion cites are its parents' own: each parent's type page, locator page, page,
    schedule rows' and legend rows' pages, in that order, once each. A parent can cite its sheet by any of these (a
    wall listed from a plan carries only `page`), so the companion never takes the first parent's type page alone."""
    row_page = {r["id"]: r.get("page") for r in ((inp or {}).get("rows") or {}).get("rows") or []}
    out: list[str] = []
    for p in parents:
        got = [(p.get("type") or {}).get("page"), (p.get("locator") or {}).get("page"), p.get("page")]
        got += [row_page.get(r) for r in p.get("rows") or []]
        got += [x.get("page") or row_page.get(x.get("row")) for x in p.get("legend") or [] if isinstance(x, dict)]
        out += [g for g in got if g and g not in out]
    return out


def _missing(want: set, held: list[dict], order: list[str]) -> list[str]:
    """The storeys the companion is wanted on that no held entry (the companion or an `unless` node, in the
    building) covers. W1.120 (K52): held on another storey only is not held here (F-007: a screen entry on gf, the
    four trays on ff: no ff screen, the house could not count one). Wanted on all, or one held on all: held, as
    before. Nothing held: every wanted storey."""
    if not held:
        return [ALL] if ALL in want else sorted(want, key=order.index)
    have = {s for e in held for s in e.get("storeys") or [ALL]}
    if ALL in want or ALL in have:
        return []
    return sorted(want - have, key=order.index)


def implied_companions(ks: dict, dic: dict, inp: dict | None = None, rows: list[dict] | None = None) -> list[str]:
    """Rebuild rule `implies`: the ids of the companion entries added. A companion is added in a building when a
    listed entry there is on one of its row's parents and no listed or question entry there holds the companion or a
    node of its `unless` list on the parents' storeys (`_missing`: W1.120, the storeys not held get the entry). Type to confirm with a question naming the parent; locator the parent's, else a
    locator question. Plain code, no quantity."""
    rows = load() if rows is None else rows
    probs = check_table(rows, dic)
    if probs:
        raise ValueError(f"implies table: {probs}")
    nodes = K.dict_nodes(dic)
    order = [s for s in dic["enums"]["storeys"]]
    added: list[str] = []
    for row in rows:
        comp = row["companion"]
        cnode = nodes[comp]
        blocked = {comp} | set(row.get("unless") or [])
        want: dict[str, dict] = {}                 # building -> {"parents": [...], "storeys": set}
        for p in ks["entries"]:
            if p.get("outcome") != "listed" or p.get("node") not in row["parents"] or p.get("counted_in"):
                continue
            for b in _home(p, cnode["group"], ks):
                st = _storeys(row, p, ks, b)
                if not st:
                    continue
                w = want.setdefault(b, {"parents": [], "storeys": set()})
                w["parents"].append(p)
                w["storeys"] |= set(st)
        for b, w in want.items():
            held = [e for e in ks["entries"] if _live(e) and e["node"] in blocked and b in (e.get("buildings") or [])]
            st = _missing(w["storeys"], held, order)
            if not st:
                continue
            first = w["parents"][0]
            by = ", ".join(f"{p['id']} ({p['node']})" for p in w["parents"])
            loc = dict(first["locator"]) if first.get("locator") else None
            pages = _parent_pages(w["parents"], inp)
            e = _entry(ks, nodes, comp, [b], st, "implied", pages[0] if pages else None, None,
                       status="to_confirm", locator=loc)
            e["implied"] = {"rule": row["id"], "by": [p["id"] for p in w["parents"]], "reason": f"implied by {by}",
                            "pages": pages}
            _ask(ks, e["id"], comp, "type", f"{cnode['what']}: implied by {by}; {row['why']}. No page names it: "
                                            f"confirm its type and that it is in the job", e["type"]["page"])
            if not loc:
                _ask(ks, e["id"], comp, "locator", f"where is it? It goes with {by}", e["type"]["page"])
            added.append(e["id"])
    return added
