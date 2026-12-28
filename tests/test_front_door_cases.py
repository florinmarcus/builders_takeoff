"""The front door against whole folders (W1.282): sheets drawn here, every name and number invented. The faults a fresh reviewer found in W1.274,
by the rule that mends them. Every case runs the command itself, with no AI or a stand-in for it. Design: bim-reader-job.md, "The drawing list as built"."""
from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto/w1274"))

import start

from bim.reader.job.ledger import Lost, balance
from bim.reader.job.scale_check import check
from tests.front_door_sheets import (
    A3,
    MM,
    UP,
    Sheet,
    first,
    ground,
    house_in_single_lines,
    one,
)


class Run:
    """What came out of one folder."""

    def __init__(self, out: Path):
        self.rec = json.loads((out / "record.json").read_text())
        self.all = [json.loads((out / f"questions/{i}.json").read_text()) for i in self.rec["questions"]]
        self.asked = {q["cause"]: q["unclear"] for q in self.all}
        self.drawing = {d["id"]: {**d, "file": p["file"]} for p in self.rec["pages"] for d in p["drawings"]}
        self.plans = {" ".join(x for x in (p["building"], p["storey"], p["part"]) if x): self.drawing[p["drawing"]]["file"] for p in self.rec["plans"]}
        self.ends = {}
        pages = {p["id"] for p in self.rec["pages"]}
        for line in self.rec["ledger"]:
            if line["item"] not in pages:
                self.ends.setdefault(line["end"], []).append(self.drawing.get(line["item"], {"file": line["item"]})["file"])

    def box(self, floor="ground"):
        return next(self.drawing[p["drawing"]]["box"] for p in self.rec["plans"] if p["storey"] == floor)


@pytest.fixture
def go(tmp_path, monkeypatch):
    def run(ai=None, **files):
        """`files`: name (`_pdf` for `.pdf`) and sheet, or bytes. `ai`: its one answer for every drawing, or what is done when it is asked."""
        n = len(list(tmp_path.iterdir()))
        up, out = tmp_path / f"in{n}", tmp_path / f"out{n}"
        up.mkdir()
        for name, s in files.items():
            to = up / (name if "." in name else f"{name}.pdf")
            if isinstance(s, bytes):
                to.write_bytes(s)
            else:
                s.save(to)
        monkeypatch.setattr(start, "ask", ai if callable(ai) else lambda run_, prompt, model, tag: {"D": {i.strip(): ai for i in prompt.split("The ids:")[1].split(",")}})
        start.main(up, out, "none", bool(ai), None)
        return Run(out)
    return run


# ---- 1. the ledger ---------------------------------------------------------------------------------------------------------------------------

NO_PAGES = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj trailer<</Root 1 0 R>>"


def test_every_file_is_named(go):
    got = go(**{"g": ground(), "first floor.dwg": b"AC1027", "first floor.jpg": b"xx", "Thumbs.db": b"x", "first.pdf": NO_PAGES})
    said = got.asked["a file we could not read"]
    assert all(x in said for x in ("first floor.dwg", "first floor.jpg", "first.pdf")) and "Thumbs" not in said
    assert "Thumbs.db" in got.ends["left out"] and got.plans == {"ground": "g.pdf"}


@pytest.mark.parametrize("title,floor", [("Second Floor RCP", "second"), ("Third Floor Reflected Ceiling Plan", "third"), ("Fourth Floor Joist Layout", "fourth"), ("Second Floor Ceiling Plan", "second")])
def test_a_floor_only_a_ceiling_or_joists_show(go, title, floor):
    got = go(a=ground(), b=one(title, "QX/303"))
    assert floor in got.asked["a floor with no plan"] and len(got.asked) == 1


def section(*levels, title="Section A-A", number="QX/500"):
    s = Sheet()
    s.wall(100, 100, 300, 250)
    s.titled(100, 290, title)
    for i, x in enumerate(levels):
        s.text(60, 120 + 40 * i, x)
    s.block("Sections", number)
    return s


def test_sections_and_schedules_are_handed_on(go):
    got = go(a=ground(), s=section("Ground Floor FFL"), d=one("Door Schedule", "QX/12", plan=False), w=one("Window Schedule", "QX/14", plan=False))
    on = {got.drawing[h["drawing"]]["file"]: h for h in got.rec["handed_on"]}
    assert set(on) == {"s.pdf", "d.pdf", "w.pdf"} and not got.asked
    assert on["s.pdf"]["storeys"] == ["ground"] and on["s.pdf"]["box"]


def test_a_level_printed_without_ffl(go):
    got = go(a=ground(), s=section("Second Floor", "Second Floor +5.400"))
    assert "second" in got.asked["a floor with no plan"]


def test_a_half_that_is_not_sent(go):
    assert "part 2" in go(a=one("Ground Floor Plan 1 of 2")).asked["a floor with no plan"]
    both = go(a=one("Ground Floor Plan 1 of 2"), b=one("Ground Floor Plan 2 of 2", "QX/302"))
    assert set(both.plans) == {"ground 1", "ground 2"} and not both.asked


def test_a_sheet_not_sent_whose_number_has_no_letter(go):
    note = {"after": lambda s: s.text(60, 500, "Refer to drawing 2431-105 for doors")}
    got = go(a=ground("2431-101", **note), b=first("2431-102"))
    assert "2431-105" in got.asked["a sheet that is not in the folder"]
    assert not go(a=ground("QX/9"), b=first("QX/302")).asked            # QX/9 is in the folder


def test_ceilings_are_chosen_as_plans_are(go):
    old, new = one("Existing Ground Floor Ceiling Plan", "QX/303"), one("Proposed Ground Floor Ceiling Plan", "QX/304")
    got = go(a=ground(), b=old, c=new)
    assert got.drawing[got.rec["plans"][0]["ceiling"]]["file"] == "c.pdf" and got.ends["left out"] == ["b.pdf"] and not got.asked
    got = go(a=ground(), b=one("Ground Floor Ceiling Plan Part 1", "QX/303"), c=one("Ground Floor Ceiling Plan Part 2", "QX/304"))
    assert got.rec["plans"][0]["ceiling"] and list(got.asked) == ["which ceiling plan of a floor to use"]           # half a ceiling is not said by leaving it out


def test_two_ceilings_on_one_sheet_and_one_plan(go):
    s = Sheet()
    for x, t in ((60, "Ground Floor Ceiling Plan"), (400, "First Floor Ceiling Plan")):
        s.plan(x, 100, 240, 260)
        s.titled(x, 400, t)
    s.block("Ceilings", "QX/319")
    got = go(a=ground(), c=s)
    assert got.rec["plans"][0]["ceiling"] and "first" in got.asked["a floor with no plan"]


def test_the_plan_of_a_floor_and_plans_of_its_flats(go):
    got = go(a=ground(), b=one("Flat 1 Ground Floor Plan", "QX/303"), c=one("Flat 2 Ground Floor Plan", "QX/304"))
    assert got.plans == {"ground": "a.pdf"} and list(got.asked) == ["which plan of a floor to measure"]


def test_all_the_ai_says_is_used(go):
    s = Sheet()
    s.plan(80, 100, 240, 260, rooms=(), dims=False)
    got = go({"kind": "floor plan", "storey": "ground", "status": "existing"}, a=s, b=ground())
    assert got.plans == {"ground": "b.pdf"} and not got.asked and "a.pdf" in got.ends["left out"]


def test_no_plan_is_asked_about_twice(go):
    got = go(a=one("Proposed Layout"))
    assert set(got.asked) == {"which floor a plan shows"}
    assert set(go(**{"note.txt": b"hello"}).asked) == {"a file we could not read", "no floor plan"}


def test_an_item_with_no_end_stops_the_run():
    from bim.reader.job.ledger import Lost, balance

    with pytest.raises(Lost, match="D7"):
        balance({"D6": "a plan", "D7": "a joist plan"}, {"D6": ("used", "ground")})


def folder(seed):
    """A made-up folder: three to seven sheets, of whatever floors, kinds, numbers and revisions the seed says."""
    r = random.Random(seed)
    out = []
    for _ in range(r.randint(3, 7)):
        floor = r.choice(["Ground Floor", "First Floor", "Second Floor", "Loft", "Basement", "Level 1", "Level 0"])
        what = r.choice(["Plan"] * 6 + ["GA Plan", "Electrical Plan", "Furniture Plan", "Ceiling Plan", "RCP", "Joist Layout", "Demolition Plan", "Plan and Section", "Fire Plan"])
        title = r.choice([""] * 5 + ["Existing ", "Proposed ", "Plot 1 ", "Plot 2 "]) + f"{floor} {what}" + r.choice([""] * 6 + [" Part 1", " Part 2"])
        own = title if r.random() < 0.3 else ""
        out.append({"title": title if not own or r.random() < 0.7 else "Floor Plans", "number": f"QX/{300 + r.randint(0, 6)}", "rev": r.choice("ABB"), "own": own, "note": r.choice(["1 : 50"] * 3 + ["Not to scale"]),
                    "dims": r.random() < 0.8, "w": r.choice([200, 240, 300]), "rooms": r.choice([("Kitchen", "Hall", "Lounge"), ("Bedroom", "Bathroom"), ()])})
    return out


@pytest.mark.parametrize("seed", range(12))
def test_nothing_of_a_random_folder_is_lost(go, seed):
    go(**{f"n{k}": one(**s) for k, s in enumerate(folder(seed))})         # the ledger stops the run if anything is


# ---- 4. one storey reader --------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("titles,floors", [
    (("Ground Floor Plan - Level 0", "First Floor Plan - Level 1"), {"ground", "first"}),
    (("L0 Plan", "L1 Plan"), {"ground", "first"}),
    (("Level -1 Plan", "Ground Floor Plan", "Level 1 Plan"), {"basement", "ground", "first"}),
    (("Level -1 Plan", "Level 0 Plan"), {"basement", "ground"}),
    (("Basement Plan", "Lower Ground Floor Plan", "Ground Floor Plan"), {"basement", "lower ground", "ground"}),
    (("Upper Ground Floor Plan", "Lower Ground Floor Plan", "Ground Floor Plan"), {"upper ground", "lower ground", "ground"}),
    (("Ground Floor Plan - Level 1", "Level 2 Plan"), {"ground", "first"}),               # this job counts from one
    (("Level 1 Plan", "Level 2 Plan"), {"level 1", "level 2"}),                           # nothing says where it counts from
    (("Ground Floor Plan - Level 1", "First Floor Plan - Level 1", "Level 2 Plan"), {"ground", "first", "level 2"}),
])
def test_one_numbering_for_the_job(go, titles, floors):
    got = go(**{f"f{k}": one(t, f"QX/30{k}") for k, t in enumerate(titles)})
    assert set(got.plans) == floors and not got.asked and len({f["settings"] for f in got.rec["floors"]}) == len(titles)


def test_ceilings_and_sections_go_by_the_same_numbering(go):
    got = go(a=ground(), b=one("Level 1 Plan", "QX/302", rooms=UP), c=one("Level 01 Ceiling Plan", "QX/303"), s=section("First Floor FFL", "Level 0 FFL"))
    assert not got.asked and [bool(p["ceiling"]) for p in got.rec["plans"]] == [False, True]
    assert "second" in go(a=ground(), b=one("Level 1 Plan", "QX/302", rooms=UP), s=section("Level 2 FFL", "Level 1 FFL")).asked["a floor with no plan"]


def test_ceilings_of_a_job_that_counts_from_nought(go):
    got = go(**{f"f{k}": one(t, f"QX/30{k}") for k, t in enumerate(("Level 00 Plan", "Level 01 Plan", "Level 00 Ceiling Plan", "Level 01 Ceiling Plan"))})
    assert [(p["storey"], got.drawing[p["ceiling"]]["file"]) for p in got.rec["plans"]] == [("ground", "f2.pdf"), ("first", "f3.pdf")]


# ---- 3. titles are joined, then combined with the sheet's ------------------------------------------------------------------------------------

@pytest.mark.parametrize("own,kind,storey,status", [
    ("FIRST FLOOR|CEILING PLAN", "ceiling plan", "first", ""), ("GROUND FLOOR PLAN|AS EXISTING", "floor plan", "ground", "existing"), ("GENERAL ARRANGEMENT|GROUND FLOOR", "floor plan", "ground", ""),
    ("PROPOSED|GROUND FLOOR|FLOOR PLAN", "floor plan", "ground", "proposed"), ("FLOOR PLAN|FIRST FLOOR", "floor plan", "first", ""),
])
def test_a_title_on_two_lines(go, own, kind, storey, status):
    got = go(a=one("Plans", own=own))
    d, = got.drawing.values()
    assert (d["said"]["kind"], d["storey"], d["said"]["status"]) == (kind, storey, status) and d["box"]
    assert set(got.asked) <= {"a floor with no plan", "only an existing plan of a floor"}


def test_two_titles_one_over_the_other_stay_two(go):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.text(80, 400, "Ground Floor Plan", 6.5)
    s.text(80, 408, "Section A-A", 6.5)
    s.block("Drawings")
    assert [d["title"] for d in go(a=s).drawing.values()][:2] == ["Ground Floor Plan", "Section A-A"]


@pytest.mark.parametrize("sheet,own,floor", [("Steelwork", "First Floor Plan", "first"), ("Structural Layouts", "First Floor Plan", "first"), ("Reflected Ceiling Plan", "First Floor", "first")])
def test_the_sheet_says_what_kind_of_plan(go, sheet, own, floor):
    got = go(a=one(sheet, "QX/100", own=own), b=ground())
    assert got.plans == {"ground": "b.pdf"} and floor in got.asked["a floor with no plan"]


def test_a_demolition_plan_on_two_lines_is_not_measured(go):
    got = go(a=one("Plans", "QX/100", own="FIRST FLOOR|DEMOLITION PLAN"), b=first())
    assert got.plans == {"first": "b.pdf"} and not got.asked


def test_a_sheet_of_a_plan_and_a_section(go):
    got = go(a=one("Ground Floor Plan and Sections"), b=one("Ground Floor Furniture Plan", "QX/302"))
    assert got.plans == {"ground": "a.pdf"}


def extra(title="", x=450, y=100, w=150, h=120, scale="1 : 20"):
    def after(s):
        s.wall(x, y, x + w, y + h)
        if title:
            s.titled(x, y + h + 40, title, scale)
    return after


def test_the_sheets_title_names_the_large_drawing_without_one(go):
    for more in (extra("Section A-A"), extra("Key Plan", 600, 400, 15, 10, "1 : 500")):
        got = go(a=ground(after=more), b=one("Ground Floor Furniture Plan", "QX/309"))
        assert got.plans == {"ground": "a.pdf"} and not got.asked and got.box()[0] < 90


def test_a_tables_title_over_a_plan_does_not_hide_it(go):
    for own in ("", "Ground Floor Plan"):
        got = go(a=ground(own=own, after=lambda s: s.text(150, 96, "Window Schedule", 4)))
        assert got.plans == {"ground": "a.pdf"} and not got.asked


@pytest.mark.parametrize("room", ["Garage", "Zork"])
def test_a_second_drawing_with_no_title_is_asked_about(go, room):
    got = go(a=ground(own="Ground Floor Plan", after=lambda s: s.plan(480, 100, 110, 150, (room,), dims=False)))
    assert got.plans == {"ground": "a.pdf"} and set(got.asked) == {"drawings nobody has named"} and got.box()[2] < 340


def test_a_number_out_of_the_files_name(go):
    def sheet(rev):
        s = one("Ground Floor Plan", "", rev)
        s.text(300, 560, "ZQ-1234", 4)
        return s
    got = go(**{"ZQ-1234 A.pdf": sheet("A"), "ZQ-1234 B.pdf": sheet("B")})
    assert {(p["number"], p["number_how"]) for p in got.rec["pages"]} == {("ZQ-1234", "printed on the sheet and in the file's name")} and got.plans == {"ground": "ZQ-1234 B.pdf"}
    other, = go(**{"ZQ-9999.pdf": sheet("A")}).rec["pages"]
    assert (other["number"], other["number_how"]) == ("", "")


@pytest.mark.parametrize("a,b", [("9999-AR-MB-00-DR-A-2000", "9999-ST-B1-00-DR-S-2000")])
def test_an_engineers_volume_is_no_second_building(go, a, b):
    got = go(a=ground(a), b=one("Ground Floor Plan", b, rooms=()))
    assert got.plans == {"ground": "a.pdf"}


def test_a_title_of_the_whole_sheet_is_no_lost_plan(go):
    s = Sheet()
    s.plan(80, 100, 240, 260)
    s.titled(80, 400, "Ground Floor Plan")
    s.text(500, 60, "Proposed Floor Plans", 10)
    s.block("Proposed Floor Plans")
    got = go(a=s, c=one("Reflected Ceiling Plan", "QX/319"))
    assert got.plans == {"ground": "a.pdf"} and list(got.asked) == ["which floor a ceiling plan shows"]


# ---- 5. revisions ----------------------------------------------------------------------------------------------------------------------------

def note(text):
    return lambda s: s.text(60, 500, text)


def test_a_later_revision_settles_two_older_ones(go):
    got = go(a=ground(after=note("one")), b=ground(after=note("two")), c=ground(rev="B"))
    assert got.plans == {"ground": "c.pdf"} and not got.asked


@pytest.mark.parametrize("old,new", [("P02", "P03.1"), ("P03.1", "P03.2"), ("P04", "C02 Construction"), ("A", "B - Construction"), ("P02", "C01")])
def test_a_revision_written_another_way(go, old, new):
    got = go(a=ground(rev=new, after=note("new")), b=ground(rev=old))
    assert set(got.plans.values()) == {"a.pdf"} and not got.asked


def test_a_revision_nobody_can_read_is_not_none(go):
    got = go(a=ground(rev="B"), b=ground(rev="Issued for works", after=note("new")))
    assert list(got.asked) == ["which revision is the latest"] and "Issued for works" in got.asked["which revision is the latest"]


def test_three_revisions_of_two_kinds_are_one_question(go):
    names = ("a", "b", "c")
    for order in (names, names[::-1]):
        got = go(**dict(zip(order, (ground(rev="3", after=note("1 and a few words more")), ground(rev="B", after=note("2"))), strict=False)), **{order[2]: ground(rev="C", after=note("3"))})
        assert got.asked["which revision is the latest"].count("Sheet") == 1 and '"B"' not in got.asked["which revision is the latest"]
        assert got.plans == {"ground": f"{order[0]}.pdf"}                 # the one with most on it, wherever it stands in the folder


def test_a_new_revision_with_a_section_more(go):
    got = go(a=one("Ground Floor Plan"), b=one("Ground Floor GA Plan", rev="B", own="Ground Floor Plan", after=extra("Section A-A")))
    assert got.plans == {"ground": "b.pdf"} and not got.asked


def test_moved_walls_under_one_revision_are_a_question(go):
    a, b = (ground(w=w, dims=False) for w in (240, 280))                  # the same words, the same number and revision
    got = go(a=a, b=b)
    assert "which revision is the latest" in got.asked and len(got.ends["asked"]) == 1


def test_two_ceiling_plans_that_nothing_tells_apart_are_a_question(go):
    got = go(a=ground(), b=one("Ground Floor Ceiling Plan", "QX/303"), c=one("Ground Floor RCP", "QX/304", rooms=("Kitchen",)))
    assert list(got.asked) == ["which ceiling plan of a floor to use"] and got.rec["plans"][0]["ceiling"]


def test_the_pages_of_a_report_with_drawings_are_no_revisions(go):
    pages = [one("Report", "2431-1", rev="", rooms=(), dims=False, after=note(f"Page {k}")) for k in (1, 2)]
    assert "which revision is the latest" not in go(a=pages[0], b=pages[1]).asked


def test_a_job_number_is_no_sheet_number(go):
    got = go(a=one("Proposed Layout", "2431-1"), b=one("Proposed Layout", "2431-1", rev="B", w=500, h=120))
    assert len(got.ends["asked"]) == 2 and not got.ends.get("left out")


@pytest.mark.parametrize("seed", range(6))
def test_the_order_and_the_names_of_the_files_change_nothing(go, seed):
    sheets, seen = folder(seed), []
    for turn in (1, -1):
        names = [f"n{k}" for k in range(len(sheets))][::turn]
        got = go(**{n: one(**s) for n, s in zip(names, sheets, strict=True)})
        which = {f"{n}.pdf": k for k, n in enumerate(names)}
        seen.append((sorted((floor, which[f]) for floor, f in got.plans.items()), sorted(got.asked), sorted((end, which[f]) for end, fs in got.ends.items() for f in fs if f in which)))
    assert seen[0] == seen[1]


# ---- 2. the box is checked -------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("grey,w", [(0.8, 0.1), (0.8, 0.18), (0.8, 0.25), (0.8, 0.35), (0.0, 0.1), (0.9, 0.25)])
def test_rooms_outside_the_box_widen_it_or_are_asked_about(go, grey, w):
    got = go(a=ground(after=house_in_single_lines(grey, w)))              # the double lines of its walls can be thick enough for a drawing of their own
    assert got.box()[2] >= 555 or any(d["box"] and d["box"][2] >= 555 for d in got.drawing.values()) and set(got.asked) == {"drawings nobody has named"}


def test_rooms_outside_that_nothing_joins_are_asked_about(go):
    got = go(a=ground(after=lambda s: [s.text(x, 480, r) for x, r in ((90, "Dining Room"), (200, "Study"), (310, "Bedroom"))]))
    assert "rooms outside every drawing" in got.asked and got.box()[2] < 340


def test_a_list_of_rooms_is_no_room_outside(go):
    def table(s):
        for k, room in enumerate(("Kitchen", "Hall", "Lounge", "Bathroom", "Bedroom")):
            s.text(500, 100 + 6 * k, room)
            s.text(560, 100 + 6 * k, "Paint")
    assert not go(a=ground(after=table)).asked


def test_a_plan_that_reaches_into_the_strip_of_the_title_block(go):
    side = Sheet()
    side.plan(80, 60, 700, 380)
    side.block("Ground Floor Plan")
    assert go(a=side).box()[2] >= 780
    assert go(a=ground(w=500, h=460)).box()[3] >= 560


def test_two_large_drawings_never_share_a_box(go):
    beside = lambda *rooms: lambda s: s.plan(420, 100, 230, 250, rooms, dims=False)
    for title, rooms in (("Existing and Proposed Ground Floor Plan", ("Kitchen", "Hall")), ("Ground Floor Plan", ("Bedroom", "Bathroom")), ("Ground Floor Plan", ("Zork",))):
        got = go(a=one(title, after=beside(*rooms)))
        assert "drawings nobody has named" in got.asked and got.box()[2] < 340


def test_a_pale_plan_beside_a_dark_drawing(go):
    s = Sheet(grey=0.93)
    s.plan(80, 100, 240, 260, dims=False)
    s.titled(80, 400, "Ground Floor Plan")
    s.pg.draw_rect((450 / MM, 100 / MM, 560 / MM, 200 / MM), color=(0, 0, 0), fill=(0.2, 0.2, 0.2))
    s.titled(450, 240, "Section A-A")
    s.block("Plans")
    got = go(a=s)
    assert got.plans == {"ground": "a.pdf"} and got.box()[0] < 90 and "a plan we cannot find on its sheet" not in got.asked


def test_a_plan_smaller_than_any_floor(go):
    got = go(a=ground(own="Ground Floor Plan", note="1 : 5", w=200, h=200, scale=5))
    assert "a plan much smaller than the others" in got.asked


def test_a_store_in_single_lines_at_the_foot_of_the_plan(go):
    """Half its name stands in the plan too."""
    def foot(s):
        for a, b in (((120, 360), (120, 400)), ((120, 400), (220, 400)), ((220, 400), (220, 360))):
            s.line(a, b, 0.2)
        s.text(150, 384, "Bin Store")
    got = go(a=ground(rooms=("Kitchen", "Store", "Lounge"), after=foot))
    assert got.box()[3] >= 400 and not got.asked


def test_untitled_drawings_on_a_sheet_of_elevations(go):
    s = Sheet()
    for x in (60, 260, 460):
        s.wall(x, 100, x + 150, 220)
    s.block("Elevations", "QX/500")
    got = go(a=ground(), e=s)
    assert not got.asked and got.ends["handed on"] == ["e.pdf"] * 3


def test_a_bare_word_with_no_drawing_by_it(go):
    """"GROUND FLOOR" over a list: no plan we lost, where the floor has one."""
    s = Sheet()
    s.wall(80, 100, 280, 220)
    s.titled(80, 260, "Section A-A")
    s.text(600, 60, "GROUND FLOOR", 6.5)
    s.block("Sections", "QX/500")
    assert not go(a=ground(), s=s).asked
    assert "First" in go(a=first(plan=False), b=ground()).asked["a plan we cannot find on its sheet"]


def test_a_list_of_the_drawings_is_no_sheet_of_plans(go):
    s = Sheet()
    for k, name in enumerate(("Ground Floor Plan", "First Floor Plan", "Second Floor Plan")):
        s.text(60, 180 + 20 * k, name, 6.5)
        for x in (300, 400, 500):
            s.text(x, 180 + 20 * k, "sent by post")
    assert not go(a=ground(), b=first(), c=one("Second Floor Plan", "QX/303"), s=s).asked
    got = go(a=ground(), b=first(), s=s)
    assert list(got.asked) == ["a floor with no plan"] and "second" in got.asked["a floor with no plan"]
    for box in ((40, 30, 46, 460), (600, 30, 606, 460), (40, 30, 606, 36), (40, 454, 606, 460)):             # a frame round it, which the AI calls no drawing
        s.wall(*box)
    other = {"kind": "other", "storey": "", "status": "", "why": "a table"}
    assert list(go(ai=other, a=ground(), b=first(), s=s).asked) == ["a floor with no plan"]


def test_one_type_of_flat_is_not_the_name_of_the_building(go):
    got = go(a=ground(), b=first(), c=one("Type 4 First Floor Plan", "QX/309"))
    assert set(got.plans) == {"ground", "first"} and list(got.asked) == ["which plan of a floor to measure"]


def test_one_sheet_in_two_files_that_are_not_alike_to_the_byte(go, tmp_path):
    from bim.reader.job.page_view import view

    f, g = (ground(after=a).save(tmp_path / n) for n, a in (("x.pdf", lambda s: (s.text(60, 500, "one"), s.text(60.6, 520, "two"), s.text(120.6, 519.6, "two"))), ("y.pdf", lambda s: (s.text(120.4, 520, "two"), s.text(60, 520, "two"), s.text(60.2, 500, "one"), s.line((400, 400), (402, 400), 0.4)))))
    assert view(f, 0).same_as(view(g, 0))
    assert not view(f, 0).same_as(view(ground(after=lambda s: (s.text(60, 500, "one"), s.text(60, 520, "two"), s.text(120.4, 520, "two"), s.wall(150, 200, 153, 260))).save(tmp_path / "z.pdf"), 0))


# ---- 6. the scale ----------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("more,scale,how", [
    ({"bscale": "As shown"}, 50, "from the dimensions"), ({"size": A3, "w": 160, "h": 110, "scale": 100}, 100, "from the dimensions"), ({"size": (900, 650), "bsize": ""}, 50, "checked"),
    ({"bscale": "1 : 50, 1 : 20"}, 50, "from the dimensions"), ({"bscale": "1 : 150", "scale": 150}, 150, "checked"), ({"bsize": "A3"}, 50, "checked"), ({"scale": 100}, 100, "from the dimensions"),
])
def test_dimensions_that_settle_the_scale_end_the_question(go, more, scale, how):
    got = go(a=ground(**more))
    d, = got.drawing.values()
    assert (d["scale_check"]["scale"], d["scale_check"]["how"]) == (scale, how) and not got.asked


@pytest.mark.parametrize("more", [{"size": A3, "w": 160, "h": 110}, {"size": (900, 650), "bsize": ""}, {"bscale": "NTS"}, {}])
def test_no_dimensions_leave_the_question(go, more):
    got = go(a=ground(dims=False, **more))
    assert list(got.asked) == ["the scale of a plan"] and ("A1" in got.asked["the scale of a plan"]) == (more.get("size") == A3)


def test_a_few_dimensions_of_many_settle_nothing():
    from bim.reader.job.scale_check import check

    values = [(100.0 * n * k, float(n)) for n, k in zip(range(20, 60), [1.0] * 3 + [1.13 + 0.04 * j for j in range(37)], strict=True)]
    got = check(values, ((100, ""),), "A1", "A1")
    assert got.how == "stated" and got.doubts                            # three of forty fit by chance
    got = check([(100.0 * n * k, float(n)) for n, k in zip(range(20, 60), [1.0] * 9 + [1.13 + 0.04 * j for j in range(31)], strict=True)], ((100, ""),), "A3", "A1")
    assert (got.how, got.doubts) == ("checked", ())                      # nine do, and no other scale has more than one or two


# ---- seen on the practice jobs ---------------------------------------------------------------------------------------------------------------

def test_a_plan_found_by_the_sheets_title_is_not_lost_by_its_own(go):
    """Its own title stands too far off to be matched."""
    s = one("GA Ground Floor Plan")
    s.titled(520, 60, "GA Plan - Ground Floor")
    got = go(a=s)
    assert got.plans == {"ground": "a.pdf"} and not got.asked


def test_a_plan_at_the_scale_of_a_detail_does_not_go_first(go):
    detail = one("Lift - Ground Floor Plan", "QX/701", bscale="1 : 20", scale=20, after=lambda s: s.dims(80, 480, [30.0] * 8, 20))
    got = go(a=detail, b=ground(bscale="1 : 100", scale=100))
    assert got.plans == {"ground": "b.pdf"} and "which plan of a floor to measure" in got.asked


def test_a_small_scale_plan_does_not_push_the_others_back(go):
    got = go(a=ground(), b=one("Ground Floor Plan", "QX/702", bscale="1 : 500", dims=False), c=one("Ground Floor Plan", "QX/703", bscale="", dims=False))
    assert got.plans == {"ground": "a.pdf"}


def test_a_height_on_a_section_is_no_floor(go):
    got = go(a=ground("QX/301", own="Ground Floor Plan - Level 0"), s=section("Level 21.350", "Level +24.100 FFL", "Level 26"))
    assert not {"21", "24"} & set("".join(got.asked.values()).replace(".", " ").split()) and "floor 26 (" in got.asked["a floor with no plan"]


def test_a_plan_its_words_name_goes_before_one_only_the_ai_named(go):
    """The unnamed one prints twice as many dimensions."""
    seen = {"kind": "floor plan", "storey": "ground", "status": "", "why": "a front door"}
    poor = one("Ground Floor Plan", dims=False)
    rich = one("", "QX/309", rooms=("Kitchen", "Lounge", "Bathroom", "Hall"))
    got = go(ai=seen, words=poor, picture=rich)
    assert got.plans == {"ground": "words.pdf"} and "which plan of a floor to measure" in got.asked


# ---- the second sweep: causes A to I ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("title", ["Ground Floor Plan with Roof Terrace", "Ground Floor Plan showing Roof Over", "Ground Floor Plan & External Works", "Ground Floor Plan and Door Schedule", "Ground Floor Plan - New WC and Shower Room", "Ground Floor and Site Plan"])
def test_a_floors_plan_whatever_else_its_title_names(go, title):
    got = go(a=one(title), b=one("Ground Floor Furniture Plan", "QX/309"))
    assert got.plans == {"ground": "a.pdf"} and not got.asked
    assert go(a=one("Plans", own=title), b=first()).plans == {"ground": "a.pdf", "first": "b.pdf"}


def test_a_plan_that_may_be_something_else_is_asked_about(go):
    got = go(a=one("Ground Floor Section Plan"), b=one("Ground Floor Furniture Plan", "QX/309"))
    assert "which plan of a floor to measure" in got.asked
    assert "a floor plan or a structure plan" in go(a=one("Ground Floor Plan - Steelwork")).asked["only a poorer plan of a floor"]
    assert go(a=one("Ground Floor Plan - Steelwork"), b=ground("QX/309")).plans == {"ground": "b.pdf"}


@pytest.mark.parametrize("title", ["Proposed Rear Extension - Existing Ground Floor Plan", "Existing Ground Floor"])
def test_the_status_is_the_word_next_to_the_floor(go, title):
    assert "only an existing plan of a floor" in go(a=one(title)).asked


def test_a_word_we_do_not_know_is_a_note_by_the_only_plan(go):
    got = go(a=one("Ground Floor Acoustic Plan"))
    assert not got.asked and "acoustic" in got.rec["plans"][0]["why"]
    assert "do not know" not in go(a=ground()).rec["plans"][0]["why"]


def beside(s):
    """A second drawing on the sheet, with no name and no room."""
    s.plan(480, 100, 110, 150, ("Zork",), dims=False)


NO_PLAN = "a floor with no plan"


@pytest.mark.parametrize("a,b,floor", [
    (ground, lambda: one("First Floor Joist Layout", "QX/303", after=beside), "first"), (ground, lambda: one("Level 1 Demolition Plan", "QX/302", after=beside), "first"),
    (ground, lambda: one("Second Floor Door Schedule", "QX/304", plan=False), "second"), (ground, lambda: section("Proposed Second Floor Finished Floor Level +5.400"), "second"), (ground, lambda: section("L3 +9.000"), "third"),
])
def test_another_question_does_not_silence_a_floor(go, a, b, floor):
    """The questions about the drawing beside it name no floor."""
    for more in ({}, {"c": one("", "QX/309", rooms=())}):
        assert floor in go(a=a(), b=b(), **more).asked[NO_PLAN]


def test_a_level_without_a_plan_where_nothing_numbers_the_ground(go):
    got = go(a=one("Level 1 Plan"), b=one("Level 2 Plan", "QX/302"), s=section("Level 1 FFL", "Level 2 FFL", "Level 3 FFL"))
    assert "level 3" in got.asked[NO_PLAN] and "level 2" not in got.asked[NO_PLAN]


def test_a_section_shows_the_floors_of_its_own_house(go):
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 1 First Floor Plan", "QX/302"), c=one("Plot 2 Ground Floor Plan", "QX/303"), s=section("First Floor FFL", title="Plot 2 Section A-A"))
    assert "the first floor of plot 2" in got.asked[NO_PLAN] and "plot 1" not in got.asked[NO_PLAN]


def test_plot_1_and_plot_01_are_one(go):
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 01 Ground Floor Plan", "QX/302"))
    assert len(got.plans) == 1 and "which plan of a floor to measure" in got.asked


def test_a_sheet_of_a_set_is_no_part_of_a_building(go):
    got = go(a=one("Ground Floor Plan - Sheet 1 of 4"), b=one("First Floor Plan - Sheet 2 of 4", "QX/302"))
    assert set(got.plans) == {"ground", "first"} and list(got.asked) == ["a sheet that is not in the folder"] and "sheet 3, 4 of 4" in got.asked["a sheet that is not in the folder"]
    got = go(a=one("Ground Floor Plan - Sheet 1 of 2"), b=one("Ground Floor Plan - Sheet 2 of 2", "QX/302"))
    assert len(got.plans) == 2 and not got.asked


def test_a_part_with_a_better_plan_than_the_whole_floor(go):
    got = go(a=one("Ground Floor Plan Part 1"), b=one("Ground Floor Furniture Plan", "QX/302"))
    assert got.plans == {"ground 1": "a.pdf"} and "Furniture" in got.asked["a plan of a part, and a poorer one of the whole floor"]
    assert not go(a=one("Ground Floor Plan Part 1"), b=one("Ground Floor Furniture Plan", "QX/302"), c=one("Ground Floor Plan Part 2", "QX/303")).asked
    assert go(a=one("Ground Floor Plan Part 1"), b=one("Ground Floor Furniture Plan Part 2", "QX/302")).plans == {"ground 1": "a.pdf", "ground 2": "b.pdf"}


def test_the_doors_step_gets_the_plans_of_its_own_house(go):
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 2 Ground Floor Plan", "QX/302"), c=one("Plot 1 Ground Floor Electrical Plan", "QX/303"))
    sheets = {f["floor"]: [Path(p).name for p in json.loads((Path(f["settings"]) / "sheets.json").read_text())["plans"]] for f in got.rec["floors"]}
    assert sheets == {"Plot 1 ground floor": ["c.pdf"], "Plot 2 ground floor": []}


def test_the_question_on_a_scale_names_the_part(go):
    got = go(a=one("Ground Floor Plan Part 1", dims=False), b=one("Ground Floor Plan Part 2", "QX/302", dims=False))
    assert "part 1" in got.asked["the scale of a plan"] and "part 2" in got.asked["the scale of a plan"]


def test_a_ceiling_plan_of_one_of_two_houses(go):
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 2 Ground Floor Plan", "QX/302"), c=one("Ground Floor Ceiling Plan", "QX/303"))
    assert list(got.asked) == ["which building a ceiling plan is of"]


def test_a_plan_of_two_floors_is_one_question_that_names_them(go):
    got = go(a=one("Ground and First Floor Plan"))
    assert list(got.asked) == ["which floor a plan shows"] and "first" in got.asked["which floor a plan shows"]


@pytest.mark.parametrize("old,new", [
    ("Ground Floor Plan", "Ground Floor Electrical Plan"), ("Proposed Ground Floor Plan", "Existing Ground Floor Plan"), ("Ground Floor Plan", "Ground Floor Ceiling Plan"),
    ("First Floor Plan", "Second Floor Joist Layout"), ("Plot 1 Ground Floor Plan", "Plot 2 Ground Floor Plan"), ("Ground Floor Plan Part 1", "Ground Floor Plan Part 2"),
])
def test_one_number_and_another_content_is_no_revision(go, old, new):
    """The job's number read as the sheet's; the walls are alike."""
    got = go(a=one(old, "2431-1"), b=one(new, "2431-1", rev="B"))
    assert "a.pdf" in got.plans.values() and not [x for x in got.rec["pages"] if x["instead"]]


def test_two_sheets_of_details_under_one_number(go):
    a, b = (one("Details", "2431-1", rev=r, rooms=(), w=w, h=h, dims=False) for r, w, h in (("A", 220, 120), ("B", 120, 270)))
    assert not [x for x in go(a=a, b=b).rec["pages"] if x["instead"]]


def test_a_later_sheet_that_shows_less_does_not_take_a_floor_away(go):
    both = one("Ground Floor Plan", "2431-1", own="Ground Floor Plan", after=first_beside)
    got = go(a=both, b=one("Ground Floor Plan", "2431-1", rev="B"))
    assert set(got.plans) == {"ground", "first"} and "which plan of a floor to measure" in got.asked


def first_beside(s):
    s.plan(480, 100, 240, 260)
    s.titled(480, 400, "First Floor Plan")


def test_a_file_name_makes_no_revision(go):
    """A code printed on both sheets, with no label, and in both names."""
    def sheets():
        return [one("Ground Floor Plan", "", rev=r, after=lambda s, r=r: s.text(300, 500, "ZQ-1234", 4)) for r in "AB"]
    a, b = sheets()
    named = go(**{"ZQ-1234 one": a, "ZQ-1234 two": b})
    assert "which plan of a floor to measure" in named.asked and not [x for x in named.rec["pages"] if x["instead"]]


def test_two_schedules_under_one_number_are_a_question(go):
    """The later revision, or the doors of another floor: nothing on them says which."""
    a, b = (one("Door Schedule", "QX/12", rev=r, plan=False, after=note(n)) for r, n in (("A", "D01 838"), ("B", "D01 926")))
    got = go(g=ground(), a=a, b=b)
    assert list(got.asked) == ["a sheet that may be an old one"] and len(got.rec["handed_on"]) == 2


UPSTAIRS = ("Bedroom", "Landing", "Study")


@pytest.mark.parametrize("kind", ["other", "detail", "section", "3d view"])
def test_the_ai_alone_drops_no_drawing_with_rooms(go, kind):
    said = {"kind": kind, "storey": "", "status": ""}
    got = go(ai=said, a=ground(), b=one("Upstairs", "QX/309", rooms=UPSTAIRS))
    assert kind in got.asked["a drawing with rooms that the AI calls no plan"]
    assert not go(ai=said, a=ground(), b=one("Upstairs", "QX/309", rooms=("Zork",))).asked


def test_a_plan_in_thin_lines_on_a_page_of_its_own_is_asked_about(go):
    s = Sheet((210, 297))
    for x, y, r in ((40, 90, "Bedroom"), (90, 95, "Bathroom"), (43, 140, "Study"), (94, 145, "Landing")):
        s.text(x, y, r)
    s.text(30, 180, "Upstairs as proposed", 5)
    got = go(g=ground(), a=s)
    assert "4 room name(s) on 1 sheet(s)" in got.asked["rooms outside every drawing"] and got.ends["asked"]


TWO = "two floors printed for one plan"


def test_two_titles_of_two_floors_are_a_question(go):
    got = go(a=one("Ground Floor Plan", own="First Floor Plan"))
    assert set(got.plans) == {"first"} and "the sheet's title says ground" in got.asked[TWO]
    assert TWO not in go(a=one("Ground Floor Plan", own="Ground Floor Plan", after=first_beside)).asked         # both are there
    assert "plot 2" in go(a=one("Plot 2 Ground Floor Plan", own="Plot 1 Ground Floor Plan")).asked[TWO]


def test_a_sheet_number_that_says_another_floor_is_a_question(go):
    def iso(title, level):
        return one(title, f"9999-AR-ZZ-{level}-DR-A-2000")
    assert "the sheet's number says first" in go(a=iso("Ground Floor Plan", "01")).asked[TWO]
    assert not go(a=iso("Ground Floor Plan", "00"), b=iso("First Floor Plan", "01")).asked
    assert not go(a=iso("Ground Floor Plan", "01"), b=iso("First Floor Plan", "02")).asked                       # a way of numbering
    assert not go(a=iso("Attic Plan", "03"), b=iso("Ground Floor Plan", "00")).asked


def test_a_floor_told_by_its_number_alone_goes_by_the_way_of_the_others(go):
    a, b = (one(t, f"9999-AR-ZZ-{n}-DR-A-2000") for t, n in (("Ground Floor Plan", "01"), ("First Floor Plan", "02")))
    assert "the sheet's number says second" in go(a=a, b=b, c=one("Floor Plan", "9999-AR-ZZ-03-DR-A-2000")).asked[TWO]


@pytest.mark.parametrize("fault", [FileNotFoundError("claude"), subprocess.TimeoutExpired("claude", 1), PermissionError(), RuntimeError(), IndexError(), RecursionError(), ValueError()])
def test_a_run_ends_with_a_record_whatever_the_ai_does(go, fault):
    def fails(*_):
        raise fault
    got = go(ai=fails, a=ground(), b=one("Upstairs", "QX/309"))
    assert got.plans == {"ground": "a.pdf"} and "drawings nobody has named" in got.asked


@pytest.mark.parametrize("answer", [None, [], {"D": 3}, {"D": {}}, {"D": {"D2": None}}, {"D": {"D2": {"kind": ["other"], "storey": "", "status": ""}}}, {"D": {"D2": {"kind": "floor plan", "storey": "roof 7", "status": ""}}}])
def test_an_answer_that_makes_no_sense_leaves_the_drawing_unnamed(go, answer):
    assert "drawings nobody has named" in go(ai=lambda *_: answer, a=ground(), b=one("Upstairs", "QX/309")).asked


@pytest.mark.parametrize("floor", ["lower ground", "upper ground", "basement 2", "basement 3", "floor 9", "floor 12"])
def test_the_ai_can_say_every_floor(go, floor):
    got = go(ai={"kind": "floor plan", "storey": floor, "status": ""}, a=one("Upstairs", "QX/309"))
    assert list(got.plans) == [floor]


def test_every_place_of_a_question_is_listed(go):
    got = go(**{f"f{k:02}": one("", f"QX/4{k:02}", rooms=("Zork",)) for k in range(14)})
    q, = [x for x in got.all if x["cause"] == "drawings nobody has named"]
    assert len(q["places"]) == 14 and len(q["pictures"]) == 12 and q["not_pictured"] == 2 and "f13.pdf, page 1" in q["places"]


NOT_SENT = "a sheet that is not in the folder"


def test_a_short_number_is_asked_for_where_the_words_call_it_a_drawing(go):
    got = go(a=ground("A101", after=note("Refer to drawing A105 for the doors")), b=first("A102", after=note("A107")))
    assert "A105" in got.asked[NOT_SENT] and "A107" not in got.asked[NOT_SENT]


def test_a_file_of_a_longer_number_is_not_the_sheet(go):
    a = ground("QX/301", after=note("Refer to drawing QX/30 for the doors"))
    assert "QX/30" in go(**{"QX-301": a}).asked[NOT_SENT]
    assert not go(**{"QX-301": ground("QX/301", after=note("Refer to drawing QX/30 for the doors")), "QX_30.dwg": b"AC1027"}).asked.get(NOT_SENT)


# ---- 9. rules that choose a plan, order a revision, settle a scale or decide the settings: each fails here when it is taken out -------------------

def test_the_plan_with_the_most_dimensions_goes_first(go):
    """The other one has more ink and more words on its page."""
    def notes(s):
        s.titled(480, 440, "Section A-A")
        s.wall(480, 100, 760, 420)
        for k in range(20):
            s.text(480, 445 + 4 * k, f"note {k}")
    for names in (("a", "b"), ("b", "a")):
        got = go(**{names[0]: ground(dims=False, after=notes), names[1]: ground("QX/302")})
        assert got.plans == {"ground": f"{names[1]}.pdf"} and "which plan of a floor to measure" in got.asked


def test_the_dimensions_of_the_drawing_beside_it_do_not_count(go):
    def beside_(s):
        s.plan(380, 100, 160, 260, (), scale=100)
        s.titled(380, 400, "Site Plan", "1 : 100")
    got = go(a=one("", own="Ground Floor Plan", after=beside_))
    chk = next(d["scale_check"] for d in got.drawing.values() if d["scale_check"])
    assert chk["fit"] == chk["of"] == 6


def test_a_door_schedule_goes_to_the_floors_it_is_of(go):
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 2 Ground Floor Plan", "QX/302"), c=one("Plot 1 First Floor Plan", "QX/303"), d=one("Plot 2 Door Schedule", "QX/12", plan=False),
             e=one("Door Schedule", "QX/13", plan=False), f=one("Plot 1 First Floor Door Schedule", "QX/14", plan=False))
    sheets = {f["floor"]: {Path(p).stem for p in json.loads((Path(f["settings"]) / "sheets.json").read_text())["schedules"]} for f in got.rec["floors"]}
    assert sheets == {"Plot 1 ground floor": {"e"}, "Plot 2 ground floor": {"d", "e"}, "Plot 1 first floor": {"e", "f"}}


def test_a_clause_of_a_contract_shows_no_floor(go):
    assert NO_PLAN not in go(a=ground(), b=one("Seventh Recital and Part 1 of Schedule 2", "QX/1", plan=False)).asked


def test_the_floors_stand_in_their_own_order(go):
    got = go(a=one("First Floor Plan Part 2"), b=one("First Floor Plan Part 1", "QX/302"), c=ground("QX/303"))
    assert list(got.plans) == ["ground", "first 1", "first 2"]


def test_a_plan_of_a_numbered_flat_is_no_building(go):
    assert go(a=ground(), b=one("Flat 3 Ground Floor Plan", "QX/302")).plans == {"ground": "a.pdf"}


def test_levels_go_to_the_section_they_stand_by(go):
    s = Sheet()
    for x, house, floor in ((100, 1, "Ground"), (500, 2, "Second")):
        s.wall(x, 100, x + 200, 250)
        s.titled(x, 290, f"Plot {house} Section A-A")
        s.text(x - 40, 120, f"{floor} Floor FFL")
    s.block("Sections", "QX/500")
    got = go(a=one("Plot 1 Ground Floor Plan"), b=one("Plot 2 Ground Floor Plan", "QX/302"), s=s)
    assert "the second floor of plot 2" in got.asked[NO_PLAN] and "plot 1" not in got.asked[NO_PLAN]


@pytest.mark.parametrize("name,end", [("~$ground.pdf", "left out"), (".ground.pdf", "left out"), ("ground.pdf", "asked")])
def test_files_that_are_no_sheets(go, name, end):
    assert name in go(**{"a": ground(), name: b"not a pdf"}).ends[end]


def test_a_locked_file_is_asked_about(go, tmp_path):
    s = ground()
    s.done()
    s.doc.save(tmp_path / "locked", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x")
    assert "locked with a password" in go(**{"a": ground(), "b.pdf": (tmp_path / "locked").read_bytes()}).asked["a file we could not read"]


def test_pages_not_reached_in_time_are_asked_about(tmp_path):
    (tmp_path / "in").mkdir()
    ground().save(tmp_path / "in" / "a.pdf")
    start.main(tmp_path / "in", tmp_path / "out", "none", False, 0.0000001)
    assert "out of time" in Run(tmp_path / "out").asked["a file we could not read"]


def test_the_ai_gets_a_second_try(go):
    tries = []

    def answer(run, prompt, model, tag):
        tries.append(tag)
        if len(tries) == 1:
            raise ValueError
        return {"D": {i.strip(): {"kind": "floor plan", "storey": "first", "status": ""} for i in prompt.split("The ids:")[1].split(",")}}
    assert go(ai=answer, a=ground(), b=one("Upstairs", "QX/309")).plans == {"ground": "a.pdf", "first": "b.pdf"}


def test_a_line_with_no_reason_is_a_lost_one():
    with pytest.raises(Lost):
        balance({"D1": "a plan"}, {"D1": ("used", "")})


def test_a_lost_drawing_stops_the_run_with_its_record(go, monkeypatch, tmp_path):
    monkeypatch.setattr(start.Job, "ledger", lambda *_: balance({"D1": "a plan"}, {}))
    with pytest.raises(Lost):
        go(a=ground())
    assert (next(tmp_path.glob("out*")) / "record.json").exists()


@pytest.mark.parametrize("fits,scales,scale,doubt", [
    ({50: 4, 100: 3}, ((50, ""),), 50, "could not be checked"),            # nearly as many fit another
    ({50: 4}, ((100, ""),), 100, "could not be checked"),                  # too few to go against what is stated
    ({50: 5}, ((100, ""),), 50, ""),
    ({}, ((50, "A1"), (100, "A3")), 100, "could not be checked"),          # the one for this page
    ({}, ((50, ""), (100, "")), None, "more than one scale"),
    ({50: 2}, (), None, "no scale is stated"),
    ({50: 3, 100: 2}, (), 50, "3 of 5"),
])
def test_what_settles_a_scale(fits, scales, scale, doubt):
    values = [(s * float(n), float(n)) for s, k in fits.items() for n in range(20 + s // 10, 20 + s // 10 + k)]
    got = check(values, scales, "A3", "A3")
    assert got.scale == scale and (any(doubt in d for d in got.doubts) if doubt else not got.doubts)


def test_a_sheet_of_ceilings_and_floor_plans_does_not_rename_its_plans(go):
    assert go(a=one("Ceiling Plans and Floor Plans", own="Ground Floor Plan")).plans == {"ground": "a.pdf"}
    assert not go(a=one("Ceiling Plans", own="Ground Floor Plan")).plans


def test_one_page_in_two_files_keeps_the_number_the_name_gives(go):
    """Whichever file comes first."""
    for names in (("zq-1234", "a"), ("ZQ-1234", "a")):
        got = go(**{n: one("Ground Floor Plan", "", after=lambda s: s.text(300, 500, "ZQ-1234", 4)) for n in names})
        assert next(p["number"] for p in got.rec["pages"] if not p["instead"]) == "ZQ-1234"


def test_a_part_proposed_and_the_whole_floor_existing(go):
    got = go(a=one("Proposed Ground Floor Plan Part 1"), b=one("Existing Ground Floor Plan", "QX/302"))
    assert got.plans == {"ground 1": "a.pdf"} and "Existing Ground Floor Plan" in got.asked["a plan of a part, and a poorer one of the whole floor"]


def test_a_table_the_ai_calls_a_schedule_is_no_question(go):
    s = Sheet()
    s.wall(100, 100, 300, 106)
    s.wall(100, 100, 106, 300)
    s.wall(100, 294, 300, 300)
    for k, r in enumerate(("Bedroom", "Landing", "Study", "Hall")):
        s.text(120, 130 + 40 * k, r)
        s.text(200, 130 + 40 * k, "paint")
    s.block("", "QX/309")
    assert not go(ai={"kind": "schedule", "storey": "", "status": ""}, a=ground(), b=s).asked


def test_a_plan_not_found_is_one_question(go):
    got = go(a=ground(), b=one("Elevations", "QX/500", plan=False, own="First Floor Plan"))
    assert list(got.asked) == ["a plan we cannot find on its sheet"]


def test_a_ceiling_plan_of_two_floors_does_not_silence_the_one_with_no_plan(go):
    got = go(a=ground(), b=one("Ground and First Floor Ceiling Plan", "QX/302"))
    assert "first" in got.asked[NO_PLAN] and "which floor a ceiling plan shows" in got.asked


def test_a_drawing_with_no_name_goes_with_an_old_sheet_only_where_the_ink_agrees(go):
    def with_(x, y, w, h):
        return lambda s: s.plan(x, y, w, h, ("Zork",), dims=False)
    a, same, other = (one("Ground Floor Plan", "2431-1", rev=r, own="Ground Floor Plan", w=120, h=100, dims=False, after=with_(*at)) for r, at in (("A", (400, 60, 300, 320)), ("B", (400, 60, 300, 320)), ("B", (420, 130, 90, 240))))
    assert [x["file"] for x in go(a=a, b=same).rec["pages"] if x["instead"]] == ["a.pdf"]
    a = one("Ground Floor Plan", "2431-1", own="Ground Floor Plan", w=120, h=100, dims=False, after=with_(400, 60, 300, 320))
    assert not [x for x in go(a=a, b=other).rec["pages"] if x["instead"]]


def test_a_note_or_a_table_on_the_old_sheet_does_not_keep_it(go):
    """The old one has a line that reads as a title, with no drawing by it, and a table that has no name; the new one has neither."""
    def more(s):
        s.titled(520, 470, "First Floor")
        for k in range(4):
            s.wall(560, 100 + 24 * k, 640, 112 + 24 * k)
    got = go(a=ground(after=more), b=ground(rev="B", after=lambda s: s.text(300, 480, "walls moved")))
    assert got.plans == {"ground": "b.pdf"} and list(got.asked) == [NO_PLAN] and "first" in got.asked[NO_PLAN]


def test_a_door_schedule_that_the_new_sheet_lacks_keeps_the_old_one(go):
    got = go(a=ground(after=lambda s: s.text(500, 100, "Door Schedule", 6)), b=ground(rev="B", dims=False))
    assert got.plans == {"ground": "b.pdf"}                            # of the two plans the later one goes ahead
    assert "a.pdf" in got.ends["handed on"] and "which plan of a floor to measure" in got.asked


def test_of_three_revisions_the_last_stands_for_both(go):
    got = go(a=ground(rev="A"), b=ground(rev="B", after=note("one")), c=ground(rev="C", after=note("two")))
    last = next(x["id"] for x in got.rec["pages"] if x["revision"] == "C")
    assert {x["instead"] for x in got.rec["pages"]} == {"", last} and not got.asked
    assert all(why.endswith(f"revision C is used: {last}") for _, why in got.rec["left_out"])


def test_of_two_in_no_order_the_one_that_shows_more_is_used(go):
    more = one("Ground Floor Plan", rev="3", own="Ground Floor Plan", after=first_beside)
    heavy = ground(rev="B", after=lambda s: [s.text(60, 480 + 3 * k, f"note {k} and a few more words") for k in range(30)])
    got = go(a=more, b=heavy)
    assert set(got.plans) == {"ground", "first"} and "which revision is the latest" in got.asked


def test_a_plan_in_doubt_goes_behind_a_plain_one(go):
    """Its title names another kind of plan too; it has the more rooms."""
    got = go(a=one("Ground Floor Plan - Steelwork", rooms=("Kitchen", "Hall", "Lounge", "Study", "Pantry", "Utility", "WC")), b=ground("QX/302"))
    assert got.plans == {"ground": "b.pdf"}


def test_the_plans_of_a_part_go_with_that_part(go):
    got = go(a=one("Ground Floor Plan Part 1"), b=one("Ground Floor Plan Part 2", "QX/302"), c=one("Ground Floor Electrical Plan Part 2", "QX/303"), d=one("Ground Floor Electrical Plan", "QX/304"))
    sheets = {f["floor"]: {Path(p).stem for p in json.loads((Path(f["settings"]) / "sheets.json").read_text())["plans"]} for f in got.rec["floors"]}
    assert sheets == {"Ground floor part 1": {"d"}, "Ground floor part 2": {"c", "d"}}


def test_of_two_copies_the_one_whose_file_name_gives_the_number_stays(go):
    def sheet():
        s = Sheet()
        s.plan(100, 80, 240, 260)
        s.text(120, 350, "Ground Floor Plan", 6)
        s.text(760, 560, "QX-30177", 4)
        return s
    for files in (("A copy", "QX-30177 plan"), ("QX-30177 plan", "Z copy")):
        got = go(**{f: sheet() for f in files})
        assert [x["number"] for x in got.rec["pages"] if not x["instead"]] == ["QX-30177"], files


def test_a_plan_with_no_scale_gets_no_settings(go):
    got = go(a=ground(bscale="", dims=False))
    assert got.plans == {"ground": "a.pdf"} and "the scale of a plan" in got.asked and got.rec["floors"] == []


@pytest.mark.parametrize("ai", [None, ("floor plan", "ground", "")])
def test_a_plan_of_a_level_nobody_knows_is_asked_whatever_its_sheet_or_the_ai_says(go, ai):
    got = go(ai=ai, a=one("Ground Floor Plan", own="Level P1 Plan"), b=first())
    assert set(got.plans) == {"first"} and "names a level we do not know, and the sheet's title says ground" in got.asked["which floor a plan shows"]
