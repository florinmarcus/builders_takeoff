"""W1.529: the old plan of a floor, from the first stop to the draft (design: architecture/design/bim-model-old-walls.md, "In the run and the draft"). The run command
itself, on a house drawn by code, with a stand-in for the AI. Every size is invented. The new plan is that of `tests/run_house.py`: 8 x 6 m inside, and a wall across
it at x = 5. The old house is 6.5 m wide, with that wall in it: the end wall and the last 1.5 m of the two long ones are new."""
from __future__ import annotations

import json
from itertools import pairwise

import pytest

pytest.importorskip("pymupdf")
pytest.importorskip("openpyxl")
from bim.joblist import old_walls as ow
from bim.run import gates, old_plans
from bim.run.gates import Page, Refused
from tests.run_house import AT, HOLE, PT, D, Job, P, T, rows_of

G, F = "Ground floor", "First floor"
OLD = {"file": "old.pdf", "page": 1, "box_mm": [20, 20, 300, 260]}


def old_sheet(job, name="old.pdf", by=(12, -9), wide=6.5, scale=50, half=False, across=True):
    """The house as it is now, elsewhere on its sheet. `half`: of the wall across, beyond its door, one face alone is drawn, so nobody can tell. Without
    the wall `across` it is a plain box, which fits as well turned half round."""
    import pymupdf
    page = (pdf := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)

    def line(*pts):
        for a, b in pairwise(pts):
            page.draw_line(*(((AT[0] + by[0] + x * 1000 / scale) * PT, (AT[1] + by[1] - y * 1000 / scale) * PT) for x, y in (a, b)), width=0.3)
    line((-T, -T), (wide + T, -T), (wide + T, D + T), (-T, D + T), (-T, -T))
    line((0, 0), (wide, 0), (wide, D), (0, D), (0, 0))
    for x in (P, P + 0.1) if across else ():
        line((x, 0), (x, HOLE[0]))
        if not half or x == P:
            line((x, HOLE[1]), (x, D))
    pdf.save(job.home / "in" / name)


def run(tmp_path, kind="extension", floors=(G,), old=None, **sheet):
    """A job to its draft; what of it is asked at the third stop stays open."""
    job = Job(tmp_path, floors)
    old_sheet(job, **sheet)
    job.what_job(says="put right", kind=kind, old=[{"file": "old.pdf", "page": 1}])
    job.sheets(**({G: {"old": old}} if old else {}))
    job.go()
    return job


def draft(job):
    job.yes()
    job.go("--no-answer")
    assert job.code == 0, job.said
    return sheet(job)


def sheet(job):
    """`lines`: every row of the draft's sheet, those under a line too, which have no ref and no storey."""
    import openpyxl
    path, = (job.run / "draft").glob("*.xlsx")
    return {**job.draft(), "lines": rows_of(openpyxl.load_workbook(path)["Draft take-off"])}


def doubted(row):
    """The question "Is all of this new work?" may change this line's number, and is not only named on it."""
    return "all new work or not" in (row[8] or "").split("Changes no number here")[0]


def lists(job):
    return json.loads((job.run / "list" / "list.json").read_text())


def walls(d, storey=G):
    """Each length of walls with the rows under it: (quantity, state, [(what, metres)])."""
    out, last = {}, None
    for r in d["lines"]:
        if r[1]:                                              # a line; else a row under the line before it, or a heading
            last = r[2] if r[1] == storey and r[4] == "m" and "kirting" not in r[2] else None
            if last:
                out[last] = (round(r[3], 2), r[7], [])
        elif last and (r[2] or "").startswith("of it, "):
            out[last][2].append((r[2].removeprefix("of it, "), round(r[3], 2)))
    return out


@pytest.fixture(scope="module")
def told(tmp_path_factory):
    """The same extension twice: with the old plan of its floor named, and with none."""
    pair = []
    for old in (OLD, None):
        job = run(tmp_path_factory.mktemp("job"), old=old)
        pair.append((job, json.loads(next((job.run / "gate2").glob("*/question.json")).read_text()), draft(job)))
    return pair


def test_each_length_says_how_much_of_it_stands_and_no_number_of_today_moves(told):
    (job, _, now), (bare, _, was) = told
    got = walls(now)
    assert len(got) == 3 and {k: v[0] for k, v in got.items()} == {k: v[0] for k, v in walls(was).items()} and not any(v[2] for v in walls(was).values())
    by = {v[0]: dict(v[2]) for v in got.values()}
    assert by[6.0] == {"stands already": 6.0}
    for whole, stands in ((29.2, 6.3 + 2 * 6.8), (30.4, 6.6 + 2 * 6.95)):                          # west, and the two long ones to the middle of the old end wall, x = 6.65
        assert (by[whole]["stands already"], by[whole]["new"]) == pytest.approx((stands, whole - stands), abs=0.25) and sum(by[whole].values()) == pytest.approx(whole, abs=0.011)
    a, b = (lists(x)["lines"] for x in (job, bare))
    assert [{k: v for k, v in x.items() if k != "of_it"} for x in a] == b and [x["of_it"] for x in a if "of_it" in x]
    for x in a:
        if "of_it" in x:
            assert sum(x["of_it"].values()) == pytest.approx(x["quantity"], abs=0.001)
    assert lists(job)["rooms"] == lists(bare)["rooms"] and lists(job)["walls"] == lists(bare)["walls"]


def test_where_all_of_a_length_is_clear_the_one_doubt_goes_and_from_no_other_line(told):
    (_, _, now), (_, _, was) = told
    def said(d):
        return {(r[1], r[2]): doubted(r) for r in d["lines"] if r[1]}
    before, after = said(was), said(now)
    assert all(before.values()) and {k[1].split(":")[0] for k, v in after.items() if not v} == {"Inside walls, length"}
    assert all(v[1] == "In doubt" for k, v in walls(now).items() if "utside" in k)                  # of each long wall 0.1 m is not clear, where the old end wall stood


def test_the_second_stop_says_what_the_colours_mean_and_asks_nothing_new(told):
    (job, asked, _), (_, plain, _) = told
    assert "brown stands already, orange is new, purple is not clear" in asked["text"] and "old.pdf, page 1" in asked["text"]
    assert asked["says"] == plain["says"] and "old plan" not in plain["text"] and "old.pdf" not in plain["text"]
    import pymupdf
    brown, none = (pymupdf.Pixmap(str(next((x.run / "gate2").glob("*/picture.png")))) for x in (job, told[1][0]))
    assert dots(brown) > 1000 and dots(none) < 10


def test_one_stop_asks_the_types_and_shows_the_old_walls_and_the_line_has_both(tmp_path, told):
    """A floor with an old plan, in a job whose inside walls are priced by type (W1.546)."""
    job = Job(tmp_path, (G,))
    old_sheet(job)
    job.what_job(says="put right", kind="extension", old=[{"file": "old.pdf", "page": 1}])
    job.sheets(**{G: {"old": OLD}})
    first = job.run / "gate1" / "answer.json"
    first.write_text(json.dumps({**json.loads(first.read_text()), "by_type": True}))
    job.go()
    (folder,) = job.open(2).values()
    asked = json.loads((folder / "question.json").read_text())
    assert "brown stands already, orange is new" in asked["text"] and "Which type is each inside wall?" in asked["text"] and "Does a side of this house join" in asked["text"]
    job.answer(folder, says="yes", types={"S1": {"walls": [asked["inside_walls"][0]["place"]], "made": "framed"}})
    job.go("--no-answer")
    assert job.code == 0, job.said
    got, without = walls(sheet(job)), walls(told[0][2])
    (typed,) = (k for k in got if "S1" in k)
    much, state, _ = got.pop("New inside walls, length: total of the storey")          # it stands by the old plan, and was typed: the total is in doubt (W1.589)
    assert (much, state) == (6.0, "In doubt")
    assert got[typed][0] == 6.0 and dict(got[typed][2]) == {"stands already": 6.0}
    assert {k: v for k, v in got.items() if k != typed} == {k: v for k, v in without.items() if "nside" not in k}


def dots(pix):
    """How much of the picture is brown."""
    of = pix.samples
    return sum(100 < r < 130 and 50 < g < 80 and b < 30 for r, g, b in zip(of[::3], of[1::3], of[2::3], strict=True))


def test_the_first_sheet_names_the_floors_told_apart_and_those_that_are_not(told):
    (_, _, now), (_, _, was) = told
    assert "Old and new walls are told apart by the old plan on Ground floor" in now["first"] and "NOT TOLD APART: Ground" not in now["first"]
    assert "OLD AND NEW WALLS WERE NOT TOLD APART: Ground floor. No old plan was named for this floor." in was["first"]
    assert "every number counts all of it as new work" in was["first"] and "every number still counts all of it as new work" in now["first"]


def test_a_replay_has_the_old_plan_too(told, tmp_path):
    """Its sheets are files of one page each: the old plan goes along with its box, and the run takes the answer that names it."""
    from evals import replay as rp
    (job, *_), (bare, *_) = told
    given = rp.job("P-901", job.run, rp.saved_floors(job.run), tmp_path / "in")
    old = given["floors"][0]["old"]
    assert old == {"file": "ground-floor old plan.pdf", "page": 1, "box_mm": OLD["box_mm"]} and (tmp_path / "in" / old["file"]).stat().st_size > 500
    pages = [Page(p.name, 1) for p in (tmp_path / "in").iterdir()]
    assert gates.sheets({"floors": given["floors"]}, pages, ())[0][0].old.page.file == old["file"]
    assert "old" not in rp.job("P-901", bare.run, rp.saved_floors(bare.run), tmp_path / "bare")["floors"][0]


@pytest.mark.parametrize("why", ["a step failed", "no scale"])
def test_a_floor_whose_reading_stopped_can_still_be_replayed(tmp_path, why):
    from evals import replay as rp
    job = Job(tmp_path, (G,), **({G: {"printed": None, "sizes": False}} if why == "no scale" else {}))
    old_sheet(job)
    if why == "a step failed":
        said = json.loads((job.ai / "said.json").read_text())
        (job.ai / "said.json").write_text(json.dumps({**said, "fails": {G: ["rooms"]}}))
    job.sheets(**{G: {"old": OLD, "schedules": []}})          # a floor with no scale keeps no page of its schedules (P1463)
    job.go()
    assert not list(job.run.rglob("old walls.json")) and not list((job.run / "list").glob("*"))
    given = rp.job("P-901", job.run, rp.saved_floors(job.run), tmp_path / "again")
    assert given["floors"][0]["old"]["file"] == "ground-floor old plan.pdf"


def test_a_floor_that_does_not_fit_has_no_part_and_the_first_sheet_says_why(tmp_path):
    job = run(tmp_path, old=OLD, across=False)
    asked = json.loads(next((job.run / "gate2").glob("*/question.json")).read_text())["text"]
    d = draft(job)
    assert "could not be told apart on this floor by old.pdf, page 1: another place fits nearly as well" in asked and "are coloured" not in asked
    assert "OLD AND NEW WALLS COULD NOT BE TOLD APART: Ground floor." in d["first"] and not any(v[2] for v in walls(d).values())
    assert all(doubted(r) for r in d["lines"] if r[1]) and not [x for x in lists(job)["lines"] if "of_it" in x]


def test_what_is_not_clear_stays_in_doubt_with_its_metres(tmp_path):
    d = draft(run(tmp_path, old=OLD, half=True))
    inside = next(v for k, v in walls(d).items() if "nside" in k and v[0] == 6.0)
    parts = dict(inside[2])
    assert inside[1] == "In doubt" and parts["not clear whether it stands"] == pytest.approx(D - HOLE[0], abs=0.05)         # beyond the door, and the door itself
    assert sum(parts.values()) == pytest.approx(6.0, abs=0.011)
    row = next(r for r in d["lines"] if r[1] == G and r[3] == pytest.approx(6.0) and r[4] == "m" and "nside" in r[2])
    assert "the old plan does not say whether it stands already" in row[5] and doubted(row)


def test_an_old_plan_named_later_reads_no_floor_again(tmp_path):
    job = run(tmp_path)
    draft(job)
    asked = len(job.asked)
    job.sheets(**{G: {"old": OLD}})
    job.yes()
    job.go("--no-answer")
    assert job.code == 0 and len(job.asked) == asked and any(v[2] for v in walls(sheet(job)).values())
    job.sheets()                                              # and taken back: as if it had never been named
    job.go("--no-answer")
    assert not any(v[2] for v in walls(sheet(job)).values())


def test_another_box_for_the_old_plan_draws_the_picture_of_the_second_stop_again(tmp_path):
    """Put right before anybody answered there: the colours on the picture are those that the draft will use."""
    job = run(tmp_path, old={**OLD, "box_mm": [300, 20, 400, 200]})                                 # an empty corner of the sheet
    (at,) = (job.run / "gate2").glob("*/picture.png")
    before, asked = at.read_bytes(), (at.parent / "question.json").read_text()
    job.sheets(**{G: {"old": {**OLD, "box_mm": [20, 20, 200, 260]}}})                               # cuts the house in two
    job.go()
    cut = at.read_bytes()
    job.sheets(**{G: {"old": OLD}})
    job.go()
    assert len({before, cut, at.read_bytes()}) == 3 and (at.parent / "question.json").read_text() != asked


def test_a_new_house_with_no_old_plan_has_no_word_of_it(tmp_path):
    job = Job(tmp_path)
    job.sheets()
    job.go()
    d = draft(job)
    assert not any(v[2] for v in walls(d).values()) and "told apart" not in d["first"].lower() and not list(job.run.rglob("old *"))


@pytest.mark.parametrize("old, why", [
    ({"file": "nowhere.pdf", "box_mm": [0, 0, 1, 1]}, "no page of the folder"), ({"file": "old.pdf"}, "box_mm must be"), ({"file": "old.pdf", "box_mm": [5, 5, 1, 9]}, "box_mm must be"),
    ({"file": "old.pdf", "box_mm": [0, 0, 9, 9], "scale": "fifty"}, "scale must be a number"), ({"file": "old.pdf", "box_mm": [0, 0, 9, 9], "who": "x"}, "may not hold 'who'"), ("old.pdf", "is no old plan"),
    ({"file": "new.pdf", "box_mm": [0, 0, 100, 60]}, "is the new plan of Ground floor")])
def test_an_old_plan_that_cannot_be_used_is_refused_with_the_reason(old, why):
    pages = [Page("new.pdf", 1), Page("old.pdf", 1)]
    floor = {"name": G, "file": "new.pdf", "box_mm": [0, 0, 100, 100], "number": "P-1"}
    with pytest.raises(Refused, match=why):
        gates.sheets({"floors": [{**floor, "old": old}]}, pages, ())
    (f,), _ = gates.sheets({"floors": [{**floor, "old": {"file": "new.pdf", "box_mm": [110, 0, 210, 100], "scale": 100}}]}, pages, ())
    assert f.old.page == pages[0] and f.old.scale == 100 and f.pages == (pages[0], pages[0])


@pytest.mark.parametrize("old, other, why", [
    ({"file": "up.pdf", "box_mm": [10, 10, 90, 90]}, {}, "is the new plan of First floor"),
    ({"file": "both.pdf", "box_mm": [0, 0, 50, 50]}, {"ceilings": {"file": "both.pdf"}}, "is given as the ceiling plan of First floor"),
    ({"file": "both.pdf", "box_mm": [0, 0, 50, 50]}, {"plans": [{"file": "both.pdf"}]}, "is given as another plan of First floor")])
def test_a_sheet_of_the_new_work_is_no_old_plan_of_any_floor(old, other, why):
    """Its walls would all be said to stand. The refusal says what to do."""
    pages = [Page(f"{x}.pdf", 1) for x in ("new", "up", "both", "old")]
    floors = [{"name": G, "file": "new.pdf", "box_mm": [0, 0, 100, 100], "number": "P-1", "old": old}, {"name": F, "file": "up.pdf", "box_mm": [0, 0, 100, 100], "number": "P-2", **other}]
    with pytest.raises(Refused, match=why) as e:
        gates.sheets({"floors": floors}, pages, ())
    assert "Leave it out, or give the page of the old plan alone" in str(e.value)
    floors[0]["old"] = {"file": "up.pdf", "box_mm": [110, 0, 210, 100]}                          # beside the other floor's plan, in a box of its own
    assert gates.sheets({"floors": floors}, pages, ())[0][0].old


def test_where_the_old_plan_shows_nothing_new_the_doubt_stays_and_the_line_says_why(tmp_path):
    """The new plan itself, in a file of its own, given as the old one: all its walls would stand, and the draft would look surer than it is."""
    import shutil
    job = Job(tmp_path)
    shutil.copy(job.home / "in" / "ground.pdf", job.home / "in" / "old.pdf")
    job.what_job(says="put right", kind="extension", old=[])
    job.sheets(**{G: {"old": {**OLD, "box_mm": [50, 45, 270, 235]}}})
    job.go()
    asked = json.loads(next((job.run / "gate2").glob("*/question.json")).read_text())["text"]
    d = draft(job)
    lengths = [r for r in d["lines"] if r[1] and r[4] == "m"]
    assert len(lengths) == 3 and all(doubted(r) and "nothing new, or the wrong sheet" in r[5] for r in lengths)
    assert all(v[1] == "In doubt" and {k for k, _ in v[2]} <= {"stands already", "not clear whether it stands"} for v in walls(d).values())
    assert "nothing new, or the wrong sheet" in asked and "nothing new, or the wrong sheet" in d["first"]


def test_what_is_saved_comes_back_the_very_same_and_a_wall_made_otherwise_has_no_part():
    from tests.test_wall_parts import house
    m = house()
    some = tuple((w.face_a, w.face_b, (ow.WallPart(0.0, w.length / 3, "stands"), ow.WallPart(w.length / 3, w.length, "new"))) for w in m.walls.values())
    old = ow.OldWalls(ow.Source("old.pdf", 2, "the old plan"), "", some[1:])
    assert ow.read(json.loads(json.dumps(ow.saved(old)))) == old
    ow.hold(m, G, old)
    assert set(m.wall_parts) == {"W2", "W3", "W4", "W5"}
    ow.hold(house(), G, None)


def test_every_floor_not_told_apart_is_named_with_its_reason_whoever_named_the_old_pages():
    from types import SimpleNamespace as Some
    told = ow.OldWalls(ow.Source("old.pdf", 1, ""), "", ((((0, 0), (1, 0)), ((0, 1), (1, 1)), (ow.WallPart(0.0, 1.0, "new"),)),))
    altered, new = (Some(is_all_new=x, is_old_said=False, old=()) for x in (False, True))
    for job in (altered, new, None):                          # one floor with an old plan is enough, whatever the job is
        said = "\n".join(old_plans.notes(job, {G: told, F: None}))
        assert "OLD AND NEW WALLS WERE NOT TOLD APART: First floor. No old plan" in said and "told apart by the old plan on Ground floor" in said
    (one,) = old_plans.notes(altered, {G: None, F: None})     # an extension with none at all: one sentence for all of them
    assert "NOT TOLD APART: Ground floor and First floor. No old plan" in one
    assert old_plans.notes(new, {G: None}) == old_plans.notes(None, {G: None}) == []
    both = "\n".join(old_plans.notes(altered, {G: ow.OldWalls(told.source, "it lies 80 mm off"), F: None}))
    assert "COULD NOT BE TOLD APART: Ground floor. It lies 80 mm off" in both and "NOT TOLD APART: First floor" in both


def test_of_two_floors_the_one_with_no_old_plan_is_named_on_the_first_sheet(tmp_path):
    job = Job(tmp_path, (G, F))
    old_sheet(job)
    job.what_job(says="put right", kind="extension")          # nobody named a page of the old house
    job.sheets(**{G: {"old": OLD}})
    job.go()
    d = draft(job)
    assert "NOT TOLD APART: First floor. No old plan" in d["first"] and "told apart by the old plan on Ground floor" in d["first"]
    assert any(v[2] for v in walls(d).values()) and not any(v[2] for v in walls(d, F).values()) and all(doubted(x) for x in d["lines"] if x[1] == F)


def test_an_old_plan_at_its_own_scale_and_a_floor_read_again(tmp_path):
    """Drawn 1:100 beside a new plan at 1:50. Read anew, the floor is judged anew, on its own reading; a mere start judges nothing again."""
    old = {**OLD, "scale": 100}
    job = run(tmp_path, old=old, scale=100)
    first = walls(draft(job))
    (at,) = job.run.rglob("old walls.json")
    when = at.stat().st_mtime_ns
    assert next(v for v in first.values() if v[0] == 6.0)[2] == [("stands already", 6.0)] and any(k == "new" for v in first.values() for k, _ in v[2])
    job.go("--read-again", G)
    assert at.stat().st_mtime_ns == when and len(list(job.run.rglob("old walls.json"))) == 2
    assert walls(draft(job)) == first
