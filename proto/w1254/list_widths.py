"""Scratch (W1.264): one fresh AI session lists the printed door widths of one floor, blind; code turns its places to the page and freezes the list.

    python proto/w1254/list_widths.py cut FLOORS.json OUT_DIR
    python proto/w1254/list_widths.py ask FLOORS.json OUT_DIR
    python proto/w1254/list_widths.py freeze FLOORS.json OUT_DIR

A counting tool, no part of the reader: it sees the sheets only, never our code's output or the count of doors. FLOORS.json: {plan id: {"plan":
[pdf, page index, storey], "box": [x0, y0, x1, y1], "dpi": n, "tags": [pdf, ...], "schedules": [[pdf, page index, box or null], ...]}}; a box is in
fractions of the page as displayed. `cut` writes OUT_DIR/pics/ID/*.png and OUT_DIR/ID.map.json: the box each close-up really covers. `ask` runs one
session a floor (prompts/list_widths.v1.md), once; an answer refused is asked once more, unchanged; refused again, the floor has no list. A floor with no
schedule is not asked. `freeze` writes OUT_DIR/frozen/ID.json and SHA256SUMS, read-only,
which proto/w1254/score.py reads: each door's `where` (close-up, x, y) becomes `centre`, a fraction of the page.
A floor with no list gets an empty one that says why, so the scorer still counts its doors.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

PROMPT = Path(__file__).parent / "prompts" / "list_widths.v1.md"
TILE_PX, OVERLAP, WHOLE_PX = 1500, 0.14, 1900
IS = {"hole", "frame", "clear", "leaf", "not told"}


def starts(a: float, b: float, size: float) -> list[float]:
    """Where close-ups of one size start, to cover a..b with an overlap."""
    if b - a <= size:
        return [a]
    n = math.ceil((b - a - size) / (size * (1 - OVERLAP))) + 1
    return [a + (b - a - size) * i / (n - 1) for i in range(n)]


def picture(page: pymupdf.Page, box: list[float], zoom: float, file: Path) -> list[float]:
    """Saves one part of the page; the box it really covers, since a picture starts and ends on a whole pixel."""
    w, h = page.rect.width, page.rect.height
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=pymupdf.Rect(box[0] * w, box[1] * h, box[2] * w, box[3] * h))
    pix.save(file)
    return [pix.x / zoom / w, pix.y / zoom / h, (pix.x + pix.width) / zoom / w, (pix.y + pix.height) / zoom / h]


def cut(page: pymupdf.Page, name: str, box: list[float], dpi: int, folder: Path) -> dict[str, list[float]]:
    """The part whole, and in overlapping close-ups: file name to box."""
    w, h = page.rect.width, page.rect.height
    x0, y0, x1, y1 = box
    out = {f"{name}_whole.png": picture(page, box, WHOLE_PX / max((x1 - x0) * w, (y1 - y0) * h), folder / f"{name}_whole.png")}
    zoom = dpi / 72
    tw, th = TILE_PX / zoom / w, TILE_PX / zoom / h
    for r, y in enumerate(starts(y0, y1, th), 1):
        for c, x in enumerate(starts(x0, x1, tw), 1):
            file = f"{name}_r{r}c{c}.png"
            out[file] = picture(page, [x, y, min(x + tw, x1), min(y + th, y1)], zoom, folder / file)
    return out


def words_box(page: pymupdf.Page) -> list[float]:
    """The part of the page that holds words, with a small margin; all of it when code reads no word."""
    b = [pymupdf.Rect(q[:4]) * page.rotation_matrix for q in page.get_text("words")]
    if not b:
        return [0, 0, 1, 1]
    w, h = page.rect.width, page.rect.height
    return [max(0, min(r.x0 for r in b) / w - 0.01), max(0, min(r.y0 for r in b) / h - 0.01),
            min(1, max(r.x1 for r in b) / w + 0.01), min(1, max(r.y1 for r in b) / h + 0.01)]


def on_page(where: dict | None, boxes: dict[str, list[float]]) -> list[float] | None:
    """A place on a close-up of the plan, as a fraction of the page as displayed. None: the door was not found on the plan. Any other place is refused."""
    if where is None:
        return None
    name = where["tile"].removesuffix(".png") + ".png"
    if not name.startswith("plan_") or name not in boxes or not (0 <= where["x"] <= 1 and 0 <= where["y"] <= 1):
        raise ValueError("a place that is on no close-up of the plan")
    x0, y0, x1, y1 = boxes[name]
    return [x0 + where["x"] * (x1 - x0), y0 + where["y"] * (y1 - y0)]


def checked(text: str, boxes: dict[str, list[float]]) -> dict:
    """The answer, each door with its `centre`; ValueError or KeyError when it is not in the form asked for."""
    got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    for d in got["doors"]:
        if any(w["is"] not in IS or not isinstance(w["mm"], int | float) for w in d["widths"]) or d["leaf_is"] not in {"one leaf", "both leaves", "not told", "single"}:
            raise ValueError("a width of no known kind")
        d["pair"], d["tag"] = bool(d["pair"]), d["tag"] or None
        d["centre"] = on_page(d["where"], boxes)
    return {"doors": got["doors"], "no_size": got["no_size"], "could_not_read": got["could_not_read"]}


def cut_floor(floor: str, f: dict, out: Path) -> None:
    folder = out / "pics" / floor
    folder.mkdir(parents=True, exist_ok=True)
    pdf, n, _ = f["plan"]
    boxes = cut(pymupdf.open(pdf)[n], "plan", f["box"], f["dpi"], folder)
    for i, t in enumerate(f["tags"], 1):
        boxes |= cut(pymupdf.open(t)[0], f"tags_{i}", [0, 0, 1, 1], 100, folder)
    for i, (t, n, box) in enumerate(f["schedules"], 1):
        page = pymupdf.open(t)[n]
        boxes |= cut(page, f"sched_{i}", box or words_box(page), 170 if box else 130, folder)
    (out / f"{floor}.map.json").write_text(json.dumps(boxes))
    print(floor, len(boxes), "pictures")


def ask_floor(floor: str, f: dict, out: Path) -> None:
    if not f["schedules"]:
        print(floor, "has no schedule: not asked")
        return
    if (out / f"{floor}.try1.log").exists():
        raise SystemExit(f"{floor} was asked before: a list is asked for once")
    boxes = json.loads((out / f"{floor}.map.json").read_text())
    prompt = PROMPT.read_text().replace("%FILES%", ", ".join(sorted(boxes))).replace("%STOREY%", f["plan"][2])
    for go in (1, 2):
        r = subprocess.run(["claude", "-p", "--safe-mode", "--strict-mcp-config", "--tools", "Read", "--output-format", "json"], input=prompt,
                           cwd=out / "pics" / floor, capture_output=True, text=True, check=False)
        (out / f"{floor}.try{go}.log").write_text(r.stdout + "\n--ERR--\n" + r.stderr)
        try:
            e = json.loads(r.stdout)
            got = checked(e["result"], boxes)
        except (ValueError, KeyError, TypeError, AttributeError) as x:
            print(floor, "refused", go, type(x).__name__, x, flush=True)
            continue
        (out / f"{floor}.json").write_text(json.dumps(got | {"ai": list(e.get("modelUsage", {})), "tries": go}, indent=1))
        print(floor, "doors", len(got["doors"]), "with a width", sum(bool(d["widths"]) for d in got["doors"]), "placed", sum(d["centre"] is not None for d in got["doors"]), flush=True)
        return


def freeze(floors: dict[str, dict], out: Path) -> None:
    lists = {}
    for floor, f in floors.items():
        file = out / f"{floor}.json"
        why = "no schedule" if not f["schedules"] else "the answer was refused twice"
        if f["schedules"] and not file.exists() and not (out / f"{floor}.try2.log").exists():
            raise SystemExit(f"{floor} has not been asked")
        lists[floor] = json.loads(file.read_text()) if file.exists() else {"doors": [], "no_size": [], "could_not_read": [], "no_list": why}
        if not file.exists():
            print(floor, "has no list:", why)
    folder = out / "frozen"
    folder.mkdir()                                       # once: a frozen list is never written again
    sums = []
    for floor, got in lists.items():
        text = json.dumps({"floor": floor, "what": "AI list of printed door widths, one fresh session, sheets only", **got}, indent=1)
        (folder / f"{floor}.json").write_text(text)
        sums.append(f"{hashlib.sha256(text.encode()).hexdigest()}  {floor}.json")
    (folder / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    for file in folder.iterdir():
        file.chmod(0o444)
    print("\n".join(s[:16] + s[64:] for s in sums))


if __name__ == "__main__":
    todo, floors, out = sys.argv[1], json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    if todo == "freeze":
        freeze(floors, out)
    else:
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda k: (cut_floor if todo == "cut" else ask_floor)(k, floors[k], out), floors))
