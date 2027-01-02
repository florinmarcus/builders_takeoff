"""A house of a few floors drawn by code as PDF sheets, and a stand-in for the AI that gives saved answers (W1.451). Every size here is invented.
`python tests/run_house.py FOLDER` takes one through the whole run, to look at.

Each floor is 8.0 x 6.0 m inside walls 300 mm thick, parted by a wall 100 mm thick at x = 5.0 with one door in it, tag D1 on the first floor drawn, D2 on the next:

    west room   5.0 x 6.0 = 30.00 m2        east room   2.9 x 6.0 = 17.40 m2        the wall between them   6.00 m
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

T, P, W, D, HOLE = 0.3, 5.0, 8.0, 6.0, (2.5, 3.4)                     # metres; HOLE: the door's, along the wall between the rooms
AT, PT = (80, 200), 72 / 25.4                                         # where the inside corner stands on the sheet, mm
BOX = [50, 45, 270, 235]
STAIR = (0.9, 1.5, 4.5)                                               # metres: its width, and its first and last line along the wall
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]                                            # run by itself too
ROOMS = {"Ground floor": ("Kitchen", "Study"), "First floor": ("Bedroom", "Office"), "Second floor": ("Playroom", "Store")}
FILES = {"Ground floor": "ground.pdf", "First floor": "first.pdf", "Second floor": "second.pdf"}
TIMES = {"shown": "2026-03-02T09:00:00+00:00", "answered": "2026-03-02T09:02:00+00:00", "pauses": []}


def sheet(path: Path, name: str, rooms: tuple[str, str], tag: str, scale: int = 50, printed: str | None = "1:50", sizes: bool = True, number: str = "P-101", note: str = "", stair: bool = False) -> None:
    """One floor plan. `printed`: the scale the sheet says; `sizes`: whether it prints dimensions; `note`: a number that is no size of the line it stands by;
    `stair`: 12 steps of 0.25 m, 0.9 m wide, up the west wall: 0.9 x 3.0 = 2.70 m2."""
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
    if stair:
        line((STAIR[0], STAIR[1]), (STAIR[0], STAIR[2]))
        for n in range(13):
            line((0, y := STAIR[1] + 0.25 * n), (STAIR[0], y))
        words((0.3, STAIR[1] + 0.06), "UP", 7)
    if note:                                                  # over a cut line of 1.5 m with a tick at each end
        line((1.0, 1.0), (2.5, 1.0))
        for x in (1.0, 2.5):
            line((x - 0.04, 0.96), (x + 0.04, 1.04))
        words((1.6, 1.05), note, 7)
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


def paper(path: Path, *pages: tuple[str, ...]) -> None:
    """A paper of the planning file: a page of A4 for each of these, a paragraph for each of its sentences. All words are made up."""
    import pymupdf
    pdf = pymupdf.open()
    for lines in pages:
        page = pdf.new_page(width=210 * PT, height=297 * PT)
        for n, words in enumerate(lines):
            page.insert_textbox(pymupdf.Rect(60, 70 + 60 * n, 530, 120 + 60 * n), words, fontsize=11)
    pdf.save(path)


STAND_IN = """#!{python}
import json, os, re, sys
from pathlib import Path
here, prompt = Path(os.environ["RUN_HOUSE_AI"]), sys.argv[-1]
said = json.loads((here / "said.json").read_text())
if sys.argv[1:] == ["--version"]:                             # of the program, and no question: the next in the list each time it is asked, and the last stays
    of = said.get("programs", ["9.9.9"])
    n = len(list(here.glob("carried *")))
    (here / f"carried {{n}}").touch()
    print(f"{{of[min(n, len(of) - 1)]}} (Claude Code)")
    sys.exit()
if prompt.startswith("An estimator is about to measure"):      # what the job is: by the words of each line, as said.json has them for this look or for both
    look = Path.cwd().name
    with (here / "asked.jsonl").open("a") as f:
        f.write(json.dumps({{"floor": look, "step": "job"}}) + "\\n")
    if "job" not in said:
        sys.exit("no answer")
    known = {{**said["job"], **said.get(look, {{}})}}
    lines = dict(re.findall(r"^([SD]\\d+) (.*)$", Path("lines.txt").read_text(encoding="utf-8"), re.MULTILINE))
    none = {{"facts": [], "old": "no"}}
    got = {{"S": {{i: known[w] for i, w in lines.items() if i[0] == "S" and w in known}}, "D": {{i: known.get(w, none) for i, w in lines.items() if i[0] == "D"}}}}
    print(json.dumps({{"result": json.dumps(got), "modelUsage": {{said.get("version") or sys.argv[sys.argv.index("--model") + 1]: {{}}}}}}))
    sys.exit()
STEPS = {{"You trace the walls": "trace", "You read the words": "names", "You label a building plan": None, "You look once more": "look", "You look at one floor plan of a building, in": "doors", "You look at one small part of a floor plan": "stairs"}}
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
busy = here / f"busy {{step}}"                                  # how often it still says so
if busy.exists() and int(busy.read_text()):
    busy.write_text(str(int(busy.read_text()) - 1))
    print(json.dumps({{"is_error": True, "result": "API Error: 529 overloaded"}}))
    sys.exit(1)
if step in said.get("fails", {{}}).get(floor["storey"], []):
    sys.exit("no answer")
word = said["words"]


def of_stair():                          # the prompt gives ids alone, so the stand-in looks at the lines that code saved, not at the picture
    lines = json.loads((Path.cwd().parent / "place.json").read_text())["lines"]
    def is_(p):
        flat, long = abs(p[0][1] - p[-1][1]) < 0.01, abs(p[0][0] - p[-1][0])
        return "tread" if flat and 0.85 < long < 0.95 else "side" if not flat and abs(p[0][1] - p[-1][1]) > 2.9 else "not of the stair"
    return {{"L": {{i: is_(p) for i, p in lines.items()}}, "doubts": []}}


answer = {{"stairs": of_stair, "trace": lambda: said["trace"][floor["storey"]], "names": lambda: {{"T": {{i: "room" if t in word["rooms"] else "no room name" for i, t in texts.items()}}}},
          "gaps": lambda: {{"G": {{i: {{"what": "already closed", "why": ""}} for i in ids}}}},
          "rooms": lambda: {{"RG": {{i: {{**({{"is": "stair", "ceiling": "none"}} if i in said.get("stairs", {{}}).get(floor["storey"], ()) else {{"is": "room", "ceiling": "cannot tell"}}), "height": "", "why": ""}} for i in re.findall(r"RG\\d+(?= at)", prompt)}}}},
          "look": lambda: {{"open": {{i: {{"what": "nothing there"}} for i in ids if i[0] in "AE"}}, "H": {{}}, "drop": [], "walls": [], "piers": [], "doubts": []}},
          "doors": lambda: {{"K": {{i: {{"what": "single door", "why": ""}} for i in ids}}}}}}[step]()
version = said.get("version") or sys.argv[sys.argv.index("--model") + 1]
print(json.dumps({{"result": json.dumps(answer), "modelUsage": {{version: {{}}}}}}))
"""


def stand_in(folder: Path, trace: dict[str, dict], rooms: list[str]) -> dict[str, str]:
    """The environment in which `claude` is the stand-in. `trace`: by floor. Every call is a line in `asked.jsonl`."""
    folder.mkdir()
    (folder / "said.json").write_text(json.dumps({"trace": trace, "words": {"rooms": rooms}}))
    (folder / "claude").write_text(STAND_IN.format(python=sys.executable))
    (folder / "claude").chmod(0o755)
    (folder / "passing").mkdir()                              # what a run puts in the machine's folder for passing files stays with the test
    return {**os.environ, "TMPDIR": str(folder / "passing"), "RUN_HOUSE_AI": str(folder), "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


def asked(folder: Path) -> list[tuple[str, str]]:
    """Each call the stand-in took: the floor and the step."""
    log = folder / "asked.jsonl"
    return [(x["floor"], x["step"]) for x in map(json.loads, log.read_text().splitlines())] if log.exists() else []


class Job:
    """A drawn job in a folder, its run beside it, and the answers a person gives."""

    def __init__(self, home: Path, floors=("Ground floor",), **drawn):
        self.home, self.floors, self.run, self.ai = home, floors, home / "run", home / "ai"
        (home / "in").mkdir()
        for n, name in enumerate(floors, 1):
            sheet(home / "in" / FILES[name], name, ROOMS[name], f"D{n}", number=f"P-10{n}", **drawn.get(name, {}))
        schedule(home / "in" / "doors.pdf", tuple(f"D{n}" for n in range(1, len(floors) + 1)))
        self.env = stand_in(self.ai, {f: traced() for f in floors}, [r for f in floors for r in ROOMS[f]])

    def go(self, *more: str) -> str:
        r = subprocess.run([sys.executable, str(ROOT / "proto" / "w1451" / "run.py"), str(self.home / "in"), str(self.run), *more], capture_output=True, text=True, check=False, env=self.env)
        assert "Traceback" not in r.stderr, r.stderr
        self.code, self.said = r.returncode, r.stdout + r.stderr
        return self.said

    def answer(self, folder: Path, **said) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "answer.json").write_text(json.dumps({**TIMES, **said}))

    def what_job(self, **said) -> Path:
        """Gate 1, first: what the job is. A new house, unless a test says another thing."""
        from proto.w1451.steps import Scripts
        self.answer(folder := self.run / "job" / Scripts(self.home / "in").mark(), **(said or {"says": "put right", "kind": "new"}))
        return folder

    def sheets(self, not_yours=(), **changed) -> None:
        """Gate 1, with what differs on a floor under its name; and what the job is, where a test has not said it."""
        if not any((self.run / "job").glob("*/answer.json")):
            self.what_job()
        floors = [{"name": f, "file": FILES[f], "page": 1, "box_mm": BOX, "number": f"P-10{n}", "schedules": [{"file": "doors.pdf", "page": 1}], **changed.get(f, {})} for n, f in enumerate(self.floors, 1)]
        self.answer(self.run / "gate1", floors=floors, not_yours=list(not_yours), set_up=TIMES)

    def open(self, gate: int) -> dict[str, Path]:
        """The questions of a gate with no answer yet, by their floor or their words."""
        out = {}
        for q in sorted((self.run / f"gate{gate}").rglob("question.json")):
            if not (q.parent / "answer.json").exists():
                got = json.loads(q.read_text())
                assert (q.parent / got["picture"]).stat().st_size > 1000
                out[got.get("floor") or got["text"]] = q.parent
        return out

    def yes(self) -> None:
        for folder in self.open(2).values():
            self.answer(folder, says="yes")

    def doubts(self, choice=lambda q: "unknown") -> list[dict]:
        """Every doubt of gate 3 answered as it comes, till there is a draft."""
        out = []
        while self.go() and (left := self.open(3)):
            (folder,) = left.values()
            out.append(json.loads((folder / "question.json").read_text()))
            self.answer(folder, choice=choice(out[-1]))
            assert len(out) <= 10
        return out

    @property
    def asked(self) -> list[tuple[str, str]]:
        return asked(self.ai)

    def draft(self) -> dict:
        """The workbook as a person opens it: its lines, what is not measured, and the words of the first sheet."""
        import openpyxl
        path, = (self.run / "draft").glob("*.xlsx")
        book = openpyxl.load_workbook(path)
        rows = rows_of(book["Draft take-off"])
        return {"lines": [r for r in rows if r[1]], "missing": [[c.value for c in r] for r in book["Not measured"].iter_rows(min_row=4)],
                "first": "\n".join(str(r[0].value) for r in book["Read me first"].iter_rows())}


def rows_of(sheet) -> list[list]:
    """The rows under the heads of a sheet of lines, without the column of the rooms' numbers, which has tests of its own (`test_on_picture.py`)."""
    heads = [c.value for c in next(sheet.iter_rows(min_row=3, max_row=3))]
    return [[c.value for c, name in zip(r, heads, strict=True) if name != "On the picture"] for r in sheet.iter_rows(min_row=4)]


def main() -> None:
    """A whole drawn job, gate after gate, every answer given here: what a person would see at each, left on disk to look at."""
    home = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else sys.exit("python tests/run_house.py FOLDER: a new folder, outside this repo")
    if home.exists() or ROOT in home.parents:
        sys.exit(f"Stopped: {home} must be a new folder outside this repo.")
    home.mkdir(parents=True)
    job = Job(home, ("Ground floor", "First floor"))
    print(job.go())
    job.sheets(["Roof"])
    print(job.go())
    job.yes()
    job.doubts(lambda q: "flat" if q["question"] == "ceiling" else "unknown")
    print(job.said)
    print("Look at:", *sorted(job.run.glob("gate*/**/picture.png")), *sorted(job.run.glob("gate*/**/question.json")), *(job.run / "draft").glob("*.xlsx"), job.run / "status.jsonl", sep="\n  ")


if __name__ == "__main__":
    main()
