"""The step that asks what is behind an upper floor's outside walls: which floors, what is drawn, what is saved (W1.408; architecture/design/roof-space.md).
The plan is drawn by code, 1:50, sizes invented; no AI is called."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from bim.joblist import behind as bh
from bim.joblist import held
from bim.joblist import lines as li
from tests import joblist_house as d
from tests.test_joblist_doubts import F, G
from tests.test_joblist_roof_space import floor

pymupdf = pytest.importorskip("pymupdf")                    # needs the bim dependency group: uv sync --group bim
pytest.importorskip("numpy")

ROOT = Path(__file__).resolve().parents[1]
OFF = 2.0                                 # metres: the drawings stand this far in from the sheet's corner


@pytest.fixture(scope="module")
def step():
    had = list(sys.path), {k: sys.modules.pop(k) for k in ("find", "house", "trace_walls", "build", "label") if k in sys.modules}
    spec = importlib.util.spec_from_file_location("behind_step", ROOT / "proto/w1408/behind.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    yield m
    sys.path[:] = had[0]
    for k in ("find", "house", "trace_walls", "build", "label"):
        sys.modules.pop(k, None)
    sys.modules.update(had[1])


def moved_down(a):
    """The sheet's y runs down from its top edge, so a plan on it has y below 0."""
    a = d.moved(a, OFF)
    for w in a["walls"].values():
        for f in ("face_a", "face_b"):
            w[f] = [[x, y - 9.0] for x, y in w[f]]
    for r in a["rooms"].values():
        for e in (e for loop in r["loops"] for e in loop):
            e.update({k: [e[k][0], e[k][1] - 9.0] for k in ("from", "to")})
    for n in a["names_read"]:
        n["at"][1] += 9.0 * 1000 / 50
    return a


def house(tmp_path, up):
    """HOUSE.json of a ground floor and `up`, each on a sheet of its own."""
    storeys = []
    (tmp_path / "doors.json").write_text(json.dumps(d.doors()))
    for name, a in ((G, floor()), (F, up)):
        a, pdf = moved_down(a), pymupdf.open()
        page = pdf.new_page(width=240 / 25.4 * 72, height=200 / 25.4 * 72)
        for w in a["walls"].values():
            for f in ("face_a", "face_b"):
                page.draw_line(*(pymupdf.Point(x * 20 / 25.4 * 72, -y * 20 / 25.4 * 72) for x, y in w[f]))
        pdf.save(tmp_path / f"{name}.pdf")
        (tmp_path / f"{name}.json").write_text(json.dumps(a))
        read = [str(tmp_path / f"{name}.json"), str(tmp_path / "doors.json")]
        storeys.append({"name": name, "plan": str(tmp_path / f"{name}.pdf"), "box_mm": [0, 0, 240, 200], "scale": 50, "readings": [read, read]})
    path = tmp_path / "HOUSE.json"
    path.write_text(json.dumps({"job": "drawn", "sheet": "P-1", "page": 1, "storeys": storeys}))
    return path


def said(out, name, words):
    dest = out / "1" / name
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "behind_said.json").write_text(json.dumps({"B": {i: {"what": w} for i, w in words.items()}}))


ATTIC = floor(1.5, 1.5, 6.5, 4.5)


def test_only_a_floor_with_a_sign_is_looked_at(step, tmp_path):
    assert list(step.floors(json.loads(house(tmp_path, ATTIC).read_text()))) == [1]
    assert step.floors(json.loads(house(tmp_path, floor()).read_text())) == {}


def test_a_house_with_no_such_floor_costs_no_call(step, tmp_path, monkeypatch):
    monkeypatch.setattr(step, "ask", lambda *_: pytest.fail("asked"))
    path = house(tmp_path, floor())
    assert step.main(path, tmp_path / "out") == 0 and json.loads((tmp_path / "out/HOUSE.json").read_text()) == json.loads(path.read_text())


def test_two_looks_are_asked_apart_and_what_both_say_reaches_the_list(step, tmp_path, monkeypatch):
    """No look is told of the other. Low walls south and north: 5.3 m each."""
    seen = []

    def answer(run, prompt, model, name, refused):
        seen.append((run.name, prompt, sorted(x.name for x in run.iterdir())))
        got = {"B": {i: {"what": "roof space" if i in ("B1", "B3") else "open air"} for i in ("B1", "B2", "B3", "B4")}}
        assert refused(got) is None and "ids missing" in refused({"B": {"B1": {"what": "open air"}}}) and "outside the set" in refused({"B": {**got["B"], "B1": {"what": "loft"}}})
        return got
    monkeypatch.setattr(step, "ask", answer)
    path, out = house(tmp_path, ATTIC), tmp_path / "out"
    assert step.main(path, out) == 2
    assert [x[0] for x in seen] == ["look1", "look2"] and seen[0][1:] == seen[1][1:]
    assert any(n.startswith("clean_") for n in seen[0][2]) and any(n.startswith("marked_") for n in seen[0][2]) and all(n.endswith(".png") for n in seen[0][2])
    assert "- B4: from" in seen[0][1] and "- B5: from" not in seen[0][1]
    now = json.loads((out / "HOUSE.json").read_text())
    lines = [x for x in li.lines(held.hold(step.hs.reading(now, 0))) if x.item == li.ROOF_WALL]
    assert [x.quantity for x in lines] == pytest.approx([10.6]) and [s.get("behind") is not None for s in now["storeys"]] == [False, True]


def test_saved_answers_are_used_again_with_no_call_and_checked(step, tmp_path, monkeypatch):
    monkeypatch.setattr(step, "ask", lambda *_: pytest.fail("asked"))
    path, out = house(tmp_path, ATTIC), tmp_path / "out"
    words = dict.fromkeys(("B1", "B2", "B3", "B4"), bh.AIR)
    said(out, "look1", words)
    said(out, "look2", {**words, "B2": bh.ROOF})
    assert step.main(path, out, saved=True) == 0
    assert [x["looks"] for x in json.loads((out / "1/behind.json").read_text())["stretches"].values()] == [[bh.AIR] * 2, [bh.AIR, bh.ROOF], [bh.AIR] * 2, [bh.AIR] * 2]
    said(out, "look2", {"B1": bh.AIR})
    with pytest.raises(SystemExit, match="ids missing"):
        step.main(path, out, saved=True)


def test_the_marks_stand_on_the_walls_and_the_clean_pictures_have_none(step, tmp_path):
    s = json.loads(house(tmp_path, ATTIC).read_text())
    step.draw(s, s["storeys"][1], step.floors(s)[1], tmp_path / "look")

    def red(name):
        p = pymupdf.Pixmap(str(tmp_path / "look" / name))
        px = p.samples
        return sum(px[i] > 180 and px[i + 1] < 60 and px[i + 2] < 60 for i in range(0, len(px), p.n))
    names = sorted(x.name for x in (tmp_path / "look").iterdir())
    assert sum(red(n) for n in names if n.startswith("marked")) > 200 and sum(red(n) for n in names if n.startswith("clean")) == 0


def test_the_looks_see_the_page_the_house_names(step, tmp_path):
    """Two floors on two pages of one PDF: the attic's own page is drawn, not the first."""
    house_ = json.loads(house(tmp_path, ATTIC).read_text())
    both, s = pymupdf.open(), house_["storeys"][1]
    for x in house_["storeys"]:
        both.insert_pdf(pymupdf.open(x["plan"]))
    both.save(tmp_path / "both.pdf")
    places = step.floors(house_)[1]
    step.draw(house_, s, places, tmp_path / "own")
    s |= {"plan": str(tmp_path / "both.pdf"), "page": 2, "sheet": "P-1"}
    step.draw(house_, s, places, tmp_path / "second")
    names = sorted(x.name for x in (tmp_path / "own").iterdir())
    assert names and all((tmp_path / "own" / n).read_bytes() == (tmp_path / "second" / n).read_bytes() for n in names)


@pytest.mark.parametrize("stop", ["answer", "page"])
def test_a_step_that_stops_half_way_leaves_no_house_and_the_question_of_the_floor(step, tmp_path, monkeypatch, stop):
    path, out, looks = house(tmp_path, ATTIC), tmp_path / "out", []

    def answer(*_):
        looks.append(1)
        if len(looks) == 2:
            raise SystemExit("refused twice")
        return {"B": {i: {"what": bh.ROOF} for i in ("B1", "B2", "B3", "B4")}}
    monkeypatch.setattr(step, "ask", answer)
    out.mkdir()
    (out / "HOUSE.json").write_text("{}")                     # of an earlier run
    if stop == "page":
        h = json.loads(path.read_text())
        h["storeys"][1]["page"] = 7
        path.write_text(json.dumps(h))
    with pytest.raises((SystemExit, IndexError)):
        step.main(path, out)
    assert not (out / "HOUSE.json").exists()
    assert "roof_behind" in {x.kind for x in held.hold(step.hs.reading(json.loads(path.read_text()), 0)).doubts}


def test_a_house_that_names_looks_that_are_not_there_stops(step, tmp_path):
    h = json.loads(house(tmp_path, ATTIC).read_text())
    h["storeys"][1]["behind"] = str(tmp_path / "gone.json")
    with pytest.raises(FileNotFoundError, match="gone.json"):
        step.hs.reading(h, 0)


def test_every_word_the_prompt_offers_is_one_the_code_knows(step):
    text = step.PROMPT.read_text()
    assert all(f"- `{w}`:" in text for w in bh.WORDS) and text.count("\n- `") == len(bh.WORDS)
