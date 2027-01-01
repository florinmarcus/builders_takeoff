"""W1.521, a try: the old plan of a floor laid over the new one (evals/old_new.py). Pairs of plans drawn by code, every size invented, metres with y up."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from bim.bimmodel.wall_parts import STATES
from bim.reader.job import plan_lines as pl
from evals import old_new as on

PT = 72 / 25.4


def box(x0, y0, x1, y1):
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def wall(i, a, b, thick, external=False):
    """By its middle line, along x or along y."""
    (x0, y0), (x1, y1), h = a, b, thick / 2
    sides = ((0, h), (0, -h)) if y0 == y1 else ((h, 0), (-h, 0))
    return on.Wall(i, tuple(((x0 + u, y0 + v), (x1 + u, y1 + v)) for u, v in sides), external)


OUT = [wall("N", (0, 7.0), (11.0, 7.0), 0.3, True), wall("S", (0, 0), (11.0, 0), 0.3, True), wall("W", (0, 0), (0, 7.0), 0.3, True), wall("E", (11.0, 0), (11.0, 7.0), 0.3, True)]
INSIDE = [wall("P", (4.0, 0.15), (4.0, 6.85), 0.1), wall("Q", (4.05, 4.2), (10.85, 4.2), 0.1)]
DOOR = {"P": (2.0, 2.9)}                                      # the gap along it


def drawn(walls, doors=DOOR, more=()):
    """The lines of a plan: each wall's faces, broken where a door stands in it."""
    out = list(more)
    for w in walls:
        for a, b in w.faces:
            gap = doors.get(w.id)
            if gap:
                out += [(a, (a[0], gap[0])), ((a[0], gap[1]), b)]
            else:
                out.append((a, b))
    return out


def moved(lines, by=(3.21, -1.73), turn=0.0):
    u = (math.cos(math.radians(turn)), math.sin(math.radians(turn)))
    return [tuple((u[0] * x - u[1] * y + by[0], u[1] * x + u[0] * y + by[1]) for x, y in line) for line in lines]


def lay(now, before, held, strips=()):
    return on.laid(on.Floor("P-901", "Ground floor", held_m=sum(w.length for w in held)), held, pl.Lines(now), pl.Lines(before), strips)


def states(x):
    out = {}
    for p in x.pieces:
        out.setdefault(p.wall, {}).setdefault(p.state, 0)
        out[p.wall][p.state] = round(out[p.wall][p.state] + p.metres, 1)
    return out


ALL = [*OUT, *INSIDE]


@pytest.mark.parametrize("turn", [0, 90, 180, 270, 0.4])
def test_the_same_plan_elsewhere_on_its_sheet_all_stands_its_door_too(turn):
    x = lay(drawn(ALL), moved(drawn(ALL), turn=turn), ALL)
    assert not x.why_not and x.fit.off_m < 0.005 and x.fit.share > 0.9
    assert states(x) == {"N": {"stands": 11.0}, "S": {"stands": 11.0}, "W": {"stands": 7.0}, "E": {"stands": 7.0}, "P": {"stands": 6.7}, "Q": {"stands": 6.8}}


def test_a_wall_added_is_new_and_one_taken_out_is_told_apart():
    added = wall("A", (7.5, 0.15), (7.5, 4.15), 0.1)
    gone = wall("G", (0.15, 3.0), (3.95, 3.0), 0.1)
    x = lay(drawn([*ALL, added]), moved(drawn([*ALL, gone])), [*ALL, added], [on.Wall("", tuple(moved(w.faces))) for w in (*ALL, gone, gone)])
    assert states(x)["A"] == {"new": 4.0} and all(states(x)[w.id] == {"stands": round(w.length, 1)} for w in ALL)
    assert x.out_m == pytest.approx(3.8, abs=0.2)


@pytest.mark.parametrize("y", [2.99, 3.0, 3.05, 3.1])
def test_one_old_wall_found_as_a_leaf_and_as_a_whole_counts_once_and_two_beside_each_other_twice(y):
    leaf, whole = wall("G", (0.15, y), (3.95, y), 0.1), wall("G", (0.15, y + 0.1), (3.95, y + 0.1), 0.3)
    other = wall("H", (0.15, y + 0.6), (3.95, y + 0.6), 0.1)
    strips = [on.Wall("", tuple(moved(w.faces))) for w in (leaf, whole, other)]
    before = moved(drawn([*ALL, leaf, whole, other]))
    assert lay(drawn(ALL), before, ALL, strips[:2]).out_m == pytest.approx(3.8, abs=0.2)
    assert lay(drawn(ALL), before, ALL, strips).out_m == pytest.approx(7.6, abs=0.3)


def test_a_doorway_closed_up_is_new_there_alone_and_one_made_now_is_part_of_the_wall_that_stands():
    x = lay(drawn(ALL, {}), moved(drawn(ALL)), ALL)
    assert states(x)["P"] == {"stands": pytest.approx(5.8, abs=0.11), "new": pytest.approx(0.9, abs=0.11)}
    assert states(lay(drawn(ALL), moved(drawn(ALL, {})), ALL))["P"] == {"stands": 6.7}


def with_end(new_from, drawn_to, top=6.85):
    """P stands up to `new_from`, goes on as new work to `drawn_to`, and is held to its top, where nothing is drawn."""
    def faces(y):
        return [((a[0], 0.15), (a[0], y)) for a, _ in INSIDE[0].faces]
    one = on.Wall("P", tuple(((a[0], 0.15), (a[0], top)) for a, _ in INSIDE[0].faces))
    rest = [*OUT, INSIDE[1]]
    return lay(drawn(rest) + faces(drawn_to), moved(drawn(rest) + faces(new_from)), [*rest, one])


@pytest.mark.parametrize("new_from, drawn_to, says, lent", [
    (6.6, 6.85, {"stands": 6.7}, 0.3),                       # new for less than 0.3 m at its end: with the wall it ends
    (6.85, 6.6, {"stands": 6.7}, 0.3),                       # nothing drawn there, as in a corner
    (6.0, 6.85, {"stands": 5.8, "new": 0.9}, 0.0),           # longer, and drawn: judged by its own faces
    (6.0, 6.0, {"stands": 5.9, "not clear": 0.8}, 0.0)])     # longer, and nothing drawn: nobody can tell
def test_the_end_of_a_wall(new_from, drawn_to, says, lent):
    x = with_end(new_from, drawn_to)
    got = states(x)["P"]
    assert set(got) == set(says) and all(got[k] == pytest.approx(v, abs=0.11) for k, v in says.items())
    assert sum(p.lent for p in x.pieces if p.wall == "P") == pytest.approx(lent, abs=0.11)


def test_a_wall_shorter_than_a_piece_has_no_neighbour_and_is_not_clear():
    stub = wall("s", (7.0, 2.0), (7.25, 2.0), 0.1)
    assert states(lay(drawn([*ALL, stub]), moved(drawn([*ALL, stub])), [*ALL, stub]))["s"] == {"not clear": pytest.approx(0.25, abs=0.06)}


def test_the_metres_that_took_their_state_from_a_neighbour_are_told_and_a_floor_with_many_is_named():
    few, many = lay(drawn(ALL), moved(drawn(ALL)), ALL), lay(drawn(ALL, {"P": (1.0, 4.0)}), moved(drawn(ALL)), ALL)
    for x, m, named in ((few, 0.9, False), (many, 3.0, True)):
        said = "\n".join(on.report([x]))
        assert x.lent == pytest.approx(m, abs=0.11) and f"| {x.lent:.1f} |" in said
        assert ("More than 5% of what is called took its state from a neighbour: P-901 floor 1" in said) is named


def test_a_door_in_a_wall_that_is_not_clear_names_no_floor():
    """What it lends is "not clear": of the metres that are called, none took its state from a neighbour."""
    held = [OUT[0], OUT[1], OUT[2], INSIDE[0], INSIDE[1], wall("E", (11.05, 0), (11.05, 7.0), 0.4, True)]
    x = lay(drawn(held, {"E": (2.0, 5.0)}), moved(drawn(ALL, {})), held)
    assert states(x)["E"] == {"not clear": 7.0} and x.lent == pytest.approx(3.0, abs=0.11)
    said = "\n".join(on.report([x]))
    assert f"| {x.lent:.1f} |" in said and "took its state from a neighbour" not in said


def test_an_extension_is_new_and_the_wall_it_goes_on_from_stands_in_its_old_part():
    wide = [wall("N", (0, 7.0), (15.0, 7.0), 0.3, True), wall("S", (0, 0), (15.0, 0), 0.3, True), OUT[2], wall("E", (15.0, 0), (15.0, 7.0), 0.3, True), *INSIDE]
    x = lay(drawn(wide), moved(drawn(ALL)), wide)
    got = states(x)
    assert got["E"] == {"new": 7.0} and got["N"]["stands"] == pytest.approx(11.1, abs=0.2) and got["N"]["new"] == pytest.approx(3.9, abs=0.2)


def test_a_wall_of_which_one_face_moved_is_not_guessed():
    lined = on.Wall("Q", (INSIDE[1].faces[0], tuple((x, y - 0.12) for x, y in INSIDE[1].faces[1])))
    held = [*OUT, INSIDE[0], lined]
    assert states(lay(drawn(held), moved(drawn(ALL)), held))["Q"] == {"not clear": 6.8}


def test_a_wall_that_moved_by_more_than_the_mark_is_new():
    there = wall("Q", (4.05, 4.4), (10.85, 4.4), 0.1)
    held = [*OUT, INSIDE[0], there]
    assert states(lay(drawn(held), moved(drawn(ALL)), held))["Q"] == {"new": 6.8}


def test_another_house_does_not_fit_and_all_its_metres_are_not_clear():
    other = [wall("a", (0, 9.1), (6.4, 9.1), 0.25), wall("b", (0, 0), (6.4, 0), 0.25), wall("c", (0, 0), (0, 9.1), 0.25), wall("d", (6.4, 0), (6.4, 9.1), 0.25), wall("e", (0.1, 3.3), (6.3, 3.3), 0.12)]
    x = lay(drawn(ALL), moved(drawn(other, {})), ALL)
    assert x.why_not and not x.pieces and x.metres(on.UNCLEAR) == x.held_m and x.metres(on.STANDS) == 0
    assert "(mark: 9 of 11)" in "\n".join(on.report([x])) and "fits on 0 of 1" in "\n".join(on.report([x]))


def test_a_house_that_looks_the_same_from_both_ends_is_not_guessed():
    """Nothing tells which way round it lies: four walls and no more."""
    assert "another place fits" in lay(drawn(OUT), moved(drawn(OUT)), OUT).why_not


def test_an_old_plan_at_a_scale_that_is_not_its_own_does_not_pass():
    wrong = [tuple((x * 1.02, y * 1.02) for x, y in line) for line in moved(drawn(ALL))]
    assert lay(drawn(ALL), wrong, ALL).why_not


def furniture():
    """Units along two walls, tables, a stair and a hatched floor: lines enough to lie near anything."""
    out = [*box(0.15, 0.15, 3.9, 0.75), *box(4.05, 6.25, 8.0, 6.85), *box(6.0, 1.0, 7.6, 1.9), *box(1.0, 4.5, 2.5, 6.4)]
    out += [((9.0 + 0.25 * i, 0.15), (9.0 + 0.25 * i, 1.1)) for i in range(7)]
    return out + [((0.15, 1.0 + 0.3 * i), (3.9, 1.0 + 0.3 * i)) for i in range(18)]


@pytest.mark.parametrize("now, before", [(True, False), (False, True), (True, True)])
def test_furniture_and_hatching_change_nothing(now, before):
    added = wall("A", (7.5, 2.1), (7.5, 4.15), 0.1)
    x = lay(drawn([*ALL, added], more=furniture() if now else ()), moved(drawn(ALL, more=furniture() if before else ())), [*ALL, added])
    assert not x.why_not and states(x)["A"] == {"new": 2.0}
    assert all(states(x)[w.id] == {"stands": round(w.length, 1)} for w in ALL)


def boards(x0, x1, apart):
    return [((x0, 4.3 + apart * i), (x1, 4.3 + apart * i)) for i in range(round(2.5 / apart))]


@pytest.mark.parametrize("apart", [0.05, 0.1, 0.15])
def test_a_new_wall_on_a_floor_of_old_boards_is_never_said_to_stand(apart):
    """The boards run along it, and at some of these distances there is one under each of its faces."""
    added = wall("A", (0.15, 5.35), (3.95, 5.35), 0.1)
    x = lay(drawn([*ALL, added]), moved(drawn(ALL, more=boards(0.15, 3.95, apart))), [*ALL, added])
    assert not x.why_not and "stands" not in states(x)["A"]
    assert states(x)["E"] == {"stands": 7.0}


def test_a_new_wall_among_boards_with_none_under_its_faces_is_new():
    """No line lies near either face, so nothing among the boards can speak for it."""
    added, old = wall("A", (0.15, 5.35), (3.95, 5.35), 0.1), [((0.15, 4.88 + y), (3.95, 4.88 + y)) for y in (0.0, 0.1, 0.2, 0.3, 0.64, 0.74, 0.84, 0.94)]
    assert states(lay(drawn([*ALL, added]), moved(drawn(ALL, more=old)), [*ALL, added]))["A"] == {"new": 3.8}


def test_a_wall_three_centimetres_off_where_all_else_lies_close_is_not_guessed():
    near = wall("Q", (4.05, 4.23), (10.85, 4.23), 0.1)
    held = [*OUT, INSIDE[0], near]
    assert states(lay(drawn(held), moved(drawn(ALL)), held))["Q"] == {"not clear": 6.8}


def test_an_old_plan_by_another_hand_still_tells():
    """Each of its lines lies up to 2 cm elsewhere."""
    shaky = [tuple((x + 0.02 * math.sin(9 * i), y + 0.02 * math.cos(7 * i)) for x, y in line) for i, line in enumerate(moved(drawn(ALL)))]
    x = lay(drawn(ALL), shaky, ALL)
    assert not x.why_not and x.metres("stands") > 0.9 * x.held_m and x.metres("new") == 0


def test_a_slanting_wall_is_judged_as_any_other():
    a, b = (4.05, 4.25), (9.0, 6.85)
    n = math.dist(a, b)
    u = (-(b[1] - a[1]) / n * 0.05, (b[0] - a[0]) / n * 0.05)
    slant = on.Wall("X", tuple(((a[0] + s * u[0], a[1] + s * u[1]), (b[0] + s * u[0], b[1] + s * u[1])) for s in (1, -1)))
    assert states(lay(drawn([*ALL, slant]), moved(drawn([*ALL, slant])), [*ALL, slant]))["X"] == {"stands": round(n, 1)}
    assert states(lay(drawn([*ALL, slant]), moved(drawn(ALL)), [*ALL, slant]))["X"] == {"new": round(n, 1)}


def test_held_walls_that_are_not_on_their_own_plan_prove_nothing():
    assert "its own plan" in lay(moved(drawn(ALL)), moved(drawn(ALL)), ALL).why_not


# ---- the files -----------------------------------------------------------------------------------------------------------------------------------

def pdf(path: Path, lines, scale=50):
    import pymupdf
    page = (doc := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)
    for a, b in lines:
        page.draw_line(*(((40 + x * 1000 / scale) * PT, (250 - y * 1000 / scale) * PT) for x, y in (a, b)), width=0.3)
    doc.save(path)


def on_sheet(line):
    """As the list has it: the sheet's own corner, metres, y up."""
    return tuple((2.0 + x, -12.5 + y) for x, y in line)


def made(home: Path) -> tuple[Path, Path]:
    pytest.importorskip("pymupdf")
    added = wall("A", (7.5, 0.15), (7.5, 4.15), 0.1)
    run, at = home / "run", home / "run" / "floors" / "ground-floor" / "k"
    for p in (run / "list", run / "gate1", at):
        p.mkdir(parents=True)
    pdf(at / "plan.pdf", drawn([*ALL, added]))
    pdf(home / "old.pdf", moved(drawn(ALL), (1.1, 0.7)))
    (at / "config.json").write_text(json.dumps({"plan_box_mm": [0, 0, 420, 297]}))
    (at / "steps.json").write_text(json.dumps({"scale": 50}))
    (run / "gate1" / "answer.json").write_text(json.dumps({"floors": [{"name": "Ground floor"}, {"name": "High Street loft"}]}))
    (run / "list" / "list.json").write_text(json.dumps({"walls": {w.id: {"storey": "Ground floor", "external": w.external, "faces": [on_sheet(f) for f in w.faces]} for w in (*ALL, added)}}))
    (old := home / "old.json").write_text(json.dumps({"P-901": {"Ground floor": {"file": str(home / "old.pdf"), "page": 1, "box_mm": [0, 0, 420, 297]}}}))
    return run, old


def test_from_the_files_of_a_run_and_an_old_sheet_to_what_is_said(tmp_path, capsys):
    run, old = made(tmp_path)
    before = {p: p.read_bytes() for p in run.rglob("*") if p.is_file()}
    assert on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")]) == 0
    said = capsys.readouterr().out
    assert "| P-901 | floor 1 | yes | " in said and "| 53.5 | 49.5 | 4.0 | 0.0 |" in said
    assert "| P-901 | floor 2 | no: no wall is held on it |" in said and "fits on 1 of 2 floors" in said
    assert "High Street" not in said and "old.pdf" not in said and "[" not in said
    rows = json.loads((tmp_path / "out" / "rows.json").read_text())
    assert {(p["wall"], p["state"]) for p in rows[0]["pieces"]} == {("A", "new"), *((w.id, "stands") for w in ALL)}
    assert {p: p.read_bytes() for p in run.rglob("*") if p.is_file()} == before
    with pytest.raises(SystemExit, match="every run is kept"):
        on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")])


def test_an_old_plan_on_a_later_page_is_read_from_that_page_alone(tmp_path, monkeypatch):
    """Its first page holds a picture: nothing of it may come in."""
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.floor import find
    made(tmp_path)
    doc = pymupdf.open()
    shot = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40))
    shot.clear_with(0)
    doc.new_page(width=420 * PT, height=297 * PT).insert_image(pymupdf.Rect(100, 100, 400, 130), pixmap=shot, keep_proportion=False)
    doc.insert_pdf(pymupdf.open(tmp_path / "old.pdf"))
    doc.save(tmp_path / "two.pdf")
    seen, was = [], find.candidates

    def spy(pdf, vec, scale):
        with pymupdf.open(pdf) as it:
            seen.append((len(it), len(it[0].get_images())))
        return was(pdf, vec, scale)
    monkeypatch.setattr(find, "candidates", spy)
    one, two = (on.sheet(tmp_path / f, n, [0, 0, 420, 297], 50) for f, n in (("old.pdf", 1), ("two.pdf", 2)))
    assert seen == [(1, 0), (1, 0)]
    assert one[0].all == two[0].all and [w.faces for w in one[1]] == [w.faces for w in two[1]]


def test_a_run_with_no_list_stops_its_house_and_no_mark_is_worked_out_over_fewer_floors(tmp_path, capsys):
    run, old = made(tmp_path)
    (tmp_path / "two").mkdir()
    other, _ = made(tmp_path / "two")
    (other / "list" / "list.json").unlink()
    old.write_text(json.dumps({h: json.loads(old.read_text())["P-901"] for h in ("P-901", "P-902")}))
    assert on.main([f"P-901={run}", f"P-902={other}", "--old", str(old), "--out", str(tmp_path / "out")]) == 1
    said = capsys.readouterr().out
    assert said.count("stopped: P-902's run holds no list") == 2 and "2 of 4 floors tried." in said
    assert "no mark is worked out" in said and "(mark:" not in said and "53.5" in said
    with pytest.raises(SystemExit, match="named twice"):
        on.main([f"P-901={run}", f"P-901={other}", "--old", str(old), "--out", str(tmp_path / "o")])


def test_a_floor_whose_old_sheet_nobody_named_was_not_tried(tmp_path, capsys):
    run, old = made(tmp_path)
    old.write_text("{}")
    assert on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")]) == 1
    assert "1 of 2 floors tried." in capsys.readouterr().out


def test_a_line_that_runs_on_past_the_box_counts_for_its_part_inside(tmp_path):
    """As the front wall of a terrace, drawn in one line with the house next door's."""
    run, old = made(tmp_path)
    on_ = [((-1.5, y), (16.0, y)) for y in (6.85, 7.15)]
    pdf(tmp_path / "old.pdf", moved(drawn([w for w in ALL if w.id != "N"], more=on_), (1.1, 0.7)))
    left, right = 40 + (1.1 - 0.3) * 20, 40 + (1.1 + 11.3) * 20
    old.write_text(json.dumps({"P-901": {"Ground floor": {"file": str(tmp_path / "old.pdf"), "box_mm": [left, 0, right, 297]}}}))
    assert on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")]) == 0
    rows = json.loads((tmp_path / "out" / "rows.json").read_text())
    assert {(p["wall"], p["state"]) for p in rows[0]["pieces"]} == {("A", "new"), *((w.id, "stands") for w in ALL)}


@pytest.mark.parametrize("a, b, inside", [
    ((-5, 5), (15, 5), ((0, 5), (10, 5))), ((5, 15), (5, 5), ((5, 10), (5, 5))), ((2, 2), (3, 3), ((2, 2), (3, 3))), ((-5, 5), (5, 15), None), ((-2, 3), (4, 9), ((0, 5), (4, 9))),
    ((11, 0), (11, 9), None), ((-1, 5), (-3, 5), None)])
def test_what_is_kept_of_a_line(a, b, inside):
    got = pl.inside(a, b, (0, 0, 10, 10))
    assert got == inside if inside is None else got == tuple(pytest.approx(p) for p in inside)


def test_an_old_sheet_of_several_pages_with_no_page_named_stops_before_anything_is_judged(tmp_path, capsys):
    run, old = made(tmp_path)
    import pymupdf
    (doc := pymupdf.open(tmp_path / "old.pdf")).insert_pdf(pymupdf.open(tmp_path / "old.pdf"))
    doc.save(tmp_path / "two.pdf")
    said = {"file": str(tmp_path / "two.pdf"), "box_mm": [0, 0, 420, 297]}
    for more in ({}, {"page": 3}, {"page": 0}):
        old.write_text(json.dumps({"P-901": {"Ground floor": {**said, **more}}}))
        with pytest.raises(SystemExit, match="P-901, floor 1: its old sheet has 2 pages") as e:
            on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")])
        assert "two.pdf" not in str(e.value) and not (tmp_path / "out").exists()
    old.write_text(json.dumps({"P-901": {"Ground floor": {**said, "file": str(tmp_path / "old.pdf")}}}))          # one page: there is nothing to choose
    assert on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "out")]) == 0


def test_rows_in_a_checkout_an_address_for_a_house_and_a_floor_of_no_run_are_refused(tmp_path):
    run, old = made(tmp_path)
    for args, why in (([f"P-901={run}", "--out", str(on.ROOT / "rows")], "outside"), ([f"12 High Street={run}", "--out", str(tmp_path / "o")], "no id")):
        with pytest.raises(SystemExit, match=why):
            on.main([*args, "--old", str(old)])
    old.write_text(json.dumps({"P-901": {"Ground flor": {}}}))
    with pytest.raises(SystemExit, match="no floors of its run"):
        on.main([f"P-901={run}", "--old", str(old), "--out", str(tmp_path / "o")])


def test_the_words_are_those_of_the_bim_model():
    assert (on.STANDS, on.NEW, on.UNCLEAR) == STATES
