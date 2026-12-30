"""A house of a few floors drawn by code as PDF sheets, and a stand-in for the AI that gives saved answers (W1.451). Every size here is invented.

Each floor is 8.0 x 6.0 m inside walls 300 mm thick, parted by a wall 100 mm thick at x = 5.0 with one door in it, tag D1 on the first floor drawn, D2 on the next:

    west room   5.0 x 6.0 = 30.00 m2        east room   2.9 x 6.0 = 17.40 m2        the wall between them   6.00 m
"""
from __future__ import annotations

import json
import math
import os
import sys
from itertools import pairwise
from pathlib import Path

T, P, W, D, HOLE = 0.3, 5.0, 8.0, 6.0, (2.5, 3.4)                     # metres; HOLE: the door's, along the wall between the rooms
AT, PT = (80, 200), 72 / 25.4                                         # where the inside corner stands on the sheet, mm
BOX = [50, 45, 270, 235]


def sheet(path: Path, name: str, rooms: tuple[str, str], tag: str, scale: int = 50, printed: str | None = "1:50", sizes: bool = True, number: str = "P-101") -> None:
    """One floor plan. `printed`: the scale the sheet says; `sizes`: whether it prints dimensions."""
    import pymupdf
    page = (pdf := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)

    def at(p):
        return (AT[0] + p[0] * 1000 / scale) * PT, (AT[1] - p[1] * 1000 / scale) * PT

    def line(*pts):
        for a, b in pairwise(pts):
            page.draw_line(at(a), at(b), width=0.3)

    def words(p, text, size=8):
        x, y = at(p)
        page.insert_text((x, y), text, fontsize=size)
    line((-T, -T), (W + T, -T), (W + T, D + T), (-T, D + T), (-T, -T))
    line((0, 0), (P, 0), (P, HOLE[0]), (P + 0.1, HOLE[0]), (P + 0.1, 0), (W, 0), (W, D), (P + 0.1, D), (P + 0.1, HOLE[1]), (P, HOLE[1]), (P, D), (0, D), (0, 0))
    leaf = HOLE[1] - HOLE[0] - 0.074
    y0 = HOLE[0] + 0.037
    line(*((P + 0.1 + leaf * math.sin(t * math.pi / 24), y0 + leaf * math.cos(t * math.pi / 24)) for t in range(13)))
    line((P + 0.1, y0), (P + 0.1 + leaf, y0))
    words((2.0, 3.0), rooms[0])
    words((6.6, 4.6), rooms[1])
    words((P + 0.35, HOLE[0] - 0.25), tag, 7)
    if sizes:
        for y, stops in ((-1.0, (-T, W + T)), (-0.65, (0, P)), (-0.65, (P + 0.1, W))):
            line((stops[0], y), (stops[1], y))
            for x in stops:
                line((x - 0.04, y - 0.04), (x + 0.04, y + 0.04))
            words(((stops[0] + stops[1]) / 2 - 0.2, y + 0.05), f"{(stops[1] - stops[0]) * 1000:.0f}", 7)
    page.insert_text((300 * PT, 250 * PT), f"{name} plan", fontsize=10)
    page.insert_text((300 * PT, 256 * PT), number, fontsize=8)
    if printed:
        page.insert_text((300 * PT, 262 * PT), f"Scale {printed} @ A3", fontsize=8)
    pdf.save(path)


def schedule(path: Path, tags: tuple[str, ...] = ("D1", "D2")) -> None:
    import pymupdf
    page = (pdf := pymupdf.open()).new_page()
    page.insert_text((60, 70), "Door Schedule", fontsize=9)
    rows = (("Ref", "Leaf Width", "Leaf Height"), *((t, "826", "2040") for t in tags))
    for n, row in enumerate(rows):
        for x, t in zip((60, 160, 260), row, strict=True):
            page.insert_text((x, 95 + 20 * n), t, fontsize=8)
    low = 80 + 20 * len(rows)
    for a, b in (*(((50, 80 + 20 * n), (350, 80 + 20 * n)) for n in range(len(rows) + 1)), *(((x, 80), (x, low)) for x in (50, 150, 250, 350))):
        page.draw_line(a, b)
    pdf.save(path)


def traced(scale: int = 50) -> dict:
    """The walls as an AI would trace them on that sheet: each as its two faces, in sheet units (100 to 10 mm of paper)."""
    def face(a, b):
        return [round((AT[i % 2] + (1, -1)[i % 2] * v * 1000 / scale) * 10, 1) for i, v in enumerate((*a, *b))]
    walls = (("outside", ((-T, -T), (W + T, -T)), ((0, 0), (W, 0))), ("outside", ((W + T, -T), (W + T, D + T)), ((W, 0), (W, D))), ("outside", ((W + T, D + T), (-T, D + T)), ((W, D), (0, D))),
             ("outside", ((-T, D + T), (-T, -T)), ((0, D), (0, 0))), ("inside", ((P, 0), (P, D)), ((P + 0.1, 0), (P + 0.1, D))))
    return {"H": {}, "walls": [{"id": f"T{n}", "side": side, "face_a": face(*a), "face_b": face(*b), "where": ""} for n, (side, a, b) in enumerate(walls, 1)], "piers": [], "doubts": []}


STAND_IN = """#!{python}
import json, os, re, sys
from pathlib import Path
here, prompt = Path(os.environ["RUN_HOUSE_AI"]), sys.argv[-1]
said = json.loads((here / "said.json").read_text())
STEPS = {{"You trace the walls": "trace", "You read the words": "names", "You label a building plan": None, "You look once more": "look", "You look at one floor plan of a building, in": "doors"}}
step = next((s for k, s in STEPS.items() if prompt.startswith(k)), "unknown")
if step is None:
    step = "rooms" if "Spaces: " in prompt else "gaps"
sheet = Path.cwd()
while not (sheet / "config.json").exists():
    sheet = sheet.parent
floor = json.loads((sheet / "config.json").read_text())
ids = re.findall(r"^- ([A-Z]+\\d+)", prompt, re.MULTILINE)
texts = dict(re.findall(r'^- (T\\d+) "(.*?)" at', prompt, re.MULTILINE))
with (here / "asked.jsonl").open("a") as f:
    f.write(json.dumps({{"floor": floor["storey"], "step": step}}) + "\\n")
if step in said.get("fails", {{}}).get(floor["storey"], []):
    sys.exit("no answer")
word = said["words"]
answer = {{"trace": lambda: said["trace"][floor["storey"]], "names": lambda: {{"T": {{i: "room" if t in word["rooms"] else "no room name" for i, t in texts.items()}}}},
          "gaps": lambda: {{"G": {{i: {{"what": "already closed", "why": ""}} for i in ids}}}},
          "rooms": lambda: {{"RG": {{i: {{"is": "room", "ceiling": "cannot tell", "height": "", "why": ""}} for i in re.findall(r"RG\\d+(?= at)", prompt)}}}},
          "look": lambda: {{"open": {{i: {{"what": "nothing there"}} for i in ids if i[0] in "AE"}}, "H": {{}}, "drop": [], "walls": [], "piers": [], "doubts": []}},
          "doors": lambda: {{"K": {{i: {{"what": "single door", "why": ""}} for i in ids}}}}}}[step]()
print(json.dumps({{"result": json.dumps(answer)}}))
"""


def stand_in(folder: Path, trace: dict[str, dict], rooms: list[str]) -> dict[str, str]:
    """The environment in which `claude` is the stand-in. `trace`: by floor. Every call is a line in `asked.jsonl`."""
    folder.mkdir()
    (folder / "said.json").write_text(json.dumps({"trace": trace, "words": {"rooms": rooms}}))
    (folder / "claude").write_text(STAND_IN.format(python=sys.executable))
    (folder / "claude").chmod(0o755)
    return {**os.environ, "RUN_HOUSE_AI": str(folder), "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


def asked(folder: Path) -> list[tuple[str, str]]:
    """Each call the stand-in took: the floor and the step."""
    log = folder / "asked.jsonl"
    return [(x["floor"], x["step"]) for x in map(json.loads, log.read_text().splitlines())] if log.exists() else []
