"""W1.588: the pages of the folder that no floor was read with: one line on the first sheet, and each on a sheet of its own at the end."""
import openpyxl
import pytest

from bim.draft import workbook
from bim.draft.beside import Beside
from bim.run import job as jb
from bim.run import left_pages, papers
from bim.run.gates import Page
from tests.test_run_job import Job, Steps, page
from tests.test_run_parts import G


def pages(n, file="a.pdf"):
    return [Page(file, k) for k in range(1, n + 1)]


def test_the_first_sheet_says_how_many_and_names_only_plans_sections_and_elevations():
    left = pages(169)
    one, = left_pages.note(left, [Page("a.pdf", 7), Page("a.pdf", 90), Page("b.pdf", 1)])
    assert one == ("169 pages of the folder were not used: see the sheet 'Pages not used'. By title, plans, sections or elevations among them: a.pdf page 7, a.pdf page 90. "
                   "Please look if one should have been used.")
    assert left_pages.note(left[:1], ()) == ["1 page of the folder was not used: see the sheet 'Pages not used'."] and left_pages.note([], left) == []


def test_at_most_twelve_are_named_and_the_rest_counted():
    one, = left_pages.note(pages(40), pages(40))
    assert one.count("a.pdf page") == left_pages.MOST == 12 and ", and 28 more, first on that sheet. Please" in one
    one, = left_pages.note(pages(12), pages(12))
    assert one.count("a.pdf page") == 12 and "more" not in one


def test_every_page_has_one_row_those_a_person_may_miss_first():
    got = left_pages.rows(pages(5), [Page("a.pdf", 4), Page("z.pdf", 1)])
    assert got == [("a.pdf", 4, left_pages.DRAWN), *(("a.pdf", n, "") for n in (1, 2, 3, 5))]


@pytest.mark.parametrize(("words", "named"), [
    ("Ground floor plan", True), ("PROPOSED FIRST FLOOR PLAN", True), ("Existing elevations", True), ("Section A-A", True), ("Section B", True), ("Elevation 2", True), ("Front elevation, Scale 1:100 @ A3", True), ("Notes\nRoof plan", True),
    ("Plans and Elevations", True), ("Proposed Floor Plans and Elevations", True), ("PROPOSED ELEVATIONS & SECTION", True), ("GA SECTIONS", True), ("Site Location Plan", True), ("General Arrangement Plan", True), ("Plans, Sections", True), ("Ground Floor Plan - Plot 2", True), ("Front Elevation (North)", True),
    ("Plans and schedules", False), ("Planning statement", False), ("Section 106 agreement", False), ("The plan", False),
    ("Window schedule", False), ("See the first floor plan", False), ("For the walls look at the\nfloor plan", False), ("Plan of the works to be done by others before the start of it all", False), ("Site photographs", False)])
def test_a_page_is_named_by_a_title_of_its_own_and_not_by_a_note_that_speaks_of_a_plan(words, named):
    assert papers.offer([page("a.pdf", 1, words, drawing=True)]).drawn == ((Page("a.pdf", 1),) if named else ())
    assert papers.offer([page("a.pdf", 1, words)]).drawn == ()                  # a page of a paper is no drawing


def test_the_pages_are_kept_with_what_the_job_is_and_read_back_and_an_older_run_has_none():
    offered = papers.offer([page("a.pdf", 1, "Ground floor plan", drawing=True), page("letter.pdf", 1, "We build a house.")])
    for found in (jb.found(offered, ()), jb.no_answer(offered)):
        assert found.drawn == (Page("a.pdf", 1),)
        was = jb.saved(found)
        assert jb.read({**was, **{k: [vars(p) if isinstance(p, Page) else p for p in was[k]] for k in ("drawn",)}}).drawn == found.drawn
        assert jb.read({k: v for k, v in was.items() if k != "drawn"}).drawn == ()


def test_the_run_hands_them_to_the_draft(tmp_path):
    job = Job(tmp_path, Steps(jb.Found("new", drawn=(Page("Site.pdf", 1), Page(f"{G}.pdf", 1)))))
    job.go()
    job.say(job.at, says="yes")
    done = job.end()
    assert [n for n in done.notes if "not used" in n] == [
        "1 page of the folder was not used: see the sheet 'Pages not used'. By title, plans, sections or elevations among them: Site.pdf page 1. Please look if one should have been used."]
    assert job.steps.unused == [("Site.pdf", 1, left_pages.DRAWN)]
    book, without = (openpyxl.load_workbook(workbook.write(done.draft, "Drawn", tmp_path / f"{n}.xlsx", done.notes, Beside(unused=x))) for n, x in enumerate((job.steps.unused, ())))
    assert book.sheetnames == [*without.sheetnames, "Pages not used"]
    assert [[c.value for c in r] for r in book["Pages not used"].iter_rows(min_row=3)] == [["File", "Page", "By its title"], ["Site.pdf", 1, left_pages.DRAWN]]
    assert all([[c.value for c in r] for r in book[s].iter_rows()] == [[c.value for c in r] for r in without[s].iter_rows()] for s in without.sheetnames)
