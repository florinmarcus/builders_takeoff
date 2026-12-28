"""Scratch (W1.274, W1.282): the front door. A folder in; the job record, the settings of every floor and the questions out.

    python proto/w1274/start.py FOLDER OUT [--model opus] [--no-ai] [--minutes N]

OUT/record.json: every page, every drawing on it with its box, the plans to measure from and why, the ledger (one end for every file, page and drawing), the time of each step.
OUT/questions/Q1.json, Q1.png ...: written as each one comes up. OUT/settings/FLOOR/config.json and sheets.json: what `proto/w1232` takes.
`--minutes`: stop looking at pages, and later naming drawings, after so long, and say how far it got. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "w1232")]
from trace_walls import ask

from bim.reader.job.drawing_list import (
    Page,
    Question,
    nameless,
    one_a_cause,
    read_page,
    renamed,
    settled,
)
from bim.reader.job.ledger import ENDS, Lost, balance
from bim.reader.job.level_sheet import read_level_sheet
from bim.reader.job.page_view import MM, view
from bim.reader.job.plan_choice import (
    Choice,
    Floor,
    choose,
    much_smaller,
    not_in_folder,
    sheets_not_sent,
)
from bim.reader.job.revisions import drop_old
from bim.reader.job.scale_check import ScaleSaid, check, dimensions
from bim.reader.job.storeys import STOREYS
from bim.reader.job.titles import KINDS

PROMPT = HERE / "prompts" / "name_drawings.v2.md"
AT_ONCE = 12                     # pictures in one question to the AI
MORE_MM = 45.0                   # the dimensions stand round a drawing
PICTURES = 12                    # of one question; it lists the file and page of every place
DEEP_OR_HIGH = re.compile(r"basement [2-9]|floor (?:9|[1-9]\d)")
SAID = {*KINDS, "other", "more than one drawing here"}
NO_SHEETS = ("thumbs.db", "desktop.ini", "ds_store")
NOT_COVERED = [{"what": "Linings", "note": "a lining moves a wall's face; not measured"}, {"what": "Heights", "note": "not read from the sections yet"}]


def is_floor(name: str) -> bool:
    return name in STOREYS or bool(DEEP_OR_HIGH.fullmatch(name))


class Job:
    def __init__(self, folder: Path, out: Path):
        self.folder, self.out, self.start, self.steps, self.asked = folder, out, time.time(), [], []
        self.files = sorted(p for p in folder.rglob("*") if p.is_file())
        self.at: dict[str, tuple[Path, int]] = {}                      # page id: file, page (0-based)
        self.pages: list[Page] = []
        self.ends: dict[str, tuple[str, str]] = {}                     # a file's, by its path in the folder
        (out / "questions").mkdir(parents=True, exist_ok=False)

    def step(self, name: str, since: float) -> None:
        self.steps.append({"step": name, "seconds": round(time.time() - since, 1)})
        print(f"[{time.time() - self.start:6.1f} s] {name}", flush=True)

    def ask(self, q: Question) -> None:
        """Kept at once, with a picture of the first places and the file and page of every one."""
        i = f"Q{len(self.asked) + 1}"
        pics = []
        for n, (page, box) in enumerate(q.where[:PICTURES], 1):
            pics.append(f"{i}{'' if n == 1 else f'_{n}'}.png")
            self.picture(page, box, self.out / "questions" / pics[-1], 1400)
        places = [f"{self.name_of(self.at[p][0])}, page {self.at[p][1] + 1}" for p, _ in q.where]
        got = {"id": i, **asdict(q), "pictures": pics, "places": places, "not_pictured": len(places) - len(pics), "after_seconds": round(time.time() - self.start, 1)}
        self.asked.append(got)
        (self.out / "questions" / f"{i}.json").write_text(json.dumps(got, indent=1))
        print(f"  {i} {q.cause}: {q.unclear}", flush=True)

    def picture(self, page: str, box, to: Path, px: int) -> None:
        pdf, n = self.at[page]
        pg = pymupdf.open(pdf)[n]
        clip = pymupdf.Rect(*(v / MM for v in box)) & pg.rect if box else pg.rect
        z = px / max(clip.width, clip.height)
        pg.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, alpha=False).save(to)

    def name_of(self, f: Path) -> str:
        return str(f.relative_to(self.folder))

    def look(self, minutes: float | None) -> None:
        seen: dict[str, str] = {}
        for f in self.files:
            name, closed = self.name_of(f), ""
            if f.name.lower() in NO_SHEETS or f.name.startswith((".", "~$")):
                self.ends[name] = ("left out", "a file of the computer's own")
                continue
            mark = hashlib.sha256(f.read_bytes()).hexdigest()
            if mark in seen:
                self.ends[name] = ("left out", f"the same file as {seen[mark]}")
                continue
            seen[mark] = name
            if f.suffix.lower() != ".pdf":
                self.ends[name] = ("asked", "not a PDF")
                continue
            try:
                doc = pymupdf.open(f)
                many = 0 if doc.needs_pass else doc.page_count
                closed = "locked with a password" if doc.needs_pass else "" if many else "it has no page"
            except (pymupdf.FileDataError, RuntimeError) as e:
                many, closed = 0, f"does not open ({type(e).__name__})"
            for n in range(many):
                if minutes and time.time() - self.start > 60 * minutes:
                    closed = f"pages {n + 1} to {many}, out of time"
                    break
                try:
                    seen_ = view(f, n, doc)
                except (pymupdf.FileDataError, RuntimeError) as e:
                    closed = f"{closed}, " * bool(closed) + f"page {n + 1} does not open ({type(e).__name__})"
                    continue
                i = len(self.pages) + 1
                self.at[f"P{i}"] = (f, n)
                self.pages.append(read_page(i, seen_, 1 + sum(len(p.drawings) for p in self.pages)))
            self.ends[name] = ("asked", closed) if closed else ("used", f"{many} page(s) read")

    def ledger(self, choice: Choice, asks: list[Question]) -> list:
        """One line for each file, page and drawing; one with no end stops the run."""
        ends, items = dict(self.ends), {self.name_of(f): "a file" for f in self.files}
        ends |= choice.ends() | {i: ("asked", q.cause) for q in asks for i in q.about}
        for p in self.pages:
            items |= {p.id: f"page {p.view.page} of {p.view.file}"} | {d.id: f"{d.said.kind or 'a drawing'} \"{d.title}\" on {p.id}" for d in p.drawings}
            of = [ends[d.id][0] for d in p.drawings if d.id in ends]
            if p.instead:
                ends[p.id] = ("left out", p.why)
            elif of:                                                  # a page ends as the best of its drawings; each has a line of its own
                ends[p.id] = (min(of, key=ENDS.index), "see its drawings")
        return balance(items, ends)

    def name(self, model: str, minutes: float | None) -> int:
        """The AI names, by id, what no words name, those with room names in them first. Two tries a batch; refused twice: those drawings stay unnamed, and are asked about.
        Where the AI cannot be reached or does not answer in time, nothing more is asked of it; the run goes on."""
        todo = sorted(nameless(self.pages), key=lambda d: (-min(d.rooms, 5), int(d.id[1:])))
        words: dict[str, tuple[str, str, str]] = {}
        for k in range(0, len(todo), AT_ONCE):
            if minutes and time.time() - self.start > 60 * minutes:
                break
            batch, run = todo[k:k + AT_ONCE], self.out / "named" / f"b{k // AT_ONCE + 1}"
            (run / "name").mkdir(parents=True)
            for d in batch:
                self.picture(d.page, d.box if len(self.page(d.page).drawings) > 1 else None, run / "name" / f"{d.id}.png", 1500)
            for go in (1, 2):
                try:
                    got = ask(run, PROMPT.read_text() + ", ".join(d.id for d in batch), model, f"names{go}")["D"]
                    if set(got) == {d.id for d in batch} and all(x["kind"] in SAID and (is_floor(x["storey"]) or x["storey"] in ("", "cannot tell")) for x in got.values()):
                        words |= {i: (x["kind"], x["storey"] if is_floor(x["storey"]) and x["kind"].endswith("plan") else "", x["status"] if x["status"] in ("existing", "proposed") else "") for i, x in got.items()}
                        break
                except (OSError, subprocess.SubprocessError) as e:
                    self.step(f"the AI did not answer: {type(e).__name__}; {len(todo) - len(words)} drawings stay unnamed", time.time())
                    self.pages = [renamed(p, words) for p in self.pages]
                    return len(words)
                except Exception as e:  # noqa: BLE001  whatever it wrote, the run goes on, and what it did not name is asked about
                    print("  an answer refused:", type(e).__name__, flush=True)
        self.pages = [renamed(p, words) for p in self.pages]
        return len(words)

    def page(self, i: str) -> Page:
        return self.pages[int(i[1:]) - 1]

    def drawing(self, i: str):
        return next(d for p in self.pages for d in p.drawings if d.id == i)

    def dimensions(self, i: str) -> list[tuple[float, float]]:
        d = self.drawing(i)
        v = self.page(d.page).view
        others = [o.box for o in self.page(d.page).drawings if o.id != i and o.box]
        x0, y0, x1, y1 = d.box
        box = [max(0.0, x0 - MORE_MM), max(0.0, y0 - MORE_MM), min(v.width, x1 + MORE_MM), min(v.height, y1 + MORE_MM)]
        for o in others:                                             # not over the middle to the drawing beside it
            if o[0] >= x1:
                box[2] = min(box[2], (x1 + o[0]) / 2)
            if o[2] <= x0:
                box[0] = max(box[0], (x0 + o[2]) / 2)
        pdf, n = self.at[d.page]
        return dimensions(read_level_sheet(pdf, n, tuple(box), None, i))

    def one_page(self, page: str) -> Path:
        """The rough reader opens a file's first page: a later page goes in a file of its own."""
        pdf, n = self.at[page]
        doc = pymupdf.open(pdf)
        if doc.page_count == 1:
            return pdf.resolve()
        to = self.out / "pages" / f"{page}.pdf"
        if not to.exists():
            to.parent.mkdir(exist_ok=True)
            new = pymupdf.open()
            new.insert_pdf(doc, from_page=n, to_page=n)
            new.save(to)
        return to.resolve()


def scale_question(d, s: ScaleSaid, where: str) -> Question:
    return Question("the scale of a plan", f"{where}: {'; '.join(s.doubts)}.", tuple(dict.fromkeys([*(f"1:{x}" for x in (s.stated, s.scale) if x), "give one known dimension on it"])),
                    f"Every length and area of {where}.", f"Measured at 1:{s.scale}." if s.scale else "Not measured.", ((d.page, d.box),))


def settings(job: Job, choice: Choice, scales: dict[str, ScaleSaid]) -> list[dict]:
    blank_pdf, blank_walls = job.out / "settings" / "no_ceiling_plan.pdf", job.out / "settings" / "no_new_walls.json"
    blank_pdf.parent.mkdir()
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "No ceiling plan in this job")
    doc.save(blank_pdf)
    blank_walls.write_text(json.dumps({"types": {}, "walls": {}}))
    live = [d for p in job.pages if not p.instead for d in p.drawings]
    doors = [d for d in live if "schedule" in (d.said.kind, *d.said.also) and re.search(r"\bdoors?\b", d.title, re.IGNORECASE)]

    def of(d, floor: Floor) -> bool:
        """A door schedule that names no other building, floor or part than this one's."""
        return any(floor.covers(Floor(s, d.said.building, d.said.part)) for s in d.said.storeys or (floor.storey,))
    out, many = [], len({p.building for p in choice.plans}) > 1
    for p in choice.plans:
        d, s = job.drawing(p.drawing), scales[p.drawing]
        if not s.scale:
            continue
        name = " ".join(x for x in (p.building.capitalize() if many else "", p.storey if re.match(r"level|floor|basement|mezzanine|attic", p.storey) else f"{p.storey} floor", f"part {p.part}" if p.part else "") if x)
        folder = re.sub(r"[^a-z0-9]+", "-", name.lower().replace(" -", " minus ")).strip("-")
        to = next(x for n in range(1, 99) if not (x := job.out / "settings" / (folder if n == 1 else f"{folder}-{n}")).exists())
        to.mkdir()
        plan = job.one_page(d.page)
        ceiling = job.drawing(p.ceiling) if p.ceiling else None
        same = [str(job.one_page(o.page)) for o in map(job.drawing, p.others) if o.page != d.page and (not p.part or o.said.part in ("", p.part))]      # of this building and part alone
        number = job.page(d.page).block.number or f"{d.page} (no number read)"
        got = {"plan": str(plan), "plan_number": number, "storey": name[0].upper() + name[1:], "plan_box_mm": [round(v, 1) for v in d.box], "scale": s.scale,
               "ceilings": str(job.one_page(ceiling.page) if ceiling else blank_pdf.resolve()), "ceilings_number": job.page(ceiling.page).block.number if ceiling else "none",
               "new_walls": str(blank_walls.resolve()), "not_covered": NOT_COVERED}
        (to / "config.json").write_text(json.dumps(got, indent=1))
        (to / "sheets.json").write_text(json.dumps({"schedules": list(dict.fromkeys(str(job.one_page(o.page)) for o in doors if of(o, p.floor))), "plans": list(dict.fromkeys(same))}, indent=1))
        out.append({"floor": got["storey"], "settings": str(to), "drawing": d.id})
    return out


def main(folder: Path, out: Path, model: str, ai: bool, minutes: float | None) -> None:
    job = Job(folder, out)
    print(f"{len(job.files)} files", flush=True)
    t = time.time()
    job.look(minutes)
    job.step(f"looked at {len(job.pages)} pages, {sum(len(p.drawings) for p in job.pages)} drawings", t)
    t = time.time()
    job.pages, asks = drop_old(settled(job.pages))
    if ai and nameless(job.pages):
        job.step(f"the AI named {job.name(model, minutes)} drawings", t)
        t = time.time()
    job.pages = settled(job.pages)
    first = choose(job.pages)
    rivals = {i for p in first.plans if (alike := [o for o in p.others if job.drawing(o).said.rank == job.drawing(p.drawing).said.rank]) for i in (p.drawing, *alike)}
    values = {i: job.dimensions(i) for i in rivals}
    choice = choose(job.pages, {i: len(v) for i, v in values.items()})
    if closed := [f"{f}: {why}" for f, (end, why) in job.ends.items() if end == "asked"]:
        asks.insert(0, Question("a file we could not read", f"{'; '.join(closed)}.", ("it will be sent again, as a PDF", "carry on without it"), "What is in it is in no quantity.", "We carry on without it."))
    for q in [*asks, *choice.questions, *one_a_cause([*sheets_not_sent(job.pages), *not_in_folder(job.pages, [f.name for f in job.files])])]:
        job.ask(q)
    job.step(f"chose {len(choice.plans)} plans", t)
    t = time.time()
    scales, doubts = {}, []
    for p in choice.plans:
        d = job.drawing(p.drawing)
        page = job.page(d.page)
        scales[d.id] = check(values.get(d.id) or job.dimensions(d.id), d.scales, page.view.paper, page.block.size)
        if scales[d.id].doubts:
            doubts.append(scale_question(d, scales[d.id], str(p.floor)))
    small = much_smaller([(p, job.drawing(p.drawing), scales[p.drawing].scale) for p in choice.plans])
    for q in [*one_a_cause(doubts), *small]:
        job.ask(q)
    job.step("checked the scales", t)
    t = time.time()
    lines, fault = [], None
    try:
        lines = job.ledger(choice, asks)
    except Lost as e:
        fault = e                                                    # raised once the record is written, so that it can be looked into
    floors = [] if fault else settings(job, choice, scales)
    job.step(f"wrote the settings of {len(floors)} floors", t)
    pages = [{"id": p.id, "file": p.view.file, "page": p.view.page, "size_mm": [round(p.view.width), round(p.view.height)], "paper": p.view.paper, "number": p.block.number,
              "number_how": p.block.number_how, "revision": p.block.revision, "title": p.block.title, "stated_scale": p.block.scales, "stated_size": p.block.size, "instead": p.instead,
              "texts": len(p.view.texts), "pictures": p.view.pictures,
              "drawings": [{**asdict(d), "storey": d.storey, "scale_check": asdict(scales[d.id]) if d.id in scales else None} for d in p.drawings]} for p in job.pages]
    handed = [{**h, "title": d.title, "file": job.page(d.page).view.file, "page": job.page(d.page).view.page, "box": d.box} for h in choice.handed_on for d in [job.drawing(h["drawing"])]]
    (out / "record.json").write_text(json.dumps({"files": len(job.files), "ledger": [asdict(x) for x in lines], "handed_on": handed, "pages": pages, "plans": [asdict(p) for p in choice.plans], "left_out": choice.left_out,
                                                 "floors": floors, "questions": [q["id"] for q in job.asked], "steps": job.steps, "seconds": round(time.time() - job.start, 1)}, indent=1))
    if fault:
        raise fault
    for p in choice.plans:
        d, s = job.drawing(p.drawing), scales[p.drawing]
        print(f"{p.building} {p.storey} {p.part}: {d.id} on {d.page} ({job.page(d.page).block.number}), 1:{s.scale} {s.how} ({s.fit} of {s.of}), box {[round(v) for v in d.box]}; {p.why}")
    print(f"left out: {choice.left_out}\n{len(job.asked)} questions; {time.time() - job.start:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--minutes", type=float)
    a = ap.parse_args()
    main(a.folder, a.out, a.model, not a.no_ai, a.minutes)
