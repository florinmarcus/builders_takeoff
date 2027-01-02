"""The single run whole, from PDFs drawn by code to the draft, the AI's answers saved (design: architecture/design/run.md). The command is run as a person's session runs it."""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim.run import listing
from tests import run_house as h
from tests.run_house import FILES, ROOMS, Job

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")

ROOT = Path(__file__).resolve().parents[1]


def test_one_floor_goes_from_its_pdf_to_the_draft_with_a_stop_at_each_gate(tmp_path):
    job = Job(tmp_path)
    assert "waits at the first stop" in job.go().lower() and job.asked == []
    job.what_job(says="put right", kind="mix")
    job.sheets()
    job.go()
    assert list(job.open(2)) == ["Ground floor"] and [s for _, s in job.asked] == ["trace", "names", "rooms", "doors"]
    look = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert (look["scale"], look["printed_m"], look["measured_m"]) == (50, 8.6, pytest.approx(8.6, abs=0.01))
    told = [json.loads(x) for x in (job.run / "status.jsonl").read_text().splitlines()]
    steps = [x["step"] for x in told if x["state"] == "done" and x["step"][:2].isdigit()]
    assert steps[0] == "01 find" and steps[-1] == "22 stairs" and steps == sorted(steps) and [x["state"] for x in told[-2:]] == ["waiting", "done"]
    calls = len(job.asked)
    job.yes()
    asked = job.doubts()
    assert asked[0]["text"].startswith("Is the ceiling flat here?") and "Is all of this new work?" not in [q["text"] for q in asked]
    got = job.draft()
    assert "Old and new are not told apart: every number counts all of it as new work." in got["first"] and "To confirm: no floor, wall or ceiling finish" in got["first"]
    assert {(r[2], round(r[3], 2)) for r in got["lines"]} >= {("Floor, area to finish: Kitchen", 30.0), ("Floor, area to finish: Study", 17.4), ("Ceiling, area: total of the storey", 47.4), ("Inside walls, length: 60 to 120 mm thick", 6.0)}
    assert sum(r[3] for r in got["lines"] if r[2].startswith("Inside door")) == 1
    assert len(job.asked) == calls                            # every stop, and going on, asked the AI nothing
    assert "stands on one reading" in got["first"]


def in_scope(d) -> list[tuple]:
    """The lines of a draft made by hand that the run covers. To nine decimals: a workbook keeps 15 digits."""
    from bim.run import work
    return [(x.line.storey, x.description, round(x.line.quantity, 9), x.line.unit, x.state) for x in d.lines if x.line.item in work.kept(())]


def by_hand(job: Job, name: str, n: int) -> dict:
    """The steps of `proto/w1232/README.md` for one floor, one after another, with no run: its part of HOUSE.json."""
    import pymupdf

    from proto.w1451.steps import _script
    at = job.home / "hand" / name.split()[0]
    at.mkdir(parents=True)
    (blank := pymupdf.open()).new_page()
    blank.save(at / "blank.pdf")
    (at / "new_walls.json").write_text('{"types": {}, "walls": {}}')
    (at / "sheets.json").write_text(json.dumps({"schedules": [str(job.home / "in" / "doors.pdf")], "plans": []}))
    plan, c, r = str(job.home / "in" / FILES[name]), str(at / "config.json"), at / "run"
    (at / "config.json").write_text(json.dumps({"plan": plan, "ceilings": str(at / "blank.pdf"), "new_walls": str(at / "new_walls.json"), "plan_number": f"P-10{n}", "ceilings_number": "none", "storey": name, "plan_box_mm": h.BOX, "not_covered": []}))
    (at / "stairs.json").write_text(json.dumps({"pdf": plan, "page": 0, "scale": 50, "box": [h.BOX[0] / 420, h.BOX[1] / 297, h.BOX[2] / 420, h.BOX[3] / 297]}))
    (at / "stairs").mkdir()
    again, glass = r / "again", r / "again" / "glass"
    for step in (f"find {c} {r}", f"trace_walls {r}", f"label_names {c} {r}", f"build {c} {r}", f"label_gaps {r}", f"build {c} {r}", f"label_rooms {c} {r}", f"build {c} {r}", f"look_again {c} {r}", f"build {c} {again}",
                 f"label_gaps {again} --before {r}", f"build {c} {again}", f"label_rooms {c} {again} --before {r}", f"build {c} {again}", f"glass {c} {again}", f"build {c} {glass}", f"label_rooms {c} {glass} --before {again}",
                 f"build {c} {glass}", f"doors {c} {glass} {at / 'sheets.json'} {r / 'doors'}",
                 *(f"stairs {at / 'stairs.json'} {at / 'stairs'} {x}" for x in ("find", "ask", "measure"))):
        script, *args = step.split()
        subprocess.run([sys.executable, *_script(script.replace("label_", "label ")), *args], capture_output=True, check=True, env={**job.env, "PYTHONPATH": str(ROOT)})
    of = [str(glass / "answers.json"), str(r / "doors" / "doors.json")]
    return {"name": name, "plan": plan, "box_mm": h.BOX, "scale": 50, "readings": [of, of], "stairs": [str(at / "stairs" / "stairs.json")] * 2, "sheet": f"P-10{n}", "page": 1}


def test_the_run_gives_every_line_of_the_same_steps_by_hand_and_a_changed_scale_reads_its_own_floor_only(tmp_path):
    job = Job(tmp_path, ("Ground floor", "First floor"), **{"Ground floor": {"stair": True}, "First floor": {"stair": True}})
    job.sheets()
    job.go()
    calls = job.asked
    assert [x for x in calls if x[1] == "stairs"].count(("First floor", "stairs")) == 2                       # two blind looks at its one place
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

    floor = {r[2]: r[3] for r in lines if r[1] == "First floor"}
    assert floor["Floor, area to finish: Bedroom"] == pytest.approx(30.0 - 2.7, abs=0.01) and "stair_off" in [q["question"] for q in asked]          # the stair arrives here

    # the scale of one floor changed after the draft: the drawing speaks against it, so the person is asked once more
    n = len(job.asked)
    was, = (job.run / "gate2").glob("first-floor-*")
    job.answer(was, says="another scale", scale=100)
    job.go()
    (again,) = job.open(2).values()
    assert "What is the scale" in json.loads((again / "question.json").read_text())["text"] and len(job.asked) == n and not (job.run / "draft").exists()
    job.answer(again, says="another scale", scale=100, sure=True)
    job.go()
    anew = [x for x in calls if x[0] == "First floor" and x[1] != "stairs"]                                   # at 1:100 its steps are 0.5 m deep: no stair is looked for
    assert job.asked[n:] == anew and list(job.open(2)) == ["First floor"]
    job.yes()
    job.doubts()
    got = job.draft()
    floors = {(r[1], r[2]): r for r in got["lines"]}
    assert floors["Ground floor", "Floor, area to finish: Kitchen"][3] == pytest.approx(30.0) and floors["First floor", "Floor, area to finish: Bedroom"][3] == pytest.approx(120.0)
    assert "scale 1:100 typed by you at the second stop" in floors["First floor", "Floor, area to finish: Bedroom"][5] and "was not used, as its floor was read again" in got["first"]
    assert job.asked[n:] == anew


def test_a_floor_whose_stairs_step_failed_is_listed_in_doubt_till_the_command_it_gives_reads_them(tmp_path):
    import shlex
    job = Job(tmp_path, ("Ground floor", "First floor"), **{"First floor": {"stair": True}})
    said = job.ai / "said.json"
    was = said.read_text()
    said.write_text(json.dumps({**json.loads(was), "fails": {"First floor": ["stairs"]}}))
    job.sheets()
    job.go()
    command = job.said.split("The stairs of First floor are not read: ")[1].split("type: ")[1].splitlines()[0]
    assert shlex.split(command)[-2:] == ["--read-again", "First floor"]
    job.yes()                                                 # both floors are asked at gate 2: the rooms were read
    job.doubts()

    def upstairs(got):
        return {x[2]: x for x in got["lines"] if x[1] == "First floor"}
    got = job.draft()
    rows, totals = upstairs(got), [x for x in got["lines"] if "the stairs could not be read, no stair is taken off this floor" in str(x)]
    assert rows["Floor, area to finish: Bedroom"][3] == pytest.approx(30.0, abs=0.01)
    assert {x[1] for x in totals} == {"First floor"} and all("In doubt" in x and x[2].startswith(("Floor", "Ceiling")) for x in totals)
    assert {x[2] for x in totals} == {k for k in rows if k.startswith(("Floor, area", "Ceiling"))} and len(totals) > 2            # each room, and the two totals
    (gone,) = (r for r in got["missing"] if r[1] == listing.NO_STAIRS)
    assert gone[2] == "First floor" and "step 21 stairs: " in gone[3] and "start the same run again with --read-again 'First floor'" in gone[3] and "P-102" in gone[4]
    assert "Its stairs could not be read" in got["first"] and "NOT MEASURED" not in got["first"]
    assert all(str(job.home) not in x for x in (str(got), (job.run / "status.jsonl").read_text()))           # a draft is passed on, and a path may hold a person's name
    (saved,) = (job.run / "floors" / "first-floor").glob("*/steps.json")
    now = json.loads(saved.read_text())
    saved.write_text(json.dumps({k: v for k, v in now.items() if k not in ("told", "ours")}))                # as code before W1.567 saved it
    job.doubts()
    assert now["told"] in gone[3] and [r[3] for r in job.draft()["missing"] if r[1] == listing.NO_STAIRS] == [gone[3].replace(now["told"].rstrip("."), "step 21 stairs: the terminal says why")]

    said.write_text(was)
    n = len(job.asked)
    r = subprocess.run(shlex.split(command), capture_output=True, text=True, check=True, env=job.env)
    assert job.asked[n:] == [("First floor", "stairs")] * 2 and "not read" not in r.stdout and not job.open(2)
    job.doubts()
    got = job.draft()
    assert upstairs(got)["Floor, area to finish: Bedroom"][3] == pytest.approx(27.3, abs=0.01) and len(job.asked) == n + 2
    assert "stairs could not be read" not in str(got) and listing.NO_STAIRS not in str(got)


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
    job.go("--read-again", "Attic")
    assert job.code == 1 and "nothing to read again" in job.said
    n, (old,) = job.asked.count(("Ground floor", "trace")), (job.run / "floors" / "ground-floor").glob("*/steps.json")
    was = old.read_text()
    job.go("--read-again", "Ground floor")                    # read whole: a person has it read anew (W1.519)
    assert job.asked.count(("Ground floor", "trace")) == n + 1 and sorted(job.open(2)) == ["Ground floor", "Second floor"]
    both = sorted((job.run / "floors" / "ground-floor").iterdir())                          # each reading in a folder of its own: no answer of the first is taken for one of the second
    assert old.read_text() == was and [x.name for x in both] == [old.parent.name, f"{old.parent.name}-again"]
    assert all({x.name for x in at.rglob("*.json*")} >= {"ai.jsonl", "steps.json"} for at in both)
    job.go("--read-again", "Ground floor")
    assert job.code == 1 and "read twice already" in job.said and job.asked.count(("Ground floor", "trace")) == n + 1              # once a floor


def test_a_second_reading_keeps_the_scale_that_a_person_gave_for_the_first(tmp_path):
    """W1.519, from the review: no whole reading is paid for at a scale that was put right."""
    job = Job(tmp_path, ("Ground floor",))
    job.sheets()
    job.go()
    job.answer(job.open(2)["Ground floor"], says="another scale", scale=100, sure=True)
    job.go()
    job.yes()
    n = job.asked.count(("Ground floor", "trace"))
    job.go("--read-again", "Ground floor")
    assert job.asked.count(("Ground floor", "trace")) == n + 1
    q = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert q["scale"] == 100 and "This floor was read twice" in q["text"]
    job.go("--read-again", "Ground floor")                    # the reading at the old scale is not taken in its place
    assert job.code == 1 and "start it without --read-again" in job.said


def test_of_a_floor_read_twice_a_person_says_which_reading_stands(tmp_path):
    """W1.519. Only that floor is read anew; the first reading comes back with all that was said of it."""
    job = Job(tmp_path, ("Ground floor", "First floor"))
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    was, asked = job.draft(), list(job.asked)
    said = job.ai / "said.json"
    words = said.read_text()
    said.write_text(json.dumps({**json.loads(words), "fails": {"Ground floor": ["trace"]}}))
    job.go("--read-again", "Ground floor")                    # it does not end: the first one stands, and is not lost
    got = job.draft()
    assert got["lines"] == was["lines"] and "the draft stands on the first reading" in got["first"] and "The second reading did not end: step 02 trace_walls" in got["first"]
    said.write_text(words)
    asked = list(job.asked)
    job.go("--read-again", "Ground floor")
    assert {f for f, _ in job.asked[len(asked):]} == {"Ground floor"} and list(job.open(2)) == ["Ground floor"]
    folder = job.open(2)["Ground floor"]
    q = json.loads((folder / "question.json").read_text())
    assert "This floor was read twice. The first reading: 47.40 m2 of floor listed and nothing in no room. This one: 47.40 m2" in q["text"], q["text"]
    assert q["says"][-1] == "the first reading" and "read_again" not in q
    job.answer(folder, says="the first reading")
    job.go()
    got = job.draft()
    assert "read once" not in got["first"]
    assert got["lines"] == was["lines"] and "It was read twice, and the draft stands on the first reading; the other is kept." in got["first"]
    job.answer(folder, says="yes")
    job.doubts()
    now = job.draft()
    assert "the draft stands on the second reading" in now["first"] and "its floor was read again" in now["first"] and "it was asked again or the list marks it" in now["first"]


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
    assert row[3] == pytest.approx(30.0) and "scale 1:50 typed by you at the second stop" in row[5] and row[6] == "P-101, page 2"


def test_the_command_refuses_to_keep_a_firms_drawings_in_the_repo_or_in_the_jobs_folder(tmp_path):
    job = Job(tmp_path)
    for run in (ROOT / "run-of-a-job", tmp_path / "in" / "run"):
        job.run = run
        assert "must be outside" in job.go() and job.code == 1 and not run.exists()


def test_an_answer_the_run_cannot_use_stops_it_with_the_reason(tmp_path):
    job = Job(tmp_path)
    job.what_job()
    job.go()
    job.answer(job.run / "gate1", floors=[], not_yours=[], answered_by="somebody")
    assert "may not hold 'answered_by'" in job.go() and job.code == 1


def test_the_command_goes_on_where_the_status_file_cannot_be_written_and_says_so_at_the_end(tmp_path):
    job = Job(tmp_path)
    (job.run / "status.jsonl").mkdir(parents=True)
    assert "waits at the first stop" in job.go() and job.code == 0 and "status file could not be written" in job.said.strip().splitlines()[-1]


def test_two_floors_read_at_once_never_open_a_pdf_at_the_same_time(tmp_path, monkeypatch):
    """PyMuPDF is for one thread at a time. The scripts are left out: only what the run itself does with a PDF counts here."""
    import time

    from bim.joblist.held import Reading
    from bim.run.gates import Floor, Page
    from proto.w1451 import steps
    from tests import joblist_house as j
    up = j.upper()
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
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
    monkeypatch.setattr(steps.Scripts, "reading", alone(lambda self, f, at: Reading(f.name, up, j.doors(), 50, "P")))
    monkeypatch.setattr(steps.apart, "run", lambda *a, **k: steps.apart.Ended("", "", None))
    scripts = steps.Scripts(job.home / "in")
    floors = [Floor(n, Page(FILES[n], 1), tuple(h.BOX), "P", schedules=(Page("doors.pdf", 1),)) for n in job.floors]
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda f: scripts.read(f, tmp_path / f.name, lambda *a, **k: None), floors))
    assert [x.scale for x in got] == [50, 50] and all(x.seen["printed_m"] == 8.6 and x.seen["not_counted"] == ["Stairs, 30.00 m2"] for x in got)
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


def test_a_sheet_that_prints_existing_wall_retained_is_never_passed_off_as_new_in_silence(tmp_path):
    job = Job(tmp_path, **{"Ground floor": {"note": "Existing wall retained"}})
    job.what_job(says="put right", kind="mix")
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    assert "Old and new are not told apart" in job.draft()["first"]                                       # said to be a mix, before any floor


def test_a_doubt_on_more_floors_shows_each_and_one_above_a_gap_only_the_floor_there(tmp_path):
    import pymupdf
    from bim.joblist.held import Reading
    from bim.run import listing, money, work
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures
    from tests import joblist_house as j
    names = ("Ground floor", "First floor", "Second floor")
    h.sheet(tmp_path / "a.pdf", names[0], ROOMS["Ground floor"], "D1")
    of = [listing.Storey(n, None if n == names[1] else Reading(n, j.upper(), j.doors(), 50, "P")) for n in names]
    below, above = listing.works(of, {})
    floors = {s.name: (Floor(s.name, Page("a.pdf", 1), tuple(h.BOX), "P"), s.reading) for s in of if s.reading}
    high = []
    for some in ([above], [below, above]):
        x = next(x for x in money.doubts(some, work.kept(())) if x.question == "ceiling")
        pictures.doubt(tmp_path, x, floors, tmp_path / "p.png")
        high.append(pymupdf.Pixmap(tmp_path / "p.png").height)
    whole = next(x for x in money.doubts([above], work.kept(())) if x.question == "status")
    pictures.doubt(tmp_path, whole, floors, tmp_path / "whole.png")          # of the whole job: a plan of each floor in that part of the list
    assert (tmp_path / "whole.png").stat().st_size > 1000 and whole.storeys == ()
    assert x.storeys == (names[0], names[2]) and high[1] > 2 * high[0]


# ---- what the first real run found (W1.460) -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sizes", [False, True])
def test_a_notes_number_by_a_line_is_never_set_beside_what_we_measure(tmp_path, sizes):
    """A note "9300" stands over a cut line of 1.5 m, longer than any size of the house. The scale is right."""
    from bim.reader.job.scale_check import drawing_scale
    from proto.w1451 import pictures
    h.sheet(tmp_path / "a.pdf", "Ground floor", ROOMS["Ground floor"], "D1", sizes=sizes, note="9300")
    got = drawing_scale(tmp_path / "a.pdf", 0, h.BOX)
    assert got.scale == 50 and ("not checked by any dimension" in got.how) == (not sizes)
    seen = pictures.longest(tmp_path / "a.pdf", h.BOX, got.scale, got.how)
    if sizes:
        assert (seen["printed_m"], seen["measured_m"]) == (8.6, pytest.approx(8.6, abs=0.01)) and seen["scale_check"] == "The scale fits 3 printed dimensions; the longest we could read is marked."
    else:
        assert seen == {"printed_m": None, "measured_m": None, "line_mm": None, "scale_check": "No printed size checks this scale."}


@pytest.mark.parametrize(("by", "says"), [
    ("its written sizes are", "The printed sizes are a little off this scale; how much stands in the question."),
    ("the sizes written on the sheet are", "The printed sizes are a little off this scale; how much stands in the question."),
    ("its scale bar is", "A scale bar is a little off this scale; how much stands in the question."),
    ("a scale bar on the sheet, read by its numbers alone, is", "A scale bar is a little off this scale; how much stands in the question.")])
@pytest.mark.parametrize("known", ["as printed; the sheet says 1:100", "as printed; the sheet says 1:100, nothing in this drawing checks it", "given by the settings; no scale is printed on this sheet"])
def test_the_picture_says_what_is_a_little_off_as_the_words_of_the_scale_do(by, says, known):
    """W1.510, seen on a real house: in red "No printed size checks this scale", though its sizes were read and are 1.3% off."""
    from pathlib import Path

    from proto.w1451 import pictures
    how = f"{known}, and by what we could measure {by} about 1.3% off that, so areas may be up to about 3% off"
    assert pictures.longest(Path("not opened.pdf"), h.BOX, 100, how) == {"printed_m": None, "measured_m": None, "line_mm": None, "scale_check": says}


def test_gate_2_says_in_its_question_and_on_its_picture_that_nothing_checks_the_scale(tmp_path, monkeypatch):
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures
    job = Job(tmp_path, **{"Ground floor": {"sizes": False, "note": "9300"}})
    job.sheets()
    job.go()
    q = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert (q["scale"], q["printed_m"], q["measured_m"], q["scale_check"]) == (50, None, None, "No printed size checks this scale.") and "not checked by any dimension" in q["scale_how"]
    words = []
    monkeypatch.setattr(pictures.Sheet, "words", lambda self, p, text, *a: words.append(text))
    from bim.joblist.held import Reading
    from tests import joblist_house as j
    up = j.upper()
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
    colours = []
    monkeypatch.setattr(pictures.Sheet, "shape", lambda self, loops, colour, *a, **k: colours.append(colour))
    pictures.floor(tmp_path / "in" / "ground.pdf", Floor("Ground floor", Page("ground.pdf", 1), tuple(h.BOX), "P"), Reading("Ground floor", up, j.doors(), 50, "P"), q, tmp_path / "p.png")
    assert [x["side"] for x in q["sides"]] == [1, 2, 3, 4] and "Does a side of this house join a neighbour's?" in q["text"]          # W1.531
    assert [x["room"] for x in q["rooms"]] == [1, 2] and "or a room, not of this home" in q["text"]          # W1.571: each room of the list has its number too
    assert sorted(words) == ["No printed size checks this scale.", "not counted", "room 1", "room 2", *(f"side {n}" for n in range(1, 5))] and colours.count(pictures.GREY) == 1 and pictures.GREEN in colours


def test_the_letter_of_a_grey_space_stands_where_it_is_widest_and_lets_the_print_through(tmp_path):
    import pymupdf

    from proto.w1451 import pictures
    P = pymupdf.Point
    ell = [P(0, 0), P(400, 0), P(400, 100), P(100, 100), P(100, 400), P(0, 400)]                    # the middle of its box lies outside it
    p, far = pictures._widest([ell])
    assert min(p.x, p.y) < 100 and far > 45
    (x, y), far = pictures._widest([[P(0, 0), P(300, 0), P(300, 100), P(0, 100)]])
    assert (x, y) == (150, 50) and far == pytest.approx(50)
    (blank := pymupdf.open()).new_page(width=400, height=400)
    blank[0].insert_text((150, 205), "Landing", fontsize=20)
    blank.save(tmp_path / "a.pdf")
    s = pictures.Sheet(tmp_path / "a.pdf", 0, (0, 0, 400 / pictures.PT, 400 / pictures.PT), 400)
    s.letter([[P(20, 20), P(380, 20), P(380, 380), P(20, 380)]], "A")
    pix = s.on.get_pixmap(alpha=False)
    dark = [pix.pixel(x, y) for x in range(140, 260) for y in range(130, 270)]
    assert min(sum(c) for c in dark) < 60 and sum(300 < sum(c) < 700 for c in dark) > 1500          # the print is black still, under a large pale letter


def test_a_refused_scale_names_the_word_that_the_answer_takes(tmp_path):
    job = Job(tmp_path)
    job.sheets()
    job.go()
    job.answer(job.open(2)["Ground floor"], says="another scale", scale=100)
    job.go()
    (again,) = job.open(2).values()
    text = json.loads((again / "question.json").read_text())["text"]
    assert 'add "sure": true to your answer' in text and "scale_sure" not in text and "settings" not in text
    job.answer(again, says="another scale", scale=100, sure=True)
    job.go()
    q = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert q["scale"] == 100 and q["printed_m"] is None and q["scale_check"] == "No printed size checks this scale."          # the dimensions say 1:50


def test_gate_1_keeps_a_long_file_name_over_its_own_page_and_gives_each_page_a_larger_picture(tmp_path):
    import pymupdf

    from bim.run.gates import Page
    from proto.w1451 import pictures
    names = [f"{'a very long name of a drawing, as an office gives it, ' * 3}{n}.pdf" for n in (1, 2)]
    for n in names:
        h.sheet(tmp_path / n, "Ground floor", ROOMS["Ground floor"], "D1")
    for n in names:
        said = pictures._short("1. ", n, ", page 1: 420 x 297 mm", names)
        assert pymupdf.get_text_length(said, "hebo", 9) <= pictures.WIDE and said.startswith("1. ") and f"{n[-5]}" in said.removesuffix(", page 1: 420 x 297 mm")[2:]
    (tmp_path / "gate1").mkdir()
    pictures.pages(tmp_path, [Page(n, 1) for n in names], tmp_path / "gate1" / "picture.png")
    each = sorted((tmp_path / "gate1" / "pages").glob("*.png"))
    assert [x.name for x in each] == ["01.png", "02.png"] and pymupdf.Pixmap(each[0]).width == pictures.PAGE


# ---- the words of gates 1 and 2 (W1.465) --------------------------------------------------------------------------------------------------------

def test_a_shortened_file_name_keeps_the_words_that_tell_two_sheets_apart():
    from proto.w1451 import pictures
    names = [f"24-0000 Application for a made up house, issued for planning, {state} {floor} floor plan, drawn for the applicant at the same address {n}.pdf"
             for n, (state, floor) in enumerate(((s, f) for s in ("existing", "proposed") for f in ("ground", "first", "second")), 7000001)]
    after = ", page 1: 420 x 297 mm"
    said = [pictures._short("12. ", n, after, names) for n in names]
    for n, x in zip(names, said, strict=True):
        assert all(w in x for w in ("existing", "proposed", "ground", "first", "second") if w in n), x
        assert pictures.pymupdf.get_text_length(x, "hebo", 9) <= pictures.WIDE
    assert len(set(said)) == len(names)
    assert pictures._short("1. ", "ground.pdf", after, ["ground.pdf", "first.pdf"]) == f"1. ground.pdf{after}"                    # it fits: nothing is cut


def test_the_first_question_shortens_a_file_name_as_the_sheets_question_does(tmp_path, monkeypatch):
    """W1.517, seen on a real house: two pages whose names had lost the one word that tells them apart, in the middle."""
    from bim.run.gates import Page
    from bim.run.job import Found
    from proto.w1451 import pictures
    names = [f"24-0000 Application for a made up house issued for planning existing {floor} floor plan drawn for the applicant at the same address.pdf" for floor in ("ground", "first")]
    for n in names:
        h.sheet(tmp_path / n, "Ground floor", ROOMS["Ground floor"], "D1")
    put = []
    real = pictures.pymupdf.Page.insert_text
    monkeypatch.setattr(pictures.pymupdf.Page, "insert_text", lambda self, p, text, **k: put.append((text, k["fontsize"])) or real(self, p, text, **k))
    pictures.job(tmp_path, Found("in place of old", old=tuple(Page(n, 1) for n in names)), tmp_path / "p.png")
    said = [x for x in put if "page 1" in x[0]]
    assert len(said) == 2 and "ground" in said[0][0] and "first" in said[1][0]
    assert all(text.endswith(", page 1: shows the old house: not measured") for text, _ in said)
    assert all(pictures.pymupdf.get_text_length(text, "hebo", size) <= 2 * pictures.WIDE for text, size in said)


def test_a_sheet_number_that_repeats_the_job_number_still_tells_the_sheet_apart():
    from proto.w1451 import pictures
    names = [f"24-01 Application for a made up house, issued for planning, {what} plan, drawn for the applicant at the same address-0{n}.pdf" for n, what in enumerate(("existing", "proposed", "roof"), 1)]
    for n, what in enumerate(("existing", "proposed", "roof")):
        said = pictures._short("1. ", names[n], ", page 1: 420 x 297 mm", names)
        assert what in said and f"0{n + 1}..., page 1" in said, said
    same = [f"24-01 Application for a made up house, issued for planning, a plan drawn for the applicant at the same address-0{n}.pdf" for n in (1, 2, 3)]
    cut = [pictures._short("", n, "", same) for n in same]
    assert len(set(cut)) == 3 and all(x.removesuffix(".pdf").removesuffix("...").endswith(f"0{n}") for n, x in enumerate(cut, 1)), cut


def test_a_file_name_is_cut_to_its_page_whatever_it_is():
    from proto.w1451 import pictures
    for names in (["x" * 300 + ".pdf"], ["a plan of the house " * 12 + ".pdf"], ["w " * 150 + ".pdf", "w " * 150 + "w.pdf"]):
        for n in names:
            assert pictures.pymupdf.get_text_length(pictures._short("1. ", n, ", page 1: 420 x 297 mm", names), "hebo", 9) <= pictures.WIDE


def test_the_spaces_that_are_not_counted_are_named_with_their_size():
    from bim.joblist.held import Reading
    from proto.w1451 import steps
    from tests import joblist_house as j
    up = j.upper()

    def left(r):
        return steps.named(steps.not_counted(steps.hold([r])))
    assert left(Reading("Ground floor", up, j.doors(), 50, "P")) == []
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
    assert left(Reading("Ground floor", up, j.doors(), 50, "P")) == ["Stairs, 30.00 m2"]
    up["rooms"]["R1"]["names"] = []
    assert left(Reading("Ground floor", up, j.doors(), 50, "P")) == ["a space with no name read, 30.00 m2"]


@pytest.mark.parametrize("does, ours", [("raise SystemExit('said: the answer is refused twice: ids missing: L3')", False), ("with faults.at('wall', 'T3'): raise FileNotFoundError(f'made up: {sys.argv[1]}/run/x.json')", True)])
def test_a_fault_of_the_program_is_told_apart_from_an_ai_that_refused(tmp_path, monkeypatch, does, ours):
    from bim.run.gates import Floor, Page
    from proto.w1451 import steps
    job, told = Job(tmp_path), {}
    (tmp_path / "trips.py").write_text(f"import sys\nfrom bim import faults\n{does}\n")
    monkeypatch.setattr(steps, "_script", lambda name: [str(tmp_path / "trips.py"), str(tmp_path / "at")])
    scripts = steps.Scripts(job.home / "in", command=lambda floor: f"go {floor}")
    why = scripts.read(Floor("Ground floor", Page("ground.pdf", 1), tuple(h.BOX), "P"), tmp_path / "at", lambda *a, **k: told.update(k)).failed
    assert (told["fault"]["kind"], told["fault"].get("things")) == (("a fault of ours", ["wall T3"]) if ours else ("refused", None)) and str(tmp_path) not in str(told)
    assert ("at wall T3" in why) is ours
    assert why.endswith("go on from that step, start the same run again with --read-again 'Ground floor'") and str(tmp_path) not in why and ("FileNotFoundError" if ours else "ids missing: L3") in why
    assert not ours or f"{tmp_path / 'at'}/run/x.json" in scripts.failed["Ground floor is"]                   # the terminal says its last line
    assert scripts.failed["Ground floor is"].endswith("go on from that step, type: go Ground floor")
    assert all(("a fault in the program" in x and "will not mend" in x and "Once that is mended, to go on" in x) == ours for x in (why, scripts.failed["Ground floor is"]))


def test_the_command_is_written_for_the_shell_it_is_typed_in():
    from proto.w1451.run import typed
    assert typed(["C:\\Program Files\\py.exe", "run.py", "O'Neil", "--read-again", "First floor"], windows=True) == "& 'C:\\Program Files\\py.exe' 'run.py' 'O''Neil' '--read-again' 'First floor'  # in PowerShell"
    assert typed(["/usr/bin/python", "run.py", "First floor"], windows=False) == "/usr/bin/python run.py 'First floor'"


@pytest.mark.parametrize("said", ["FileNotFoundError: no such file: '/home/person/x.json'",
                                  "can't open file 'C:\\Users\\person\\x.py'", "no room on \\\\office\\person\\x", "look in ~/person/x"])
def test_no_reason_that_is_passed_on_holds_a_path(said):
    from bim import faults
    for kind in (faults.OURS, faults.REFUSED, faults.UNREADABLE):
        got = faults.Told(kind, "OSError", said).shared()
        assert got and "erson" not in got and "home" not in got and ("OSError" in got) is (kind == faults.OURS)


def test_a_reason_in_our_own_words_is_passed_on_whole():
    from bim import faults
    for said in ("said: the answer is refused twice: ids missing: L3", "Stopped, nothing measured. The sheet prints 1:50 and 1:100, 1/50 / 1/100."):
        assert faults.Told(faults.REFUSED, "SystemExit", said).shared() == said


def test_a_space_taken_for_a_stair_is_put_back_by_a_person_at_gate_2_from_the_drawings_to_the_draft(tmp_path, monkeypatch):
    """W1.470. The stand-in calls the west room upstairs a stair: 30.00 m2 on no floor line. A person says that 20 m2 of it is floor with a ceiling.
    Its name is no word we know, or we would count it ourselves (W1.462)."""
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures, steps
    monkeypatch.setitem(h.ROOMS, "First floor", ("Zephyr", "Office"))
    job = Job(tmp_path, ("Ground floor", "First floor"), **{"First floor": {"stair": True}})
    said = json.loads((job.ai / "said.json").read_text())
    (job.ai / "said.json").write_text(json.dumps({**said, "stairs": {"First floor": ["RG1"]}}))
    job.sheets()
    job.go()
    open_ = job.open(2)
    q = json.loads((open_["First floor"] / "question.json").read_text())
    (space,) = q["spaces"]
    assert (space["letter"], space["called"], space["most_m2"]) == ("A", "Zephyr, 30.00 m2", 30.0) and json.loads((open_["Ground floor"] / "question.json").read_text())["spaces"] == []
    assert "in_no_room" not in q                              # nothing to mark: no word of it
    assert space["stair_m2"] == pytest.approx(2.7, abs=0.02) and "The stair drawn in it is 2.70 m2." in q["text"]          # 0.9 x 3.0 m
    words = []
    monkeypatch.setattr(pictures.Sheet, "words", lambda self, p, text, *a: words.append(text))
    letters = []
    monkeypatch.setattr(pictures.Sheet, "letter", lambda self, loops, text: letters.append(text))
    at = next((job.run / "floors" / "first-floor").iterdir())
    f = Floor("First floor", Page("first.pdf", 1), tuple(h.BOX), "P-102")
    steps.Scripts(job.home / "in").show_floor(f, at, SimpleNamespace(scale=50, seen=q), tmp_path / "p.png")
    assert letters == ["A"] and "grey with a letter: not counted" in words and "not counted" not in words
    job.answer(open_["Ground floor"], says="yes")
    job.answer(open_["First floor"], says="yes", spaces={space["space"]: {"floor": 20, "ceiling": True}})
    n = len(job.asked)
    job.doubts()
    got = job.draft()
    of = [r for r in got["lines"] if str(r[2]).endswith(": Zephyr")]
    assert len(of) == 2 and all(20 in r and "By your answer" in r and any("yped by you at the second stop, 2026-03-02T09:02+00:00" in str(c) for c in r) for r in of)
    assert len(job.asked) == n and "did not pass" not in got["first"]
    assert "not counted" not in str(got["missing"]).lower() and "Skirting and walls: Zephyr, 30.00 m2" in str(got["missing"])
    checks = next((job.run / "list").rglob("checks.txt")).read_text()
    assert "MISSED" not in checks and "Zephyr" in checks


def test_a_bedroom_taken_for_a_stair_is_counted_by_itself_and_gate_2_asks_nothing_of_it(tmp_path):
    """W1.462, the twin of the test above: the same drawings, but the west room upstairs has a name we know."""
    job = Job(tmp_path, ("Ground floor", "First floor"), **{"First floor": {"stair": True}})
    said = json.loads((job.ai / "said.json").read_text())
    (job.ai / "said.json").write_text(json.dumps({**said, "stairs": {"First floor": ["RG1"]}}))
    job.sheets()
    job.go()
    q = json.loads((job.open(2)["First floor"] / "question.json").read_text())
    assert q["spaces"] == [] and "not counted" not in q["text"].lower()
    job.yes()
    asked = job.doubts()
    assert [x["places"] for x in asked if x["question"] == "walked"] == [["walked|First floor|R1"]]          # asked once
    got = job.draft()
    of = {r[2]: r for r in got["lines"] if str(r[2]).endswith(": Bedroom")}
    floor, ceiling = of.pop("Floor, area to finish: Bedroom"), of.pop("Ceiling, area: Bedroom")
    assert not of and floor[3] == pytest.approx(30.0 - 2.7, abs=0.01) and ceiling[3] == pytest.approx(30.0)          # the stair drawn in it comes off once
    assert all(r[1] == "First floor" and r[7] == "In doubt" and 'our reading took it for a stair, and it is counted as a room, as "Bedroom" is printed in it' in r[8] for r in (floor, ceiling))
    assert "Bedroom" not in str(got["missing"])
