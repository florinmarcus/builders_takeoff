"""The public house-quantities API (W1.34, ADR 0060): a frozen key set and its house, read as one checked object.

Other code (builders_estimate) imports only the names in `__all__`, pinned by tests/test_public_api.py under
`API_VERSION`. Standard library only; no model, no network. Design: architecture/design/review-file.md, "The house
quantities API"; the route: architecture/design/dictionary/query.md.

```
keyset.json (frozen: output hash) ─┐                      ┌─► list_entries(): node, unit, outcome, measured_at,
house.json  (house-results.v1,    ─┼─► load() / House() ──┤     type codes as printed, with sheet and revision
             keyset hash it read)  │    checks: schemas,  ├─► storeys(): ids and names as used in quantities
dictionary (optional: measured_at)─┤    pair hashes,      ├─► rows(node=, type_code=, storey=, building=, kind=):
transcripts (optional: sheet and   ─┘    storeys add up    │     every quantity as a number, with sources; questions
             revision per page)          to the building   └─► query(node, ...): totals summed up (extract.query)
```

The internal `extract.query` calls `query` here: one implementation.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import operator
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

__all__ = ["API_VERSION", "HOUSE_READS", "KEYSET_READS", "KINDS", "STOREYS", "WHOLE_BUILDING", "House", "HouseError",
           "load", "query"]

API_VERSION = "1.0.0"                     # tags api-v<API_VERSION> (ADR 0060)
HOUSE_READS = ("house-results.v1",)       # house schemas this release reads; any other is refused
KEYSET_READS = ("keyset.v2",)             # key set schemas this release reads
# The storey ids of dictionary.v2 (levels.md), in order; 'all' = the whole building (the API gives it as None).
STOREYS = ("lg", "gf", "ff", "sf", "tf", "4f", "roof", "all")
_PAGE = re.compile(r"(P\d+)(?::|$)")       # a page ref: P623, P623:p6
_TOL = 1e-6                               # relative: storeys against the building total
_REPO_DICTIONARY = (Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method"
                    / "dictionary.v2.json")


class HouseError(ValueError):
    """A key set and house this release will not read: unknown schema, a pair that does not match, a key set changed
    since freeze, or quantities that do not add up. `problems` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


# ---------- hashes (the same as extract.keyset: output_hash, dict_hash) ----------

def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def keyset_output_hash(ks: dict) -> str:
    """The frozen key set's output hash: the file with hashes.output set to None, keys sorted."""
    k = json.loads(json.dumps(ks))
    k.setdefault("hashes", {})["output"] = None
    return _sha(json.dumps(k, sort_keys=True, ensure_ascii=False))


def dictionary_hash(dic: dict) -> str:
    return _sha(json.dumps(dic, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


# ---------- query: the node's state on this job (moved here from extract.query, unchanged) ----------

def query(ks: dict, house: dict | None, node: str, building: str | None = None, storey: str | None = None,
          room: str | None = None, layer: str | None = None, lines: list[dict] | None = None,
          strict: bool = False) -> dict:
    """The node's state on this job. `lines`: draft lines ({id, node, quantity}) to tie to the house total.
    A quantity whose value is not a number is left out of the sums; `strict` raises ValueError naming its entry
    instead (13 Dec: 0 of 10,993 quantities on the 35 v13 houses would raise)."""
    ents = [e for e in ks.get("entries") or [] if e.get("node") == node
            and (building is None or building in (e.get("buildings") or []))]
    if not ents:
        return {"node": node, "outcome": "not_listed", "total": None, "reason": "the key set has no entry on it"}
    out = {"node": node, "entries": [e["id"] for e in ents], "unit": ents[0].get("unit")}
    listed = [e for e in ents if e.get("outcome") == "listed"]
    if not listed:
        e = ents[0]
        out |= {"outcome": e.get("outcome"), "total": None,
                "reason": e.get("reason") or e.get("page") or (e.get("type") or {}).get("page")}
        out["questions"] = [q for q in ks.get("questions") or [] if q.get("entry") in out["entries"]]
        return out
    ids = {e["id"] for e in listed}
    res = {r["entry"]: r for r in (house or {}).get("results") or [] if r.get("entry") in ids}
    qs = [q for q in (house or {}).get("quantities") or [] if q.get("entry") in ids
          and (building is None or q.get("building") == building)
          and (storey is None or q.get("storey") == storey)
          and (room is None or q.get("room") == room)
          and (layer is None or q.get("layer") == layer)]
    if strict:
        bad = [q for q in qs if not isinstance(q.get("value"), (int, float)) or isinstance(q.get("value"), bool)]
        if bad:
            raise ValueError(f"entry {bad[0].get('entry')} (quantity {bad[0].get('id')}): the value "
                             f"{bad[0].get('value')!r} is not a number")
    qs = [q for q in qs if isinstance(q.get("value"), (int, float))]
    outcomes = {r.get("outcome") for r in res.values()}
    out["outcome"] = "listed"
    out["result"] = ("measured" if "measured" in outcomes else "question" if outcomes else "no_result")
    by_storey, by_room, by_building = defaultdict(float), defaultdict(float), defaultdict(float)
    for q in qs:
        by_building[q.get("building")] += q["value"]
        by_storey[(q.get("building"), q.get("storey"))] += q["value"]
        if q.get("room"):
            by_room[(q.get("building"), q.get("storey"), q.get("room"))] += q["value"]
    out["total"] = round(sum(q["value"] for q in qs), 4) if out["result"] == "measured" else None
    out["by_building"] = {b: round(v, 4) for b, v in by_building.items()}
    out["by_storey"] = {f"{b}/{s}": round(v, 4) for (b, s), v in by_storey.items()}
    if by_room:
        out["by_room"] = {f"{b}/{s}/{r}": round(v, 4) for (b, s, r), v in by_room.items()}
    out["sources"] = [{"id": q["id"], "value": q["value"], "refs": q.get("refs"), "basis": q.get("basis")} for q in qs]
    out["questions"] = ([q for q in ks.get("questions") or [] if q.get("entry") in ids]
                        + [q for q in (house or {}).get("questions") or [] if q.get("entry") in ids])
    if lines is not None:
        mine = [ln for ln in lines if node in str(ln.get("node") or "").split("+")]
        dt = round(sum(float(ln.get("quantity") or 0) for ln in mine), 4)
        out["lines"] = [ln.get("id") for ln in mine]
        out["draft_total"] = dt
        out["agrees"] = out["total"] is not None and abs(dt - out["total"]) <= 1e-6 * max(1.0, abs(out["total"]))
    return out


# ---------- a quantity's value as a number ----------

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _arith(expr: str) -> float | None:
    """A plain sum (numbers, + - * /, brackets) as a number; None for anything else."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("not a plain sum")
    try:
        v = ev(ast.parse(str(expr).replace("×", "*"), mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError, RecursionError):
        return None
    return v if math.isfinite(v) else None


def value_of(q: dict) -> float | None:
    """The quantity's value: the house's computed `value`, else its `expr` worked out; None when neither is a number."""
    v = q.get("value")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return float(v)
    return _arith(q["expr"]) if isinstance(q.get("expr"), str) and q["expr"].strip() else None


# ---------- sheets: drawing number and revision per page, from the transcripts' title blocks ----------

_NUMBER = re.compile(r"^- (?:drawing n(?:umber|o\.?|[^:\s])|dwg\.? no\.?|sheet (?:number|no\.?))(?:\s*\([^)]*\))?\s*:\s*(.+?)\s*$",
                     re.MULTILINE | re.IGNORECASE)
_REVISION = re.compile(r"^- (?:current |issue ?/ ?)?(?:revision|rev\.?)(?:\s*\([^)]*\))?\s*:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_REV_IN = re.compile(r"\brev(?:ision)?\.?\s*:\s*(\S+)", re.IGNORECASE)      # "Drawing no.: M101. Rev: T1"
_NONE = re.compile(r"^(?:none|not|no|n/?a|nil|blank|empty|unknown|the|[-–—#]+)$", re.IGNORECASE)
_REV = re.compile(r"(?:REV|Rev|rev)?[A-Z]{0,2}\d{0,3}")                # T1, A, T01, P2, REV1, 02
_QUOTES = "\"'“”‘’*`"


def _token(text: str) -> str | None:
    """The revision as printed (T1, A, P02, REV1): the value's first word, quotes and stops off, "Rev T1" gives T1.
    None when that word is not a revision mark (the transcript says in words that none is printed)."""
    words = [w.strip(_QUOTES).rstrip(".,;:").strip(_QUOTES) for w in text.split()]
    words = [w for w in words if w]
    if len(words) > 1 and words[0].lower() in ("rev", "rev.", "revision"):
        words = words[1:]
    t = words[0] if words else ""
    return t if t and _REV.fullmatch(t) and t.lower() not in ("rev", "rev.") else None


def sheet_of(transcript: str) -> dict:
    """{"sheet", "revision"} printed in one transcript's title block; None for either not printed."""
    block = transcript.split("## Title block", 1)[-1].split("\n## ", 1)[0] if "## Title block" in transcript else ""
    block = block.replace("**", "")
    m, r = _NUMBER.search(block), _REVISION.search(block)
    num = ""
    if m:
        num = re.split(r"\.\s|\s\(|;", m.group(1), maxsplit=1)[0].strip().rstrip(".").strip(_QUOTES).strip()
    rev = _token(r.group(1)) if r else None
    if rev is None and m and _REV_IN.search(m.group(1)):
        rev = _token(_REV_IN.search(m.group(1)).group(1))
    return {"sheet": None if not num or _NONE.match(num.split()[0]) else num, "revision": rev}


def read_sheets(folder: str | Path) -> dict[str, dict]:
    """{page ref: {"sheet", "revision"}} from a transcripts folder (P645.md ...)."""
    out = {}
    for p in sorted(Path(folder).glob("*.md")):
        out[p.stem] = sheet_of(p.read_text(encoding="utf-8"))
    return out


# ---------- the object ----------

WHOLE_BUILDING = "all"        # the files' storey for the whole building; the API gives storey None (ADR 0059)
KINDS = ("measured", "assumed", "check", "question")


def _dict_nodes(dic: dict) -> dict[str, dict]:
    return {n["id"]: n | {"group": g["nrm"], "element": e["nrm"]}
            for g in dic.get("groups") or [] for e in g.get("elements") or [] for n in e.get("nodes") or []}


def building_totals(quantities: list[dict]) -> dict[str, dict[str, dict[str, float]]]:
    """{entry: {building: {layer: total}}}: every quantity of an entry summed per building and layer (all storeys,
    the whole-building ones too), rounded to 4 places. Non-numbers are left out: the API refuses them apart. The
    house writes this on each result (`building_total`, house8.stamp_results); the API checks it against its own."""
    out: dict = {}
    for q in quantities:
        v = value_of(q)
        if v is None:
            continue
        cell = out.setdefault(q.get("entry"), {}).setdefault(q.get("building"), {})
        cell[q.get("layer")] = cell.get(q.get("layer"), 0.0) + v
    return {e: {b: {lay: round(v, 4) for lay, v in ls.items()} for b, ls in bs.items()} for e, bs in out.items()}


class House:
    """A frozen key set and the house that measured it, checked as one pair. Build it with `load` (files) or
    `House(keyset, house, ...)` (dicts). Refuses (HouseError) an unknown schema, a mismatched pair, a key set changed
    since freeze, a value that is not a number, and storeys that do not add up to the building total; `strict=False`
    keeps the object and lists them in `problems`."""

    def __init__(self, keyset: dict, house: dict, dictionary: dict | None = None,
                 sheets: dict[str, dict] | None = None, strict: bool = True):
        self.keyset, self.house = keyset, house
        self.sheets = dict(sheets or {})
        self.problems: list[str] = []
        self._refuse(self._pair_problems(dictionary))
        self._nodes = _dict_nodes(dictionary) if dictionary else {}
        self._entries = {e["id"]: e for e in keyset.get("entries") or [] if isinstance(e, dict) and "id" in e}
        self._results = {r.get("entry"): r for r in house.get("results") or []}
        self._assumed = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict) and a.get("id")}
        self._checks: dict[str, list[str]] = defaultdict(list)          # entry -> code questions on it
        for q in house.get("questions") or []:
            if q.get("by") == "code" and q.get("entry"):
                self._checks[q["entry"]].append(q.get("id"))
        self._rows = [self._row(q) for q in house.get("quantities") or []]
        self._rows += self._question_rows()
        self._by_node: dict[str, list[dict]] = defaultdict(list)       # rows by node, in order
        for r in self._rows:
            self._by_node[r["node"]].append(r)
        self._totals = building_totals(house.get("quantities") or [])
        self._sub: dict[str, tuple[dict, dict]] = {}                    # node -> the pair cut to that node (query)
        self.problems += self._sum_problems()
        if strict and self.problems:
            raise HouseError(self.problems)

    def _refuse(self, problems: list[str]) -> None:
        if problems:
            raise HouseError(problems)

    def _pair_problems(self, dictionary: dict | None) -> list[str]:
        ks, h = self.keyset, self.house
        if not isinstance(ks, dict) or not isinstance(h, dict):
            return ["the key set and the house must each be a JSON object"]
        out = []
        if ks.get("schema") not in KEYSET_READS:
            out.append(f"key set schema {ks.get('schema')!r} is not one this release reads ({', '.join(KEYSET_READS)})")
        if h.get("schema") not in HOUSE_READS:
            out.append(f"house schema {h.get('schema')!r} is not one this release reads ({', '.join(HOUSE_READS)})")
        if out:
            return out
        stamped = (ks.get("hashes") or {}).get("output")
        if not stamped or stamped != keyset_output_hash(ks):
            out.append("the key set's output hash does not match its content: not a frozen key set (a hand edit?)")
        measured = (h.get("keyset") or {}).get("output")
        if measured != stamped:
            out.append(f"the house measured key set {str(measured)[:12]}, not this one ({str(stamped)[:12]}): "
                       "a mismatched pair")
        if dictionary is not None and dictionary_hash(dictionary) != (ks.get("hashes") or {}).get("dictionary"):
            out.append("the dictionary is not the one the key set was built on (hash differs)")
        return out

    # ---- rows ----

    def _source(self, ref: str) -> dict:
        """One ref of a quantity: a page (P623, or a part of it, P623:p6) with the drawing number and revision its
        title block prints, when the scan read them; any other ref (a frame figure FR3, a spec S080) has page None."""
        m = _PAGE.match(ref)
        s = (self.sheets.get(m.group(1)) or {}) if m else {}
        return {"ref": ref, "page": m.group(1) if m else None, "drawing_no": s.get("sheet"),
                "revision": s.get("revision")}

    def _row(self, q: dict) -> dict:
        e = self._entries.get(q.get("entry")) or {}
        t = e.get("type") or {}
        refs = [r for r in q.get("refs") or [] if isinstance(r, str)]
        assumed = sorted(set(refs) & self._assumed)
        checks = list(self._checks.get(q.get("entry"), []))
        st = q.get("storey")
        return {"id": q.get("id"), "entry": q.get("entry"), "node": q.get("node") or e.get("node"),
                "group": e.get("group"), "element": e.get("element"), "type_codes": list(t.get("codes") or []),
                "kind": "assumed" if assumed else "check" if checks else "measured",
                "unit": q.get("unit") or e.get("unit"), "value": value_of(q),
                "building": q.get("building"), "storey": None if st == WHOLE_BUILDING else st,
                "room": q.get("room"), "layer": q.get("layer"), "expr": q.get("expr"), "basis": q.get("basis"),
                "assumptions": assumed, "checks": checks, "questions": [],
                "sources": [self._source(r) for r in refs], "_storey": st}

    def _question_rows(self) -> list[dict]:
        """One row per entry with no quantity because it is a question: the key set's (outcome question) or the
        house's (result question). Value None, kind question, its question ids."""
        have = {r["entry"] for r in self._rows}
        qids: dict[str, list[str]] = defaultdict(list)
        for q in (self.keyset.get("questions") or []) + (self.house.get("questions") or []):
            if q.get("entry"):
                qids[q["entry"]].append(q.get("id"))
        out = []
        for e in self._entries.values():
            asked = e.get("outcome") == "question" or (e.get("outcome") == "listed" and
                                                        (self._results.get(e["id"]) or {}).get("outcome") == "question")
            if not asked or e["id"] in have:
                continue
            bs = list(e.get("buildings") or [])
            out.append({"id": f"{e['id']}.question", "entry": e["id"], "node": e.get("node"),
                        "group": e.get("group"), "element": e.get("element"),
                        "type_codes": list((e.get("type") or {}).get("codes") or []), "kind": "question",
                        "unit": e.get("unit"), "value": None, "building": bs[0] if len(bs) == 1 else None,
                        "storey": None, "room": None, "layer": None, "expr": None, "basis": None,
                        "assumptions": [], "checks": list(self._checks.get(e["id"], [])),
                        "questions": qids.get(e["id"], []), "sources": [], "_storey": None})
        return out

    def _sum_problems(self) -> list[str]:
        """Every quantity a number on a known storey; per entry, building and layer the storeys add up to the
        building total (and to the one the house stored); a whole-building quantity beside storey ones is compared
        with their sum (ADR 0059)."""
        out = []
        groups: dict[tuple, list[dict]] = defaultdict(list)
        for r in self._rows:
            if r["kind"] == "question":
                continue
            if r["entry"] not in self._entries:
                out.append(f"entry {r['entry']!r} (quantity {r['id']}): not in the key set")
            if r["value"] is None:
                out.append(f"entry {r['entry']} (quantity {r['id']}): the value is not a number, and no plain sum "
                           "gives one")
            if r["_storey"] not in STOREYS:
                out.append(f"entry {r['entry']} (quantity {r['id']}): storey {r['_storey']!r} is not one of "
                           f"{', '.join(STOREYS)}")
            elif r["room"] and r["_storey"] == WHOLE_BUILDING:
                out.append(f"entry {r['entry']} (quantity {r['id']}): room {r['room']!r} with no storey")
            groups[(r["entry"], r["building"], r["layer"], r["unit"])].append(r)
        for (entry, b, layer, unit), rs in groups.items():
            per = defaultdict(float)
            for r in rs:
                if r["value"] is not None:
                    per[r["_storey"]] += r["value"]
            total = ((self._totals.get(entry) or {}).get(b) or {}).get(layer)
            if total is not None and abs(round(sum(per.values()), 4) - total) > _TOL * max(1.0, abs(total)):
                out.append(f"entry {entry} {b}/{layer}: storeys add up to {sum(per.values()):g} {unit}, the "
                           f"building total is {total:g}")
            stored = ((self._results.get(entry) or {}).get("building_total") or {}).get(b, {}).get(layer) \
                if isinstance((self._results.get(entry) or {}).get("building_total"), dict) else None
            if stored is not None and total is not None and abs(stored - total) > _TOL * max(1.0, abs(total)):
                out.append(f"entry {entry} {b}/{layer}: the house stored a building total of {stored:g} {unit}, "
                           f"its quantities add up to {total:g}")
            whole, split = per.get(WHOLE_BUILDING), {s: v for s, v in per.items() if s != WHOLE_BUILDING}
            if whole is not None and split:
                s = sum(split.values())
                same = abs(whole - s) <= 0.01 * max(1.0, abs(whole))
                out.append(f"entry {entry} {b}/{layer}: a whole-building quantity ({whole:g} {unit}) beside storey "
                           f"quantities that sum to {s:g} {unit}: "
                           + ("the same work counted twice" if same else "they do not agree"))
        return out

    @staticmethod
    def _public(r: dict) -> dict:
        return {k: (list(v) if isinstance(v, list) else v) for k, v in r.items() if k != "_storey"} | {
            "sources": [dict(s) for s in r["sources"]]}

    # ---- the public calls ----

    def list_entries(self) -> list[dict]:
        """Every key set entry: id, node, group, element, unit, outcome (listed / question / not_on_job), result
        (measured / question / no_result, listed only), measured_at (from the dictionary node), buildings, storeys
        (None = the whole building), rooms, building_total {building: {layer: total}}, and its type as printed:
        codes, label, page, drawing_no, revision, title_block ("read" or "not read")."""
        rows_of = defaultdict(list)
        for r in self._rows:
            if r["kind"] != "question":
                rows_of[r["entry"]].append(r)
        out = []
        for e in self._entries.values():
            t = e.get("type") or {}
            res = self._results.get(e["id"]) or {}
            at, at_from = (self._nodes.get(e.get("node")) or {}).get("measured_at"), "dictionary"
            if at is None and res.get("measured_at"):
                at, at_from = res["measured_at"], "house"
            if at is None:
                at, at_from = self._inferred_at(rows_of[e["id"]]), "quantities"
            src = self._source(str(t.get("page") or ""))
            read = src["drawing_no"] is not None or src["revision"] is not None
            out.append({"id": e["id"], "node": e.get("node"), "group": e.get("group"), "element": e.get("element"),
                        "unit": e.get("unit"), "outcome": e.get("outcome"),
                        "result": res.get("outcome") or ("no_result" if e.get("outcome") == "listed" else None),
                        "measured_at": at, "measured_at_from": at_from if at else None,
                        "buildings": list(e.get("buildings") or []),
                        "storeys": [None if s == WHOLE_BUILDING else s for s in e.get("storeys") or []],
                        "rooms": list(e.get("rooms") or []),
                        "building_total": {b: dict(ls) for b, ls in (self._totals.get(e["id"]) or {}).items()},
                        "type": {"codes": list(t.get("codes") or []), "status": t.get("status"),
                                 "label": t.get("label"), "page": src["page"], "drawing_no": src["drawing_no"],
                                 "revision": src["revision"], "title_block": "read" if read else "not read"}})
        return out

    @staticmethod
    def _inferred_at(rows: list[dict]) -> str | None:
        if not rows:
            return None
        if any(r["room"] for r in rows):
            return "room"
        return "storey" if any(r["_storey"] != WHOLE_BUILDING for r in rows) else "building"

    def storeys(self) -> list[dict]:
        """The storeys the quantities use, in building order: {"id", "name", "buildings"}. The whole building is no
        storey (rows give it as storey None). `name` as the key set names it; None when the scan did not read one."""
        named = {s.get("id"): s.get("name") for s in self.keyset.get("storeys") or [] if isinstance(s, dict)}
        used = defaultdict(set)
        for r in self._rows:
            if r["_storey"] not in (None, WHOLE_BUILDING):
                used[r["_storey"]].add(r["building"])
        return [{"id": s, "name": named.get(s), "buildings": sorted(b for b in used[s] if b is not None)}
                for s in STOREYS if s in used]

    def buildings(self) -> list[dict]:
        """The key set's buildings: {"id", "aliases"}."""
        return [{"id": b.get("id"), "aliases": list(b.get("aliases") or [])} for b in self.keyset.get("buildings") or []]

    def rows(self, node: str | None = None, type_code: str | None = None, storey: str | None = None,
             building: str | None = None, kind: str | None = None, layer: str | None = None) -> dict:
        """Every row that matches, in one call: {"rows": [...], "questions": [...]}.

        A row: id, entry, node, group, element, type_codes, kind, unit, value, building, storey (None = the whole
        building), room, layer, expr, basis, assumptions, checks, questions, sources [{ref, page, drawing_no,
        revision}]. `kind`: measured, assumed (cites an assumption: a rule 4 guess), check (a code question stands on
        its entry) or question (no quantity: value None). `storey`: a storey id, or WHOLE_BUILDING ("all") for the
        whole-building rows. `layer`: whole, finish, paint ... Questions beside: the key set's and the house's on the
        entries the rows come from (all when no filter is given)."""
        if kind is not None and kind not in KINDS:
            raise ValueError(f"kind {kind!r} is not one of {', '.join(KINDS)}")

        def keep(r):
            return ((node is None or r["node"] == node)
                    and (type_code is None or type_code in r["type_codes"])
                    and (storey is None or r["_storey"] == storey)
                    and (building is None or r["building"] == building)
                    and (kind is None or r["kind"] == kind)
                    and (layer is None or r["layer"] == layer))
        pool = self._rows if node is None else self._by_node.get(node, [])
        rows = [self._public(r) for r in pool if keep(r)]
        everything = all(x is None for x in (node, type_code, storey, building, kind, layer))
        asked = {r["entry"] for r in rows}
        qs = [dict(q, by=q.get("by") or "keyset") for q in self.keyset.get("questions") or []
              if everything or q.get("entry") in asked]
        qs += [dict(q) for q in self.house.get("questions") or [] if everything or q.get("entry") in asked]
        return {"rows": rows, "questions": qs}

    def query(self, node: str, building: str | None = None, storey: str | None = None, room: str | None = None,
              layer: str | None = None, lines: list[dict] | None = None) -> dict:
        """The node's state, summed up (rooms to storey, storeys to building), as extract.query gives it (storey
        names as in the files: 'all' is the whole building). Strict: a value that is not a number raises."""
        if node not in self._sub:
            self._sub[node] = self._cut(node)
        ks, house = self._sub[node]
        return query(ks, house, node, building, storey, room, layer, lines, strict=True)

    def _cut(self, node: str) -> tuple[dict, dict]:
        """The key set and house with only what `query` reads for one node, in file order: the same answer, without
        a pass over every quantity per call."""
        ids = {e["id"] for e in self.keyset.get("entries") or [] if e.get("node") == node}
        ks = {"entries": [e for e in self.keyset.get("entries") or [] if e.get("node") == node],
              "questions": [q for q in self.keyset.get("questions") or [] if q.get("entry") in ids]}
        house = {k: [x for x in self.house.get(k) or [] if x.get("entry") in ids]
                 for k in ("results", "quantities", "questions")}
        return ks, house


def _json(p: str | Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def load(keyset: str | Path, house: str | Path, dictionary: str | Path | None = None,
         transcripts: str | Path | None = None, strict: bool = True) -> House:
    """Load and check a frozen keyset.json and the house.json that measured it. `dictionary`: the dictionary file the
    key set was built on (for measured_at); without it, the repo's dictionary when its hash matches. `transcripts`:
    the job's transcripts folder (for each page's printed drawing number and revision)."""
    ks = _json(keyset)
    dic = _json(dictionary) if dictionary is not None else None
    if dic is None and _REPO_DICTIONARY.exists():
        repo = _json(_REPO_DICTIONARY)
        if isinstance(ks, dict) and dictionary_hash(repo) == (ks.get("hashes") or {}).get("dictionary"):
            dic = repo
    sheets = read_sheets(transcripts) if transcripts is not None else None
    return House(ks, _json(house), dictionary=dic, sheets=sheets, strict=strict)
