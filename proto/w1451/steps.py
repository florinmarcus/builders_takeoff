"""Today's scripts handed to the single run (design: architecture/design/run.md): the rooms reading of `proto/w1232/` and the list's checks of `proto/w1272/`, as they are."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from bim.draft import takeoff as dr
from bim.draft import workbook
from bim.joblist.answers import Answer
from bim.joblist.held import Reading, hold
from bim.joblist.not_counted import named, not_counted
from bim.reader.job.scale_check import drawing_scale
from bim.reader.not_supported import NotSupported, check
from bim.run.gates import Floor, Page, Refused
from bim.run.money import Asked
from bim.run.proposed import Search, Shown
from bim.run.run import Read, slug
from bim.run.status import DONE, FAILED, STARTED
from proto.w1232.schedules import NEVER, closed
from proto.w1272 import house
from proto.w1451 import pictures

READER = ROOT / "proto" / "w1232"
PDF = threading.Lock()                    # two floors are read at once, and PyMuPDF is for one thread at a time: only the scripts run side by side
STAIRS = "stairs"
ASKS = ("trace_walls", "label", "look_again", "glass", "doors", STAIRS)          # those that ask the AI, by its name


FAULT = "a fault in the program, not an answer of the AI, so doing it again will not mend it: "          # a script that stops by plan says why in a line, and leaves no traceback
PATH = re.compile(r"[A-Za-z]:[\\/]|\\\\|(?<!\w)[/~]\S")                 # a folder of Linux, a Mac or Windows, or what may be one
ONCE = "Each floor was read once, and that one reading is laid beside itself here. Where this says that two readings agree, it proves nothing."


# The scale finder speaks to whoever writes a settings file; at gate 2 a person writes an answer, and its words are other ones (`bim/run/gates.py`).
AS_ANSWER = (('"scale_sure"', '"sure"'), ('its id as "scale_id"', 'that scale as "scale"'), ("to the settings", "to your answer"), ("in the settings", "in your answer"), ("by the settings", "by a person"),
             ("The settings say", "A person said"), ("; the settings say", "; a person said"))


def plain(how: str) -> str:
    """What the scale finder says, in the words the answer file takes."""
    for a, b in AS_ANSWER:
        how = how.replace(a, b)
    return how


def shared(failed: str) -> str:
    """Why a step failed, for the draft and the status file: they are passed on, and a path may hold a person's name. Of a crash only its kind; the terminal says its last line, the step's log all."""
    step, _, said = failed.partition(": ")
    if said.startswith(FAULT):
        kind = said.removeprefix(FAULT).split(":")[0]
        return f"{step}: {FAULT}{kind if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]*', kind) else 'the terminal says which'}"
    return f"{step}: the terminal says why" if PATH.search(said) else failed


class Scripts:
    """`folder`: the job's PDFs. `model`: which AI the reading asks; none: as each script has it. `command`: what to type so that a floor goes on from the step that failed."""

    def __init__(self, folder: Path, model: str | None = None, command: Callable[[str], str] = lambda _: "") -> None:
        self.folder, self.model, self.command = folder, model, command
        self.found: dict = {}                                 # what the search for schedules saved, its files as `Page` names them
        self.failed: dict[str, str] = {}                      # "First floor is", or "The stairs of First floor are" (not read): why, and what to type, for the terminal

    def pages(self) -> list[Page]:
        out = []
        for path in sorted(p for p in self.folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"):
            with pymupdf.open(path) as pdf:
                out += [Page(path.relative_to(self.folder).as_posix(), n) for n in range(1, len(pdf) + 1)]
        return out

    def show_pages(self, to: Path) -> None:
        pictures.pages(self.folder, self.pages(), to)

    # ---- the schedules nobody listed ---------------------------------------------------------------------------------------------------------

    def search_key(self, floors: Sequence[Floor]) -> str:
        """The mark of all the search stands on: every PDF by its name, the names nobody may open, the plans and their boxes."""
        files = sorted(p for p in self.folder.rglob("*") if p.is_file() and (p.suffix.lower() == ".pdf" or p.name == NEVER))
        on = [[[p.relative_to(self.folder).as_posix(), "" if closed(str(p)) else hashlib.sha256(p.read_bytes()).hexdigest()] for p in files], [[f.plan.file, f.plan.page, f.box_mm, f.name] for f in floors]]
        return hashlib.sha256(json.dumps(on).encode()).hexdigest()[:10]

    def schedules(self, floors: Sequence[Floor], at: Path) -> Search:
        out, failed = at / "found.json", at / "failed.json"
        if not (out.exists() or failed.exists()):
            print("The search for door and window schedules", flush=True)
            with PDF:
                plans = [self._one(f.plan, at / f"plan {n}.pdf") for n, f in enumerate(floors, 1)]
            for n, (f, plan) in enumerate(zip(floors, plans, strict=True), 1):
                _save(at / f"floor {n}.json", {"plan": str(plan), "storey": f.name, "plan_box_mm": list(f.box_mm)})
            files = dict.fromkeys(str(self.folder.absolute() / p.file) for p in self.pages())
            r = subprocess.run([sys.executable, str(READER / "schedules.py"), str(new := at / "found.new"), "--floors", *(str(at / f"floor {n}.json") for n in range(1, len(floors) + 1)), "--files", *files], capture_output=True, text=True, check=False)
            (at / "log.txt").write_text(r.stdout + "\n--ERR--\n" + r.stderr)
            if r.returncode:
                _save(failed, f"the search: {FAULT if 'Traceback' in r.stderr else ''}{(r.stderr.strip().splitlines() or ['it gave no reason'])[-1]}")
            else:
                new.replace(out)
        if failed.exists():
            why = json.loads(failed.read_text())
            self.failed["The schedules nobody listed are"] = f"{why.rstrip('.')}. To search again, remove the folder {at} and start the run again"
            return Search(failed=shared(why).rstrip("."))
        got = json.loads(out.read_text())

        def name(file: str) -> str:
            return Path(file).relative_to(self.folder.absolute()).as_posix()
        self.found = {k: [{**x, "file": name(x["file"]), "copies": [[name(f), n] for f, n in x["copies"]]} for x in got[k]] for k in ("sheets", "doubted")} | {"doors": [name(f) for f in got["doors"]]}
        return Search(tuple(Shown(Page(x["file"], x["page"]), tuple(x["tags"]), tuple(Page(*c) for c in x["copies"]), k == "sheets") for k in ("sheets", "doubted") for x in self.found[k]), tuple(got["said"]))

    def show_some(self, pages: Sequence[Page], to: Path) -> None:
        pictures.pages(self.folder, pages or self.pages(), to)

    def _found(self, f: Floor, at: Path) -> Path:
        """The search's list with only the pages a person said yes to, each file copied. In a copy a page they took off is an empty one, so that every other keeps its number."""
        def places(x: Mapping) -> list[Page]:
            return [Page(x["file"], x["page"]), *(Page(*c) for c in x["copies"])]
        use = {k: [x for x in self.found[k] if places(x)[0] in f.found] for k in ("sheets", "doubted")}
        off = {p for k in use for x in self.found[k] if x not in use[k] for p in places(x)}
        copy: dict[str, str] = {}
        (at / "found").mkdir(exist_ok=True)
        for file in dict.fromkeys(p.file for of in use.values() for x in of for p in places(x)):
            to = at / "found" / file.replace("/", " - ")                       # a question names the file, so its name says where it lies
            while str(to) in copy.values():
                to = to.with_name(f"_{to.name}")
            if gone := sorted(p.page - 1 for p in off if p.file == file):
                with pymupdf.open(self.folder / file) as pdf:
                    for n in gone:
                        r = pdf[n].rect
                        pdf.delete_page(n)
                        pdf.new_page(n, width=r.width, height=r.height)
                    pdf.save(to, garbage=3)
            else:
                shutil.copyfile(self.folder / file, to)
            copy[file] = str(to)
        _save(at / "found.json", {**{k: [{**x, "file": copy[x["file"]], "copies": [[copy[c], n] for c, n in x["copies"]]} for x in of] for k, of in use.items()}, "doors": [copy[x] for x in self.found["doors"] if x in copy]})
        return at / "found.json"

    def key(self, f: Floor) -> str:
        """The mark of all a reading stands on."""
        def sheet(p: Page | None) -> list | None:
            return [hashlib.sha256((self.folder / p.file).read_bytes()).hexdigest(), p.page] if p else None
        on = [sheet(f.plan), f.box_mm, f.name, f.number, f.scale, f.sure, sheet(f.ceilings), *([sheet(p) for p in of] for of in (f.schedules, f.plans, *([f.found] if f.found else [])))]          # with none found, the mark is the one of a run made before the search was
        return hashlib.sha256(json.dumps(on).encode()).hexdigest()[:10]

    # ---- one floor ---------------------------------------------------------------------------------------------------------------------------

    def read(self, f: Floor, at: Path, tell: Callable[..., None]) -> Read:
        at.mkdir(parents=True, exist_ok=True)
        log = at / "steps.json"
        with PDF:
            plan = self._one(f.plan, at / "plan.pdf")
            try:
                check(plan, 0, list(f.box_mm))
            except NotSupported as e:
                return Read(None, "", str(e))
            got = json.loads(log.read_text()) if log.exists() else {}
            if "how" not in got:
                s = drawing_scale(plan, 0, f.box_mm, f.scale, None, sure=f.sure)
                got = {"scale": s.scale, "how": s.how, "done": [], "failed": ""}
                _save(log, got)
            if got["scale"] is None:
                return Read(None, plain(got["how"]))
            steps = self._steps(f, at, plan, got["scale"])
        no_stairs = ""
        for n, (name, *args) in enumerate(steps, 1):
            step = f"{n:02} {name}"
            if step in got["done"]:
                continue
            if not got["failed"]:
                print(f"{f.name}: {step}", flush=True)
                tell(step, STARTED)
                r = subprocess.run([sys.executable, str(READER / f"{name}.py"), *args, *(["--model", self.model] if self.model and name in ASKS else [])], capture_output=True, text=True, check=False)
                (at / f"log {step}.txt").write_text(r.stdout + "\n--ERR--\n" + r.stderr)
                if r.returncode:
                    got["failed"] = f"step {step}: {FAULT if 'Traceback' in r.stderr else ''}{(r.stderr.strip().splitlines() or ['it gave no reason'])[-1]}"
                else:
                    got["done"].append(step)
                _save(log, got)
                if got["failed"]:
                    tell(step, FAILED, why=shared(got["failed"]))
                else:
                    tell(step, DONE)
            if got["failed"]:
                on = f". {'Once that is mended, to' if FAULT in got['failed'] else 'To'} go on from that step, "
                self.failed[f"The stairs of {f.name} are" if name == STAIRS else f"{f.name} is"] = f"{got['failed'].rstrip('.')}{on}type: {self.command(f.name)}"
                why = f"{shared(got['failed']).rstrip('.')}{on}start the same run again with --read-again '{f.name}'"
                if name != STAIRS:
                    return Read(got["scale"], plain(got["how"]), why)
                no_stairs = why                               # the last steps, and no other stands on them: the floor is listed without
                break
        with PDF:
            return Read(got["scale"], plain(got["how"]), no_stairs=no_stairs, seen={**pictures.longest(plan, f.box_mm, got["scale"], got["how"]), "not_counted": named(not_counted(hold([self.reading(f, at)])))})

    def again(self, name: str, at: Path) -> int:
        """Forget why a floor, or its stairs alone, could not be read, so that it goes on from the step that failed. One read whole stays as it is: its answers stand on it."""
        n = 0
        for log in (at / slug(name)).glob("*/steps.json"):
            got = json.loads(log.read_text())
            if got["failed"]:
                _save(log, {**got, "failed": ""})
                n += 1
        return n

    def _one(self, p: Page, to: Path) -> Path:
        """One page as a file of its own: the scripts read the first page of a file."""
        if not to.exists():
            to.parent.mkdir(parents=True, exist_ok=True)
            with pymupdf.open(self.folder / p.file) as pdf:
                pdf.select([p.page - 1])
                pdf.save(new := to.with_suffix(".new"))
            new.replace(to)                                   # whole or not at all, as `_save`
        return to

    def _steps(self, f: Floor, at: Path, plan: Path, scale: float) -> list[list[str]]:
        """The order of `proto/w1232/README.md`: the first look, the second look, the glass, the doors, the stairs."""
        if not (at / "config.json").exists():
            blank = at / "no ceiling plan.pdf"
            if not f.ceilings:
                pdf = pymupdf.open()
                pdf.new_page()
                pdf.save(blank)
            _save(at / "new_walls.json", {"types": {}, "walls": {}})
            _save(at / "sheets.json", {**{k: [str(self._one(p, at / f"{k} {n}.pdf")) for n, p in enumerate(of, 1)] for k, of in (("schedules", f.schedules), ("plans", f.plans))}, **({"found": str(self._found(f, at))} if f.found else {})})
            _save(at / "config.json", {"plan": str(plan), "ceilings": str(self._one(f.ceilings, at / "ceilings.pdf") if f.ceilings else blank), "new_walls": str(at / "new_walls.json"), "plan_number": f.number,
                                       "ceilings_number": "given at gate 1" if f.ceilings else "none", "storey": f.name, "plan_box_mm": list(f.box_mm), "not_covered": [],
                                       **({"scale": f.scale, "scale_sure": f.sure} if f.scale else {})})
        if not (of_stairs := at / "stairs" / "settings.json").exists():             # its own file: the scale here is the one found, and in config.json a scale is one that a person gave
            of_stairs.parent.mkdir(exist_ok=True)
            with pymupdf.open(plan) as pdf:
                r = pdf[0].rect
            _save(of_stairs, {"pdf": str(plan), "page": 0, "scale": scale, "box": [v * pictures.PT / long for v, long in zip(f.box_mm, (r.width, r.height) * 2, strict=True)]})
        c, first = str(at / "config.json"), at / "run"
        again, glass = first / "again", first / "again" / "glass"

        def rounds(run: Path, *before: str) -> list[list[str]]:
            return [["build", c, str(run)], ["label", c, str(run), "gaps", *before], ["build", c, str(run)], ["label", c, str(run), "rooms", *before], ["build", c, str(run)]]
        return [["find", c, str(first)], ["trace_walls", str(first)], ["label", c, str(first), "names"], *rounds(first), ["look_again", c, str(first)], *rounds(again, "--before", str(first)),
                ["glass", c, str(again)], ["build", c, str(glass)], ["label", c, str(glass), "rooms", "--before", str(again)], ["build", c, str(glass)],
                ["doors", c, str(glass), str(at / "sheets.json"), str(first / "doors")], *([STAIRS, str(of_stairs), str(of_stairs.parent), x] for x in ("find", "ask", "measure"))]

    # ---- the readings, the list, the draft ---------------------------------------------------------------------------------------------------

    def _storey(self, f: Floor, at: Path, scale: float) -> dict:
        r = [str(at / "run" / "again" / "glass" / "answers.json"), str(at / "run" / "doors" / "doors.json")]
        stairs = {} if json.loads((at / "steps.json").read_text())["failed"] else {"stairs": [str(at / "stairs" / "stairs.json")] * 2}
        return {"name": f.name, "plan": str(self.folder / f.plan.file), "box_mm": list(f.box_mm), "scale": scale, "readings": [r, r], **stairs, "sheet": f.number, "page": f.plan.page}

    def reading(self, f: Floor, at: Path) -> Reading:
        return house.reading({"storeys": [self._storey(f, at, json.loads((at / "steps.json").read_text())["scale"])]}, 0)[0]

    def show_floor(self, f: Floor, at: Path, got: Read, to: Path) -> None:
        pictures.floor(at / "plan.pdf", f, self.reading(f, at) if got.scale else None, got.seen, to)

    def show_doubt(self, x: Asked, floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None:
        pictures.doubt(self.folder, x, floors, to)

    def check(self, floors: Sequence[tuple[Floor, Path, float]], answers: Sequence[Answer], to: Path) -> list[str]:
        """The checks of `house.py` on these floors, its list and what it printed saved beside each other. Returns those that did not pass."""
        to.mkdir(parents=True, exist_ok=True)
        _save(to / "house.json", {"job": self.folder.name, "notes": [ONCE], "storeys": [self._storey(*x) for x in floors]})
        _save(to / "answers.json", {"answers": [{"question": a.question, "spots": dict(a.spots)} for a in answers]})
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                house.main(to / "house.json", to, to / "answers.json")
        except SystemExit as e:
            raise Refused(str(e)) from e
        finally:
            (to / "checks.txt").write_text(f"{ONCE}\n\n{said.getvalue()}")
        return json.loads((to / "list.json").read_text())["missed_marks"]

    def write(self, d: dr.Draft, notes: Sequence[str], to: Path) -> Path:
        to.mkdir(parents=True, exist_ok=True)
        job = self.folder.resolve().name
        return workbook.write(d, job, to / f"{job} draft take-off.xlsx", notes)


def _save(path: Path, what: object) -> None:
    """Whole or not at all: a run stopped halfway through writing finds the file it had."""
    new = path.with_suffix(".new")
    new.write_text(json.dumps(what, indent=1))
    new.replace(path)
