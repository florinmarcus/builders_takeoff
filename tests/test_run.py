"""The single run whole, from PDFs drawn by code to the draft, the AI's answers saved (design: architecture/design/run.md). The command is run as a person's session runs it."""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tests import run_house as h

pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

ROOT = Path(__file__).resolve().parents[1]
ROOMS = {"Ground floor": ("Kitchen", "Study"), "First floor": ("Bedroom", "Office"), "Second floor": ("Playroom", "Store")}
FILES = {"Ground floor": "ground.pdf", "First floor": "first.pdf", "Second floor": "second.pdf"}
TIMES = {"shown": "2026-03-02T09:00:00+00:00", "answered": "2026-03-02T09:02:00+00:00", "pauses": []}


class Job:
    """A drawn job in a folder, its run beside it, and the answers a person gives."""

    def __init__(self, home: Path, floors=("Ground floor",), **drawn):
        self.home, self.floors, self.run, self.ai = home, floors, home / "run", home / "ai"
        (home / "in").mkdir()
        for n, name in enumerate(floors, 1):
            h.sheet(home / "in" / FILES[name], name, ROOMS[name], f"D{n}", number=f"P-10{n}", **drawn.get(name, {}))
        h.schedule(home / "in" / "doors.pdf", tuple(f"D{n}" for n in range(1, len(floors) + 1)))
        self.env = h.stand_in(self.ai, {f: h.traced() for f in floors}, [r for f in floors for r in ROOMS[f]])

    def go(self, *more: str) -> str:
        r = subprocess.run([sys.executable, str(ROOT / "proto" / "w1451" / "run.py"), str(self.home / "in"), str(self.run), *more], capture_output=True, text=True, check=False, env=self.env)
        assert "Traceback" not in r.stderr, r.stderr
        self.code, self.said = r.returncode, r.stdout + r.stderr
        return self.said

    def answer(self, folder: Path, **said) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "answer.json").write_text(json.dumps({**TIMES, **said}))

    def sheets(self, not_yours=(), **changed) -> None:
        """Gate 1, with what differs on a floor under its name."""
        floors = [{"name": f, "file": FILES[f], "page": 1, "box_mm": h.BOX, "number": f"P-10{n}", "schedules": [{"file": "doors.pdf", "page": 1}], **changed.get(f, {})} for n, f in enumerate(self.floors, 1)]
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
        return h.asked(self.ai)

    def draft(self) -> dict:
        """The workbook as a person opens it: its lines, what is not measured, and the words of the first sheet."""
        path, = (self.run / "draft").glob("*.xlsx")
        book = openpyxl.load_workbook(path)
        rows = [[c.value for c in r] for r in book["Draft take-off"].iter_rows(min_row=4)]
        return {"lines": [r for r in rows if r[1]], "missing": [[c.value for c in r] for r in book["Not measured"].iter_rows(min_row=4)],
                "first": "\n".join(str(r[0].value) for r in book["Read me first"].iter_rows())}


def test_one_floor_goes_from_its_pdf_to_the_draft_with_a_stop_at_each_gate(tmp_path):
    job = Job(tmp_path)
    assert "gate 1" in job.go().lower() and job.asked == []
    job.sheets()
    job.go()
    assert list(job.open(2)) == ["Ground floor"] and [s for _, s in job.asked] == ["trace", "names", "rooms", "doors"]
    look = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert (look["scale"], look["printed_m"], look["measured_m"]) == (50, 8.6, pytest.approx(8.6, abs=0.01))
    calls = len(job.asked)
    job.yes()
    asked = job.doubts()
    assert asked[0]["text"] == "Is all of this new work?" and "Is the ceiling flat here?" in [q["text"] for q in asked]
    got = job.draft()
    assert {(r[2], round(r[3], 2)) for r in got["lines"]} >= {("Floor, area to finish: Kitchen", 30.0), ("Floor, area to finish: Study", 17.4), ("Ceiling, area: total of the storey", 47.4), ("Inside walls, length: 60 to 120 mm thick", 6.0)}
    assert sum(r[3] for r in got["lines"] if r[2].startswith("Inside door")) == 1
    assert len(job.asked) == calls                            # every stop, and going on, asked the AI nothing
    assert "read once" in got["first"]


def in_scope(d) -> list[tuple]:
    """The lines of a draft made by hand that the run covers. To nine decimals: a workbook keeps 15 digits."""
    from bim.run import work
    return [(x.line.storey, x.description, round(x.line.quantity, 9), x.line.unit, x.state) for x in d.lines if x.line.item in work.kept(())]


def by_hand(job: Job, name: str, n: int) -> dict:
    """The steps of `proto/w1232/README.md` for one floor, one after another, with no run: its part of HOUSE.json."""
    import pymupdf
    at = job.home / "hand" / name.split()[0]
    at.mkdir(parents=True)
    (blank := pymupdf.open()).new_page()
    blank.save(at / "blank.pdf")
    (at / "new_walls.json").write_text('{"types": {}, "walls": {}}')
    (at / "sheets.json").write_text(json.dumps({"schedules": [str(job.home / "in" / "doors.pdf")], "plans": []}))
    plan, c, r = str(job.home / "in" / FILES[name]), str(at / "config.json"), at / "run"
    (at / "config.json").write_text(json.dumps({"plan": plan, "ceilings": str(at / "blank.pdf"), "new_walls": str(at / "new_walls.json"), "plan_number": f"P-10{n}", "ceilings_number": "none", "storey": name, "plan_box_mm": h.BOX, "not_covered": []}))
    again, glass = r / "again", r / "again" / "glass"
    for step in (f"find {c} {r}", f"trace_walls {r}", f"label {c} {r} names", f"build {c} {r}", f"label {c} {r} gaps", f"build {c} {r}", f"label {c} {r} rooms", f"build {c} {r}", f"look_again {c} {r}", f"build {c} {again}",
                 f"label {c} {again} gaps --before {r}", f"build {c} {again}", f"label {c} {again} rooms --before {r}", f"build {c} {again}", f"glass {c} {again}", f"build {c} {glass}", f"label {c} {glass} rooms --before {again}",
                 f"build {c} {glass}", f"doors {c} {glass} {at / 'sheets.json'} {r / 'doors'}"):
        script, *args = step.split()
        subprocess.run([sys.executable, str(ROOT / "proto" / "w1232" / f"{script}.py"), *args], capture_output=True, check=True, env=job.env)
    of = [str(glass / "answers.json"), str(r / "doors" / "doors.json")]
    return {"name": name, "plan": plan, "box_mm": h.BOX, "scale": 50, "readings": [of, of], "sheet": f"P-10{n}", "page": 1}


def test_the_run_gives_every_line_of_the_same_steps_by_hand_and_a_changed_scale_reads_its_own_floor_only(tmp_path):
    job = Job(tmp_path, ("Ground floor", "First floor"))
    job.sheets()
    job.go()
    calls = job.asked
    job.yes()
    asked = job.doubts(lambda q: "flat" if q["question"] == "ceiling" else "unknown")
    lines = job.draft()["lines"]

    from proto.w1272 import house
    out = tmp_path / "hand"
    (out / "list").mkdir(parents=True)
    with ThreadPoolExecutor(2) as pool:
        storeys = list(pool.map(lambda x: by_hand(job, *x), (("Ground floor", 1), ("First floor", 2))))
    (out / "house.json").write_text(json.dumps({"job": "drawn", "storeys": storeys}))
    (out / "answers.json").write_text(json.dumps({"answers": [{"question": q["question"], "spots": dict.fromkeys(q["places"], "flat" if q["question"] == "ceiling" else "unknown")} for q in asked]}))
    hand = in_scope(house.main(out / "house.json", out / "list", out / "answers.json"))
    assert len(hand) == len(lines) >= 17 and [(r[1], r[2], round(r[3], 9), r[4], r[7]) for r in lines] == hand            # every line, 0 different

    # the scale of one floor changed after the draft: the drawing speaks against it, so the person is asked once more
    n = len(job.asked)
    was, = (job.run / "gate2").glob("first-floor-*")
    job.answer(was, says="another scale", scale=100)
    job.go()
    (again,) = job.open(2).values()
    assert "What is the scale" in json.loads((again / "question.json").read_text())["text"] and len(job.asked) == n and not (job.run / "draft").exists()
    job.answer(again, says="another scale", scale=100, sure=True)
    job.go()
    assert job.asked[n:] == [x for x in calls if x[0] == "First floor"] and list(job.open(2)) == ["First floor"]
    job.yes()
    job.doubts()
    got = job.draft()
    floors = {(r[1], r[2]): r for r in got["lines"]}
    assert floors["Ground floor", "Floor, area to finish: Kitchen"][3] == pytest.approx(30.0) and floors["First floor", "Floor, area to finish: Bedroom"][3] == pytest.approx(120.0)
    assert "scale 1:100 given by a person at gate 2" in floors["First floor", "Floor, area to finish: Bedroom"][5] and "was not used, as its floor was read again" in got["first"]
    assert job.asked[n:] == [x for x in calls if x[0] == "First floor"]


def test_a_refused_floor_and_one_with_a_wrong_outline_are_named_in_the_draft_with_no_number(tmp_path):
    job = Job(tmp_path, ("Ground floor", "First floor", "Second floor"))
    said = job.ai / "said.json"
    said.write_text(json.dumps({**json.loads(said.read_text()), "fails": {"Second floor": ["trace"]}}))
    job.sheets()
    job.go()
    assert sorted(job.open(2)) == ["First floor", "Ground floor"]
    tried = job.asked.count(("Second floor", "trace"))
    job.answer(job.open(2)["First floor"], says="outline wrong", where="the wall between the two rooms")
    job.yes()
    job.doubts()
    got = job.draft()
    assert {r[1] for r in got["lines"]} == {"Ground floor"} and job.asked.count(("Second floor", "trace")) == tried >= 1
    gone = {r[2]: r for r in got["missing"] if r[2] != "Whole house"}
    assert "outline is wrong" in gone["First floor"][3] and "the wall between the two rooms" in gone["First floor"][4] and "could not be read: step 02 trace_walls" in gone["Second floor"][3]
    said.write_text(json.dumps({**json.loads(said.read_text()), "fails": {}}))
    job.go("--read-again", "Second floor")                    # the line was down: it goes on from the step that failed
    assert list(job.open(2)) == ["Second floor"]
    job.go("--read-again", "Ground floor")
    assert job.code == 1 and "nothing to read again" in job.said


def test_a_plan_on_a_later_page_with_no_scale_waits_for_a_persons_and_says_whose_it_is(tmp_path):
    import pymupdf
    job = Job(tmp_path, **{"Ground floor": {"printed": None, "sizes": False}})
    with pymupdf.open(job.home / "in" / "doors.pdf") as cover, pymupdf.open(job.home / "in" / "ground.pdf") as plan:
        cover.insert_pdf(plan)
        cover.save(job.home / "both.pdf")
    (job.home / "both.pdf").replace(job.home / "in" / "ground.pdf")
    job.sheets(**{"Ground floor": {"page": 2}})
    job.go()
    folder = job.open(2)["Ground floor"]
    assert "What is the scale" in json.loads((folder / "question.json").read_text())["text"] and job.asked == []
    job.go("--no-answer")
    assert "Nobody knows its scale" in str(job.draft()["missing"]) and job.draft()["lines"] == []
    job.answer(folder, says="another scale", scale=50)
    job.go()
    job.yes()
    job.doubts()
    (row,) = (r for r in job.draft()["lines"] if r[2] == "Floor, area to finish: Kitchen")
    assert row[3] == pytest.approx(30.0) and "scale 1:50 given by a person at gate 2" in row[5] and row[6] == "P-101, page 2"


def test_the_command_refuses_to_keep_a_firms_drawings_in_the_repo_or_in_the_jobs_folder(tmp_path):
    job = Job(tmp_path)
    for run in (ROOT / "run-of-a-job", tmp_path / "in" / "run"):
        job.run = run
        assert "must be outside" in job.go() and job.code == 1 and not run.exists()


def test_an_answer_the_run_cannot_use_stops_it_with_the_reason(tmp_path):
    job = Job(tmp_path)
    job.go()
    job.answer(job.run / "gate1", floors=[], not_yours=[], answered_by="somebody")
    assert "may not hold 'answered_by'" in job.go() and job.code == 1


def test_two_floors_read_at_once_never_open_a_pdf_at_the_same_time(tmp_path, monkeypatch):
    """PyMuPDF is for one thread at a time. The scripts are left out: only what the run itself does with a PDF counts here."""
    import time

    from bim.run.gates import Floor, Page
    from proto.w1451 import steps
    job, inside, most = Job(tmp_path, ("Ground floor", "First floor")), [], []

    def alone(real):
        def call(*a, **k):
            inside.append(1)
            most.append(len(inside))
            time.sleep(0.05)
            try:
                return real(*a, **k)
            finally:
                inside.pop()
        return call
    monkeypatch.setattr(steps, "check", alone(steps.check))
    monkeypatch.setattr(steps, "drawing_scale", alone(steps.drawing_scale))
    monkeypatch.setattr(steps.pictures, "longest", alone(steps.pictures.longest))
    monkeypatch.setattr(steps.Scripts, "_one", alone(steps.Scripts._one))
    monkeypatch.setattr(steps.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    scripts = steps.Scripts(job.home / "in")
    floors = [Floor(n, Page(FILES[n], 1), tuple(h.BOX), "P", schedules=(Page("doors.pdf", 1),)) for n in job.floors]
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda f: scripts.read(f, tmp_path / f.name), floors))
    assert [x.scale for x in got] == [50, 50] and all(x.seen["printed_m"] == 8.6 for x in got)
    assert len(most) >= 10 and max(most) == 1


def test_a_box_past_the_edge_of_the_page_leaves_the_plan_under_its_outline(tmp_path):
    """The dark lines of the plan stand where their paper mm say, whatever part of the box is off the page."""
    import pymupdf

    from proto.w1451.pictures import Sheet
    h.sheet(tmp_path / "a.pdf", "Ground floor", ROOMS["Ground floor"], "D1")
    s = Sheet(tmp_path / "a.pdf", 0, (-60, 45, 270, 235))
    corner = s.at(h.AT[0] - h.T * 20, h.AT[1] - 3 * 20)       # the outside face of the west wall, half way up
    pix = s.on.get_pixmap(clip=pymupdf.Rect(corner.x - 3, corner.y - 1, corner.x + 3, corner.y + 1))
    assert min(pix.samples) < 200


def test_a_doubt_of_the_whole_job_open_above_a_gap_only_is_shown_on_a_floor_there(tmp_path):
    from bim.joblist.held import Reading
    from bim.run import listing, money, work
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures
    from tests import joblist_house as j
    names = ("Ground floor", "First floor", "Second floor")
    h.sheet(tmp_path / "a.pdf", names[0], ROOMS["Ground floor"], "D1")
    of = [listing.Storey(n, None if n == names[1] else Reading(n, j.upper(), j.doors(), 50, "P")) for n in names]
    _, above = listing.works(of, {})
    x = next(x for x in money.doubts([above], work.kept(())) if x.question == "status")
    pictures.doubt(tmp_path, x, {s.name: (Floor(s.name, Page("a.pdf", 1), tuple(h.BOX), "P"), s.reading) for s in of if s.reading}, tmp_path / "p.png")
    assert (tmp_path / "p.png").stat().st_size > 1000
