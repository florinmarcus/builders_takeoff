"""Stage 3 of the house route: the house measures ONLY the frozen key set's listed entries (ADR 0057, ADR 0058).

Contract: architecture/design/dictionary/stages/3-house.md (with life.md, freeze.md, query.md).

```
keyset.json (FROZEN, hash checked) ─┐
transcripts/ specs roomsizes outlines ┼─► FRAME (v15: 3 calls at once, plan / faces / roof, joined by code; v14: 1
                                      │     call): per building and storey the plan outline (gross, inside the
                                      │     external walls), girth, height, wall faces by facing material (elevations),
                                      │     roof parts flat / pitched with pitch.  Code computes; slope = plan / cos.
                                      └─► 3 ENTRIES calls (envelope, interiors, services): every listed entry
                                            measured at its node's measured_at, from the frame, with sources,
                                            or a question.  Plan tags with no schedule row.  Change-log rows.
code: compute each expr ({FR3} = a frame figure), ground it, check_house (hard rules, one retry per call), then
settle: questions raised by code (count differs from the schedule; whole-plan entry under 0.9 x the storey outline;
facings against their faces; roof by type; board under tiles; frame faces against the girth).
writes OUT/house8/<key set run>/house.json and changelog.json; never the key set.
```

    python -m extract.house8 OUT --keyset OUT/keyset/<run>/keyset.json --dictionary PATH [--model opus]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import house as H
from extract import keyset as KS

PROMPT = Path(__file__).with_name("prompts") / "house.v15.md"
FRAME_SPLIT = {"plan": ("outline_gross", "outline_inside", "girth", "height"), "faces": ("face",),
               "roof": ("roof_part",)}   # v15 (P144): the frame in three calls at once, joined by code
CHECK_TOL = 0.10              # a check sheet's figure more than 10% off the measured total is a question (v14)
SCHEMA = "house-results.v1"
STAGE = "house"
WHOLE_PLAN_MIN = 0.9          # a whole-plan entry under 0.9 x the storey outline is a question (house-depth fix 2)
FACE_GIRTH_TOL = 0.05         # wall faces of a storey add up to its girth within 5%
FACING_RANGE = (0.6, 1.05)    # a facing entry against its faces' gross area: net of openings, never above gross
ROOF_PLAN_TOL = (0.85, 1.05)  # roof parts' plan areas against the code roof plan (parapet walls and gutters between)
FINISH_COVER_MIN = 0.75       # a storey's floor finishes (or ceiling boards) against its inside outline: walls inside
                              # take about 10%, stair wells a little more
FINISH_LAYERS = {"3.2": ("finish", "tile"), "3.3": ("board", "whole")}
WALL_RUN_BANDS = {"partition": (0.6, None), "lining": (0.6, None), "skirting": (0.8, 1.2)}
                              # a storey's partitions (m2 / height) and linings (largest layer / height) against the
                              # code wall runs; skirting against the code net skirting
STOREY_FACING_MIN = 0.7       # all facings of a storey against girth x height: openings rarely take more than 30%
FRAME_KINDS = ("outline_gross", "outline_inside", "girth", "height", "face", "roof_part")
BOARD_LAYERS = ("board", "finish", "plaster", "skim")
# which entries call measures which group (the frame call needs no entries)
CALLS = {"env": re.compile(r"^(0|1|2\.[1-6])(\.|$)"), "int": re.compile(r"^(2\.[7-9]|3|4)(\.|$)"),
         "svc": re.compile(r"^(5|6|7|8)(\.|$)")}
CALLS_V15 = {"sub": re.compile(r"^(0|1)(\.|$)"), "env": re.compile(r"^2\.[1-6](\.|$)"),
             "int": re.compile(r"^(2\.[7-9]|3|4)(\.|$)"), "svc": re.compile(r"^(5|6|7|8)(\.|$)")}
                              # v15 (P144): substructure apart from the envelope, four entries calls at once


def sha(b: bytes | str) -> str:
    return hashlib.sha256(b.encode("utf-8") if isinstance(b, str) else b).hexdigest()


def frame_parts(frame: str) -> dict[str, str] | None:
    """v15: {plan, faces, roof} -> the frame text one call gets (the common part, then its own); None when the
    prompt has the frame as one call (v14 and before)."""
    if "--- PLAN ---" not in frame:
        return None
    common, rest = frame.split("--- PLAN ---", 1)
    plan, rest = rest.split("--- FACES ---", 1)
    faces, roof = rest.split("--- ROOF ---", 1)
    return {k: f"{common.strip()}\n\n{v.strip()}" for k, v in (("plan", plan), ("faces", faces), ("roof", roof))}


FR_ID = re.compile(r"\bFR(\d+)\b")
A_ID = re.compile(r"\ba(\d+)\b")


def join_frames(answers: list[tuple[str, dict]]) -> tuple[dict, list[str]]:
    """The frame calls' answers as one frame answer: each call's rows of its own kinds only (others are logged and
    dropped), FR ids numbered on across the calls, assumption ids a1.. numbered on too, and every ref, pitch ref,
    expr and basis that names them rewritten. Questions and assumptions added up."""
    out = {"frame": [], "questions": [], "assumptions": []}
    log, nfr, na = [], 0, 0
    for name, ans in answers:
        rows = [f for f in ans.get("frame") or [] if isinstance(f, dict)]
        keep = [f for f in rows if f.get("kind") in FRAME_SPLIT.get(name, FRAME_KINDS)]
        log += [f"frame {name}: dropped {f.get('id')} of kind {f.get('kind')!r} (another call gives it)"
                for f in rows if f not in keep]
        frmap = {}
        for f in keep:
            nfr += 1
            frmap[str(f.get("id"))] = f"FR{nfr}"
        ams = [a for a in ans.get("assumptions") or [] if isinstance(a, dict)]
        amap = {}
        for a in ams:
            na += 1
            amap[str(a.get("id"))] = f"a{na}"
        fr_sub = lambda s: FR_ID.sub(lambda m: frmap.get(m.group(0), m.group(0)), s)
        a_sub = lambda s: A_ID.sub(lambda m: amap.get(m.group(0), m.group(0)), s)
        text = lambda s: a_sub(fr_sub(s)) if isinstance(s, str) else s
        refs = lambda rs: [frmap.get(r, amap.get(r, r)) if isinstance(r, str) else r for r in rs or []]
        for f in keep:
            g = dict(f, id=frmap[str(f.get("id"))], refs=refs(f.get("refs")), expr=text(f.get("expr")),
                     basis=text(f.get("basis")))
            if "pitch_refs" in f:
                g["pitch_refs"] = refs(f.get("pitch_refs"))
            out["frame"].append(g)
        for a in ams:
            out["assumptions"].append(dict(a, id=amap[str(a.get("id"))], refs=refs(a.get("refs"))))
        for q in ans.get("questions") or []:
            if isinstance(q, dict):
                out["questions"].append(dict(q, q=text(q.get("q")), refs=refs(q.get("refs"))))
    return out, log


def prompt_parts(path: Path = PROMPT) -> tuple[str, str, str]:
    """(common head, frame part, entries part) of the one prompt file."""
    t = path.read_text(encoding="utf-8")
    head, rest = t.split("=== FRAME ===", 1)
    frame, entries = rest.split("=== ENTRIES ===", 1)
    return head.strip(), frame.strip(), entries.strip()


# ---------- the key set, as the house reads it ----------

def load_keyset(path: Path) -> dict:
    """A frozen key set, refused when its output hash does not match (a hand edit)."""
    if not KS.verify(path):
        raise ValueError(f"{path}: the key set's output hash does not match: not a frozen key set")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def to_measure(ks: dict, nodes: dict[str, dict]) -> list[dict]:
    """Every listed entry on a real node (to_confirm ones included); never an `other` entry."""
    return [e for e in ks.get("entries") or [] if e.get("outcome") == "listed"
            and (nodes.get(e.get("node")) or {}).get("element")]


def entry_view(e: dict, n: dict, checks: bool = False) -> dict:
    """The entry as the model sees it. `checks` (house v14 on): the other sheets that show the entry's work (the key
    set's `cited`, E70), to measure it again from."""
    t = e.get("type") or {}
    v = {"entry": e["id"], "node": e["node"], "what": n.get("what"), "unit": e.get("unit") or n.get("unit"),
         "layer": n.get("layer", "whole"), "faces": n.get("faces"), "measured_at": n.get("measured_at"),
         "type": {k: t.get(k) for k in ("status", "codes", "axes", "label")},
         "buildings": e.get("buildings"), "storeys": e.get("storeys"), "rooms": e.get("rooms") or [],
         "expect_count": e.get("expect_count"), "locator": e.get("locator")}
    if checks and e.get("cited"):
        v["checks"] = [c for c in e["cited"] if c != e.get("page")]
    return v


def prompt_version(prompt: Path) -> int:
    m = re.search(r"\.v(\d+)\.md$", Path(prompt).name)
    return int(m.group(1)) if m else 0


def split_checks(quants: list[dict]) -> tuple[list[dict], list[dict]]:
    """(measured quantities, check quantities): a check measures the entry again from another sheet; it never adds."""
    return [q for q in quants if not q.get("check")], [q for q in quants if q.get("check")]


PRINTED_REF = re.compile(r"^P\d+[:/]")   # a figure on a drawing or schedule page: P004:d12, P001:p1


def depth_guessed(node: str | None, unit: str | None) -> bool:
    """Below-DPC masonry and substructure volumes: their size rests on the foundation depth (and trench width)."""
    node = node or ""
    return node.startswith("fnd_wall.") or (node.startswith("fnd.") and (unit or "").lower() == "m3")


def unprinted_depth_guesses(house: dict) -> list[dict]:
    """House v14: a below-DPC height or a trench or disposal volume may rest on a guess only when the guess is built
    from printed figures (GL to DPC, the trench-fill top below GL, the trench width and depth), cited in the
    assumption's `refs`. One resting on a guess with no printed figure (a default depth, say 1.0 m) is withdrawn and
    asked instead: the firm's own figure differs too much to stand a default (F-007 rung 5: about 0.48 m drawn
    against 1.0 m). Returns the code questions; the withdrawn quantities go to house['withdrawn']."""
    bare = {a["id"] for a in house.get("assumptions") or [] if isinstance(a, dict) and a.get("guess")
            and not any(PRINTED_REF.match(str(r)) for r in a.get("refs") or [])}
    keep, out, asked = [], [], {}
    for q in house.get("quantities") or []:
        hit = [r for r in q.get("refs") or [] if r in bare]
        if hit and depth_guessed(q.get("node"), q.get("unit")):
            out.append(dict(q, withdrawn=f"rests on a guess with no printed figure: {', '.join(hit)}"))
            asked.setdefault(q.get("entry"), set()).update(hit)
        else:
            keep.append(q)
    if not out:
        return []
    house["quantities"] = keep
    house.setdefault("withdrawn", []).extend(out)
    left = {q.get("entry") for q in keep}
    for r in house.get("results") or []:
        if r.get("entry") in asked and r.get("entry") not in left:
            r["outcome"] = "question"
    return [{"entry": e, "kind": "depth", "by": "code",
             "text": "The foundation depth (or trench width) is not printed, so this is not measured on a default: "
                     "give GL to DPC, the trench-fill top below GL, and the trench width and depth "
                     f"(the guess {', '.join(sorted(a))} was withdrawn)."} for e, a in sorted(asked.items())]


def compare_checks(measured: list[dict], checks: list[dict], tol: float = CHECK_TOL) -> list[dict]:
    """A code question per entry, building and storey whose check figure is more than `tol` off the measured total
    there (or has no measured figure at all). Numbers only: the estimator decides which is right."""
    tot = defaultdict(float)
    for q in measured:
        if isinstance(q.get("value"), (int, float)):
            tot[(q["entry"], q.get("building"), q.get("storey"))] += q["value"]
    chk, refs = defaultdict(float), defaultdict(list)
    for q in checks:
        if isinstance(q.get("value"), (int, float)):
            k = (q["entry"], q.get("building"), q.get("storey"))
            chk[k] += q["value"]
            refs[k] += [r for r in q.get("refs") or [] if r not in refs[k]]
    out = []
    for k, c in sorted(chk.items(), key=lambda kv: [str(x) for x in kv[0]]):
        m = tot.get(k)
        if m is None and k[2] == "all":                 # a whole-entry check against every storey's total
            m = sum(v for kk, v in tot.items() if kk[0] == k[0] and kk[1] == k[1]) or None
        if m is not None and abs(c - m) <= tol * max(abs(m), 1e-9):
            continue
        where = f"{k[1] or ''} {k[2] or ''}".strip()
        out.append({"entry": k[0], "kind": "check", "by": "code", "refs": refs[k],
                    "text": (f"measured {m:.2f}, the check sheet ({', '.join(refs[k][:3])}) gives {c:.2f} ({where}): "
                             "which is right?") if m is not None else
                            f"the check sheet ({', '.join(refs[k][:3])}) gives {c:.2f} ({where}); nothing measured there"})
    return out


def call_of(group: str, calls: dict | None = None) -> str | None:
    for name, rx in (calls or CALLS).items():
        if rx.match(str(group)):
            return name
    return None


def schedule_tags(ks_folder: Path) -> list[dict]:
    """The schedule rows code built (rows.json beside the key set): tag, storey, count."""
    p = Path(ks_folder) / "rows.json"
    if not p.exists():
        return []
    rows = json.loads(p.read_text(encoding="utf-8"))
    return [{"row": r["id"], "tag": r.get("tag"), "storey": r.get("storey"), "count": r.get("count")}
            for r in rows.get("rows") or []]


# ---------- the drawings, as the old house reads them ----------

def sheet_context(out: Path, ks_path: Path | None = None) -> tuple[dict, str, dict]:
    """(sheet facts by ref, the text every call gets, grounds: spec items, symbols, room sizes, outlines by id)."""
    fs, _ = H.latest(H.sheets(out, all_revisions=True))
    shown = H.trim(fs)
    grounds = H.spec_items(out)
    text = "\n\n".join(f"SHEET {s}:\n{json.dumps(f, separators=(',', ':'))}" for s, f in shown.items())
    text += "\n\nSPECS:\n" + json.dumps(list(grounds.values()), separators=(",", ":"))
    sym = H.symbol_counts(out)
    if sym:
        text += "\n\nSYMBOLS (counted room by room from each services sheet's legend; cite as SYM-P335):\n" + \
                json.dumps(sym, separators=(",", ":"))
    rs = {}
    if (Path(out) / "roomsizes").exists():                # its module needs pymupdf; only when the step has run
        from extract.roomsize import for_house as rooms_for_house
        rs = rooms_for_house(out)
    if rs:
        text += ("\n\nROOM SIZES (scaled off the plan by its checked scale bar; a printed figure always wins; cite as "
                 "RS-P003, the sheet's sum as RS-P003-SUM):\n" + json.dumps(rs, separators=(",", ":")))
    ol = outlines(out)
    if ol:
        text += ("\n\nOUTLINES (each floor plan's building outline measured by code from its CAD wall layers: "
                 "footprint_m2_gross inside the outer face, girth_m_gross the outer face length; cite as OL-P003):\n"
                 + json.dumps(ol, separators=(",", ":")))
    from extract.roofplan import for_house as roof_plans         # no PDF library: reads the step's json
    rp = roof_plans(out)
    if rp:
        text += ("\n\nROOF PLANS (each roof plan's outer edge measured by code from its CAD roof layers: roof_plan_m2 "
                 "is the plan area, overhangs included; cite as RP-P021):\n" + json.dumps(rp, separators=(",", ":")))
    gr = ground_report(out)
    if gr:
        text += ("\n\nGROUND REPORT (text of the job's ground investigation pages; cite as GR-P309 for a depth, a "
                 "stratum or a bearing level):\n" + json.dumps(gr, ensure_ascii=False, separators=(",", ":")))
    wr = wall_runs(out, ks_path)
    if wr:
        text += ("\n\nWALL RUNS (measured by code from each floor plan's CAD lines, scaled: per storey the internal "
                 "wall runs by thickness class, the lining face length and the net skirting; per room its perimeter "
                 "and area, with the words inside it to tell which room it is; cite WR-P019, or WR-P019/r3 for a room):\n"
                 + json.dumps(wr, separators=(",", ":")))
    grounds = (grounds | {k: {"page": k[3:]} for k in gr} |
               sym | rs | {r["id"]: r for v in rs.values() for r in v.get("rooms") or []}
               | {v["sum"]["id"]: v["sum"] for v in rs.values() if "sum" in v} | ol | rp | wall_grounds(wr))
    return fs, text, grounds


def outlines(out: Path) -> dict[str, dict]:
    """Sound outlines per sheet, keyed OL-<ref>: `footprint.for_house`'s rule, read here so the house needs no PDF
    library (footprint.py imports pymupdf through roomsize)."""
    res = {}
    d = Path(out) / "footprints"
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        if o.get("area_m2") and not o.get("question"):
            res[f"OL-{o['sheet']}"] = {"basis": "vector", "sheet_title": o.get("title"),
                                        "footprint_m2_gross": o["area_m2"], "girth_m_gross": o["girth_m"],
                                        "note": o.get("note")}
    return res


GROUND_TITLE = re.compile(r"ground (investigation|conditions)|site investigation|geotechnic|soil (investigation|report|"
                          r"survey)|borehole|trial pit|window sample|foundation design", re.I)
GROUND_PAGES, GROUND_CHARS = 8, 4000


def ground_report(out: Path) -> dict[str, str]:
    """The ground investigation pages' text (report or document pages whose title names the ground or the
    foundation design, take-off yes or maybe), keyed GR-<ref>, for the foundation depth. Needs the PDF library;
    without it, or with no such page, empty."""
    try:
        import pymupdf
        from extract.roomsize import job_dir_of
    except ImportError:
        return {}
    sb = Path(out) / "scrapbook.json"
    if not sb.exists():
        return {}
    pages = {p["ref"]: p for p in json.loads((Path(out) / "pages.json").read_text(encoding="utf-8"))["pages"]}
    res = {}
    for e in json.loads(sb.read_text(encoding="utf-8"))["entries"]:
        if (e.get("kind") in ("report", "specification", "document") and GROUND_TITLE.search(e.get("title") or "")
                and str(e.get("takeoff")).lower() in ("yes", "maybe") and e.get("ref") in pages):
            p = pages[e["ref"]]
            try:
                with pymupdf.open(job_dir_of(out) / p["file"]) as doc:
                    t = " ".join(doc[p["page"] - 1].get_text().split())
            except Exception:                                   # a page that will not open is left out
                continue
            if t:
                res[f"GR-{e['ref']}"] = t[:GROUND_CHARS]
        if len(res) >= GROUND_PAGES:
            break
    return res


def wall_runs(out: Path, ks_path: Path | None = None) -> dict[str, dict]:
    """Wall runs per plan sheet (`extract/wallruns.py`'s wallruns.json, read here: no PDF library), keyed WR-<ref>,
    from OUT or, failing that, the key set's job folder (where the key set step ran it). Sheets with a question are
    left out; each keeps its rooms (id WR-<ref>/<room>)."""
    places = [Path(out)] + ([Path(ks_path).resolve().parents[2]] if ks_path else [])
    for d in places:
        f = d / "wallruns.json"
        if not f.exists():
            continue
        res = {}
        for ref, sh in json.loads(f.read_text(encoding="utf-8"))["sheets"].items():
            if sh.get("question"):
                continue
            det = d / "wallruns" / f"{ref}.json"
            rooms = json.loads(det.read_text(encoding="utf-8")).get("rooms") or [] if det.exists() else []
            if sh.get("basis") == "picture":          # no CAD layers: runs from the plan picture (extract/wallpic)
                res[f"WR-{ref}"] = {
                    "basis": "picture", "storey": sh.get("storey"), "plan_title": sh.get("plan_title"),
                    "internal_runs_m_by_class": {r["class"]: r["length_m"] for r in sh.get("wall_runs") or []
                                                 if r.get("side") == "internal"},
                    "internal_runs_m_by_key": {f"{b['kind']}: {' / '.join(b['key_rows']) or 'no key row'}": b["length_m"]
                                               for b in sh.get("by_kind") or [] if b.get("side") == "internal"},
                    "separating_runs_m_by_key": {f"{b['kind']}: {' / '.join(b['key_rows']) or 'no key row'}":
                                                 b["length_m"] for b in sh.get("by_kind") or []
                                                 if b.get("side") == "separating"},
                    "internal_wall_run_m": sh.get("internal_wall_m"), "external_wall_run_m": sh.get("external_wall_m"),
                    "separating_wall_run_m": sh.get("separating_wall_m"),
                    "doubt": sh.get("doubt"), "note": sh.get("note")}
                continue
            res[f"WR-{ref}"] = {
                "basis": "vector", "storey": sh.get("storey"),
                "internal_runs_m_by_class": {r["class"]: r["length_m"] for r in sh.get("wall_runs") or []
                                             if r.get("side") == "internal"},
                "internal_wall_run_m": sh.get("internal_wall_m"), "lining_face_m": sh.get("lining_face_m"),
                "room_perimeter_m": sh.get("room_perimeter_m"), "skirting_net_m": (sh.get("skirting") or {}).get("net_m"),
                "doubt": sh.get("doubt"),
                "rooms": [{"id": f"WR-{ref}/{r['id']}", "area_m2": r.get("area_m2"), "perimeter_m": r.get("perimeter_m"),
                           "words": [w for w in r.get("words") or [] if len(w) > 1][:12]}
                          for r in rooms if not r.get("open_air")]}
        return res
    return {}


def wall_grounds(wr: dict) -> dict[str, dict]:
    """WR-<ref> and WR-<ref>/<room> as grounds (each a dict, as the other code readings are)."""
    g = {}
    for k, v in wr.items():
        g[k] = {x: y for x, y in v.items() if x != "rooms"}
        for r in v.get("rooms") or []:
            g[r["id"]] = r
    return g


# ---------- computing ----------

FR_TOKEN = re.compile(r"\{(FR\d+)\}")


def substitute(expr: str, frame_vals: dict[str, float]) -> str | None:
    """`{FR3}` -> its value; None when a token names no computed frame figure."""
    bad = [t for t in FR_TOKEN.findall(str(expr)) if frame_vals.get(t) is None]
    if bad:
        return None
    return FR_TOKEN.sub(lambda m: fmt(frame_vals[m.group(1)]), str(expr))


def fmt(v: float) -> str:
    """A frame value as written into an expression (and as it grounds)."""
    return f"{v:.4f}".rstrip("0").rstrip(".")


def compute_frame(frame: list[dict]) -> list[str]:
    """Values in place (value; slope and plan for pitched roof parts). Problems for the retry."""
    probs, ids = [], set()
    for f in frame:
        if not isinstance(f, dict):
            continue
        i = f.get("id")
        if not re.fullmatch(r"FR\d+", str(i)) or i in ids:
            probs.append(f"frame id {i!r} not FRn or used twice")
        ids.add(i)
        if f.get("kind") not in FRAME_KINDS:
            probs.append(f"{i}: kind {f.get('kind')!r} not one of {FRAME_KINDS}")
        f["value"] = H.evaluate(f.get("expr", ""))
        if f["value"] is None:
            probs.append(f"{i}: expression does not compute: {f.get('expr')}")
        if not f.get("refs"):
            probs.append(f"{i}: no refs")
        if f.get("kind") == "roof_part":
            f["storey"] = "roof"
            if f.get("roof") not in ("flat", "pitched"):
                probs.append(f"{i}: roof part is flat or pitched, not {f.get('roof')!r}")
            p = f.get("pitch_deg")
            if f.get("roof") == "pitched" and isinstance(p, (int, float)) and 0 < p < 90 and f["value"] is not None:
                f["slope"] = round(f["value"] / math.cos(math.radians(p)), 3)
            elif f.get("roof") == "flat" and f["value"] is not None:
                f["slope"] = f["value"]
    return probs


def frame_values(frame: list[dict]) -> dict[str, float]:
    """id -> value; a roof part's value is its plan area (its slope is `slope`)."""
    return {f["id"]: f.get("value") for f in frame if isinstance(f, dict) and f.get("id")}


def frame_grounds(frame: list[dict]) -> dict[str, dict]:
    out = {}
    for f in frame:
        if isinstance(f, dict) and f.get("id"):
            out[f["id"]] = {k: f.get(k) for k in ("expr", "value", "slope", "pitch_deg")}
            out[f["id"]]["as_written"] = [fmt(f[k]) for k in ("value", "slope") if isinstance(f.get(k), (int, float))]
    return out


# ---------- the hard checks (stages/3-house.md) ----------

def level_problem(q: dict, e: dict, n: dict, storeys: list[str]) -> str | None:
    at, s, room = n.get("measured_at"), q.get("storey"), q.get("room")
    if q.get("building") not in (e.get("buildings") or []):
        return f"building {q.get('building')!r} is not one of the entry's {e.get('buildings')}"
    if s not in storeys:
        return f"storey {s!r} is not a storey of the enums"
    if q.get("layer", n.get("layer", "whole")) != n.get("layer", "whole"):
        return f"layer {q.get('layer')!r} is not the node's {n.get('layer')!r}"
    if at == "room":
        if not room or s == "all":
            return "a room-level entry needs storey and room on every quantity (code adds the storey total)"
    elif at == "storey":
        if room or s == "all":
            return "a storey-level entry gives one quantity per storey, no room"
    elif at in ("building", "job"):
        if room or s != "all":
            return f"a {at}-level entry gives storey 'all' and no room"
    ks_storeys = e.get("storeys") or []
    if at in ("room", "storey") and ks_storeys and "all" not in ks_storeys and s not in ks_storeys:
        return f"storey {s!r} is not one of the entry's {ks_storeys} (send it to the change log)"
    return None


def check_change_log(rows: list[dict]) -> list[str]:
    """Each row has stage, page, what, proposed node."""
    out = []
    for i, r in enumerate(rows):
        miss = [k for k in ("stage", "page", "what", "node") if not (r or {}).get(k)]
        if miss:
            out.append(f"change log row {i + 1}: no {', '.join(miss)}")
    return out


def check_house(ks: dict, nodes: dict[str, dict], house: dict, enums: dict) -> list[str]:
    """Every rule of stages/3-house.md that code checks. Empty = pass."""
    out: list[str] = []
    entries = {e["id"]: e for e in ks.get("entries") or []}
    want = {e["id"] for e in to_measure(ks, nodes)}
    storeys = enums["storeys"]
    res = {}
    for r in house.get("results") or []:
        i = r.get("entry")
        if i not in want:
            why = "is not a listed entry" if i in entries else "is no entry"
            out.append(f"result for {i!r}: {why} (a quantity on no entry)")
            continue
        if i in res:
            out.append(f"{i}: two results")
        res[i] = r
        if r.get("outcome") not in enums["house_outcomes"]:
            out.append(f"{i}: outcome {r.get('outcome')!r}")
        if r.get("outcome") == "question" and not r.get("question"):
            out.append(f"{i}: question with no text")
    out += [f"{i}: listed entry with no result (measured or question)" for i in sorted(want - set(res),
                                                                                        key=_eid)]
    qs_by = defaultdict(list)
    for q in house.get("quantities") or []:
        qs_by[q.get("entry")].append(q)
    seen = set()
    for q in house.get("quantities") or []:
        i = q.get("entry")
        if i not in want:
            out.append(f"{q.get('id')}: on {i!r}, not a listed entry")
            continue
        e, n = entries[i], nodes[entries[i]["node"]]
        if (res.get(i) or {}).get("outcome") != "measured":
            out.append(f"{q.get('id')}: entry {i} is not measured but has a quantity")
        if not q.get("refs") or not q.get("basis"):
            out.append(f"{q.get('id')} ({i}): a quantity needs sources (refs) and how it was measured (basis)")
        if not isinstance(q.get("value"), (int, float)):
            out.append(f"{q.get('id')} ({i}): expression does not compute: {q.get('expr')}")
        if q.get("unit") != (e.get("unit") or n.get("unit")):
            out.append(f"{q.get('id')} ({i}): unit {q.get('unit')!r} not the entry's {e.get('unit')!r}")
        p = level_problem(q, e, n, storeys)
        if p:
            out.append(f"{q.get('id')} ({i}): {p}")
        k = (i, q.get("building"), q.get("storey"), q.get("room"), q.get("layer"))
        if k in seen:
            out.append(f"{q.get('id')} ({i}): two quantities on one key {k[1:]}")
        seen.add(k)
    for i, r in res.items():
        if r.get("outcome") == "measured" and not qs_by.get(i):
            out.append(f"{i}: measured with no quantity")
    qe = {(q.get("entry"), q.get("kind")) for q in house.get("questions") or []}
    for i in want:
        e = entries[i]
        if e.get("expect_count") is not None and (res.get(i) or {}).get("outcome") == "measured":
            got = sum(q.get("value") or 0 for q in qs_by.get(i, []))
            if abs(got - e["expect_count"]) > 1e-6 and (i, "count") not in qe:
                out.append(f"{i}: count {got:g} is not the schedule's {e['expect_count']} and no count question")
    for t in house.get("tags") or []:
        if not t.get("tag") or not (isinstance(t.get("count"), (int, float)) or t.get("question")):
            out.append(f"plan tag {t.get('tag')!r}: needs a count or a question")
    out += check_change_log(house.get("changelog") or [])
    return out


def _eid(i) -> tuple:
    m = re.fullmatch(r"e(\d+)", str(i))
    return (0, int(m.group(1))) if m else (1, str(i))


# ---------- settle: questions raised by code ----------

def _frame_by(frame: list[dict], kind: str) -> dict[tuple, float]:
    out = defaultdict(float)
    for f in frame:
        if f.get("kind") == kind and isinstance(f.get("value"), (int, float)):
            out[(f.get("building"), f.get("storey"))] += f["value"]
    return out


def is_whole_plan(n: dict) -> bool:
    """Slab, upper floor structure and deck, screed: from the storey outline, never a sum of rooms."""
    if n.get("unit") != "m2" or n.get("measured_at") not in ("storey", "building"):
        return False
    g = str(n.get("group"))
    if g == "3.2":
        return n.get("layer") == "screed"
    return g in ("1.1", "2.2") and n.get("faces") in ("slab", "floor") and n.get("layer") in ("whole", "board", "screed")


def roof_kind(n: dict) -> str | None:
    """'pitched' (measured on the slope), 'flat' (plan area of a flat covering), or None (no roof-type check)."""
    if str(n.get("group")) != "2.3" or n.get("unit") != "m2" or n.get("faces") != "roof":
        return None
    w = str(n.get("what") or "").lower()
    if "slope" in w or "pitched" in w:
        return "pitched"
    if "flat" in w and "plan area" in w:
        return "flat"
    return None


def settle(ks: dict, nodes: dict[str, dict], house: dict) -> list[dict]:
    """Code's own questions (never a number), added to house['questions']. Returns the ones added."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    frame = house.get("frame") or []
    res = {r.get("entry"): r for r in house.get("results") or []}
    qs_by = defaultdict(list)
    for q in house.get("quantities") or []:
        qs_by[q.get("entry")].append(q)
    added: list[dict] = []

    def ask(entry, kind, text):
        added.append({"entry": entry, "kind": kind, "text": text, "by": "code"})

    inside = _frame_by(frame, "outline_inside")            # every part and the whole, added (fallback only)
    inside_by_id = {f["id"]: f for f in frame if f.get("kind") == "outline_inside"
                    and isinstance(f.get("value"), (int, float))}
    whole_inside = {(f.get("building"), f.get("storey")): f["value"] for f in inside_by_id.values()
                    if not f.get("part")}
    parts_of = defaultdict(int)
    for f in inside_by_id.values():
        if f.get("part"):
            parts_of[(f.get("building"), f.get("storey"))] += 1
    girth = _frame_by([f for f in frame if not f.get("part")], "girth") or _frame_by(frame, "girth")
    heights = {(f.get("building"), f.get("part"), f.get("storey")): f["value"] for f in frame
               if f.get("kind") == "height" and isinstance(f.get("value"), (int, float))}

    def height_of(f):
        b, p, s = f.get("building"), f.get("part"), f.get("storey")
        if (b, p, s) in heights:
            return heights[(b, p, s)]
        same = [v for (bb, _, ss), v in heights.items() if bb == b and ss == s]
        return max(same) if same else 0
    # frame: faces add up to the girth; pitched parts have a pitch
    faces = defaultdict(float)
    for f in frame:
        if f.get("kind") == "face" and isinstance(f.get("value"), (int, float)):
            faces[(f.get("building"), f.get("storey"))] += f["value"]
    for k, s in sorted(faces.items(), key=str):
        g = girth.get(k)
        if g and abs(s - g) > FACE_GIRTH_TOL * g:
            ask(None, "frame", f"wall faces of {k[0]} {k[1]} add up to {s:.1f} m, the outline girth is {g:.1f} m")
    for f in frame:
        if f.get("kind") != "face" or not isinstance(f.get("value"), (int, float)):
            continue
        where = f"wall face {f.get('id')} of {f.get('building')} {f.get('storey')} ({f.get('face')}, {f['value']:.1f} m)"
        if not f.get("entry"):
            ask(None, "facing", f"{where} has no facing entry: not measured")
        elif f.get("material_read") is False:
            ask(f["entry"], "facing", f"{where}: material not read, taken as {f['entry']}: confirm the facing")
        if f.get("retained"):
            ask(f.get("entry"), "facing", f"{where} is a kept wall: is it refaced (counted in {f.get('entry')})?")
    # the roof parts against the code roof plan (one building on the job: its roof plan is the job's)
    rp = [v.get("roof_plan_m2") for v in (house.get("roof_plans") or {}).values() if v.get("roof_plan_m2")]
    parts = [f for f in frame if f.get("kind") == "roof_part" and isinstance(f.get("value"), (int, float))]
    blds = {f.get("building") for f in parts}
    real = [b for b in ks.get("buildings") or [] if (b.get("id") if isinstance(b, dict) else b) != "site"]
    if rp and parts and len(blds) == 1 and len(real) <= 1:
        tot, ref = sum(f["value"] for f in parts), max(rp)
        if not ROOF_PLAN_TOL[0] * ref <= tot <= ROOF_PLAN_TOL[1] * ref:
            ask(None, "roof", f"roof parts of {next(iter(blds))} add up to {tot:.1f} m2 plan, the code roof plan is "
                              f"{ref:.1f} m2: a part left out or taken as a share?")
    for f in frame:
        if f.get("kind") == "roof_part" and f.get("roof") == "pitched" and "slope" not in f:
            ask(None, "frame", f"roof part {f.get('id')} of {f.get('building')} is pitched with no pitch read")
    # per entry
    for i, r in res.items():
        e = entries.get(i)
        if not e or r.get("outcome") != "measured":
            continue
        n = nodes[e["node"]]
        qs = qs_by.get(i, [])
        tot = sum(q.get("value") or 0 for q in qs if isinstance(q.get("value"), (int, float)))
        if e.get("expect_count") is not None and abs(tot - e["expect_count"]) > 1e-6:
            ask(i, "count", f"house counts {tot:g}, the schedule {e['expect_count']} ({e['node']})")
        if is_whole_plan(n):
            per, cited = defaultdict(float), defaultdict(set)
            for q in qs:
                k = (q.get("building"), q.get("storey"))
                per[k] += q.get("value") or 0
                cited[k] |= {r for r in q.get("refs") or [] if r in inside_by_id}
            for (b, s), v in sorted(per.items(), key=str):
                if cited[(b, s)]:                         # the outline(s) it says it is measured from: a part's
                    whole = [r for r in cited[(b, s)] if not inside_by_id[r].get("part")]
                    ref = (max(inside_by_id[r]["value"] for r in whole) if whole      # the whole wins over its parts
                           else sum(inside_by_id[r]["value"] for r in cited[(b, s)]))
                    where = f"{b} {s} ({'+'.join(sorted(cited[(b, s)]))})"
                elif s == "all":
                    ref = sum(x for (bb, ss), x in inside.items() if bb == b and not parts_of.get((bb, ss)))
                    ref = ref or sum(x for (bb, ss), x in inside.items() if bb == b)
                    where = f"{b} (all storeys)"
                else:
                    ref, where = whole_inside.get((b, s)) or inside.get((b, s)), f"{b} {s}"
                if not ref:
                    ask(i, "whole_plan", f"{e['node']}: no frame outline for {where} to check against")
                elif v < WHOLE_PLAN_MIN * ref:
                    ask(i, "whole_plan", f"{e['node']} on {where} is {v:.1f} m2, under {WHOLE_PLAN_MIN} x the "
                                         f"outline inside the walls ({ref:.1f} m2): whole plan, not a sum of rooms?")
        rk = roof_kind(n)
        if rk:
            for b in e.get("buildings") or []:
                parts = [f for f in frame if f.get("kind") == "roof_part" and f.get("building") == b
                         and f.get("roof") == rk and isinstance(f.get("slope"), (int, float))]
                ref = sum(f["slope"] for f in parts)
                v = sum(q.get("value") or 0 for q in qs if q.get("building") == b)
                if not parts:
                    ask(i, "roof", f"{e['node']}: no {rk} roof part in the frame for {b}")
                elif v < WHOLE_PLAN_MIN * ref:
                    ask(i, "roof", f"{e['node']} on {b} is {v:.1f} m2, the {rk} roof parts give {ref:.1f} m2 "
                                   f"({'slope' if rk == 'pitched' else 'plan'})")
    # facings against the faces that carry them
    for i, e in entries.items():
        n = nodes.get(e.get("node")) or {}
        if n.get("element") != "2.5.1" or n.get("unit") != "m2" or (res.get(i) or {}).get("outcome") != "measured":
            continue
        fs = [f for f in frame if f.get("kind") == "face" and f.get("entry") == i
              and isinstance(f.get("value"), (int, float))]
        if not fs:
            ask(i, "facing", f"{e['node']}: no frame wall face carries this facing")
            continue
        g = sum(f["value"] * height_of(f) for f in fs)
        v = sum(q.get("value") or 0 for q in qs_by.get(i, []))
        if not g:
            ask(i, "facing", f"{e['node']}: its faces have no storey height in the frame")
        elif not FACING_RANGE[0] * g <= v <= FACING_RANGE[1] * g:
            ask(i, "facing", f"{e['node']} is {v:.1f} m2, its faces give {g:.1f} m2 gross (length x storey height)")
    # every storey's facings against its girth x height (faces dropped show here)
    fac_ids = {f.get("entry") for f in frame if f.get("kind") == "face" and f.get("entry")}
    got = defaultdict(float)
    for q in house.get("quantities") or []:
        if q.get("entry") in fac_ids and q.get("storey") not in (None, "all"):
            got[(q.get("building"), q.get("storey"))] += q.get("value") or 0
    whole_b = {q.get("building") for q in house.get("quantities") or []
               if q.get("entry") in fac_ids and q.get("storey") in (None, "all")}
    for (b, s), g in sorted(girth.items(), key=str):
        h = height_of({"building": b, "part": None, "storey": s})
        if not h or s == "roof" or b in whole_b or not fac_ids:
            continue
        if got.get((b, s), 0) < STOREY_FACING_MIN * g * h:
            ask(None, "facing", f"facings of {b} {s} come to {got.get((b, s), 0):.1f} m2, girth x height is "
                                f"{g * h:.1f} m2 (openings rarely over {1 - STOREY_FACING_MIN:.0%}): faces left out?")
    # floor finishes and ceilings of a storey against its inside outline: communal areas left out show here
    cover = defaultdict(float)
    for q in house.get("quantities") or []:
        e = entries.get(q.get("entry"))
        n = nodes.get((e or {}).get("node")) or {}
        g = str(n.get("group"))
        if n.get("unit") == "m2" and n.get("layer") in FINISH_LAYERS.get(g, ()) and q.get("storey") not in (None, "all"):
            cover[(g, q.get("building"), q.get("storey"))] += q.get("value") or 0
    for (g, b, s), v in sorted(cover.items(), key=str):
        ref = whole_inside.get((b, s))
        if ref and v < FINISH_COVER_MIN * ref:
            what = "floor finishes" if g == "3.2" else "ceilings"
            ask(None, "communal", f"{what} of {b} {s} come to {v:.1f} m2, the outline inside the walls is {ref:.1f} m2: "
                                  f"corridors, stairs and landings (the outline less the flats) left out?")
    # partitions, linings and skirting of a storey against the code wall runs
    wr = {}
    for v in (house.get("wall_runs") or {}).values():
        if v.get("storey"):
            wr.setdefault(v["storey"], v)
    if wr:
        part, lin, skirt = defaultdict(float), defaultdict(float), defaultdict(float)
        for q in house.get("quantities") or []:
            e = entries.get(q.get("entry"))
            n = nodes.get((e or {}).get("node")) or {}
            st, v = q.get("storey"), q.get("value") or 0
            if st not in wr:
                continue
            if n.get("faces") == "int_wall" and n.get("unit") == "m2" and n.get("layer") == "whole":
                part[st] += v
            elif n.get("faces") == "wall_lining" and n.get("unit") == "m2":
                lin[(st, n.get("layer"))] += v
            elif n.get("faces") == "skirting" and n.get("unit") == "m":
                skirt[st] += v
        has = {x: any((nodes.get(e.get("node")) or {}).get("faces") == x for e in entries.values()
                      if e.get("outcome", "listed") == "listed") for x in ("int_wall", "wall_lining", "skirting")}
        for st, w in sorted(wr.items()):
            h = max([hv for (b, p, ss), hv in heights.items() if ss == st] or [0])
            lo, _ = WALL_RUN_BANDS["partition"]
            if has["int_wall"] and h and w.get("internal_wall_run_m") and part[st] < lo * w["internal_wall_run_m"] * h:
                ask(None, "wall_runs", f"partitions on {st} come to {part[st]:.1f} m2, the code internal wall runs "
                                       f"give {w['internal_wall_run_m'] * h:.1f} m2 (run x height): walls left out?")
            lmax = max([v for (ss, _), v in lin.items() if ss == st] or [0])
            lo, _ = WALL_RUN_BANDS["lining"]
            if has["wall_lining"] and h and w.get("lining_face_m") and lmax < lo * w["lining_face_m"] * h:
                ask(None, "wall_runs", f"wall linings on {st} come to {lmax:.1f} m2 at most, the code lining faces "
                                       f"give {w['lining_face_m'] * h:.1f} m2 (face x height): faces left out?")
            lo, hi = WALL_RUN_BANDS["skirting"]
            sk = w.get("skirting_net_m")
            if has["skirting"] and sk and not lo * sk <= skirt[st] <= hi * sk:
                ask(None, "wall_runs", f"skirting on {st} comes to {skirt[st]:.1f} m, the code net skirting is "
                                       f"{sk:.1f} m")
    # board under tiles: the board entries of a storey cover at least its tiled area
    tile, board = defaultdict(float), defaultdict(float)
    for q in house.get("quantities") or []:
        e = entries.get(q.get("entry"))
        n = nodes.get((e or {}).get("node")) or {}
        if str(n.get("group")) != "3.1" or n.get("unit") != "m2":
            continue
        k = (q.get("building"), q.get("storey"))
        if n.get("layer") == "tile":
            tile[k] += q.get("value") or 0
        elif n.get("layer") in BOARD_LAYERS:
            board[k] += q.get("value") or 0
    for k, t in sorted(tile.items(), key=str):
        if t > 0 and board.get(k, 0) < t:
            ask(None, "board_under_tiles", f"{k[0]} {k[1]}: tiles {t:.1f} m2 but wall board only "
                                           f"{board.get(k, 0):.1f} m2: the board under tiles stays in the board entry")
    for j, q in enumerate(added):
        house.setdefault("questions", []).append({"id": f"cq{j + 1}"} | q)
    return added


# ---------- the calls ----------

def frame_prompt(head: str, part: str, ks: dict, ents: list[dict], context: str, facings: bool = True) -> str:
    bl = [{k: b.get(k) for k in ("id", "aliases", "uses")} for b in ks.get("buildings") or [] if b.get("id") != "site"]
    fac = [v for v in ents if str(v["node"]).startswith("ext_wall") or v.get("faces") == "ext_wall"] if facings else []
    return (f"{head}\n\n{part}\n\nBUILDINGS:\n{json.dumps(bl, ensure_ascii=False)}\n\nSTOREYS OF THE KEY SET: "
            f"{json.dumps(sorted({s for e in ks.get('entries') or [] for s in e.get('storeys') or []}))}\n\n"
            f"ENTRIES (external wall facings, for the `entry` of each face):\n{json.dumps(fac, ensure_ascii=False)}"
            f"\n\nSHEETS:\n\n{context}")


def entries_prompt(head: str, part: str, ks: dict, ents: list[dict], frame: list[dict], tags: list[dict],
                   context: str) -> str:
    bl = [{k: b.get(k) for k in ("id", "aliases")} for b in ks.get("buildings") or []]
    fr = [{k: f.get(k) for k in ("id", "kind", "building", "part", "storey", "face", "material", "entry", "roof",
                                 "pitch_deg", "value", "slope", "basis") if f.get(k) is not None} for f in frame]
    return (f"{head}\n\n{part}\n\nBUILDINGS:\n{json.dumps(bl, ensure_ascii=False)}\n\nFRAME (computed by code):\n"
            f"{json.dumps(fr, ensure_ascii=False)}\n\nENTRIES (measure every one):\n"
            f"{json.dumps(ents, ensure_ascii=False)}\n\nSCHEDULE TAGS (rows code built):\n"
            f"{json.dumps(tags, ensure_ascii=False)}\n\nSHEETS:\n\n{context}")


def _retry(prompt: str, problems: list[str], prev: dict) -> str:
    return (prompt + "\n\nYOUR LAST ANSWER FAILED THESE CODE CHECKS. Answer again, whole, with every one fixed:\n"
            + "\n".join(f"- {p}" for p in problems[:150])
            + "\n\nYour last answer:\n" + json.dumps(prev, ensure_ascii=False))


def ground(house: dict, fs: dict, grounds: dict) -> dict:
    """The old house's checks on these quantities: cited sheets and dimension ids exist; numbers grounded."""
    pseudo = {"quantities": [{"id": q["id"], "expr": q.get("expr") or "", "refs": q.get("refs")}
                             for q in house.get("quantities") or []]
              + [{"id": f["id"], "expr": f.get("expr"), "refs": f.get("refs")} for f in house.get("frame") or []],
              "assumptions": house.get("assumptions") or []}
    return H.check(pseudo, fs, grounds)


MEASURED_UNITS = ("m", "m2", "m3")


def blind_sheet(f: dict) -> bool:
    """A sheet that cannot be measured: no scale, no dimension, no chain, no figure in its rooms (rule 4)."""
    if f.get("dimensions") or f.get("chains") or str(f.get("scale") or "").strip():
        return False
    return not any(H.figures_on(r) for r in f.get("rooms") or [] if isinstance(r, dict))


def blind_problems(quantities: list[dict], fs: dict) -> list[str]:
    """A measured quantity (m, m2, m3) whose every source is a sheet with no scale and no figure is a guess: a
    problem, so the call asks a question instead (AGENTS.md rule 4; P138). Counts need no scale; an assumption,
    a spec, a frame figure or a ground cited beside the sheet makes it not blind."""
    out = []
    for q in quantities:
        if not isinstance(q, dict) or str(q.get("unit")) not in MEASURED_UNITS:
            continue
        refs = [str(r).partition(":")[0] for r in q.get("refs") or []]
        if refs and all(s in fs and blind_sheet(fs[s]) for s in refs):
            out.append(f"{q.get('id')}: measured off {', '.join(sorted(set(refs)))}, which print no scale and no "
                       f"figure: ask a question, or cite an assumption")
    return out


def prefix_assumptions(ans: dict, name: str) -> dict:
    """Assumption ids made unique per call (a1 -> env_a1), and every ref to them in that call's answer with them."""
    amap = {a["id"]: f"{name}_{a['id']}" for a in ans.get("assumptions") or [] if isinstance(a, dict) and a.get("id")}
    ans = json.loads(json.dumps(ans))
    for a in ans.get("assumptions") or []:
        if isinstance(a, dict) and a.get("id") in amap:
            a["id"] = amap[a["id"]]

    def fix(refs, item=None):
        out = [amap.get(r, r) if isinstance(r, str) else r for r in refs or []]
        if item is not None:                       # ids named in the basis or expr but left out of refs (rule 4)
            out += [x for x in named_ids(item, amap) if x not in out]
        return out
    for f in ans.get("frame") or []:
        if isinstance(f, dict):
            f["refs"], f["pitch_refs"] = fix(f.get("refs"), f), fix(f.get("pitch_refs"))
    for r in ans.get("results") or []:
        for q in (r.get("quantities") or []) if isinstance(r, dict) else []:
            if isinstance(q, dict):
                q["refs"] = fix(q.get("refs"), q)
    return ans


NAMED_ID = re.compile(r"\b((?:frame_)?(?:(?:sub|env|int|svc)_)?a\d+)\b")
NAMED_FR = re.compile(r"\bFR\d+\b")


def named_ids(item: dict, amap: dict) -> list[str]:
    """Assumption ids a row names in its basis or expr text (a1 is this call's own, renamed)."""
    text = f"{item.get('basis') or ''} {item.get('expr') or ''}"
    out = []
    for m in NAMED_ID.findall(text):
        x = amap.get(m, m)
        # only this call's own assumptions (renamed) and the frame's, which every entries call may cite
        if x not in amap.values() and not (x.startswith("frame_") and m not in amap):
            continue
        if x not in out:
            out.append(x)
    return out


ASSUMPTION_REF = re.compile(r"(?:\w+_)?a\d+")


def resolve_refs(house: dict) -> int:
    """After every call: an assumption ref no call owns under that id is matched to the one it names (env_a4 ->
    frame_env_a4, a single match), else dropped with a code question on its row. A bad ref never loses the run."""
    known = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict) and a.get("id")}
    by_q = {q.get("id"): q for q in house.get("quantities") or []}
    n = 0
    for row in list(house.get("frame") or []) + list(house.get("quantities") or []):
        for key in ("refs", "pitch_refs"):
            refs, out = row.get(key) or [], []
            for r in refs:
                if not isinstance(r, str) or not ASSUMPTION_REF.fullmatch(r) or r in known:
                    out.append(r)
                    continue
                hit = [k for k in known if k.endswith("_" + r)]
                if len(hit) == 1:
                    out.append(hit[0])
                else:
                    house.setdefault("questions", []).append(
                        {"entry": row.get("entry") if row.get("id") in by_q else None, "kind": "ref", "by": "code",
                         "text": f"{row.get('id')} cites {r}, which no listed assumption is: what does it rest on?"})
                n += 1
            if key in row:
                row[key] = out
    return n


def carry_assumptions(house: dict) -> int:
    """Each quantity cites, in its refs, the assumptions under the frame figures it cites (through FR to FR), so a
    line resting on an assumed frame figure is flagged downstream. Returns how many refs were added."""
    fr = {f["id"]: f for f in house.get("frame") or [] if isinstance(f, dict) and f.get("id")}
    known = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict)}
    memo: dict[str, set] = {}

    def under(i, seen=()):
        if i in memo:
            return memo[i]
        got = set()
        for r in (fr.get(i) or {}).get("refs") or []:
            if r in known:
                got.add(r)
            elif r in fr and r not in seen:
                got |= under(r, seen + (i,))
        for r in (fr.get(i) or {}).get("pitch_refs") or []:
            if r in known:
                got.add(r)
        memo[i] = got
        return got
    def cited(row):                              # FRs in refs, and FRs the basis names (\"roof plan less FR58\")
        text = f"{row.get('basis') or ''} {row.get('expr') or ''}"
        return [r for r in list(row.get("refs") or []) + NAMED_FR.findall(text) if r in fr and r != row.get("id")]
    n = 0
    for row in list(fr.values()) + list(house.get("quantities") or []):
        have = set(row.get("refs") or [])
        add = sorted(set().union(*[under(r) for r in cited(row)] or [set()]) - have)
        add += sorted({r for r in cited(row) if r not in have} - set(add))
        row["refs"] = list(row.get("refs") or []) + add
        n += len(add)
    return n


def whole_storey(quants: list[dict], nodes: dict) -> int:
    """A building- or job-level entry with ONE quantity for a building, no room, written on one storey: that figure
    is the building's, so its storey is `all` (P144: the check sent the whole call back for this alone, 25 s on L3).
    Two or more quantities of one building on storeys stay as written and fail the check. Returns how many."""
    by = defaultdict(list)
    for q in quants:
        if (nodes.get(q.get("node")) or {}).get("measured_at") in ("building", "job") and not q.get("check"):
            by[(q.get("entry"), q.get("building"))].append(q)
    n = 0
    for qs in by.values():
        if len(qs) == 1 and not qs[0].get("room") and qs[0].get("storey") not in (None, "all"):
            qs[0]["storey"] = "all"
            n += 1
    return n


def take_entries(ans: dict, call: str, nodes: dict, entries: dict, fvals: dict) -> tuple[list, list, list, list, list]:
    """(results, quantities, tags, changelog, questions) of one entries answer; quantity ids and values by code."""
    results, quants = [], []
    for r in ans.get("results") or []:
        if not isinstance(r, dict):
            continue
        i = r.get("entry")
        results.append({"entry": i, "outcome": r.get("outcome"), "question": r.get("question"), "call": call})
        e = entries.get(i) or {}
        n = nodes.get(e.get("node")) or {}
        for j, q in enumerate(r.get("quantities") or []):
            if not isinstance(q, dict):
                continue
            expr = substitute(q.get("expr", ""), fvals)
            refs = list(dict.fromkeys(list(q.get("refs") or []) + FR_TOKEN.findall(str(q.get("expr")))))
            quants.append({"id": f"{i}.{'c' if q.get('check') is True else 'q'}{j + 1}", "entry": i, "node": e.get("node"),
                           "building": q.get("building"), "storey": q.get("storey"), "room": q.get("room"),
                           "layer": q.get("layer") or n.get("layer", "whole"),
                           "unit": e.get("unit") or n.get("unit"), "expr_in": q.get("expr"), "expr": expr,
                           "value": H.evaluate(expr) if expr is not None else None, "refs": refs,
                           "basis": q.get("basis")} | ({"check": True} if q.get("check") is True else {}))
    whole_storey(quants, nodes)
    tags = [t for t in ans.get("tags") or [] if isinstance(t, dict)]
    cl = [{"stage": STAGE} | {k: c.get(k) for k in ("page", "what", "node")} for c in ans.get("changelog") or []
          if isinstance(c, dict)]
    qs = [{"entry": None, "kind": "other", "text": q.get("q"), "refs": q.get("refs"), "by": call}
          for q in ans.get("questions") or [] if isinstance(q, dict)]
    for r in results:
        if r["outcome"] == "question":
            qs.append({"entry": r["entry"], "kind": "measure", "text": r.get("question"), "by": call})
    return results, quants, tags, cl, qs


def build(out: Path, ks_path: Path, dic: dict, call, jobs: int = 3, retries: int = 1,
          prompt: Path = PROMPT) -> dict:
    ks = load_keyset(ks_path)
    nodes = KS.dict_nodes(dic)
    enums = dic["enums"]
    ents = to_measure(ks, nodes)
    v14 = prompt_version(prompt) >= 14
    views = {e["id"]: entry_view(e, nodes[e["node"]], checks=v14) for e in ents}
    entries = {e["id"]: e for e in ks.get("entries") or []}
    head, fpart, epart = prompt_parts(prompt)
    fs, context, grounds = sheet_context(out, ks_path)
    tags = schedule_tags(Path(ks_path).parent)
    calls_log = []

    def run(p: str, check_fn, name: str):
        ans, probs = {}, []
        for attempt in range(retries + 1):
            text, cost, secs = call(p if attempt == 0 else _retry(p, probs, ans))
            calls_log.append({"call": name, "attempt": attempt, "chars": len(p), "cost_usd": cost,
                              "seconds": round(secs, 1)})
            if not str(text).strip():
                raise RuntimeError(f"{name}: the model call returned nothing (an API error or a usage limit)")
            from extract.llm import first_json
            ans = first_json(text) or {}
            probs = check_fn(ans)
            if not probs:
                break
        return ans, probs

    # 1 the frame
    def frame_check(ans):
        fr = [f for f in ans.get("frame") or [] if isinstance(f, dict)]
        p = compute_frame(fr)
        p += [x for x in ground({"frame": fr, "assumptions": ans.get("assumptions")}, fs, grounds)["problems"]]
        return p
    split = frame_parts(fpart)
    if split is None:
        fans, fprobs = run(frame_prompt(head, fpart, ks, list(views.values()), context), frame_check, "frame")
        join_log: list[str] = []
    else:                                   # v15: plan, faces and roof at once; code joins them
        def one_frame(kp):
            k, txt = kp
            ans, probs = run(frame_prompt(head, txt, ks, list(views.values()), context, facings=k == "faces"),
                             frame_check, f"frame-{k}")
            return k, ans, probs
        with ThreadPoolExecutor(max_workers=3) as ex:
            got = list(ex.map(one_frame, split.items()))
        fans, join_log = join_frames([(k, a) for k, a, _ in got])
        fprobs = [f"{k}: {p}" for k, _, ps in got for p in ps]
    fans = prefix_assumptions(fans, "frame")
    frame = [f for f in fans.get("frame") or [] if isinstance(f, dict)]
    compute_frame(frame)
    fvals = frame_values(frame)
    grounds = grounds | frame_grounds(frame)

    # 2 the entries, one call per part of the building
    parts = defaultdict(list)
    for i, v in views.items():
        parts[call_of(nodes[v["node"]]["group"], CALLS_V15 if split is not None else CALLS) or "svc"].append(v)

    def one(item):
        name, vs = item
        mine = {v["entry"] for v in vs}

        def chk(ans):
            res, qs, tg, cl, _ = take_entries(ans, name, nodes, entries, fvals)
            qs, _ = split_checks(qs)
            sub = {"entries": [entries[i] for i in mine] + [e for e in ks.get("entries") or [] if e["id"] not in mine
                                                            and e.get("outcome") != "listed"]}
            h = {"results": res, "quantities": qs, "tags": tg, "changelog": cl,
                 "questions": [{"entry": i, "kind": "count"} for i in mine]}       # count questions: code adds them
            p = check_house(sub, nodes, h, enums)
            g = ground({"quantities": qs, "assumptions": ans.get("assumptions")}, fs, grounds)
            return p + g["problems"] + blind_problems(qs, fs)
        ans, probs = run(entries_prompt(head, epart, ks, vs, frame, tags, context), chk, name)
        return name, ans, probs
    answers = {}
    with ThreadPoolExecutor(max_workers=max(jobs, len(parts))) as ex:
        for name, ans, probs in ex.map(one, sorted(parts.items())):
            answers[name] = (ans, probs)

    house = {"schema": SCHEMA, "job": ks.get("job"),
             "roof_plans": {k: v for k, v in grounds.items() if str(k).startswith("RP-")},
             "wall_runs": {k: v for k, v in grounds.items() if re.fullmatch(r"WR-[^/]+", str(k))},
             "keyset": {"path": str(ks_path), "version": ks.get("version"), "output": ks["hashes"].get("output")},
             "frame": frame, "results": [], "quantities": [], "checks": [], "tags": [], "changelog": [], "questions": [],
             "assumptions": list(fans.get("assumptions") or [])}
    house["questions"] += [{"entry": None, "kind": "frame", "text": q.get("q"), "refs": q.get("refs"), "by": "frame"}
                           for q in fans.get("questions") or [] if isinstance(q, dict)]
    for name, (ans, _) in sorted(answers.items()):
        ans = prefix_assumptions(ans, name)
        res, qs, tg, cl, qq = take_entries(ans, name, nodes, entries, fvals)
        qs, cks = split_checks(qs)
        house["results"] += res
        house["quantities"] += qs
        house["checks"] += cks
        house["tags"] += tg
        house["changelog"] += cl
        house["questions"] += qq
        house["assumptions"] += [a for a in ans.get("assumptions") or [] if isinstance(a, dict)]
    for i, q in enumerate(house["questions"]):
        q.setdefault("id", f"hq{i + 1}")
    resolved = resolve_refs(house)
    carried = carry_assumptions(house)
    if v14:
        house["questions"] += unprinted_depth_guesses(house)
    settle(ks, nodes, house)
    house["questions"] += compare_checks(house["quantities"], house["checks"])
    stamp_results(house, ks, nodes)
    g = ground(house, fs, grounds)
    problems = check_house(ks, nodes, house, enums) + g["problems"] + blind_problems(house["quantities"], fs)
    if not KS.verify(ks_path):
        problems.append("the frozen key set changed during the house run")
    house["_meta"] = {"prompt": prompt.name, "scan_matches_keyset": KS.scan_hash(out) == ks["hashes"].get("scan"), "prompt_sha256": sha(prompt.read_bytes()), "code": _git_head(), "refs_carried": carried, "refs_resolved": resolved, "calls": calls_log,
                      "cost_usd": round(sum(c["cost_usd"] for c in calls_log), 4),
                      "frame_problems": fprobs, "frame_join": join_log, "call_problems": {n: p for n, (_, p) in answers.items()},
                      "problems": problems, "ungrounded": g["ungrounded"], "uncited": g["uncited"]}
    return house


def stamp_results(house: dict, ks: dict, nodes: dict[str, dict]) -> None:
    """Written by code on each result, for readers of the house file (the public API, ADR 0062): the entry's
    `measured_at` (its node's, from the dictionary) and `building_total` {building: {layer: total}} of its
    quantities. Measuring is unchanged: nothing here moves a quantity."""
    from takeoff.quantities import building_totals
    node_of = {e.get("id"): e.get("node") for e in ks.get("entries") or []}
    totals = building_totals(house.get("quantities") or [])
    for r in house.get("results") or []:
        r["measured_at"] = (nodes.get(node_of.get(r.get("entry"))) or {}).get("measured_at")
        r["building_total"] = totals.get(r.get("entry"), {})


def resettle(house: dict, ks: dict, dic: dict) -> dict:
    """Code questions again on a saved house (no model): the old code questions dropped, settle and check rerun."""
    nodes = KS.dict_nodes(dic)
    house["questions"] = [q for q in house.get("questions") or [] if q.get("by") != "code"]
    settle(ks, nodes, house)
    house["questions"] += compare_checks(house.get("quantities") or [], house.get("checks") or [])
    house["_meta"]["problems"] = check_house(ks, nodes, house, dic["enums"])
    return house


def _git_head() -> str | None:
    """The commit the house code ran at (with a + when the tree has changes): a run names its method."""
    import subprocess
    root = Path(__file__).resolve().parent.parent
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True,
                              timeout=20).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "extract"], cwd=root, capture_output=True,
                               text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return (head + ("+" if dirty else "")) or None


def summary(ks: dict, nodes: dict, house: dict) -> dict:
    want = {e["id"] for e in to_measure(ks, nodes)}
    res = {r["entry"]: r["outcome"] for r in house.get("results") or [] if r.get("entry") in want}
    return {"listed": len(want), "measured": sum(v == "measured" for v in res.values()),
            "question": sum(v == "question" for v in res.values()), "no_result": len(want - set(res)),
            "quantities": len(house.get("quantities") or []), "code_questions":
            sum(q.get("by") == "code" for q in house.get("questions") or []),
            "changelog": len(house.get("changelog") or []), "problems": len(house["_meta"]["problems"])}


def run_folder(out: Path, ks_path: Path, prompt: Path = PROMPT) -> Path:
    return Path(out) / "house8" / f"{Path(ks_path).parent.name}-{prompt.stem}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.house8", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="house folder: transcripts/, specs.json, roomsizes/, outlines/")
    ap.add_argument("--keyset", type=Path, required=True, help="a frozen keyset.json")
    ap.add_argument("--dictionary", type=Path, default=KS.DICTIONARY)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=15.0)
    ap.add_argument("--to", type=Path, help="output folder (default OUT/house8/<key set run>-house.v8)")
    ap.add_argument("--prompt", type=Path, default=PROMPT, help="the house prompt version file (default: the latest)")
    ap.add_argument("--cache", type=Path, help="answer cache folder (opt-in; never across a rung's two runs, ADR 0036)")
    ap.add_argument("--resettle", type=Path, help="a saved house.json: rerun the code questions and checks only")
    a = ap.parse_args(argv)
    if a.resettle:
        dic = json.loads(a.dictionary.read_text(encoding="utf-8"))
        ks = load_keyset(a.keyset)
        house = resettle(json.loads(a.resettle.read_text(encoding="utf-8")), ks, dic)
        a.resettle.write_text(json.dumps(house, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(summary(ks, KS.dict_nodes(dic), house))
        return 0 if not house["_meta"]["problems"] else 2
    from extract.llm import cached, claude_call
    dic = json.loads(a.dictionary.read_text(encoding="utf-8"))
    t0 = time.monotonic()
    call = cached(claude_call(a.model, a.budget, 3600), a.model, a.cache)
    house = build(a.out, a.keyset, dic, call, prompt=a.prompt)
    folder = a.to or run_folder(a.out, a.keyset, a.prompt)
    folder.mkdir(parents=True, exist_ok=True)
    # a run that fails its checks (a call cut short, a missing result) is never written as house.json: the draft
    # picks up house.json only
    name = "house.json" if not house["_meta"]["problems"] else "house.failed.json"
    (folder / name).write_text(json.dumps(house, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / "changelog.json").write_text(json.dumps(house["changelog"], indent=1, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    ks = json.loads(a.keyset.read_text(encoding="utf-8"))
    s = summary(ks, KS.dict_nodes(dic), house)
    print(f"{folder}: {s}, ${house['_meta']['cost_usd']:.2f}, {time.monotonic() - t0:.0f}s")
    for p in house["_meta"]["problems"][:20]:
        print("  " + p)
    return 0 if not house["_meta"]["problems"] else 2


if __name__ == "__main__":
    sys.exit(main())
