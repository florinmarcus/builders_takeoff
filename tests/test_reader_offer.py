"""The drawing reader's look-again loop with the BIM model validator (design: architecture/design/bim-reader.md,
"From a firm-style sheet into the BIM model validator"). Red first. Made-up candidates, no PDF.
"""
import json
import math

import pytest

from bim.bimmodel import Basis, BimModel, Source, Value, WallIn
from bim.reader.offer import Trace, close_storey, offer_wall
from tests.test_finders import outline_of

SRC = Source(drawing="GROUND FLOOR PLAN", page=1, how="made up in a test")


def wall(p, q, t=0.3, printed=None):
    (px, py), (qx, qy) = p, q
    n = math.dist(p, q)
    ux, uy = (qx - px) / n, (qy - py) / n
    nx, ny, h = -uy, ux, t / 2
    a = ((px - ux * h + nx * h, py - uy * h + ny * h), (qx + ux * h + nx * h, qy + uy * h + ny * h))
    b = ((px + ux * h - nx * h, py + uy * h - ny * h), (qx - ux * h - nx * h, qy - uy * h - ny * h))
    pl = None if printed is None else Value(printed, Basis.CALCULATED)
    return WallIn(storey="00", face_a=a, face_b=b, external=True, source=SRC, basis=Basis.SCALED, printed_length=pl)


def box():
    c = [(0, 0), (10, 0), (10, 8), (0, 8)]
    return [wall(c[i], c[(i + 1) % 4]) for i in range(4)]


def always(w):
    return lambda rnd, refused: w


def test_accepted_in_round_1():
    m, tr = BimModel(), Trace("run-1")
    out = offer_wall(m, "C1", always(box()[0]), tr)
    assert out.id == "W1" and out.rounds == 1 and out.question is None
    offers = [x for x in tr.lines if x["step"] == "offer"]
    assert len(offers) == 1 and offers[0]["answer"]["accepted"] and offers[0]["candidate"] == "C1"


def test_refused_three_times_then_unresolved_with_a_question():
    m, tr = BimModel(), Trace("run-1")
    out = offer_wall(m, "C1", always(wall((0, 0), (10, 0), t=0.05)), tr)
    assert out.id is None and out.rounds == 3 and out.question == "Q1"
    assert m.questions["Q1"].cause == "wall not resolved after 3 rounds"
    assert m.questions["Q1"].elements == ("C1",) and m.questions["Q1"].storey == "00"
    offers = [x for x in tr.lines if x["step"] == "offer"]
    assert [x["round"] for x in offers] == [1, 2, 3]
    assert all(x["answer"]["rule"] == "thickness" for x in offers)
    assert tr.lines[-1]["step"] == "question" and tr.lines[-1]["question"] == "Q1"
    assert m.walls == {}


def test_the_refusal_reaches_the_look_again_function():
    seen = []

    def look(rnd, refused):
        seen.append((rnd, None if refused is None else refused.rule))
        return wall((0, 0), (10, 0), printed=12.0) if rnd == 1 else wall((0, 0), (10, 0))

    m, tr = BimModel(), Trace("run-1")
    out = offer_wall(m, "C1", look, tr)
    assert seen == [(1, None), (2, "printed-length")]
    assert out.id == "W1" and out.rounds == 2


def test_no_other_way_to_look_ends_early_with_a_question():
    m, tr = BimModel(), Trace("run-1")
    out = offer_wall(m, "C1", lambda rnd, refused: wall((0, 0), (10, 0), t=0.05) if rnd == 1 else None, tr)
    assert out.id is None and out.rounds == 1 and out.question == "Q1"


def test_two_unresolved_walls_share_one_question():
    m, tr = BimModel(), Trace("run-1")
    a = offer_wall(m, "C1", always(wall((0, 0), (10, 0), t=0.05)), tr)
    b = offer_wall(m, "C2", always(wall((0, 3), (10, 3), t=0.05)), tr)
    assert a.question == b.question == "Q1"
    assert m.questions["Q1"].elements == ("C1", "C2")


def test_close_accepted_is_traced():
    m, tr = BimModel(), Trace("run-1")
    for i, w in enumerate(box()):
        offer_wall(m, f"C{i + 1}", always(w), tr)
    r = close_storey(m, "00", ("C1", "C2", "C3", "C4"), tr)
    assert r.accepted and m.is_closed("00")
    assert tr.lines[-1]["step"] == "close" and tr.lines[-1]["answer"]["accepted"]


def test_close_refused_raises_its_question():
    m, tr = BimModel(), Trace("run-1")
    for i, w in enumerate(box()[:3]):
        offer_wall(m, f"C{i + 1}", always(w), tr)
    r = close_storey(m, "00", ("C1", "C2", "C3"), tr)
    assert not r.accepted and not m.is_closed("00")
    q = next(q for q in m.questions.values() if q.cause == "external walls do not close")
    assert q.storey == "00" and q.elements == ("C1", "C2", "C3")
    close = next(x for x in tr.lines if x["step"] == "close")
    assert close["answer"]["rule"] == "walls-close" and close["answer"]["numbers"]["gap"] == 8.0
    assert tr.lines[-1]["step"] == "question"


def test_trace_is_one_json_line_per_step(tmp_path):
    m, tr = BimModel(), Trace("run-7")
    offer_wall(m, "C1", always(box()[0]), tr)
    offer_wall(m, "C2", always(wall((0, 3), (10, 3), t=0.05)), tr)
    path = tmp_path / "trace.jsonl"
    tr.write(path)
    lines = path.read_text().splitlines()
    assert len(lines) == len(tr.lines) == 1 + 3 + 1
    for raw in lines:
        x = json.loads(raw)
        assert x["run"] == "run-7" and x["step"] in {"offer", "question"}
    first = json.loads(lines[0])
    assert first["input"]["face_a"] and first["input"]["basis"] == "scaled"


# ---- read_storey on tiny sheets drawn by code: what stops a drawing, and how it is asked -----------------------

PT_PER_MM = 72 / 25.4


def tiny_sheet(path, *, texts=(), walls=(), scale=50):
    """A small PDF page: the texts (string, x mm, y mm, size pt) and hatched walls given as (x0, y0, x1, y1) in
    metres on the plan (y up), drawn at 1:scale with lines at 45 degrees inside each. Needs PyMuPDF (group bim):
    skipped without it, as every PDF test is."""
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=420 * PT_PER_MM, height=297 * PT_PER_MM)
    for words, x, y, size in texts:
        page.insert_text((x * PT_PER_MM, y * PT_PER_MM), words, fontsize=size)
    k = 1000 / scale                                  # paper mm per metre
    for x0, y0, x1, y1 in walls:
        r = pymupdf.Rect((40 + x0 * k) * PT_PER_MM, (250 - y1 * k) * PT_PER_MM,
                         (40 + x1 * k) * PT_PER_MM, (250 - y0 * k) * PT_PER_MM)
        page.draw_rect(r, width=1)
        step = 1.5 * PT_PER_MM
        c = r.x0 - r.height
        while c < r.x1:
            a = pymupdf.Point(max(c, r.x0), r.y1 - max(0, max(c, r.x0) - c))
            b_x = min(c + r.height, r.x1)
            b = pymupdf.Point(b_x, r.y1 - (b_x - c))
            if b.x - a.x > 0.2:
                page.draw_line(a, b, width=0.3)
            c += step
    doc.save(path)
    return path


TITLE = ("GROUND FLOOR PLAN", 300, 270, 14)
SCALE = ("SCALE 1:50", 300, 280, 8)
U = [(0, 0, 10, 0.3), (9.7, 0.3, 10, 8), (0, 7.7, 9.7, 8)]          # three walls of a box: no west wall


def test_read_a_sheet_with_no_scale_stops_with_a_question(tmp_path):
    from bim.reader.offer import NO_SCALE, read_storey
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE], walls=U)
    r = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r")
    assert r.closed is False and r.outcomes == [] and r.scale is None
    assert [q.cause for q in r.model.questions.values()] == [NO_SCALE]
    steps = [json.loads(x)["step"] for x in (tmp_path / "t.jsonl").read_text().splitlines()]
    assert steps == ["read", "question"]


def test_read_a_sheet_with_a_scale_but_no_hatched_walls_stops_with_a_question(tmp_path):
    from bim.reader.offer import NO_WALLS, read_storey
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE])
    r = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r", outline=outline_of(BOX))
    assert r.closed is False and r.outcomes == [] and r.scale == 50
    assert [q.cause for q in r.model.questions.values()] == [NO_WALLS]
    assert (tmp_path / "t.jsonl").read_text().count("\n") == 2


def test_read_a_sheet_whose_walls_do_not_close_asks_and_stays_open(tmp_path):
    from bim.reader.offer import NOT_CLOSED, read_storey
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE], walls=U)
    r = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r", outline=outline_of(BOX))   # the west side has no wall
    assert len(r.outcomes) == 3 and r.closed is False
    q = [q for q in r.model.questions.values() if q.cause == NOT_CLOSED]
    assert len(q) == 1 and len(q[0].elements) == 3
    steps = [json.loads(x)["step"] for x in (tmp_path / "t.jsonl").read_text().splitlines()]
    assert steps[-2:] == ["close", "question"]


def test_no_outline_stops_the_drawing_with_a_question(tmp_path):
    from bim.reader.offer import NO_OUTLINE, read_storey
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE], walls=BOX)
    r = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r")
    assert r.outcomes == [] and [q.cause for q in r.model.questions.values()] == [NO_OUTLINE]


def test_no_title_is_a_question_never_a_made_up_name():
    from bim.reader.offer import NO_TITLE
    from bim.reader.sheet_vectors import SheetVectors
    from bim.reader.wall_faces import candidates_of
    found = candidates_of(SheetVectors([], [], [], ["SCALE 1:50"], ""), "00")
    assert found.problem == NO_TITLE and found.candidates == []


# ---- the real look-again rounds and refused dimension strings (W1.167), on tiny sheets ------------------------

BOX = [(0, 0, 10, 0.3), (9.7, 0.3, 10, 8), (0, 7.7, 9.7, 8), (0, 0.3, 0.3, 7.7)]   # 10 x 8 m outside, butt joints


def south_dims(chain, overall):
    """Number rows under the south side: the chain 1.0 m out, the overall 1.6 m out (paper mm at 1:50)."""
    out, x = [], 40.0
    for v in chain:
        out.append((str(v), x + v / 1000 * 20 / 2 - 4, 250 + 20, 7))
        x += v / 1000 * 20
    out.append((str(overall), 40 + overall / 1000 * 20 / 2 - 5, 250 + 32, 7))
    return out


def read_tiny(tmp_path, walls, texts, outline=None):
    from bim.reader.offer import read_storey
    pdf = tiny_sheet(tmp_path / "s.pdf", texts=[TITLE, SCALE, *texts], walls=walls)
    r = read_storey(pdf, "00", tmp_path / "t.jsonl", run="r", outline=outline_of(outline or BOX))
    return r, [json.loads(x) for x in (tmp_path / "t.jsonl").read_text().splitlines()]


def offers_of(trace, cid):
    return [x for x in trace if x["step"] == "offer" and x["candidate"] == cid]


def south(trace):
    """The candidate id of the south wall: its outer face is horizontal and the lowest."""
    cands = [x for x in trace if x["step"] == "candidate"
             and abs(x["outer"][0][1] - x["outer"][1][1]) < abs(x["outer"][0][0] - x["outer"][1][0])]
    return min(cands, key=lambda x: x["outer"][0][1])["candidate"]


def flen(face):
    return math.dist(face[0], face[1])


def test_the_printed_length_is_the_sides_axis_length_always_passed(tmp_path):
    # a 10 m side of 0.3 m walls: the axis between the neighbours' axes is 9.7 m; it is passed in round 1, accepted
    r, trace = read_tiny(tmp_path, BOX, [])
    cid = south(trace)
    rounds = offers_of(trace, cid)
    assert [x["round"] for x in rounds] == [1] and rounds[0]["answer"]["accepted"]
    assert rounds[0]["input"]["printed_length"]["number"] == pytest.approx(9.7)
    assert rounds[0]["input"]["printed_length"]["basis"] == "calculated"
    assert r.closed


def test_a_wall_with_no_printed_length_is_never_offered():
    # must refuse: a candidate with no printed length is not offered to the validator; it becomes a question
    from types import SimpleNamespace

    from bim.bimmodel import BimModel
    from bim.reader.offer import NO_PRINTED, Trace, offer_found
    from bim.reader.wall_faces import Candidate
    called = []
    c = Candidate("C1", lambda rnd, refused: called.append(rnd), 0.3, ((0, 0), (1, 0)), ((0, 0.3), (1, 0.3)), None)
    m, tr = BimModel(), Trace("t")
    outs, _, _closed = offer_found(m, SimpleNamespace(candidates=[c], dimensions=[]), "00", tr)
    assert called == [] and outs[0].id is None and outs[0].rounds == 0
    assert [q.cause for q in m.questions.values()] == [NO_PRINTED, "external walls do not close"]
    assert not any(x["step"] == "offer" for x in tr.lines)


def test_round_3_takes_the_faces_as_drawn_and_keeps_the_printed_length(tmp_path):
    thin = [(0, 0, 10, 0.08), (9.7, 0.08, 10, 8), (0, 7.7, 9.7, 8), (0, 0.08, 0.3, 7.7)]   # an 80 mm south wall
    r, trace = read_tiny(tmp_path, thin, [], outline=thin)
    cid = south(trace)
    rounds = offers_of(trace, cid)
    assert [x["round"] for x in rounds] == [1, 2, 3]
    assert all(x["answer"]["rule"] == "thickness" for x in rounds)
    one, two, three = (x["input"] for x in rounds)
    assert round(flen(one["face_a"]), 3) == 10.0 and one["printed_length"] is not None   # to the corners
    assert two["face_b"] != one["face_b"]                                                 # as drawn
    assert three["face_a"] == two["face_a"] and three["printed_length"] == one["printed_length"]   # never dropped
    o = next(o for o in r.outcomes if o.candidate == cid)
    assert o.id is None and o.rounds == 3 and o.question is not None


def test_a_refused_dimension_string_asks_a_question(tmp_path):
    from bim.reader.offer import DIMENSIONS_REFUSED
    r, trace = read_tiny(tmp_path, BOX, south_dims([5000, 4000], 10000))      # the chain sums to 9000
    dims = [x for x in trace if x["step"] == "dimensions"]
    assert len(dims) == 1 and dims[0]["answer"]["rule"] == "chain-sum"
    q = [q for q in r.model.questions.values() if q.cause == DIMENSIONS_REFUSED]
    assert len(q) == 1 and q[0].elements == ("S1",) and q[0].storey == "00"
    i = trace.index(dims[0])
    assert trace[i + 1]["step"] == "question" and trace[i + 1]["elements"] == ["S1"]
    assert r.dimensions == []
