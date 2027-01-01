"""W1.564, a count: which drawn lines would close an open ring of outside walls (`evals/single_lines.py`). Plans drawn by code, every size invented, metres with y up."""
from __future__ import annotations

import json

import pytest

from evals import single_lines as sl

pymupdf = pytest.importorskip("pymupdf")

T = 0.3


def wall(x0, y0, x1, y1, external=True, storey="Ground floor"):
    """By its two corners, as a strip along its longer side."""
    faces = [[[x0, y0], [x1, y0]], [[x0, y1], [x1, y1]]] if x1 - x0 > y1 - y0 else [[[x0, y0], [x0, y1]], [[x1, y0], [x1, y1]]]
    return {"storey": storey, "external": external, "faces": faces, **{k: [sum(f[n][c] for f in faces) / 2 for c in (0, 1)] for n, k in enumerate(("start", "end"))}}


SOUTH, NORTH = wall(0, 0, 10, T), wall(0, 8 - T, 10, 8)
WEST, EAST = wall(0, T, T, 8 - T), wall(10 - T, T, 10, 8 - T)
U = [SOUTH, NORTH, WEST]                                      # a house of 10 x 8 m whose east side stands open


def faces(*walls):
    return [(tuple(a), tuple(b), False) for w in walls for a, b in w["faces"]]


def seen(walls, *lines):
    """The loose ends, and the lines that would close each gap, with what stands beside each."""
    every = sl.strokes([*faces(*walls), *((a, b, False) for a, b in lines)])
    ends, gaps, alone = sl.closing(walls, every)
    assert len(ends) == 2 * len(gaps) + len(alone)
    return len(ends), [[sl.beside(a, b, every) for a, b in parts] for parts in gaps]


ONE = ((9.9, T), (9.9, 8 - T))


@pytest.mark.parametrize(("lines", "want"), [
    ([], []),
    ([ONE], [["one line"]]),
    ([ONE, ((9.95, T), (9.95, 8 - T)), ((9.85, T), (9.85, 8 - T))], [["lines close beside it"]]),
    ([((10, T), (10, 8 - T)), ((9.7, T), (9.7, 8 - T))], [["another line as a wall's other face"]]),
    ([((9.9, T), (9.9, 4)), ((9.9, 4.1), (9.9, 8 - T))], [["one line"]]),                     # a dash apart
    ([((9.9, T), (9.9, 3))], []),                                                             # it stops half way
    ([((9.9, T), (12, T)), ((12, T), (12, 8 - T)), ((12, 8 - T), (9.9, 8 - T))], [["one line"] * 3]),          # a bay, or a terrace: a person says which
    ([((9.9, T), (25, T)), ((25, T), (25, 8 - T)), ((25, 8 - T), (9.9, 8 - T))], []),        # far round: no way to close a house
])
def test_the_lines_that_would_close_an_open_side(lines, want):
    assert seen(U, *lines) == (2, want)


def test_a_corner_of_two_lines_and_two_gaps_of_one_floor():
    """North stops at x = 6 and east at y = 5: two lines make the corner. And the west side is missing, with one line there."""
    walls = [SOUTH, wall(0, 8 - T, 6, 8), wall(10 - T, T, 10, 5)]
    lines = [((6, 7.9), (9.9, 7.9)), ((9.9, 7.9), (9.9, 5)), ((0.1, T), (0.1, 8 - T))]
    n, gaps = seen(walls, *lines)
    assert n == 4 and sorted(map(len, gaps)) == [1, 2]


def test_a_ring_whose_walls_stop_at_each_others_side_has_no_loose_end():
    assert seen([*U, EAST]) == (0, [])


def test_the_line_of_a_wall_that_is_held_is_none():
    """An inside wall stands where the side is open: its own lines are no find."""
    assert seen([*U, wall(10 - T, T, 10, 8 - T, external=False)], ((9.85, T), (9.85, 8 - T)))[1] == []


def a_run(at, walls, lines, closed=False, house="P-901", names=(), box=(0, 0, 150, 150), scale=100):
    """A run as it is left, of one floor: its sheet drawn at 1:100, its list, its reading. `names`: where room names were read, metres."""
    run = at / house
    read = run / "floors" / "ground-floor" / "abc"
    (read / "run").mkdir(parents=True)
    (run / "gate1").mkdir()
    (run / "list").mkdir()
    pdf, k = pymupdf.open(), 72 / 25.4 * 1000 / scale
    page = pdf.new_page(width=600, height=600)

    def up(p):                                                # the floor stands between y = -12 m and y = 0 on the sheet
        return pymupdf.Point((p[0] + 1) * k, (11 - p[1]) * k)
    for a, b, _ in [*faces(*walls), *((a, b, False) for a, b in lines)]:
        page.draw_line(up(a), up(b), width=0.5)
    pdf.save(read / "plan.pdf")
    moved = [{**w, "faces": [[[x + 1, y - 11] for x, y in f] for f in w["faces"]], **{k: [w[k][0] + 1, w[k][1] - 11] for k in ("start", "end")}} for w in walls]
    rows = [{"storey": "Ground floor", "item": sl.ROUND[0]}] if closed else []
    ring = [(0, 0), (10, 0), (10, 8), (0, 8)]
    (run / "gate1" / "answer.json").write_text(json.dumps({"floors": [{"name": "Ground floor "}]}))
    (run / "list" / "list.json").write_text(json.dumps({"walls": {f"W{n}": w for n, w in enumerate(moved, 1)}, "lines": rows, "around": {
        "Ground floor": {"outside": [["W1", [x + 1, y - 11], [0, 0]] for x, y in ring], "inside": []}} if closed else {}}))
    (run / "list" / "house.json").write_text('"floors/ground-floor/abc/run"')
    (read / "config.json").write_text(json.dumps({"plan_box_mm": box}))
    (read / "run" / "label_raw.json").write_text("{}")          # it asked the AI: so it is the reading that stands
    (read / "steps.json").write_text(json.dumps({"scale": scale}))
    (read / "run" / "answers.json").write_text(json.dumps({"names_read": [{"name": "Hall", "at": [(x + 1) * 1000 / scale, (11 - y) * 1000 / scale]} for x, y in names]}))
    return f"{house}={run}"


def test_the_command_finds_the_lines_of_a_run_and_counts_what_a_person_says_they_are(tmp_path, capsys):
    """Two houses with one open side each, one of them drawn with lines; a third is closed, and a room's name stands outside it."""
    houses = [a_run(tmp_path, U, [ONE]), a_run(tmp_path, U, [], house="P-902"), a_run(tmp_path, [*U, EAST], [], True, "P-903", names=[(5, 4), (12, 4)])]
    out = tmp_path / "out"
    assert sl.main([*houses, "--out", str(out)]) == 0
    got = capsys.readouterr().out
    assert "| P-901 | 1 | open | 2 | 1 | yes | 1 | 0 | 0 | 0 | - |" in got and "| P-902 | 1 | open | 2 | 0 | no |" in got and "| P-903 | 1 | closed |" in got
    assert "2 of 3 floors stand open, on 2 houses. On 1 of them drawn lines would close a gap, and on 1 the whole ring. 1 closed rings have a room's name outside." in got
    assert "Not covered: 0 floors not counted; 0 open floors not looked at, their sheet holds no drawn line; 0 of 1 closed rings not checked for a room's name outside." in got
    assert "Hall" not in got and "Ground" not in got and sorted(p.name for p in out.glob("*.png")) == ["P-901 floor 1.png", "P-902 floor 1.png"]
    with pytest.raises(SystemExit, match="no answer yet"):
        sl.main(["--said", str(out)])
    say = json.loads((out / "say.json").read_text())
    assert list(say) == ["P-901/1/L1", "P-902/1/E1", "P-902/1/E2"]
    (out / "say.json").write_text(json.dumps({"P-901/1/L1": "glass wall", "P-902/1/E1": "can not tell", "P-902/1/E2": "can not tell"}))
    assert sl.main(["--said", str(out)]) == 0
    got = capsys.readouterr().out
    assert "| glass wall | 1 | 1 | 1 | 0 | 0 | 0 | 0 |" in got and "| can not tell | 1 | 1 | 0 | 0 | 0 | 2 | 0 |" in got and "Not covered: 0 floors" in got and "would close on 1 floors, of 1 houses" in got
    (out / "say.json").write_text(json.dumps({"P-901/1/L1": "a fence"}))
    with pytest.raises(SystemExit, match="is no answer"):
        sl.main(["--said", str(out)])


def test_a_floor_that_is_on_no_list_is_named_as_not_counted(tmp_path, capsys):
    house = a_run(tmp_path, U, [])
    (tmp_path / "P-901" / "list" / "list.json").write_text(json.dumps({"walls": {}, "lines": [], "around": {}}))
    assert sl.main([house, "--out", str(tmp_path / "out")]) == 0
    assert "not counted: no wall of it is on a list" in capsys.readouterr().out


def test_nothing_is_written_into_a_checkout_or_over_another_count(tmp_path):
    (tmp_path / "x" / ".git").mkdir(parents=True)
    with pytest.raises(SystemExit, match="outside every checkout"):
        sl.main([a_run(tmp_path, U, []), "--out", str(tmp_path / "x" / "out")])
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "rows.json").write_text("[]")
    with pytest.raises(SystemExit, match="every run is kept"):
        sl.main([f"P-901={tmp_path / 'P-901'}", "--out", str(tmp_path / "out")])


@pytest.mark.parametrize("gone", ["around", "answers", "names_read", "no name"])
def test_a_closed_ring_whose_names_were_not_checked_says_so_and_never_nought(tmp_path, capsys, gone):
    """An older list holds no ring, an older reading no names: that is a check not made, not a clean floor."""
    house = a_run(tmp_path, [*U, EAST], [], True, names=[] if gone == "no name" else [(5, 4), (12, 4)])
    answers, of = next((tmp_path / "P-901").rglob("answers.json")), tmp_path / "P-901" / "list" / "list.json"
    if gone == "around":
        of.write_text(json.dumps({k: v for k, v in json.loads(of.read_text()).items() if k != "around"}))
    elif gone == "answers":
        answers.unlink()
    elif gone == "names_read":
        answers.write_text("{}")
    assert sl.main([house, "--out", str(tmp_path / "out")]) == 0
    got = capsys.readouterr().out
    assert "| closed |" in got and "| not checked |" in got
    assert "0 closed rings have a room's name outside." in got and "1 of 1 closed rings not checked" in got


def test_an_open_floor_whose_sheet_holds_no_drawn_line_says_so(tmp_path, capsys):
    """A picture page: no line was looked at, so 'no line closes it' would be untrue."""
    house = a_run(tmp_path, U, [ONE])
    pdf = pymupdf.open()
    pdf.new_page(width=600, height=600)
    pdf.save(next((tmp_path / "P-901").rglob("plan.pdf")).with_name("new.pdf"))
    new = next((tmp_path / "P-901").rglob("new.pdf"))
    new.replace(new.with_name("plan.pdf"))
    assert sl.main([house, "--out", str(tmp_path / "out")]) == 0
    got = capsys.readouterr().out
    assert "| open | 2 |" + " not looked |" * 6 in got and "1 open floors not looked at" in got
    say = tmp_path / "out" / "say.json"
    say.write_text(json.dumps(dict.fromkeys(json.loads(say.read_text()), "glass wall")))
    assert sl.main(["--said", str(tmp_path / "out")]) == 0
    got = capsys.readouterr().out
    assert "| glass wall | 1 | 1 | 0 | 0 | 0 | 0 | 2 |" in got and "1 open floors not looked at" in got


def test_a_kind_seen_only_where_no_line_joins_still_counts_its_houses(tmp_path, capsys):
    """The houses decide whether the rule is built, so a house with an end alone is a house; a floor not counted is told beside them."""
    houses = [a_run(tmp_path, U, [], house=h) for h in ("P-901", "P-902", "P-903")]
    (tmp_path / "P-903" / "list" / "list.json").write_text(json.dumps({"walls": {}, "lines": []}))
    assert sl.main([*houses, "--out", str(tmp_path / "out")]) == 0
    say = tmp_path / "out" / "say.json"
    say.write_text(json.dumps(dict.fromkeys(json.loads(say.read_text()), "glass wall")))
    capsys.readouterr()
    assert sl.main(["--said", str(tmp_path / "out")]) == 0
    got = capsys.readouterr().out
    assert "| glass wall | 2 | 2 | 0 | 0 | 0 | 4 | 0 |" in got and "Not covered: 1 floors not counted" in got


@pytest.mark.parametrize(("walls", "want"), [
    (U, "they shut no space"),
    ([*U, {**EAST, "external": False}], "an inside wall stands where an outside wall should be"),
    ([*U, EAST, wall(20, 0, 30, T)], "an outside wall stands apart from the others"),
    ([*U, EAST, wall(5, T, 5 + T, 8 - T)], "they shut two spaces"),                           # its own words hold their sizes
    ([*U, EAST, wall(5, 8, 5 + T, 12)], "a wall stands out of the ring"),                     # and here a wall's id
    ([*U, EAST], "they do make one now: an answer or an older rule left it open"),
])
def test_an_open_ring_says_why_in_the_rules_own_words_with_no_id_and_no_size(walls, want):
    assert sl.why_open(walls) == want


def test_the_picture_shows_the_inside_walls_and_in_their_own_colour_those_the_draft_tells(tmp_path):
    """Blue: outside walls. Green: inside walls. Violet: an inside wall that the draft says may be an outside one."""
    inside = {**EAST, "external": False}
    for house, told in (("P-901", False), ("P-902", True)):
        run = a_run(tmp_path, [*U, inside, wall(4, T, 4 + T, 8 - T, external=False)], [], house=house)
        f = tmp_path / house / "list" / "list.json"
        f.write_text(json.dumps({**json.loads(f.read_text()), "doubts": [{"kind": "faces_out", "storey": "Ground floor", "names": ["W4"], "settled": False}] if told else []}))
        assert sl.main([run, "--out", str(tmp_path / f"out {house}")]) == 0
        pix = pymupdf.Pixmap(str(tmp_path / f"out {house}" / f"{house} floor 1.png"))
        seen = {pix.pixel(x, y)[:3] for x in range(0, pix.width, 1) for y in range(0, pix.height, 7)}
        assert (0, 76, 255) in seen and (0, 140, 51) in seen and ((153, 0, 178) in seen) == told


def test_an_open_floor_with_no_loose_end_is_told_apart(tmp_path, capsys):
    """Nothing can be asked of it by a line: so it is counted by its reason, and not as a floor that lines do not close."""
    houses = [a_run(tmp_path, U, []), a_run(tmp_path, [*U, {**EAST, "external": False}, EAST], [], house="P-902"), a_run(tmp_path, [*U, EAST, wall(5, T, 5 + T, 8 - T)], [], house="P-903")]
    assert sl.main([*houses, "--out", str(tmp_path / "out")]) == 0
    got = capsys.readouterr().out
    assert "Open, as they shut no space: 1 floors" in got and "Open, as they shut two spaces, and no end is loose: 1 floors" in got
