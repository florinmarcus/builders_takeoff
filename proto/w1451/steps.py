"""Today's scripts handed to the single run (design: architecture/design/run.md): the rooms reading of `proto/w1232/` and the list's checks of `proto/w1272/`, as they are."""
from __future__ import annotations

import contextlib
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, replace
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from bim.bimmodel import Source
from bim.draft import takeoff as dr
from bim.draft import workbook
from bim.joblist import old_walls
from bim.joblist.answers import Answer
from bim.joblist.held import Held, Reading, hold
from bim.joblist.not_counted import Space, asked, marks, named, not_counted
from bim.joblist.stairs import Seen
from bim.reader.job.plan_lines import of_sheet
from bim.reader.job.scale_check import drawing_scale
from bim.reader.not_supported import NotSupported, check
from bim.run import ask_job, by_type, large_gap, old_plans, on_picture, whole
from bim.run import floor_questions as fq
from bim.run.gates import Floor, Page, Refused
from bim.run.job import Found
from bim.run.money import Asked
from bim.run.run import AGAIN, STANDS, Read, noted, read_anew, slug
from bim.run.status import DONE, FAILED, STARTED
from proto.w1232.schedules import closed
from proto.w1272 import house
from proto.w1451 import pictures

READER = ROOT / "proto" / "w1232"
# the steps that are product code by now (#335): each a module of `bim/reader/floor/`, and still a process of its own
MOVED = {"find": "find", "trace_walls": "look_walls", "label names": "look_names", "label gaps": "look_gaps", "label rooms": "look_rooms"}
PDF = threading.Lock()                    # two floors are read at once, and PyMuPDF is for one thread at a time: only the scripts run side by side
STAIRS = "stairs"
SHOWN = "shown.txt"                       # beside the question of what the job is: where its pictures were put
ASKS = ("trace_walls", "label", "look_again", "glass", "doors", STAIRS)          # those that ask the AI, by the name it has in the log


FAULT = "a fault in the program, not an answer of the AI, so doing it again will not mend it: "          # a script that stops by plan says why in a line, and leaves no traceback
PATH = re.compile(r"[A-Za-z]:[\\/]|\\\\|(?<!\w)[/~]\S")                 # a folder of Linux, a Mac or Windows, or what may be one
EDGE = "beyond the edge of this picture"
OLD_PLAN, OLD_WALLS = "old plan.pdf", "old walls.json"                   # the plan as it is now, by itself, and what each wall is by it
ANEW = "-again"                            # ends the mark of a floor's second reading
ONCE = "Each floor stands on one reading, and that one is laid beside itself here. Where this says that two readings agree, it proves nothing."


# The scale finder speaks to whoever writes a settings file; at gate 2 a person writes an answer, and its words are other ones (`bim/run/gates.py`).
AS_ANSWER = (('"scale_sure"', '"sure"'), ('its id as "scale_id"', 'that scale as "scale"'), ("to the settings", "to your answer"), ("in the settings", "in your answer"), ("by the settings", "by a person"),
             ("The settings say", "A person said"), ("; the settings say", "; a person said"))


def left_out(held: Held, stairs: Sequence[Seen], box_mm: Sequence[float], scale: float) -> dict:
    """What the second stop says and shows of the spaces that are not counted; a floor with none in no room has no word of such.
    One whose place lies outside the picture, the plan's box, has no mark on it, and the question says so."""
    def is_shown(s: Space) -> bool:
        x, y = (v * 1000 / scale for v in s.at or (0.0, 0.0))
        return not s.at or box_mm[0] <= x <= box_mm[2] and box_mm[1] <= -y <= box_mm[3]
    of = [s if is_shown(s) else replace(s, called=f"{s.called}, {EDGE}") for s in not_counted(held)]
    in_no_room = marks([s for s in of if is_shown(s)])
    return {"not_counted": named(of), "spaces": asked(held, stairs), **({"in_no_room": in_no_room} if in_no_room else {})}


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
        self.failed: dict[str, str] = {}                      # "First floor is", or "The stairs of First floor are" (not read): why, and what to type, for the terminal

    def _files(self) -> list[Path]:
        return sorted(p for p in self.folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")

    def shut(self) -> int:
        """How many PDFs nobody may open (`never_open.txt` beside them): the schedule finder's own rule."""
        return sum(closed(str(p)) for p in self._files())

    def pages(self) -> list[Page]:
        """Every page the run may look at. All that it opens, draws, offers or marks a job by comes from here."""
        out = []
        for path in (p for p in self._files() if not closed(str(p))):
            with pymupdf.open(path) as pdf:
                out += [Page(path.relative_to(self.folder).as_posix(), n) for n in range(1, len(pdf) + 1)]
        return out

    def show_pages(self, to: Path) -> None:
        pictures.pages(self.folder, self.pages(), to)

    def mark(self) -> str:
        """The mark of all the job's PDFs: another file, or another name of one, is another job to say."""
        files = dict.fromkeys(p.file for p in self.pages())
        return hashlib.sha256(json.dumps([(f, hashlib.sha256((self.folder / f).read_bytes()).hexdigest()) for f in files]).encode()).hexdigest()[:10]

    def what_job(self, at: Path) -> Found:
        ask_job.clear_old(self.folder)
        return ask_job.what_job(self.folder, self.pages(), at, self._through, self.model)

    @functools.cached_property
    def _through(self) -> Path:
        """This start's own folder for passing files: a page of a paper may name people, so neither its words nor its picture are part of the run."""
        return ask_job.own_folder(self.folder)

    def show_job(self, x: Found, at: Path) -> str:
        """`at` keeps where each start put its picture, so that all of them go once a person answered."""
        to = self._through / "picture.png"
        pictures.job(self.folder, x, to)
        to.chmod(0o600)
        with (at / SHOWN).open("a", encoding="utf-8") as f:
            f.write(f"{self._through}\n")
        return str(to)

    def drop_job(self, at: Path) -> None:
        """Never stops a run, and takes away nothing but passing folders of this job."""
        for shown in at.parent.glob(f"*/{SHOWN}"):            # another paper in the folder was another question: its picture too
            try:
                for p in map(Path, shown.read_text(encoding="utf-8").splitlines()):
                    if ask_job.is_own(p, self.folder):
                        shutil.rmtree(p, ignore_errors=True)
                shown.unlink(missing_ok=True)
            except (OSError, ValueError):                     # another start took it away meanwhile, or it is no list of ours
                continue
        if "_through" in self.__dict__:                       # made by this start, shown or not
            shutil.rmtree(self._through, ignore_errors=True)
        ask_job.clear_old(self.folder)

    def key(self, f: Floor) -> str:
        """The mark of all a reading stands on."""
        def sheet(p: Page | None) -> list | None:
            return [hashlib.sha256((self.folder / p.file).read_bytes()).hexdigest(), p.page] if p else None
        on = [sheet(f.plan), f.box_mm, f.name, f.number, f.scale, f.sure, sheet(f.ceilings), *([sheet(p) for p in of] for of in (f.schedules, f.plans))]
        return hashlib.sha256(json.dumps(on).encode()).hexdigest()[:10] + (ANEW if f.again else "")

    # ---- one floor ---------------------------------------------------------------------------------------------------------------------------

    def read(self, f: Floor, at: Path, tell: Callable[..., None]) -> Read:
        at.mkdir(parents=True, exist_ok=True)
        log = at / "steps.json"
        with PDF:
            plan = self._one(f.plan, at / "plan.pdf")
            self._cut_old(f, at)
            try:
                check(plan, 0, list(f.box_mm))
            except NotSupported as e:
                return Read(None, "", str(e))
            got = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
            if "how" not in got:
                s = drawing_scale(plan, 0, f.box_mm, f.scale, None, sure=f.sure)
                got = {"scale": s.scale, "how": s.how, "done": [], "failed": ""}
                _save(log, got)
            if got["scale"] is None:
                return Read(None, plain(got["how"]))
            steps = self._steps(f, at, plan, got["scale"])
        no_stairs = ""
        for n, (name, *args) in enumerate(steps, 1):
            logged = name.split()[0]                          # "label" for all of its three looks, as when they were one script: a saved reading goes on
            step = f"{n:02} {logged}"
            if step in got["done"]:
                continue
            if not got["failed"]:
                print(f"{f.name}: {step}", flush=True)
                tell(step, STARTED)
                model = ["--model", self.model] if self.model and logged in ASKS else []
                r = subprocess.run([sys.executable, *_script(name), *args, *model], capture_output=True, text=True, check=False, env=_env())
                (at / f"log {step}.txt").write_text(r.stdout + "\n--ERR--\n" + r.stderr, encoding="utf-8")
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
            self._lay_old(f, at, got["scale"])
            held = hold([r := self.reading(f, at)])
            seen = pictures.longest(plan, f.box_mm, got["scale"], got["how"]) | left_out(held, r.stairs or (), f.box_mm, got["scale"])
            seen |= {k: v for q in fq.QUESTIONS for k, v in q.seen(held, f.name).items()}
            seen |= self._gap(f, at, held, no_stairs, not any(EDGE in x for x in seen["not_counted"]))
            seen |= {"old_walls": said, "old_plan": self._old_key(f)} if (said := old_plans.asked(r.old)) else {}             # another box: another picture
            return Read(got["scale"], plain(got["how"]), no_stairs=no_stairs, seen=seen)

    def _cut_old(self, f: Floor, at: Path) -> None:
        """The old plan's page by itself, before anything is read: a floor whose reading stops has it too. Another one named before goes."""
        if f.old and not self._old(f, at):
            for name in (OLD_PLAN, OLD_WALLS):
                (at / name).unlink(missing_ok=True)
            self._one(f.old.page, at / OLD_PLAN)

    def _lay_old(self, f: Floor, at: Path, scale: float) -> None:
        """The old plan laid over this reading, once for each old plan and each scale: what is saved is used as it is, whatever is answered later (W1.529)."""
        if not f.old or self._old(f, at):
            return
        walls = hold([self.reading(f, at)]).model.walls.values()
        got = old_walls.laid(list(walls), of_sheet(at / "plan.pdf", 1, f.box_mm, scale), of_sheet(at / OLD_PLAN, 1, f.old.box_mm, f.old.scale or scale),
                             Source(f.old.page.file, f.old.page.page, "the old plan, laid over the new one"))
        _save(at / OLD_WALLS, {"of": self._old_key(f), **old_walls.saved(got)})

    def _old_key(self, f: Floor) -> str:
        its = hashlib.sha256((self.folder / f.old.page.file).read_bytes()).hexdigest()
        return hashlib.sha256(json.dumps([its, f.old.page.page, f.old.box_mm, f.old.scale]).encode()).hexdigest()[:10]

    def _old(self, f: Floor, at: Path) -> Path | None:
        """What was judged of this very old plan, if it was."""
        there = at / OLD_WALLS
        return there if f.old and there.exists() and json.loads(there.read_text(encoding="utf-8"))["of"] == self._old_key(f) else None

    def _gap(self, f: Floor, at: Path, held: Held, no_stairs: str, on_picture: bool) -> dict:
        """What `large_gap` has to say of this reading, beside the first one where there are two. Where the stairs failed, they come first."""
        first = hold([self.reading(f, at.parent / at.name.removesuffix(ANEW))]) if f.again else None
        return large_gap.seen(held, f.name, first, not (f.again or no_stairs or at.name in read_anew(at.parent)), on_picture)

    def again(self, name: str, at: Path) -> int:
        """Forget why a floor, or its stairs alone, could not be read, so that it goes on from the step that failed. One read whole is read anew, once,
        under a mark of its own: the first reading stays on disk, and no answer that stood on it is used for the new one (W1.519)."""
        n, folder = 0, at / slug(name)
        for log in folder.glob("*/steps.json"):
            got = json.loads(log.read_text(encoding="utf-8"))
            if got["failed"]:
                _save(log, {**got, "failed": ""})
                n += 1
        stands = {at_.read_text(encoding="utf-8")} if (at_ := noted(folder, STANDS)).exists() else set()
        if n or stands <= (anew := read_anew(folder)):
            return n
        noted(folder, AGAIN).write_text("\n".join(sorted(anew | stands)), encoding="utf-8")
        return 1

    def _one(self, p: Page, to: Path) -> Path:
        """One page as a file of its own: the scripts read the first page of a file."""
        if not to.exists():
            to.parent.mkdir(parents=True, exist_ok=True)
            with pymupdf.open(self.folder / p.file) as pdf:
                pdf.select([p.page - 1])
                whole.by_way_of(to, pdf.save)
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
            _save(at / "sheets.json", {k: [str(self._one(p, at / f"{k} {n}.pdf")) for n, p in enumerate(of, 1)] for k, of in (("schedules", f.schedules), ("plans", f.plans))})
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
            return [["build", c, str(run)], ["label gaps", str(run), *before], ["build", c, str(run)], ["label rooms", c, str(run), *before], ["build", c, str(run)]]
        return [["find", c, str(first)], ["trace_walls", str(first)], ["label names", c, str(first)], *rounds(first), ["look_again", c, str(first)], *rounds(again, "--before", str(first)),
                ["glass", c, str(again)], ["build", c, str(glass)], ["label rooms", c, str(glass), "--before", str(again)], ["build", c, str(glass)],
                ["doors", c, str(glass), str(at / "sheets.json"), str(first / "doors")], *([STAIRS, str(of_stairs), str(of_stairs.parent), x] for x in ("find", "ask", "measure"))]

    # ---- the readings, the list, the draft ---------------------------------------------------------------------------------------------------

    def _storey(self, f: Floor, at: Path, scale: float) -> dict:
        r = [str(at / "run" / "again" / "glass" / "answers.json"), str(at / "run" / "doors" / "doors.json")]
        stairs = {} if json.loads((at / "steps.json").read_text(encoding="utf-8"))["failed"] else {"stairs": [str(at / "stairs" / "stairs.json")] * 2}
        return {"name": f.name, "plan": str(self.folder / f.plan.file), "box_mm": list(f.box_mm), "scale": scale, "readings": [r, r], **stairs, **({"floor_said": [vars(x) for x in f.said]} if f.said else {}),
                **{f"{q.key}_said": asdict(x) for q in fq.QUESTIONS if q.into_reading and (x := f.told.get(q.key))},
                **({"old_walls": str(old)} if (old := self._old(f, at)) else {}),
                "sheet": f.number, "page": f.plan.page}

    def reading(self, f: Floor, at: Path) -> Reading:
        return house.reading({"storeys": [self._storey(f, at, json.loads((at / "steps.json").read_text(encoding="utf-8"))["scale"])]}, 0)[0]

    def show_floor(self, f: Floor, at: Path, got: Read, to: Path) -> None:
        pictures.floor(at / "plan.pdf", f, self.reading(f, at) if got.scale else None, got.seen, to)
        if walls := got.seen.get("inside_walls"):
            pictures.walls(at / "plan.pdf", f, self.reading(f, at), walls, to.with_name(by_type.PICTURE))
            pictures.walls_as_drawn(at / "plan.pdf", f, self.reading(f, at), walls, to.with_name(by_type.AS_DRAWN))

    def show_doubt(self, x: Asked, floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None:
        pictures.doubt(self.folder, x, floors, to)

    def check(self, floors: Sequence[tuple[Floor, Path, float]], answers: Sequence[Answer], to: Path) -> list[str]:
        """The checks of `house.py` on these floors, its list and what it printed saved beside each other. Returns those that did not pass."""
        to.mkdir(parents=True, exist_ok=True)
        _save(to / "house.json", {"job": self.folder.name, "notes": [ONCE], "storeys": [self._storey(*x) for x in floors]})
        _save(to / "answers.json", {"answers": [
            {"question": a.question, "spots": dict(a.spots), **({"m2": dict(a.m2)} if a.m2 else {})} for a in answers]})
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                house.main(to / "house.json", to, to / "answers.json")
        except SystemExit as e:
            raise Refused(str(e)) from e
        finally:
            (to / "checks.txt").write_text(f"{ONCE}\n\n{said.getvalue()}", encoding="utf-8")
        return json.loads((to / "list.json").read_text(encoding="utf-8"))["missed_marks"]

    def write(self, d: dr.Draft, notes: Sequence[str], to: Path, seen: Mapping[str, Path]) -> Path:
        to.mkdir(parents=True, exist_ok=True)
        job = self.folder.resolve().name
        return workbook.write(d, job, to / f"{job} draft take-off.xlsx", notes, on_picture.copied(seen, to))

    def names(self) -> dict[str, str]:
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, encoding="utf-8", check=False)
        return {"made_by": r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "not known", "job": self.folder.resolve().name, "run": self.mark()}

    def drawing(self, f: Floor, at: Path) -> dict | None:
        log, plan = at / "steps.json", at / "plan.pdf"
        scale = json.loads(log.read_text(encoding="utf-8"))["scale"] if log.exists() else None
        with PDF:
            return pictures.plain(plan, f.box_mm, scale) if scale and plan.exists() else None


def _script(name: str) -> list[str]:
    return ["-P", "-m", f"bim.reader.floor.{MOVED[name]}"] if name in MOVED else [str(READER / f"{name}.py")]


def _env() -> dict[str, str]:
    """A step out of `bim/` is started by its module's name, from whatever folder the run was started in; -P keeps that folder's own files out."""
    return {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (str(ROOT), os.environ.get("PYTHONPATH"))))}


def _save(path: Path, what: object) -> None:
    """Whole or not at all: a run stopped halfway through writing finds the file it had."""
    whole.write(path, json.dumps(what, indent=1))
