"""The schedules the single run finds and proposes at gate 1, on houses drawn by code (W1.469; design: architecture/design/run.md, "The schedules the run proposes"). Every size is invented."""
from __future__ import annotations

import json

import pytest

from bim.run.gates import Floor, Page
from tests import run_house as h
from tests.run_house import FILES, Job

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")

TWO = ("Ground floor", "First floor")


def book(path, *pages: tuple[str, ...], words: str = "") -> None:
    """A door schedule of several pages, each for its own tags. `words`: printed on every page."""
    import pymupdf
    out = pymupdf.open()
    for tags in pages:
        h.schedule(path, tags)
        with pymupdf.open(path) as one:
            out.insert_pdf(one)
    for p in out:
        p.insert_text((60, 300), words, fontsize=8)
    out.save(new := path.with_suffix(".new"))
    new.replace(path)


def unsaid(job: Job, **more) -> None:
    """Gate 1, with no word of schedules."""
    job.sheets(**{f: {"schedules": None, **more} for f in job.floors})


def second(job: Job) -> tuple:
    """The second question of gate 1 and its folder."""
    assert "waits at gate 1" in job.go(), job.said
    (folder,) = job.open(1).values()
    return folder, json.loads((folder / "question.json").read_text())


def finish(job: Job) -> tuple[list, str]:
    """On to the draft: its lines, and its first sheet."""
    job.go()
    job.yes()
    job.doubts()
    got = job.draft()
    return got["lines"], got["first"]


def doors(lines) -> list[tuple]:
    return [(r[1], r[2], r[3]) for r in lines if r[2].startswith("Inside door")]


def scripts(job: Job):
    from proto.w1451.steps import Scripts
    return Scripts(job.home / "in")


@pytest.mark.parametrize("says", ["yes", "no"])
def test_a_schedule_nobody_listed_is_proposed_and_with_yes_the_draft_is_the_one_of_the_list_by_hand(tmp_path, says):
    """Marks 1, 5, 6 and 7. The list to compare with is a run of its own: ten doubts are put to a person in one run."""
    job = Job(tmp_path, TWO)
    job.run = tmp_path / "by hand"
    job.sheets(**({} if says == "yes" else {f: {"schedules": []} for f in TWO}))            # listed, and the finder agrees: no question. An empty list: "there are none"
    if says == "yes":
        by_hand = finish(job)[0]
        assert not list((job.run / "gate1").glob("schedules-*")) and all("826 x 2040" in x[1] for x in doors(by_hand)) and len(doors(by_hand)) == 2
        job.run = tmp_path / "run"
        unsaid(job)
    folder, q = second(job)
    assert [(p["file"], p["page"], p["tags"]) for p in q["pages"]] == [("doors.pdf", 1, ["D1", "D2"])] and (folder / "pages" / "01.png").exists()
    assert "1 schedule sheet found on 3 pages" in q["search"][0]
    job.answer(folder, says=says)
    lines, first = finish(job)
    if says == "no":
        assert len(doors(lines)) == 2 and not any("826" in x[1] for x in doors(lines)) and "Schedules that code found" not in first
        return
    assert lines == by_hand and "Schedules that code found, used as a person said at gate 1: doors.pdf page 1." in first
    n = len(job.asked)
    assert "The draft take-off" in job.go() and len(job.asked) == n and not job.open(1) and len(list((job.run / "schedules").iterdir())) == 1
    assert {r["gate"]: r["minutes"] for r in json.loads((job.run / "clock.json").read_text())["rows"]}["gate 1, sheets and scope"] == 4       # two for each question


def test_a_page_taken_off_gives_no_size(tmp_path):
    """Mark 2."""
    job = Job(tmp_path, TWO)
    book(tmp_path / "in" / "doors.pdf", ("D1",), ("D2",))
    unsaid(job)
    folder, q = second(job)
    assert [p["page"] for p in q["pages"]] == [1, 2]
    job.answer(folder, says="changed", take_off=[{"file": "doors.pdf", "page": 1}])
    found = doors(finish(job)[0])
    assert [("826" in what) for _, what, _ in sorted(found, key=lambda x: x[0] == "First floor")] == [False, True], found


def test_a_schedule_left_out_is_named_and_the_person_can_still_add_it(tmp_path):
    """Marks 2 and 3: it prints a price, so code leaves it out."""
    job = Job(tmp_path)
    book(tmp_path / "in" / "doors.pdf", ("D1",), words="Total \u00a3120.00")
    unsaid(job)
    _, q = second(job)
    assert q["pages"] == [] and q["text"].startswith("No schedule found on 2 pages") and any("left out, for a price" in x and "doors.pdf, page 1" in x for x in q["search"]) and "120" not in json.dumps(q)
    (folder,) = job.open(1).values()
    job.answer(folder, says="changed", add=[{"file": "doors.pdf", "page": 1}])
    assert "826" in doors(finish(job)[0])[0][1]


def test_one_more_than_the_list_is_the_only_one_shown_and_no_leaves_the_list(tmp_path):
    """Mark 5."""
    job = Job(tmp_path, TWO)
    h.schedule(tmp_path / "in" / "doors.pdf", ("D1",))
    h.schedule(tmp_path / "in" / "more.pdf", ("D2",))
    job.sheets()
    folder, q = second(job)
    assert [p["file"] for p in q["pages"]] == ["more.pdf"] and "your list does not hold" in q["text"]
    job.answer(folder, says="no")
    job.go()
    assert len(job.open(2)) == 2
    for of in (job.run / "floors").glob("*/*/sheets.json"):
        assert set(json.loads(of.read_text())) == {"schedules", "plans"}                     # nothing found is handed to the reading: the list's own rules


def test_a_search_that_fails_stops_nothing_and_says_so_in_the_terminal_and_the_draft(tmp_path):
    """Mark 4."""
    job = Job(tmp_path)
    job.sheets()
    job.go()
    (at,) = (job.run / "schedules").iterdir()
    (at / "found.json").unlink()
    (at / "failed.json").write_text(json.dumps(f"the search: a fault in the program, not an answer of the AI, so doing it again will not mend it: ValueError: {tmp_path}/x"))
    lines, first = finish(job)
    assert "826" in doors(lines)[0][1]
    assert "The schedules nobody listed are not read:" in job.said and f"remove the folder {at}" in job.said
    (line,) = [x for x in first.splitlines() if "The search for schedules did not work" in x]
    assert "ValueError" in line and str(tmp_path) not in line


def test_the_search_that_crashes_is_told_and_not_done_twice(tmp_path, monkeypatch):
    from proto.w1451 import steps
    job, calls = Job(tmp_path), []
    floors = [Floor("Ground floor", Page("ground.pdf", 1), tuple(h.BOX), "P")]

    def crash(*a, **k):
        calls.append(a)
        return steps.subprocess.CompletedProcess(a, 1, "", f"Traceback (most recent call last):\nOSError: {tmp_path}/x")
    monkeypatch.setattr(steps.subprocess, "run", crash)
    for s in (scripts(job), scripts(job)):
        got = s.schedules(floors, tmp_path / "at")
        assert "OSError" in got.failed and str(tmp_path) not in got.failed and str(tmp_path) in s.failed["The schedules nobody listed are"]
    assert len(calls) == 1


def test_the_search_stands_on_every_pdf_and_every_plan_and_its_box(tmp_path):
    job = Job(tmp_path, TWO)
    s = scripts(job)
    floors = [Floor(n, Page(FILES[n], 1), tuple(h.BOX), "P") for n in TWO]
    marks = [s.search_key(floors), s.search_key(floors[:1]), s.search_key([Floor(TWO[0], floors[0].plan, (1, *h.BOX[1:]), "P"), floors[1]])]
    h.schedule(tmp_path / "in" / "more.pdf")
    marks.append(s.search_key(floors))
    (tmp_path / "in" / "never_open.txt").write_text("more.pdf")
    marks.append(s.search_key(floors))
    assert len(set(marks)) == 5
    (tmp_path / "in" / "more.pdf").write_bytes(b"changed")                                   # nobody may open it, so what it holds is not looked at
    assert s.search_key(floors) == marks[-1]


def test_files_of_the_same_name_in_two_folders_are_kept_apart(tmp_path):
    job = Job(tmp_path, TWO)
    (tmp_path / "in" / "doors.pdf").unlink()
    for folder, tag in (("a", "D1"), ("b", "D2")):
        (tmp_path / "in" / folder).mkdir()
        h.schedule(tmp_path / "in" / folder / "doors.pdf", (tag,))
    unsaid(job)
    folder, q = second(job)
    assert [p["file"] for p in q["pages"]] == ["a/doors.pdf", "b/doors.pdf"]
    job.answer(folder, says="yes")
    job.go()
    for of in (job.run / "floors").glob("*/*/found.json"):
        got = json.loads(of.read_text())
        assert [x["file"].rsplit("/", 1)[-1] for x in got["sheets"]] == ["a - doors.pdf", "b - doors.pdf"] and got["doors"] == [x["file"] for x in got["sheets"]]
