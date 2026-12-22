"""W1.215 (scratch, not product): storey and wall heights from printed numbers. Plain code only, no files, no AI.

The AI reads, for every part of the building and each of its storeys, the height of the outside wall, and points at
the printed numbers it used (prompt_heights_v1.txt): dimensions that add up to the height, or two levels whose
difference is the height. This module checks that:

- `confirm`: one height. The pointed numbers must stand in the sheet's own text as whole numbers, and their sum (or
  the difference of the two levels) must give the AI's height within TOL. Then the height is the printed numbers'
  (PRINTED). Else it is kept as the AI's reading, ASSUMED with a question, and the reason is said: the sheet has no
  text for code to look in (a scan or outlined lettering), a number is not in the text, the numbers do not give the
  height, or nothing is printed and the AI scaled it. A height that no sheet shows is MISSING: never a stand-in.
- `parts_for_model`: the saved parts (ids kept) with their new heights, in the shape heights.py and storeys.py take.

Design of what the BIM model then does with a judged or missing height: architecture/design/bim-model.md, "Storeys
and wall heights". All arithmetic in mm.
"""
from __future__ import annotations

import re

TOL = 5.0            # mm: the printed numbers must give the AI's height this closely
NO_TEXT = 20         # a sheet with fewer characters of text than this has no text for code to look in
PRINTED, ASSUMED, MISSING = "printed", "assumed", "missing"
_NUM = re.compile(r"(?<![\d.,])[-+]?\d+(?:[.,]\d+)?(?![\d.,]*\d)")


def numbers(text: str) -> set[str]:
    """Every whole number in a text, as written but without sign, thousands comma or spaces: '2,750' -> '2750',
    '+10.250' -> '10.250'. A number is whole: '750' is not found inside '2750'."""
    out = set()
    for m in _NUM.finditer(text or ""):
        out.add(norm(m.group(0)))
    return out


def norm(s: str) -> str | None:
    """A printed number as code compares it: digits and one decimal point, or None when there is no number."""
    m = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", str(s))
    if not m:
        return None
    t = m.group(0).lstrip("+-")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):          # 2,750 or 1,234.5: thousands commas
        t = t.replace(",", "")
    return t.replace(",", ".")


def mm(s: str) -> float | None:
    """A printed dimension or level in mm, with its sign: a number with a decimal point is metres (10.250, -0.45),
    else mm. A level below the datum is printed with a minus (also the typographic one) and stays negative, so the
    difference of two levels is right across zero. `norm` drops the sign only to look the digits up in the text."""
    t = norm(s)
    if t is None:
        return None
    v = float(t) * 1000 if "." in t else float(t)
    return -v if re.search(r"[-\u2212\u2013]\s*\d", str(s)) else v


def confirm(h: dict, texts: dict[str, str]) -> dict:
    """One height as the AI gave it, checked. `texts` is {sheet id: that sheet's own text}. Returns dict(height_mm,
    basis, why, sheet): basis PRINTED (height from the printed numbers), ASSUMED (the AI's reading) or MISSING."""
    read, hm, p = h.get("read"), h.get("height_mm"), h.get("printed")
    ok_h = isinstance(hm, (int, float)) and not isinstance(hm, bool) and hm > 0
    sheet = p.get("sheet") if isinstance(p, dict) else None
    if read == "not shown" or not ok_h:
        return dict(height_mm=None, basis=MISSING, why="no sheet shows this height", sheet=None)
    if read not in ("printed dimension", "printed levels") or not isinstance(p, dict) or not p.get("texts"):
        return dict(height_mm=float(hm), basis=ASSUMED, why="nothing printed: scaled or judged by the AI", sheet=sheet)
    vals = [mm(t) for t in p["texts"]]
    if any(v is None for v in vals) or (read == "printed levels" and len(vals) != 2):
        return dict(height_mm=float(hm), basis=ASSUMED, why="the pointed text is not a number, or not two levels", sheet=sheet)
    got = abs(vals[1] - vals[0]) if read == "printed levels" else sum(abs(v) for v in vals)
    if abs(got - hm) > TOL:
        return dict(height_mm=float(hm), basis=ASSUMED, sheet=sheet,
                    why=f"the pointed numbers give {got:.0f} mm, not the {hm:.0f} mm read")
    text = texts.get(sheet)
    if text is None:
        return dict(height_mm=float(hm), basis=ASSUMED, why=f"sheet {sheet} is not one of the sheets given", sheet=sheet)
    if len(text.strip()) < NO_TEXT:
        return dict(height_mm=float(hm), basis=ASSUMED, sheet=sheet,
                    why="printed, read by the AI: the sheet has no text for code to check (scan or outlined lettering)")
    have = numbers(text)
    lost = [t for t in p["texts"] if norm(t) not in have]
    if lost:
        return dict(height_mm=float(hm), basis=ASSUMED, sheet=sheet,
                    why=f"printed number not found in the sheet's text: {', '.join(map(str, lost))}")
    return dict(height_mm=float(got), basis=PRINTED, why=f"{read}: {' , '.join(map(str, p['texts']))}", sheet=sheet)


def parts_for_model(saved: list[dict], answer: dict, texts: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """The saved parts with the new heights. `saved`: the earlier reading's parts (id, name, where; their old
    heights are dropped, never used as a stand-in). `answer`: the AI's answer. Returns (parts, rows): `parts` in the
    shape heights.py takes (a storey's height is in only when it is PRINTED or ASSUMED; the stack stops at the first
    MISSING storey, since a storey above an unknown one has no known foot; `missing_above` says how many storeys
    were left off above the last known one, so storeys.py can say that upper wall is not measured); `rows` one per part and storey for the
    heights table: part, name, storey, height_mm, basis, why, sheet, used."""
    by = {p.get("id"): p for p in answer.get("parts", []) if isinstance(p, dict)}
    parts, rows = [], []
    for sp in saved:
        pid = sp.get("id")
        hs, stopped = [], False
        new = by.get(pid, {}).get("heights") or []
        if not new:
            rows.append(dict(part=pid, name=sp.get("name"), storey="ground", height_mm=None, basis=MISSING,
                             why="the part is on no sheet, or has no height in the answer", sheet=None, used=False))
        for h in new:
            c = confirm(h, texts)
            used = c["basis"] != MISSING and not stopped
            if c["basis"] == MISSING:
                stopped = True
            rows.append(dict(part=pid, name=sp.get("name"), storey=h.get("storey"), used=used, **c))
            if used:
                lv = h.get("floor_level_mm")
                hs.append(dict(storey=h.get("storey"), height_mm=c["height_mm"], to=h.get("to"),
                               floor_level_mm=lv if isinstance(lv, (int, float)) and not isinstance(lv, bool) else None,
                               source="printed dimension" if c["basis"] == PRINTED else "judged",
                               judgement=c["basis"] != PRINTED))
        lost = sum(1 for r in rows if r["part"] == pid and not r["used"]) if new else 0
        parts.append({**{k: v for k, v in sp.items() if k not in ("heights", "missing_above")}, "heights": hs,
                      "missing_above": lost if hs else 0})
    return parts, rows


def tally(rows: list[dict]) -> dict:
    """How many storey heights are printed, assumed and missing; the assumed ones split by reason kind."""
    out = {PRINTED: 0, ASSUMED: 0, MISSING: 0, "assumed_printed_unchecked": 0, "assumed_judged": 0}
    for r in rows:
        out[r["basis"]] += 1
        if r["basis"] == ASSUMED:
            out["assumed_judged" if r["why"].startswith("nothing printed") else "assumed_printed_unchecked"] += 1
    return out
