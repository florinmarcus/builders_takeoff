"""The prompt bench's symbols unit (W1.62; design: architecture/design/prompt-bench.md, ADR 0080): the scan stage's
symbols call (extract/symbols.py) on one services sheet drawn by code, with known counts. No firm data.

```
SPEC (rooms, symbols, legend) ─► draw(pdf)  (pymupdf, --live only) ─► extract.pages.render at 300 dpi
                                                                        │
                       claude -p in the page folder, symbols prompt  ◄──┘   (as extract.symbols.count_page)
                                                                        │
       record: tests/fixtures/prompt-bench/symbols.v1/symbols/T-PS01.run-1.json (prompt + drawing sha256)
                                                                        │
TRUTH per kind ──────────────────────────────► score: band per kind, invented kinds, a kind split in two
```

Case C2 (F-007's losses, as a synthetic sheet): a two storey house, each floor 8 x 6 m with 4 rooms, one wet room a
floor with an extract fan. The key is a 2-column table with the swatch LEFT of its words; the fan isolator is a dot
with a bar (beside a one-way switch's dot, as on the real sheet), and the key holds a duplicate-meaning pair
("internal wall light" / "internal wall mounted light") on the same swatch: the wall lights are 4, one kind.
"""
from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path

JOB = "T-PS01"
KINDS = ("one_way", "two_way", "isolator", "shaver", "fan", "wall_light")
MM_PER_M = 20.0                                   # 1:50
A3_MM = (420.0, 297.0)
PLANS = {"GROUND FLOOR": (20.0, 40.0), "FIRST FLOOR": (225.0, 40.0)}    # plan origins on the sheet, mm
W, D = 8.0, 6.0                                   # each floor, m

# rooms per floor: name, (x0, y0, x1, y1) m from the plan's top left
ROOMS = {"GROUND FLOOR": (("LIVING", (0, 0, 4.5, 3.5)), ("KITCHEN", (4.5, 0, 8, 3.5)), ("HALL", (0, 3.5, 4.5, 6)),
                          ("WC", (4.5, 3.5, 8, 6))),
         "FIRST FLOOR": (("BEDROOM 1", (0, 0, 4.5, 3.5)), ("BEDROOM 2", (4.5, 0, 8, 3.5)), ("LANDING", (0, 3.5, 4.5, 6)),
                         ("BATHROOM", (4.5, 3.5, 8, 6)))}
# symbols: floor, kind, (x, y) m; a wall light's stalk runs to the wall side given
SYMBOLS = (
    ("GROUND FLOOR", "one_way", (0.45, 3.2)), ("GROUND FLOOR", "wall_light", (0.3, 1.2)),
    ("GROUND FLOOR", "wall_light", (0.3, 2.4)), ("GROUND FLOOR", "one_way", (4.85, 3.2)),
    ("GROUND FLOOR", "two_way", (0.45, 3.85)), ("GROUND FLOOR", "two_way", (4.1, 5.65)),
    ("GROUND FLOOR", "one_way", (4.8, 4.05)), ("GROUND FLOOR", "isolator", (4.8, 4.4)),
    ("GROUND FLOOR", "shaver", (7.6, 4.9)), ("GROUND FLOOR", "fan", (7.1, 5.55)),
    ("FIRST FLOOR", "one_way", (0.45, 3.2)), ("FIRST FLOOR", "wall_light", (0.3, 1.75)),
    ("FIRST FLOOR", "one_way", (4.85, 3.2)), ("FIRST FLOOR", "wall_light", (7.7, 1.75)),
    ("FIRST FLOOR", "two_way", (0.45, 3.85)), ("FIRST FLOOR", "two_way", (4.1, 5.65)),
    ("FIRST FLOOR", "one_way", (4.8, 4.05)), ("FIRST FLOOR", "isolator", (4.8, 4.4)),
    ("FIRST FLOOR", "shaver", (7.6, 4.9)), ("FIRST FLOOR", "fan", (7.1, 5.55)))
# the key: (column, kind, words); the same swatch twice for the wall lights
LEGEND = ((0, "one_way", "1-way light switch"), (0, "two_way", "2-way light switch"),
          (0, "isolator", "Fan isolator switch"), (0, "shaver", "Shaver socket"),
          (1, "fan", "Extract fan"), (1, "wall_light", "Internal wall light"),
          (1, "wall_light", "Internal wall mounted light"))
DOORS = {"GROUND FLOOR": ((4.5, 4.6, 5.4),), "FIRST FLOOR": ((4.5, 4.6, 5.4),)}    # (x of the wall, y0, y1) m

TRUTH = {k: sum(1 for _, kind, _ in SYMBOLS if kind == k) for k in KINDS}


def room_of(floor: str, x: float, y: float) -> str:
    return next(n for n, (x0, y0, x1, y1) in ROOMS[floor] if x0 <= x <= x1 and y0 <= y <= y1)


ROOM_TRUTH = {}
for _f, _k, (_x, _y) in SYMBOLS:
    _r = ROOM_TRUTH.setdefault(room_of(_f, _x, _y), {})
    _r[_k] = _r.get(_k, 0) + 1


# ---------- the drawing ----------

def draw(path: Path) -> Path:
    """The services sheet as a vector PDF (A3, 1:50), written to `path` (a temp folder: the gate blocks .pdf)."""
    import pymupdf
    pt = 72 / 25.4
    doc = pymupdf.open()
    page = doc.new_page(width=A3_MM[0] * pt, height=A3_MM[1] * pt)
    P = lambda x, y: pymupdf.Point(x * pt, y * pt)                       # noqa: E731

    def text(x, y, s, size=9):
        page.insert_text(P(x, y), s, fontsize=size, fontname="helv")

    def symbol(kind, x, y, wall=None):
        r = 1.3
        if kind in ("one_way", "two_way", "isolator"):
            page.draw_circle(P(x, y), r * pt, color=(0, 0, 0), fill=(0, 0, 0))
            if kind == "two_way":
                text(x + 1.6, y - 1.0, "2", 7)
            if kind == "isolator":
                page.draw_line(P(x - 2.2, y - 2.3), P(x + 2.2, y - 2.3), color=(0, 0, 0), width=1.6)
        elif kind == "shaver":
            page.draw_rect(pymupdf.Rect(P(x - 2.2, y - 1.6), P(x + 2.2, y + 1.6)), color=(0, 0, 0), width=0.8)
            text(x - 1.2, y + 1.0, "S", 6)
        elif kind == "fan":
            page.draw_circle(P(x, y), 2.6 * pt, color=(0, 0, 0), width=0.8)
            text(x - 1.0, y + 1.1, "F", 7)
        elif kind == "wall_light":
            page.draw_circle(P(x, y), 1.9 * pt, color=(0, 0, 0), width=0.8)
            k = 1.9 * 0.707
            page.draw_line(P(x - k, y - k), P(x + k, y + k), color=(0, 0, 0), width=0.6)
            page.draw_line(P(x - k, y + k), P(x + k, y - k), color=(0, 0, 0), width=0.6)
            if wall is not None:
                page.draw_line(P(wall, y), P(x - 1.9 if wall < x else x + 1.9, y), color=(0, 0, 0), width=0.8)

    text(20, 20, "ELECTRICAL LAYOUT  -  GROUND AND FIRST FLOOR PLANS  -  SCALE 1:50 AT A3", 12)
    text(20, 27, "Drawing E-01  rev A.  Do not scale; all positions indicative.", 8)
    for floor, (ox, oy) in PLANS.items():
        m = lambda x, y: (ox + x * MM_PER_M, oy + y * MM_PER_M)          # noqa: E731
        text(ox, oy - 4, f"{floor} PLAN", 10)
        x0, y0 = m(0, 0)
        x1, y1 = m(W, D)
        page.draw_rect(pymupdf.Rect(P(x0, y0), P(x1, y1)), color=(0, 0, 0), width=2.5)
        for name, (a, b, c, d) in ROOMS[floor]:
            for (u, v), (s_, t_) in (((a, b), (c, b)), ((c, b), (c, d)), ((c, d), (a, d)), ((a, d), (a, b))):
                page.draw_line(P(*m(u, v)), P(*m(s_, t_)), color=(0, 0, 0), width=1.2)
            cx, cy = m((a + c) / 2, (b + d) / 2)
            text(cx - len(name) * 1.6, cy, name, 9)
        for wx, wy0, wy1 in DOORS[floor]:
            gx, gy0 = m(wx, wy0)
            _, gy1 = m(wx, wy1)
            page.draw_rect(pymupdf.Rect(P(gx - 1.0, gy0), P(gx + 1.0, gy1)), color=(1, 1, 1), fill=(1, 1, 1))
            page.draw_line(P(gx, gy0), P(gx + (gy1 - gy0), gy0), color=(0, 0, 0), width=0.6)
        for f, kind, (x, y) in SYMBOLS:
            if f != floor:
                continue
            sx, sy = m(x, y)
            wall = None
            if kind == "wall_light":
                wall = m(0, 0)[0] if x < W / 2 else m(W, 0)[0]
            symbol(kind, sx, sy, wall)
    # the key: 2 columns, the swatch LEFT of its words
    lx, ly, cw, rh = 20.0, 190.0, 185.0, 11.0
    text(lx, ly - 4, "LEGEND", 11)
    rows = max(sum(1 for c, _, _ in LEGEND if c == col) for col in (0, 1))
    page.draw_rect(pymupdf.Rect(P(lx, ly), P(lx + 2 * cw, ly + rows * rh)), color=(0, 0, 0), width=0.8)
    page.draw_line(P(lx + cw, ly), P(lx + cw, ly + rows * rh), color=(0, 0, 0), width=0.8)
    for col in (0, 1):
        for i, (_, kind, words) in enumerate([r for r in LEGEND if r[0] == col]):
            x, y = lx + col * cw, ly + i * rh
            if i:
                page.draw_line(P(x, y), P(x + cw, y), color=(0, 0, 0), width=0.4)
            symbol(kind, x + 10, y + rh / 2, (x + 6) if kind == "wall_light" else None)
            text(x + 20, y + rh / 2 + 1.5, words, 9)
    page.draw_rect(pymupdf.Rect(P(300, 255), P(410, 290)), color=(0, 0, 0), width=0.8)
    text(303, 265, "BENCH HOUSE T-PS01", 9)
    text(303, 273, "Electrical layout E-01", 9)
    doc.save(str(path))
    doc.close()
    return Path(path)


def fingerprint() -> str:
    """The drawing's sha256: its code and its numbers (a change to either is a new drawing: record again)."""
    src = inspect.getsource(draw) + json.dumps([ROOMS, SYMBOLS, LEGEND, DOORS, PLANS], sort_keys=True)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


# ---------- the score ----------

def kind_of(text: str) -> str | None:
    """A legend name or meaning as one of the known kinds, by its words (None: no kind of this sheet)."""
    t = str(text or "").lower().replace("-", " ")
    if "isolat" in t:
        return "isolator"
    if "shaver" in t:
        return "shaver"
    if "2 way" in t or "two way" in t:
        return "two_way"
    if "wall" in t and ("light" in t or "lamp" in t or "luminaire" in t):
        return "wall_light"
    if "fan" in t:
        return "fan"
    if "1 way" in t or "one way" in t or "switch" in t:
        return "one_way"
    return None


def counts_by_kind(answer: dict) -> tuple[dict[str, int], dict[str, list[str]], dict[str, int]]:
    """(count per kind, the answer's symbol names per kind, counts on names of no kind) from the rooms' counts (code
    sums the rooms, as extract.symbols does); a name is read with its legend meaning."""
    from extract.symbols import sums
    meaning = {str(x.get("symbol")): str(x.get("meaning") or "") for x in answer.get("legend") or []
               if isinstance(x, dict)}
    by, names, other = {k: 0 for k in KINDS}, {k: [] for k in KINDS}, {}
    for name, n in sums(answer).items():
        k = kind_of(name) or kind_of(meaning.get(name, ""))
        if k is None:
            other[name] = n
            continue
        by[k] += n
        if n:
            names[k].append(name)
    return by, names, other


def score(record: dict) -> dict:
    """Band per kind (by number, ADR 0074); invented = counts on a name of no kind on this sheet; `split`: a kind
    counted under two names (the wall light pair counted twice)."""
    from evals.judge_flow import band_of
    from extract.llm import first_json
    ans = first_json(record.get("answer") or "") if record.get("answer") else None
    ans = ans if isinstance(ans, dict) else {}
    by, names, other = counts_by_kind(ans)
    items = []
    for k in KINDS:
        ours = by[k] if ans else None
        items.append({"key": [k], "expect": "figure", "truth": TRUTH[k], "ours": ours,
                      "outcome": "not_found" if not ours else band_of(ours, TRUTH[k]),
                      "case": "C2", "case_ok": ours == TRUTH[k] and len(names[k]) <= 1})
    return {"house": JOB, "call": "symbols", "failed": not ans, "items": items,
            "invented": [{"name": n, "count": c} for n, c in other.items() if c],
            "split": {k: v for k, v in names.items() if len(v) > 1}, "extra_rows": 0,
            "questions": len(ans.get("unsure") or [])}


# ---------- the call ----------

def prompt_sha(prompt: Path) -> str:
    return hashlib.sha256((Path(prompt).read_text(encoding="utf-8") + "\n" + fingerprint()).encode("utf-8")).hexdigest()


def run_live(prompt: Path, model: str, budget: float, timeout: float) -> dict:
    """Draw, render at the symbols call's dpi, ask claude -p in the page folder, as extract.symbols.count_page."""
    import shutil
    import subprocess
    import tempfile
    import time
    from extract import pages as P
    from extract.symbols import SYMBOL_DPI
    from extract.transcribe import command
    with tempfile.TemporaryDirectory() as tmp:
        pdf = draw(Path(tmp) / f"{JOB}.pdf")
        folder = Path(tmp) / "page"
        P.render(pdf, 1, folder, dpi=SYMBOL_DPI)
        t0 = time.monotonic()
        p = subprocess.run(command(shutil.which("claude"), model, budget), cwd=folder,
                           input=Path(prompt).read_text(encoding="utf-8"), capture_output=True, text=True,
                           encoding="utf-8", timeout=timeout)
    try:
        res = json.loads(p.stdout)
    except json.JSONDecodeError:
        res = {}
    text = str(res.get("result") or "")
    return {"schema": "prompt-bench.v1", "call": "symbols", "house": JOB, "prompt": Path(prompt).name,
            "prompt_sha256": prompt_sha(prompt), "model": model, "answer": text or None,
            "error": None if text else (p.stderr or "no answer")[:2000],
            "turns": [{"attempt": 0, "cost_usd": res.get("total_cost_usd") or 0.0,
                       "seconds": round(time.monotonic() - t0, 1)}],
            "cost_usd": round(res.get("total_cost_usd") or 0.0, 4), "seconds": round(time.monotonic() - t0, 1)}
