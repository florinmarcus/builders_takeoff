"""Which sheets the symbols step counts on (W1.91, cause K29; extract.md, "Page choices are rules"). Plain code.

A sheet is picked when it is a transcribed drawing (take-off "yes" or "maybe") and either
- its title or the scrapbook's summary names services in any common form (M&E, M+E, M & E, mechanical, electrical,
  services, lighting, power, small power, data, AV, Wi-Fi, heating, plumbing, ventilation, fire alarm); or
- its transcript holds a services key: a table titled legend, key or symbols whose rows name services items
  (sockets, switches, lights, detectors, fans, data points and the like).

No limit: every such sheet is counted, so none is ever cut silently (the limit of 6 cut F-005 and F-011).
One problem, never a guess: a storey whose proposed floor plan draws rooms, with no picked services sheet naming
that storey, while the job has services sheets. Written to OUT/symbol_sheets.json, the route log and the live page.

    {"schema": "symbol_sheets.v1", "picked": [{"ref", "why", "storeys"}], "problems": ["..."]}
"""
from __future__ import annotations

import json
import re
from pathlib import Path

FILE = "symbol_sheets.json"

# services named on a title or a summary (W1.91): the old words (electric*, lighting, power, socket) and the forms
# real jobs print that they missed ("M&E ground floor", "Mechanical services", "AV GA", data and Wi-Fi plans)
SERVICES = re.compile(r"\bm\s*(?:&|\+|and)\s*e\b|\bmep\b|\bmechanical\b|\belectric\w*|\blighting\b|\bpower\b|"
                      r"\bsockets?\b|\bservices\b|\bdata\b|\bav\b|\baudio[ -]?visual\b|\bwi-?fi\b|\bheating\b|"
                      r"\bplumbing\b|\bventilation\b|\bfire alarm\b", re.I)
KEY_TITLE = re.compile(r"\b(legend|key|symbols?)\b", re.I)
SERVICES_ITEM = re.compile(r"\b(sockets?|switch\w*|spur|fcu|fused|light\w*|lamp|luminaire|downlight\w*|pendant|"
                           r"batten|detector|smoke|alarm|fans?|extract\w*|data|rj45|tv|aerial|usb|shaver|thermostat|"
                           r"radiator|towel rail|ufh|underfloor heating|consumer unit|outlet|pir|wi-?fi|cctv|"
                           r"doorbell|intercom|isolator)\b", re.I)


def _facts(path: Path) -> dict:
    from extract.validate import facts, split
    try:
        return facts(split(path.read_text(encoding="utf-8"))[1]) or {}
    except (OSError, ValueError):
        return {}


def has_services_key(obj: dict) -> bool:
    """A transcript's table titled legend, key or symbols with at least 2 rows naming services items."""
    for t in obj.get("tables") or []:
        if not isinstance(t, dict) or not KEY_TITLE.search(str(t.get("title") or "")):
            continue
        rows = [" ".join(str(c) for c in r) if isinstance(r, list) else str(r) for r in t.get("rows") or []]
        if sum(1 for r in rows if SERVICES_ITEM.search(r)) >= 2:
            return True
    return False


def _storeys(text: str, obj: dict) -> list[str]:
    """Storeys a services sheet names: on its title and summary, else on its views' titles."""
    from extract import fillcheck as F
    from extract import schedules as SC
    st = SC.storey_of(text)
    if st and st != "roof":
        return [st]
    views = {F._view_storey(v.get("what")) for v in obj.get("views") or [] if isinstance(v, dict)} - {None}
    return sorted(views, key=F._storey_order)


def pick(entries: list[dict], out: Path | None = None) -> dict:
    """The sheets to count symbols on, with why, and the problems (see the module doc). `out` holds the transcripts;
    without it only the words are read and no storey is checked."""
    from extract import fillcheck as F
    from extract import schedules as SC
    keep = {e["ref"] for e in entries if e.get("drawing") and str(e.get("takeoff")).lower() in ("yes", "maybe")}
    folder = Path(out) / SC.FOLDER if out else None
    objs = {}
    if folder and folder.is_dir():
        for e in entries:
            if e["ref"] in keep and (folder / f"{e['ref']}.md").exists():
                objs[e["ref"]] = _facts(folder / f"{e['ref']}.md")
    picked = []
    for e in entries:
        if e["ref"] not in keep:
            continue
        text = f"{e.get('title') or ''} {e.get('shows') or ''}"
        why = "words" if SERVICES.search(text) else "key" if has_services_key(objs.get(e["ref"], {})) else None
        if why:
            picked.append({"ref": e["ref"], "why": why, "storeys": _storeys(text, objs.get(e["ref"], {}))})
    problems = []
    if picked and objs:
        pages = [{"ref": r, "kind": o.get("kind") or "other",
                  "title": next((e.get("title") for e in entries if e["ref"] == r), None) or o.get("title")}
                 for r, o in objs.items()]
        inp = {"pages": pages, "rooms": F.transcript_rooms(out), "room_views": F.transcript_room_views(out)}
        named = {s for p in picked for s in p["storeys"]}
        for st, by in sorted(F.storey_rooms(inp)[0].items(), key=lambda kv: F._storey_order(kv[0])):
            if st not in named:
                problems.append(f"storey {st} draws rooms (sheets {', '.join(sorted(by))}) but no services sheet "
                                f"counted names it ({', '.join(p['ref'] for p in picked)} picked): are its "
                                f"services drawn on a sheet the scrapbook did not name as services?")
    return {"schema": "symbol_sheets.v1", "picked": picked, "problems": problems}


def save(out: Path, res: dict) -> None:
    (Path(out) / FILE).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
