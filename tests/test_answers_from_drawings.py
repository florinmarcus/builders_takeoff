"""The three answers of the trial, from drawn PDF sheets to the draft in a workbook (W1.478, mark (c); design: architecture/design/questions.md, "What each answer does").

Ground floor: 8.0 x 6.0 m inside walls 300 mm thick. Two stubs of wall, 100 mm thick, stand at x = 5.0 from the south and the north wall, each 2.0 m long, with 2.0 m open between them:

    Kitchen 5.0 x 6.0 = 30.00 m2, Study 2.9 x 6.0 = 17.40 m2, and the open 0.1 x 2.0 = 0.20 m2 between the stubs: one space of 47.60 m2
"""
from __future__ import annotations

import json
from itertools import pairwise

import pytest

pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

from tests import run_house as rh
from tests.run_house import AT, PT, D, Job, P, T, W

G, F = "Ground floor", "First floor"
STUB = 2.0


def open_sheet(path, scale=50):
    """The ground floor, with no door and nothing drawn across the opening."""
    import pymupdf
    page = (pdf := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)

    def at(p):
        return (AT[0] + p[0] * 1000 / scale) * PT, (AT[1] - p[1] * 1000 / scale) * PT

    def line(*pts):
        for a, b in pairwise(pts):
            page.draw_line(at(a), at(b), width=0.3)
    line((-T, -T), (W + T, -T), (W + T, D + T), (-T, D + T), (-T, -T))
    line((0, 0), (P, 0), (P, STUB), (P + 0.1, STUB), (P + 0.1, 0), (W, 0), (W, D), (P + 0.1, D), (P + 0.1, D - STUB), (P, D - STUB), (P, D), (0, D), (0, 0))
    for y, stops in ((-1.0, (-T, W + T)), (-0.65, (0, P)), (-0.65, (P + 0.1, W))):
        line((stops[0], y), (stops[1], y))
        for x in stops:
            line((x - 0.04, y - 0.04), (x + 0.04, y + 0.04))
        page.insert_text(at(((stops[0] + stops[1]) / 2 - 0.2, y + 0.05)), f"{(stops[1] - stops[0]) * 1000:.0f}", fontsize=7)
    for p, words in (((2.0, 3.0), "Kitchen"), ((6.4, 3.0), "Study")):
        page.insert_text(at(p), words, fontsize=8)
    for y, words in ((250, "Ground floor plan"), (256, "P-101"), (262, "Scale 1:50 @ A3")):
        page.insert_text((300 * PT, y * PT), words, fontsize=9)
    pdf.save(path)


def two_stubs():
    """The walls as an AI would trace them: the outside ones as on the closed plan, and each stub by itself."""
    out = rh.traced()
    whole = out["walls"].pop()
    for n, (y0, y1) in enumerate(((0, STUB), (D - STUB, D)), 5):
        def face(x, y0=y0, y1=y1):
            return [round((AT[i % 2] + (1, -1)[i % 2] * v * 1000 / 50) * 10, 1) for i, v in enumerate((x, y0, x, y1))]
        out["walls"].append({**whole, "id": f"T{n}", "face_a": face(P), "face_b": face(P + 0.1)})
    return out


def job(home):
    """Two floors: the open one, and over it two bedrooms in walls of their own."""
    j = Job(home, (G, F))
    open_sheet(home / "in" / rh.FILES[G])
    said = j.ai / "said.json"
    x = json.loads(said.read_text())
    x["trace"][G] = two_stubs()
    said.write_text(json.dumps(x))
    ai = j.ai / "claude"
    ai.write_text(ai.read_text().replace('"already closed"', '"open between rooms"'))
    j.go()
    j.sheets()
    j.go()
    j.yes()
    return j


def test_the_three_answers_go_from_the_drawings_to_the_draft(tmp_path):
    j = job(tmp_path)
    j.what_job(says="put right", kind="in place of old")      # "all new" is said of the job, before any floor

    def choice(q):
        return {"joined": "one"}.get(q["question"], "unknown")
    put = []
    while j.go() and (left := j.open(3)):
        (folder,) = left.values()
        put.append(json.loads((folder / "question.json").read_text()))
        if put[-1]["question"] == "ceiling":
            j.answer(folder, places={p: "slopes" if F in p else "flat" for p in put[-1]["places"]})
        else:
            j.answer(folder, choice=choice(put[-1]))
        assert len(put) <= 10
    kinds = [q["question"] for q in put]
    assert kinds.count("joined") == kinds.count("ceiling") == 1 and "status" not in kinds, kinds
    got = j.draft()
    m2 = {(r[1], r[2].partition(", area")[0] + r[2].partition(":")[2]): (round(r[3], 2), r[7]) for r in got["lines"] if r[4] == "m2"}
    one = "Kitchen + Study (one open space)"
    assert m2[G, f"Floor {one}"] == m2[G, f"Ceiling {one}"] == (47.6, "By your answer")          # 30.00 + 17.40 + 0.20, once
    assert [k for k in m2 if k[0] == G and k[1].startswith("Floor ") and "total" not in k[1] and k[1] != "Floor in the doorways"] == [(G, f"Floor {one}")]
    assert m2["Whole house", "Floor total of the whole house"][0] == 95.0                        # and 30.00 + 17.40 upstairs
    assert not [k for k in m2 if k[0] == F and k[1].startswith("Ceiling")] and m2["Whole house", "Ceiling total of the whole house, without First floor"] == (47.6, "In doubt")
    missing = {(r[1], r[2]): r[3] for r in got["missing"]}
    assert all("How steep it is nobody has read" in missing[f"Ceiling: {x}", F] for x in ("Bedroom", "Office")) and "nothing was found" not in missing["Ceiling area", F]
    assert "The job: a new house in place of an old one, by your answer" in got["first"] and "Some of this may be existing" not in got["first"]
    book = openpyxl.load_workbook(next((j.run / "draft").glob("*.xlsx")))
    answers = {(r[1].value, r[2].value) for r in book["Your answers"].iter_rows(min_row=4)}
    assert answers >= {("Is all of this new work?", "Yes, all new"), ("Is the ceiling flat here?", "Yes, flat"), ("Is the ceiling flat here?", "No, it slopes or steps"),
                       ("No wall is drawn between these spaces. Did we part them in the right place?", "They are one space: add them together")}
    still = " ".join(str(r[1].value) for r in book["Questions"].iter_rows(min_row=4))
    assert not [x for x in ("all of this new work", "Is this ceiling flat", "No wall is drawn between") if x in still]
