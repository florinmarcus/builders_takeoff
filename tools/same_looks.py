"""Whether a moved look asks the AI the very same and leaves the very same behind (W1.561; it goes with the last of these moves).

    python tools/same_looks.py OLD NEW OUT FOLDER...

OLD, NEW: two checkouts. OUT: a new folder, outside both, as it holds the floors' drawings. FOLDER: where saved readings of floors are, at any depth: each a
`config.json` with its `run/`. Every look is played on a copy of each, by the old code and by the new, and the answer it gets is the one that is saved there; then
again with one made up that is allowed, and with one that is refused, twice. Compared: the words and the options of each question, every picture and text it could open, byte for byte, all that
was printed, and every file that was left. No AI is called, and nothing of a floor is printed but its number here. Ends with 0 where nothing differs and each look that moved has asked something.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# the look: its file before, its module after, what it is called with, the folder of the run it is played in, its saved answer there
CONFIG, RUN = "CONFIG", "RUN"
HOW = ("saved", "made up", "refused")
LOOKS = {
    "walls": ("trace_walls.py", "look_walls", (RUN,), (), "trace"),
    "names": ("label.py", "look_names", (CONFIG, RUN), ("names",), "name_words"),
    "gaps": ("label.py", "look_gaps", (CONFIG, RUN), ("gaps",), "gap_words"),
    "rooms": ("label.py", "look_rooms", (CONFIG, RUN), ("rooms",), "room_words"),
    "again": ("look_again.py", "look_again", (CONFIG, RUN), (), "again/look"),
    "glass": ("glass.py", "look_glass", (CONFIG, RUN), (), "glass/glass_words"),
}
SAW = {"walls": [], "piers": [], "doubts": []}
MADE = {                                                      # an answer that is allowed, for a reading that kept none: where its ids stand, the word, the rest
    "walls": ("H", "inside wall", SAW), "names": ("T", "room", {}), "gaps": ("G", {"what": "door", "why": ""}, {}),
    "rooms": ("RG", {"is": "room", "ceiling": "flat", "height": "", "why": ""}, {}), "again": ("open", {"what": "no wall"}, {"H": {}, "drop": [], **SAW}),
    "glass": ("S", {"what": "glass screen"}, {})}
BEFORE = {"run/again": "run", "run/again/glass": "run/again"}                     # where a round keeps the words of the one before
STAND_IN = """#!{python}
import hashlib, json, os, re, sys
from pathlib import Path
if sys.argv[1:] == ["--version"]:
    sys.exit("no version")
here = Path(os.environ["SAME_LOOKS"])
seen = {{str(p.relative_to(Path.cwd())): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path.cwd().rglob("*")) if p.is_file() and p.name != "ai.jsonl"}}
(here / f"asked_{{len(list(here.glob('asked_*')))}}.json").write_text(json.dumps({{"argv": sys.argv[1:], "seen": seen}}))
saved, made = here / "answer", json.loads((here / "made").read_text())
if made:                                                      # the same word for every id it is asked about
    key, word, more = made
    made = {{key: dict.fromkeys(re.findall(r"^- ([A-Z]+\\d+)\\b|\\b(RG\\d+) at ", sys.argv[-1], re.M) and [a or b for a, b in re.findall(r"^- ([A-Z]+\\d+)\\b|\\b(RG\\d+) at ", sys.argv[-1], re.M)], word), **more}}
by = {{"modelUsage": {{sys.argv[sys.argv.index("--model") + 1]: {{}}}}}}          # a saved answer may be of an older version of the AI, and would be refused for that alone
try:
    whole = {{**json.loads(saved.read_text(encoding="utf-8")), **by}} if saved.exists() else {{"result": json.dumps(made), **by}}
    sys.stdout.write(json.dumps(whole))
except (TypeError, ValueError):                               # one that nobody could read, then or now
    sys.stdout.write(saved.read_text(encoding="utf-8"))
"""
PROMPT_NAME = {'"prompt": "label.py"': '"prompt": "rooms.v1.md"'}                   # the one thing that may differ: the rooms' prompt has a file now


def readings(folders: list[Path]) -> list[tuple[Path, str]]:
    """Each folder of a reading in which a look can be played, with its place there."""
    out = []
    for top in folders:
        for config in sorted(top.rglob("config.json")):
            out += [(config.parent, run) for run in ("run", "run/again", "run/again/glass") if (config.parent / run / "found.json").exists()]
    return out


def played(tree: Path, look: str, floor: Path, run: str, to: Path, how_: str) -> dict:
    """One look by the code of one checkout, on a copy: what it asked, printed and left."""
    old, new, args, mode, name = LOOKS[look]
    if to.exists():
        shutil.rmtree(to)
    shutil.copytree(floor, to / "floor")
    for p in (to / "floor").rglob("ai.jsonl"):                # else an answer of then is taken again, and nothing is asked
        p.unlink()
    here, at = to / "stand in", to / "floor" / run
    here.mkdir()
    (here / "claude").write_text(STAND_IN.format(python=sys.executable))
    (here / "claude").chmod(0o755)
    (here / "made").write_text(json.dumps(MADE[look] if how_ == "made up" else {}))
    if how_ == "saved":
        shutil.copy(floor / run / f"{name}_raw.json", here / "answer")
    for p in at.glob(f"{name}*.json"):
        p.unlink()
    moved = tree / "bim" / "reader" / "floor" / f"{new}.py"
    how = ["-P", "-m", f"bim.reader.floor.{new}"] if moved.exists() else [str(tree / "proto" / "w1232" / old)]
    more = [] if moved.exists() else list(mode)
    args = (RUN,) if moved.exists() and look == "gaps" else args          # the one that was handed a settings file it never read
    before = ["--before", str(to / "floor" / BEFORE[run])] if run in BEFORE and look in ("gaps", "rooms") else []
    r = subprocess.run([sys.executable, *how, *({CONFIG: str(floor / "config.json"), RUN: str(at)}[a] for a in args), *more, *before], capture_output=True, text=True, check=False,
                       cwd=to, env={**os.environ, "PYTHONPATH": str(tree), "PATH": f"{here}{os.pathsep}{os.environ['PATH']}", "SAME_LOOKS": str(here), "BT_CALL_WAITS": ""})
    asked = [json.loads(p.read_text()) for p in sorted(here.glob("asked_*"))]
    left = {str(p.relative_to(at)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(at.rglob("*")) if p.is_file() and p.name != "ai.jsonl"}
    record = [{k: v for k, v in json.loads(x).items() if k not in ("id", "time", "seconds", "waited_seconds")} for p in sorted(at.rglob("ai.jsonl")) for x in p.read_text().splitlines()]
    fault = r.stderr.strip().splitlines()[-1:] if "Traceback" in r.stderr else r.stderr
    text = json.dumps({"ended": r.returncode, "printed": r.stdout, "fault": fault, "asked": asked, "left": left, "record": record})
    for a, b in PROMPT_NAME.items():
        text = text.replace(a, b)
    return json.loads(text.replace(str(to), "TO"))


def one(n: int, trees: tuple[Path, Path], look: str, floor: Path, run: str, out: Path, how: str) -> tuple[str, str, int, list[str]]:
    a, b = (played(t, look, floor, run, out / f"{n}{k}", how) for t, k in zip(trees, ("old", "new"), strict=True))
    differs = [k for k in a if a[k] != b[k]]
    if not differs:
        shutil.rmtree(out / f"{n}old")
        shutil.rmtree(out / f"{n}new")
    return look, how, len(a["asked"]), differs


def main() -> None:
    if os.name == "nt":                                       # the stand-in would not be found there, and the real AI would be asked
        sys.exit("Not on Windows: its stand-in for the AI starts only where a script is started by its first line")
    old, new, out, *folders = (Path(x).resolve() for x in sys.argv[1:])
    if out.exists() or any(out.is_relative_to(t) for t in (old, new)):
        sys.exit("OUT must be a new folder, outside both checkouts")
    out.mkdir(parents=True)
    todo = [(look, floor, run, how) for floor, run in readings(folders) for look, (*_, name) in LOOKS.items() for how in HOW
            if (floor / run / f"{name}_raw.json").exists() or how != "saved" and (floor / run / "answers.json").exists()]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda x: one(x[0], (old, new), *x[1][:3], out, x[1][3]), enumerate(todo)))
    for look in LOOKS:
        for how in HOW:
            of = [(n, x) for n, x in enumerate(got) if x[:2] == (look, how)]
            print(f"{look}, {how}: {len(of)} played, {sum(x[2] for _, x in of)} questions, {sum(bool(x[3]) for _, x in of)} differ {[(n, x[3]) for n, x in of if x[3]][:5] or ''}")
    silent = [look for look, (_, module, *_) in LOOKS.items() if (new / "bim" / "reader" / "floor" / f"{module}.py").exists() and not any(x[2] for x in got if x[0] == look)]
    if silent:
        print(f"NOT SHOWN: {', '.join(silent)}: moved, and not one question was asked in these readings")
    sys.exit(any(x[3] for x in got) or bool(silent) or not got)


if __name__ == "__main__":
    main()
