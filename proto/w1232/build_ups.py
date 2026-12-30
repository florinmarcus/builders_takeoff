"""Scratch (W1.333): what each storey's floor is made of, off the job's printed notes. Code finds the notes and copies the words; a fresh AI session says, by id,
what each piece is and which floor it is of (design: architecture/design/build-ups.md).

    python proto/w1232/build_ups.py CONFIG.json OUT_DIR [--model opus] [--saved]

CONFIG: {"storeys": ["ground", "first"], "files": [pdf ...]}: the storeys lowest first, and every sheet and document of the job. Writes OUT_DIR: notes.json (what was found),
pieces*.json and ties*.json (the AI's answers) and build_ups.json. `--saved`: the answers that are there already, no AI call.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from trace_walls import PROMPTS, ask, wrong

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, Value
from bim.reader.job.build_up_offer import Tied, names_another, offer
from bim.reader.job.floor_notes import PIECES, Note, all_notes, beside, offered, printed, refused, size_apart, unasked
from bim.reader.job.note_sheet import MM, read_lines

ABOUT = {"floor", "not a floor", "cannot tell"}
COVERS = {"whole", "part", "cannot tell"}
NOTES_A_CALL, TIES_A_CALL, AT_ONCE = 25, 8, 4
ROUND_MM = 130.0                      # how much of the page round a note its picture shows
WIDE_PX = 1560


def find(files: list[Path]) -> tuple[list[dict], Counter]:
    """The notes of every page, a page printed twice read once; a note printed again on its page is one note with more places. And a count of those not offered."""
    left: Counter = Counter()
    out: list[dict] = []
    seen = set()
    for f in files:
        for n, lines in enumerate(read_lines(f), 1):
            key = tuple(sorted(x.text for x in lines))
            if key in seen:
                continue
            seen.add(key)
            here: dict[str, dict] = {}
            for note in all_notes(lines):
                if not offered(note):
                    left[unasked(note)] += 1
                    continue
                if note.words in here:
                    here[note.words]["places"].append(note)
                else:
                    here[note.words] = {"file": f, "page": n, "places": [note], "lines": lines}
            out += here.values()
    del left[None]
    return out, left


def answers(run: Path, name: str, ids: list[str], size: int, saved: bool, call: Callable[[str, list[str]], dict]) -> dict:
    """The AI's answers in lots of `size`, or those saved."""
    lots = {f"{name}{k // size + 1}": ids[k:k + size] for k in range(0, len(ids), size)}
    with ThreadPoolExecutor(AT_ONCE) as pool:
        said = pool.map(lambda x: json.loads((run / f"{x[0]}.json").read_text()) if saved else call(*x), lots.items())
        return {i: v for y in said for i, v in y["N" if name == "pieces" else "B"].items()}


def pieces_wrong(y: dict, of: list[str], found: dict[str, dict]) -> str | None:
    x = y.get("N", {})
    if why := wrong({i: v.get("about") for i, v in x.items()}, of, ABOUT):
        return why
    for i, v in x.items():
        if v["about"] != "not a floor":
            p = found[i]["pieces"]
            if why := wrong(v.get("pieces", {}), p, set(PIECES)) or refused(p, v["pieces"]):
                return f"{i}: {why}"
    return None


def ties_wrong(y: dict, of: list[str], near: dict[str, dict[str, str]], storeys: dict[str, str]) -> str | None:
    x = y.get("B", {})
    why = wrong({i: v.get("what") for i, v in x.items()}, of, ABOUT) or wrong({i: v.get("covers", "cannot tell") for i, v in x.items()}, of, COVERS)
    for i, v in ({} if why else x).items():
        if v["what"] == "not a floor":
            continue
        if "covers" not in v or not isinstance(v.get("storeys"), list):
            why = f"{i}: covers, or the list of storeys, is not said"
        elif bad := set(v["storeys"]) - set(storeys):
            why = f"{i}: storeys unknown: {sorted(bad)}"
        elif v.get("named_by") not in {*near[i], "heading", "drawing"}:
            why = f"{i}: named_by {v.get('named_by')!r} is no line given"
        elif bad := set(v.get("apart", ())) - set(near[i]) or set(v.get("apart", ())) & {v["named_by"]}:
            why = f"{i}: apart is no line given, or the line that names it: {sorted(bad)}"
    return why


def pictures(run: Path, builds: dict[str, dict]) -> None:
    """Each page whole, and each note with what stands round it, the notes in red with their ids."""
    import pymupdf

    for d in ("pages", "notes"):
        (run / d).mkdir(exist_ok=True)
        for old in (run / d).glob("*.png"):
            old.unlink()
    by_page: dict[tuple[Path, int], dict[str, list[Note]]] = {}
    for i, b in builds.items():
        by_page.setdefault((b["file"], b["page"]), {})[i] = b["places"]
    for (f, n), here in by_page.items():
        page = pymupdf.open(f)[n - 1]
        for i, places in here.items():
            for note in places:
                r = pymupdf.Rect(*(v / MM for v in note.box)) + (-3, -3, 3, 3)
                page.draw_rect(r * page.derotation_matrix, color=(0.9, 0, 0), width=1.5)
                page.insert_text(pymupdf.Point(r.x0, r.y0 - 2) * page.derotation_matrix, i, fontsize=11, color=(0.9, 0, 0), fontname="hebo", rotate=page.rotation)
        name = builds[next(iter(here))]["picture"]
        z = WIDE_PX / max(page.rect.width, page.rect.height)
        page.get_pixmap(matrix=pymupdf.Matrix(z, z)).save(run / "pages" / f"{name}.png")
        for i, places in here.items():
            for k, note in enumerate(places, 1):
                x0, y0, x1, y1 = (v / MM for v in note.box)
                by = ROUND_MM / MM
                clip = pymupdf.Rect(x0 - by, y0 - by, x1 + by, y1 + by) & page.rect
                z = WIDE_PX / max(clip.width, clip.height)
                page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip).save(run / "notes" / (f"{i}.png" if k == 1 else f"{i}_{k}.png"))


def main(config: Path, run: Path, model: str, saved: bool) -> None:
    cfg = json.loads(config.read_text())
    storeys = {f"S{n}": s for n, s in enumerate(cfg["storeys"], 1)}
    run.mkdir(parents=True, exist_ok=True)
    all_found, left = find([Path(f) for f in cfg["files"]])
    found = {f"N{n}": x | {"pieces": {f"P{k}": p for k, p in enumerate(x["places"][0].pieces, 1)}} for n, x in enumerate(all_found, 1)}
    (run / "notes.json").write_text(json.dumps({i: {"file": x["file"].name, "page": x["page"], "places": len(x["places"]), "pieces": x["pieces"]} for i, x in found.items()}, indent=1))

    def ask_pieces(lot: str, ids: list[str]) -> dict:
        listed = [f"{i}\n" + "\n".join(f"  {k}: {p}" for k, p in found[i]["pieces"].items()) for i in ids]
        return ask(run, (PROMPTS / "floor_pieces.v2.md").read_text() + "\n".join(listed), model, lot, lambda y: pieces_wrong(y, ids, found))
    first: dict[tuple[str, ...], str] = {}                                    # a note printed on many sheets is asked about once: only its words are shown here
    for i, x in found.items():
        first.setdefault(tuple(x["pieces"].values()), i)
    told = answers(run, "pieces", list(first.values()), NOTES_A_CALL, saved, ask_pieces)
    if why := pieces_wrong({"N": told}, list(first.values()), found):
        raise SystemExit(f"the answer on the pieces is refused: {why}")
    said = {i: told[first[tuple(x["pieces"].values())]] for i, x in found.items()}
    builds: dict[str, dict] = {}
    pages: dict[tuple[Path, int], str] = {}
    for i, x in found.items():
        for p in printed(x["pieces"], said[i]["pieces"]) if said[i]["about"] != "not a floor" else ():
            near: list[Note] = beside(x["places"][0], x["lines"])
            builds[f"B{len(builds) + 1}"] = x | {"note": i, "printed": p, "near": {f"L{k}": ln.words for k, ln in enumerate(near, 1)},
                                                 "picture": pages.setdefault((x["file"], x["page"]), f"page{len(pages) + 1}")}
    if builds and not saved:
        pictures(run, builds)

    def ask_ties(lot: str, ids: list[str]) -> dict:
        listed = ["The storeys, lowest first: " + "; ".join(f"{i}: {s}" for i, s in storeys.items()), "The build-ups:"]
        for i in ids:
            b = builds[i]
            listed += [f"{i}: {b['picture']}, from the file \"{b['file'].name}\", page {b['page']}", f"  heading: {b['printed'].heading or 'none'}",
                       *(f"  - {y.words}" for y in b["printed"].layers), *(f"  {k}: {t}" for k, t in b["near"].items())]
        return ask(run, (PROMPTS / "floor_ties.v2.md").read_text() + "\n".join(listed), model, lot, lambda y: ties_wrong(y, ids, {i: builds[i]["near"] for i in ids}, storeys))
    ties = answers(run, "ties", list(builds), TIES_A_CALL, saved, ask_ties)
    if why := ties_wrong({"B": ties}, list(builds), {i: b["near"] for i, b in builds.items()}, storeys):
        raise SystemExit(f"the answer on the floors is refused: {why}")

    tied, not_held = [], []
    for i, b in builds.items():
        t, p = ties[i], b["printed"]
        if t["what"] == "not a floor":                            # one that may be a floor's is asked about, never dropped
            not_held.append(i)
            continue
        named = p.heading if t["named_by"] == "heading" else b["near"].get(t["named_by"], "")
        on = tuple(storeys[s] for s in storeys if s in t["storeys"]) if t["what"] == "floor" else ()
        if names_another(f"{p.heading} {named}", on):
            on = ()
        part = (named or p.heading) if t["covers"] == "part" else None
        tied.append(Tied(i, p.layers, on, part or None, t["covers"] == "whole", Source(b["file"].name, b["page"], "printed note; its floor told by the AI, by id"), named or p.heading, tuple(b["near"][k] for k in t.get("apart", ()))))
    m = BimModel()
    for s in cfg["storeys"]:
        q = m.ask("storey height and floor level not read in this step", s, (s,)).id
        m.add_storey(StoreyIn(s, Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), Source("job", 1, "the storeys given")))
    offer(m, cfg["storeys"], tied)
    floor_questions = [q for q in m.questions.values() if q.cause.startswith("what the floor is made of")]
    out = {"held": [{"id": b.id, "storeys": b.storeys, "part": b.part, "question": b.question, "file": b.source.drawing, "page": b.source.page, "how": b.source.how,
                     "layers": [{"words": x.words, "thickness_mm": x.thickness and round(x.thickness.number * 1000, 3)} for x in b.layers]} for b in m.build_ups.values()],
           "questions": [{"storey": q.storey, "cause": q.cause} for q in floor_questions],
           "not_a_floor": [{"id": i, "file": builds[i]["file"].name, "page": builds[i]["page"], "why": ties[i].get("why", "")} for i in not_held],
           "tied": {t.id: {"storeys": t.storeys, "part": t.part, "sure": t.sure, "file": t.source.drawing, "page": t.source.page, "layers": [x.words for x in t.layers],
                             "asked_about": {"labels": t.apart, "sizes": [x.words for x in t.layers if size_apart(x.words)]}} for t in tied},
           "not_asked": dict(left)}
    (run / "build_ups.json").write_text(json.dumps(out, indent=1))
    print(f"{len(found)} notes, {len(builds)} may be floors, {len(tied)} tied or asked about; held {len(m.build_ups)}; questions {len(floor_questions)}; notes the AI was not asked about: {dict(left)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--saved", action="store_true")
    z = ap.parse_args()
    main(z.config, z.out, z.model, z.saved)
