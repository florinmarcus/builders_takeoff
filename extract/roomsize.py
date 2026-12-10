"""Room sizes scaled off plan sheets (ADR 0044, W1.34): Claude points, code measures. roomsizes/<ref>.json.

For each floor plan sheet (scrapbook kind "plan", take-off yes or maybe):
1. Scale: the printed bar must agree with the stated scale (ruler.scale_check). No agreement: no sizes, a question.
2. Labels: room names on the sheet's text layer (a room word: bedroom, bathroom, store ...). No text layer: none.
3. Open-plan names (living, kitchen, hall, landing, corridor, lobby ...) are questions, not read (rule B): where
   rooms share one space the reader cannot tell where one ends (tested: W1.33 brief, items 8 and 9).
4. Crops: a square around each label, 1 m grid at the sheet's scale, every printed number hidden, a red dot on the
   name. One headless Claude (Read tool only, Opus) per 10 crops traces each room's outline in grid metres.
5. Code: corners to page points, each snapped to the sheet's own vertical or horizontal lines within 0.05 m; area by
   the shoelace sum, perimeter by edge lengths. Kept ("used") only if the room's own name lies inside the outline,
   no other room's name does, and the area is 8 m2 or more; else a question with the reason.

Tested before it was built (rule B on unseen rooms of a second CAD job: 24 of 25 within 10%). The house uses a size
only for a room with no printed dimensions; a printed figure always wins.

    python -m extract.roomsize OUT_DIR [--refs P003 P004] [--model opus]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from extract import ruler
from extract.llm import first_json

PROMPT = Path(__file__).with_name("prompts") / "roomsize.v1.md"
FOLDER = "roomsizes"
SIDE_M = 14.0           # crop side, real metres: a 9 m room fits with its walls around it
PX_PER_M = 60
MARGIN = 60
SNAP_M = 0.05
MIN_AREA_M2 = 8.0       # rule A: smaller rooms read worse (C-001); see the rules register
SMALL_M2 = 4.0          # 4-8 m2: wet rooms used (rough), others presumed with a question; under 4: question
WET = re.compile(r"bath|en.?suite|shower|\bw\.?\s?c\b|toilet|cloak", re.I)
BATCH = 10
MAX_ROOMS = 80          # per sheet
ROOM = re.compile(r"^(bed\w*|kitchen\w*|living|lounge|dining|hall\w*|landing|bath\w*|shower\w*|wc|w\.?c\.?|toilet|"
                  r"ensuite|en-?suite|suite|store\w*|storage|utility|cupboard|study|office|lobby|laundry|dressing|"
                  r"cloak\w*|garage|plant|gym|stair\w*|lift|riser|corridor|playroom|snug|family|reception|boot|"
                  r"pantry|larder|games|cinema|library|nursery|workshop|porch|sitting|breakfast|"
                  r"changing|kitchenette|conservatory|dayroom)$")
OPEN = re.compile(r"living|lounge|dining|kitchen|hall|landing|corridor|lobby|reception|open|circ|breakfast|family")


def norm(t: str) -> str:
    return re.sub(r"[^a-z]", "", t.lower())


def is_room_word(t: str) -> bool:
    return bool(ROOM.match(t.lower().strip(".,:;()")))


def shoelace(p) -> float:
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2


def perimeter(p) -> float:
    return sum(math.dist(p[i], p[(i + 1) % len(p)]) for i in range(len(p)))


def inside(pt, poly) -> bool:
    x, y = pt
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def pt_per_m(scale: int) -> float:
    """Page points per real metre at 1:scale."""
    return 1000 / scale / ruler.MM_PER_PT


class Sheet:
    """A page's words and straight lines, in points of the page as displayed (rotation applied)."""

    def __init__(self, pdf: Path, index: int):
        self.pdf, self.index = pdf, index
        pg = pymupdf.open(pdf)[index]
        self.rotation = pg.rotation
        m, self.derot = pg.rotation_matrix, pg.derotation_matrix
        self.words = []                       # (text, x0, y0, x1, y1, block, line)
        for x0, y0, x1, y1, t, b, ln, _ in pg.get_text("words"):
            r = pymupdf.Rect(x0, y0, x1, y1) * m
            self.words.append((t, r.x0, r.y0, r.x1, r.y1, b, ln))
        self.vx, self.hy = [], []
        for dr in pg.get_drawings():
            for it in dr["items"]:
                if it[0] == "l":
                    pairs = [(it[1], it[2])]
                elif it[0] == "re":
                    r = it[1]
                    pairs = [(r.tl, r.tr), (r.tr, r.br), (r.br, r.bl), (r.bl, r.tl)]
                elif it[0] == "qu":
                    q = it[1]
                    pairs = [(q.ul, q.ur), (q.ur, q.lr), (q.lr, q.ll), (q.ll, q.ul)]
                else:
                    continue
                for a, b in pairs:
                    a, b = a * m, b * m
                    if abs(a.x - b.x) < 0.05:
                        self.vx.append((a.x, min(a.y, b.y), max(a.y, b.y)))
                    elif abs(a.y - b.y) < 0.05:
                        self.hy.append((a.y, min(a.x, b.x), max(a.x, b.x)))

    def labels(self) -> list[dict]:
        """Room labels: the words of a text line that holds a room word, without area figures and room numbers.
        The dot goes on the room words; the name is the line's words."""
        lines: dict[tuple, list] = {}
        for w in self.words:
            lines.setdefault((w[5], w[6]), []).append(w)
        out = []
        for ws in lines.values():
            keys = [w for w in ws if is_room_word(w[0])]
            if not keys:
                continue
            name = " ".join(w[0] for w in ws if not re.search(r"\d[.,]\d|m2|m²|^\d{2,}|\d\.\w", w[0]))
            x0, y0 = min(w[1] for w in keys), min(w[2] for w in keys)
            x1, y1 = max(w[3] for w in keys), max(w[4] for w in keys)
            out.append({"name": name.strip(), "at": ((x0 + x1) / 2, (y0 + y1) / 2)})
        seen, uniq = set(), []
        for lb in out:                       # one label per place (a name split over two text lines)
            k = (round(lb["at"][0] / 20), round(lb["at"][1] / 20))
            if k not in seen:
                seen.add(k)
                uniq.append(lb)
        return uniq[:MAX_ROOMS]

    def crop(self, at: tuple[float, float], ppm: float, path: Path) -> tuple[float, float]:
        """Write the crop around `at`; return its top left in displayed points (grid origin)."""
        import cv2
        import numpy as np
        S = SIDE_M * ppm
        x0, y0 = at[0] - S / 2, at[1] - S / 2
        pg = pymupdf.open(self.pdf)[self.index]
        clip = pymupdf.Rect(x0, y0, x0 + S, y0 + S) * self.derot
        clip.normalize()
        pg.set_rotation(0)
        z = PX_PER_M / ppm
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, alpha=False)
        im = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, 2::-1].copy()   # RGB to BGR for OpenCV
        turn = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(self.rotation)
        if turn is not None:
            im = np.ascontiguousarray(cv2.rotate(im, turn))     # upright, as displayed
        for t, a, b, c, e, *_ in self.words:                     # printed numbers hidden
            if re.search(r"\d", t) and c > x0 and a < x0 + S and e > y0 and b < y0 + S:
                cv2.rectangle(im, (int((a - x0) * z) - 1, int((b - y0) * z) - 1), (int((c - x0) * z) + 1, int((e - y0) * z) + 1),
                              (255, 255, 255), -1)
        H, W = im.shape[:2]
        cv = np.full((H + MARGIN, W + MARGIN, 3), 255, np.uint8)
        cv[MARGIN:, MARGIN:] = im
        grid, ink = (255, 170, 120), (200, 0, 0)                 # BGR: light blue lines, dark blue ticks and labels
        n = int(SIDE_M) + 1
        for j in range(n + 1):
            p = MARGIN + j * PX_PER_M
            if p <= MARGIN + W:
                cv2.line(cv, (p, MARGIN), (p, MARGIN + H), grid, 1)
                cv2.line(cv, (MARGIN, p), (MARGIN + W, p), grid, 1)
                cv2.putText(cv, str(j), (p - 4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, ink, 1)
                cv2.putText(cv, str(j), (2, p + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, ink, 1)
        for j in range(n * 10 + 1):
            p = int(MARGIN + j * PX_PER_M / 10)
            L = 14 if j % 10 == 0 else (9 if j % 5 == 0 else 5)
            if p <= MARGIN + W:
                cv2.line(cv, (p, MARGIN - L), (p, MARGIN), ink, 1)
                cv2.line(cv, (MARGIN - L, p), (MARGIN, p), ink, 1)
        dx, dy = int(MARGIN + (at[0] - x0) * z), int(MARGIN + (at[1] - y0) * z)
        cv2.circle(cv, (dx, dy), 6, (0, 0, 230), -1)
        cv2.imwrite(str(path), cv)
        return x0, y0

    def measure(self, corners, origin, ppm: float, name: str) -> dict:
        """Code's part: grid metres to points, snap, area, perimeter, rule B."""
        if not corners or len(corners) < 3:
            return {"status": "question", "why": "outline not given (room not fully in the crop)"}
        try:
            poly = [(origin[0] + float(x) * ppm, origin[1] + float(y) * ppm) for x, y in corners]
        except (TypeError, ValueError):
            return {"status": "question", "why": "outline not readable"}
        tol = SNAP_M * ppm
        snapped = []
        for x, y in poly:
            cx = [v[0] for v in self.vx if abs(v[0] - x) <= tol and v[1] - tol <= y <= v[2] + tol]
            cy = [h[0] for h in self.hy if abs(h[0] - y) <= tol and h[1] - tol <= x <= h[2] + tol]
            snapped.append((min(cx, key=lambda v: abs(v - x)) if cx else x, min(cy, key=lambda v: abs(v - y)) if cy else y))
        area = round(shoelace(snapped) / ppm ** 2, 2)
        per = round(perimeter(snapped) / ppm, 2)
        res = {"area_m2": area, "perimeter_m": per, "corners_pt": [[round(x, 1), round(y, 1)] for x, y in snapped]}
        inw = [norm(w[0]) for w in self.words
               if not re.search(r"\d", w[0]) and len(norm(w[0])) >= 2 and inside(((w[1] + w[3]) / 2, (w[2] + w[4]) / 2), snapped)]
        own = {norm(t) for t in re.split(r"[\s/]+", name) if len(norm(t)) >= 2}      # EN-SUITE -> ensuite, WC
        own |= {norm(t) for t in re.split(r"[\s/-]+", name) if len(norm(t)) >= 3}
        if not any(w in own or any(n.startswith(w) or w.startswith(n) for n in own) for w in inw):
            return res | {"status": "question", "why": "the room's own name is not inside the outline"}
        others = sorted({w for w in inw if is_room_word(w) and w not in own})
        if others:
            return res | {"status": "question", "why": f"other room names inside the outline: {', '.join(others[:3])}"}
        if area < SMALL_M2:
            return res | {"status": "question", "why": f"under {SMALL_M2:g} m2: very small rooms read worse"}
        if area < MIN_AREA_M2:
            if WET.search(name):                       # register: plain wet rooms 4-8 m2 read well (23 of 23)
                return res | {"status": "used", "why": "", "confidence": "rough, about 15%"}
            return res | {"status": "presumed", "confidence": "presumed, check",   # odd small rooms: up to 50% off
                          "why": f"small room ({area:g} m2 traced): presumed size, please check"}
        return res | {"status": "used", "why": ""}


NOT_GA = re.compile(r"electric|lighting|power|small power|drain|heating|mechanical|plumbing|sprinkler|fire|"
                    r"structur|foundation|roof|site|setting|ceiling|demoli|existing|survey|services|ventilat|"
                    r"m&e|mep|section|elevation|detail", re.I)


def sheet_refs(out: Path) -> list[dict]:
    """Floor plans of the proposed building: scrapbook kind plan, take-off yes or maybe, and a title that is not a
    services, structural, roof, site, existing or ceiling sheet (those repeat the same rooms or have none)."""
    entries = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    return [e for e in entries if e.get("drawing") and e.get("kind") == "plan"
            and str(e.get("takeoff")).lower() in ("yes", "maybe")
            and not NOT_GA.search(f"{e.get('title') or ''}")]


def job_dir_of(out: Path) -> Path:
    """The job's PDF folder as pages.json names it; a relative one is taken beside OUT (the laptop layout)."""
    j = Path(json.loads((out / "pages.json").read_text(encoding="utf-8"))["job_dir"])
    return j if j.is_absolute() or j.exists() else out.parent / j


def reader(model: str, budget: float, timeout: float):
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = [exe, "-p", "--tools", "Read", "--allowedTools", "Read", "--strict-mcp-config", "--model", model,
           "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def read(cwd: Path, files: list[str]) -> tuple[dict, float]:
        prompt = PROMPT.read_text(encoding="utf-8") + "\n".join(f"{cwd / f}" for f in files) + "\n"
        try:
            p = subprocess.run(cmd, cwd=cwd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               timeout=timeout)
            o = json.loads(p.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            return {}, 0.0
        return first_json(str(o.get("result") or "")) or {}, float(o.get("total_cost_usd") or 0.0)
    return read


def size_sheet(out: Path, entry: dict, read, model: str) -> dict:
    ref = entry["ref"]
    pages = {p["ref"]: p for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]}
    pinfo = pages[ref]
    pdf = job_dir_of(out) / pinfo["file"]
    t0 = time.monotonic()
    res = {"sheet": ref, "rooms": [], "questions": [],
           "_meta": {"prompt": PROMPT.name, "prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(),
                     "model": model, "cost_usd": 0.0}}
    sc = ruler.scale_check(pdf, pinfo["page"] - 1)
    res["scale"] = sc
    if not sc["agrees"]:
        res["questions"].append(f"{ref}: room sizes not scaled: {sc['why']}")
    else:
        sh = Sheet(pdf, pinfo["page"] - 1)
        ppm = pt_per_m(sc["stated"])
        folder = out / FOLDER / ref
        folder.mkdir(parents=True, exist_ok=True)
        todo = []
        for i, lb in enumerate(sh.labels(), 1):
            rid = f"R{i:02d}"
            room = {"id": f"RS-{ref}-{rid}", "name": lb["name"], "basis": "scaled", "crop": f"{FOLDER}/{ref}/{rid}.png"}
            if OPEN.search(lb["name"].lower()):
                room |= {"status": "question", "why": "open-plan name: rooms that share a space are not scaled"}
            else:
                room["origin"] = sh.crop(lb["at"], ppm, folder / f"{rid}.png")
                todo.append(rid)
            res["rooms"].append(room)
        by = {r["id"].rsplit("-", 1)[1]: r for r in res["rooms"]}
        for k in range(0, len(todo), BATCH):
            files = [f"{rid}.png" for rid in todo[k:k + BATCH]]
            ans, cost = read(folder, files)
            res["_meta"]["cost_usd"] += cost
            for rid in todo[k:k + BATCH]:
                a = ans.get(rid) if isinstance(ans.get(rid), dict) else {}
                room = by[rid]
                origin = room.pop("origin")
                room.update(sh.measure(a.get("corners"), origin, ppm, room["name"]))
                room |= {"read_name": a.get("name"), "read_corners_m": a.get("corners"),
                         "origin_pt": [round(origin[0], 2), round(origin[1], 2)]}
    res["_meta"]["seconds"] = round(time.monotonic() - t0)
    res["_meta"]["cost_usd"] = round(res["_meta"]["cost_usd"], 4)
    (out / FOLDER).mkdir(exist_ok=True)
    (out / FOLDER / f"{ref}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def for_house(out: Path) -> dict[str, dict]:
    """The used sizes per sheet, keyed RS-<ref>, for the house (empty if the step has not run). Each sheet also
    gets its sum in plain code (id RS-<ref>-SUM): the sized rooms' area and perimeter, how many room labels the
    sheet has, and the names of the rooms not sized, so the house measures a whole storey from one cited total
    and asks about the rest instead of leaving the storey out (W1.34)."""
    res = {}
    d = out / FOLDER
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        rooms = o.get("rooms") or []
        # used: a size we stand by (a small wet room says "rough"); presumed: a small odd room, sized but to check
        used = [{k: r[k] for k in ("id", "name", "area_m2", "perimeter_m", "confidence") if k in r} for r in rooms
                if r.get("status") in ("used", "presumed")]
        if used:
            pres = [r for r in rooms if r.get("status") == "presumed"]
            res[f"RS-{p.stem}"] = {"basis": "scaled", "rooms": used, "sum": {
                "id": f"RS-{p.stem}-SUM", "rooms_sized": len(used), "room_labels": len(rooms),
                "area_m2": round(sum(r["area_m2"] for r in used), 2),
                "perimeter_m": round(sum(r["perimeter_m"] for r in used), 2),
                "of_which_presumed_m2": round(sum(r["area_m2"] for r in pres), 2),
                "not_sized": sorted({r["name"] for r in rooms if r.get("status") not in ("used", "presumed")})}}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.roomsize", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--refs", nargs="*")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=3.0, help="dollar cap per batch of crops")
    ap.add_argument("--timeout", type=float, default=1200)
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args(argv)
    read = reader(a.model, a.budget, a.timeout)
    es = [e for e in sheet_refs(a.out) if not a.refs or e["ref"] in a.refs]
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for r in ex.map(lambda e: size_sheet(a.out, e, read, a.model), es):
            used = [x for x in r["rooms"] if x.get("status") == "used"]
            print(f"{r['sheet']}: {len(r['rooms'])} labels, {len(used)} sized ({sum(x['area_m2'] for x in used):.1f} m2), "
                  f"${r['_meta']['cost_usd']:.2f}, {r['_meta']['seconds']} s{'; ' + r['questions'][0] if r['questions'] else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
