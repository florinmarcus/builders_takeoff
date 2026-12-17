"""The drawing reader's look-again loop with the BIM model validator (design: architecture/design/bim-reader.md,
"From a firm-style sheet into the BIM model validator"). Red first. Made-up candidates, no PDF.
"""
import json
import math

from bim.reader.offer import Trace, close_storey, offer_wall

from bim.bimmodel import Basis, BimModel, Source, Value, WallIn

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
    close = [x for x in tr.lines if x["step"] == "close"][0]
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
