"""Scratch (W1.242): one look again. Code shows what is still open, each with an id; a fresh AI session answers by id or
by a trace. The whole job is then built again from the same candidates (design: reader-walls.md, "then looks again once").

    python proto/w1232/look_again.py CONFIG.json RUN_DIR [--model VERSION]

Reads RUN_DIR after build.py's last run and changes nothing in it. Writes RUN_DIR/again: the same found strips, the trace
with the second look's walls and labels, and open.json, what was shown. build.py, look_gaps and look_rooms then run on it. The AI sees
no count, and no number of rooms to expect. One look again, no more.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim import faults
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, wrong
from bim.reader.floor.left_out import RULE
from bim.reader.floor.lines import stem
from bim.reader.floor.look_walls import LABELS
from bim.reader.floor.pictures import around, tiles

SHAPE = {"open": {"*": {"what": str}}, "H": {"*": str}, "drop": [str], "walls": [{"id": str, "replaces?": (str, type(None))}],
         "piers": [{"id": str}]}                              # of an answer, as `checked` counts on it
PROMPT = PROMPTS / "look_again.v1.md"
SAYS = {"leak": "a name is printed here and its space runs out between the walls",
        "open space": "a space held as no room: a side of it is open",
        "patch": "a closed space held as no room",
        "two names": "a room held with more than one name: a wall missed inside it, or open plan",
        "name left out": "a name printed inside a room that is held with no name",
        "outside": "a room lies partly outside the outside walls",
        "larger than printed": "a room held larger than the area the sheet gives for it: a wall missed inside it?",
        "smaller than printed": "a room held smaller than the area the sheet gives for it: a wall that is none, or in the wrong place?",
        "wall out of place": "the rooms along this wall are all off the areas the sheet gives, the same way"}
WHAT = {"wall missed", "wall held in part", "wall in the wrong place", "no wall", "open by design", "nothing there",
        "cannot tell"}
CLOSED = {"already closed"}


def still_open(answers: dict, regions: list[dict], words: dict) -> list[dict]:
    """The places still open: A ids, the floor check's asks, one for each place; E ids, the wall ends with nothing to meet:
    nothing ahead, or a gap nobody could name."""
    places: list[dict] = []
    middle = {r["id"]: r["at"] for r in regions}
    for a in answers["floor_check"]["asks"]:
        room = a["ids"][0] if a["ids"] and a["ids"][0] in answers["rooms"] else None
        at = a["at"] or (middle[answers["rooms"][room]["region"]] if room else None)
        same = next((p for p in places if room and p["room"] == room), None)
        if same:                                              # one room, two reasons: one id
            same["says"] = list(dict.fromkeys([*same["says"], SAYS[a["kind"]]]))
            same["names"] = list(dict.fromkeys([*same["names"], *a["names"]]))
            continue
        places.append({"room": room, "at": at, "says": [SAYS[a["kind"]]], "names": list(a["names"])})
    out = [{"id": f"A{i}", **p} for i, p in enumerate(places, 1)]
    ends = [x for x in answers["gaps"] if (x["end"] is None or x.get("closed_as") is None)
            and words.get(x["id"], {}).get("what") not in CLOSED]
    known = {i: stem(w["id"]) for i, w in answers["walls"].items()}
    return out + [{"id": f"E{i}", "at": x["start"], "says": [f"{known.get(x['from'], x['from'])} ends here with nothing to meet"],
                   "names": []} for i, x in enumerate(ends, 1)]


def checked(got: dict, ids: set[str], strips: set[str], traces: set[str]) -> str | None:
    """Why the answer is refused, or None. Every id once, words from the closed sets, no id it was not given."""
    new = [w["id"] for w in got["walls"]]
    gone = dict.fromkeys([*got["drop"], *(w["replaces"] for w in got["walls"] if w.get("replaces"))])
    if why := wrong({i: x["what"] for i, x in got["open"].items()}, ids, WHAT) or wrong(got["H"], strips, LABELS, every=False) or wrong(gone, traces | strips, every=False):
        return why
    if len(set(new)) != len(new) or set(new) & traces or not all(re.fullmatch(r"L\d+", i) for i in new):
        return "new walls are L1, L2 ..., each once"
    if not all(re.fullmatch(r"M\d+", p["id"]) for p in got["piers"]):
        return "new piers are M1, M2 ..."
    return None


def second(trace: dict, got: dict) -> dict:
    """The first look with the second one's answers in it: labels changed, traces dropped or replaced, walls and piers added."""
    gone = set(got["drop"]) | {w["replaces"] for w in got["walls"] if w.get("replaces")}
    labels = {**trace["H"], **got["H"], **{i: "not a wall" for i in gone if i in trace["H"]}}
    return {"H": labels, "walls": [w for w in trace["walls"] if w["id"] not in gone] + got["walls"],
            "piers": trace["piers"] + got["piers"], "doubts": trace.get("doubts", []) + got.get("doubts", [])}


def pieces(x: dict, answers: dict, trace: dict, found: dict) -> dict[str, tuple]:
    """What the AI can answer about of something not held, each by its two faces on paper: the strip or the trace, or the strips of a wall made of
    layers. Of a solid piece it boxed there is none: no answer here is about one (W1.584)."""
    drawn = {s["id"]: (s["face_a"], s["face_b"]) for s in found["strips"]} | {
        t["id"]: tuple([(f[0] / 10, f[1] / 10), (f[2] / 10, f[3] / 10)] for f in (t["face_a"], t["face_b"])) for t in trace["walls"]}
    i = stem(x["id"])
    return {n: drawn[n] for n in answers["layers"]["walls"].get(i, [i]) if n in drawn} if x["what"] == "wall" else {}


def not_held(answers: dict, trace: dict, found: dict) -> list[str]:
    """Each wall not held that the AI can answer about, and why, a line each."""
    out = []
    for x in answers["not_held"]:
        if of := list(pieces(x, answers, trace, found)):
            i, both = stem(x["id"]), " and ".join(of)
            out.append(f"- {i if of == [i] else f'{i} ({both} side by side)'}: {x['rule']}: {x['message']}")
    return out


def pictures(cfg: dict, run: Path, dest: Path, places: list[dict], answers: dict, trace: dict, found: dict) -> None:
    k = found["scale"] / 1000

    def down(p):
        return (p[0] / k, -p[1] / k)

    def middle(a, b):
        return (sum(p[0] for p in (*a, *b)) / 4, sum(p[1] for p in (*a, *b)) / 4)
    drawings, tags, shown = [], [], set()
    for w in answers["walls"].values():
        a, b = [[down(p) for p in w[f]] for f in ("face_a", "face_b")]
        drawings.append(([*around(a, b), a[0]], (0.9, 0.4, 0) if w["how_found"] == "traced" else (0.6, 0, 0.6)))
        tags.append((middle(a, b), stem(w["id"])))
        shown.add(stem(w["id"]))
    for x in answers["not_held"]:
        for i, (a, b) in pieces(x, answers, trace, found).items():
            if i not in shown:
                drawings.append(([*around(a, b), a[0]], (0.9, 0, 0)))
                tags.append((middle(a, b), i))
                shown.add(i)
    drawings += [([*(down(p) for p in (*x["corners"], x["corners"][0]))], (0, 0.5, 0.9)) for x in answers["piers"]]
    shades = [([down(e["from"]) for e in r["loops"][0]], (0.3, 0.8, 0.4)) for r in answers["rooms"].values() if r["loops"]]
    dest.mkdir(parents=True, exist_ok=True)
    tiles(Path(cfg["plan"]), cfg["plan_box_mm"], tags, dest, "plan", drawings, shades,
          [(down(p["at"]), p["id"]) for p in places])


def main(config: Path, run: Path, model: str) -> None:
    cfg = json.loads(config.read_text(encoding="utf-8"))
    answers, gaps, words, trace, found = [json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in (
        "answers", "gaps", "words", "trace", "found")]
    k = found["scale"] / 1000
    answers["not_held"] = [x for x in answers["not_held"] if x["rule"] != RULE]          # W1.558: the fault is ours, so the AI is not asked if it is a wall
    places = still_open(answers, gaps["regions"], words["G"])
    new = run / "again"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir()
    (new / "open.json").write_text(json.dumps(places, indent=1), encoding="utf-8")
    shutil.copy(run / "found.json", new)
    if (run / "names.json").exists():                         # W1.337: the texts have not moved
        shutil.copy(run / "names.json", new)
    shutil.copytree(run / "pictures", new / "pictures")
    pictures(cfg, run, new / "pictures3", places, answers, trace, found)
    listed = "\n".join(f"- {p['id']} at ({p['at'][0] / k * 10:.0f}, {-p['at'][1] / k * 10:.0f}): {'; '.join(p['says'])}"
                       + (f" (names read there: {', '.join(p['names'])})" if p["names"] else "") for p in places)
    lost = not_held(answers, trace, found)
    refused = "\n".join(lost) or "- none"
    prompt = PROMPT.read_text(encoding="utf-8") + listed + "\n\nWalls not held, and the reason (drawn red; answer only by a trace, a label or a drop):\n" + refused
    if not places and not lost:
        got = {"open": {}, "H": {}, "drop": [], "walls": [], "piers": [], "doubts": []}
        (new / "look.json").write_text(json.dumps(got), encoding="utf-8")
    else:
        got = ask(new, prompt, model, "look", lambda y: checked(y, {p["id"] for p in places}, set(trace["H"]), {w["id"] for w in trace["walls"]}),
                  PROMPT.name, shape=SHAPE)
    (new / "trace.json").write_text(json.dumps(second(trace, got), indent=1), encoding="utf-8")
    said = [x["what"] for x in got["open"].values()]
    print(f"{len(places)} places open, {len(lost)} walls not held; answers { {w: said.count(w) for w in sorted(set(said))} }; "
          f"{len(got['walls'])} walls and {len(got['piers'])} piers traced, {len(got['H'])} labels changed, {len(got['drop'])} dropped")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    a = ap.parse_args()
    with faults.command():
        main(a.config, a.run, a.model)
