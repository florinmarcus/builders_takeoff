"""The page of questions (design: architecture/design/questions.md, "The page"): made from a house drawn by code, its own script run without a browser."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bim.joblist import answers as an
from bim.joblist import questions as qs
from tests import joblist_house as d
from tests.test_joblist import F, G

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("numpy")
from proto.w1272 import house, page

DOWN = 8.0                                # metres: the house is drawn above the sheet's corner, and stands on it from here on
# a stand-in for the browser: just enough of a document for the page's own script. `pick` says which choice to press at each place.
STUB = """
const all = {}, listeners = {};
class El {
  constructor(tag) { this.tag = tag; this.kids = []; this.style = {}; this.hidden = false; this.checked = false; }
  append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; }
  querySelector() { return new El("img"); } addEventListener() {} click() {} remove() {} scrollTo() {}
}
globalThis.document = { hidden: false, body: new El("body"), createElement: t => new El(t), getElementById: i => all[i] ||= new El(i), addEventListener: () => {} };
globalThis.window = { scrollTo() {}, addEventListener() {} };
const store = {}; globalThis.localStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } };
let now = 0; Object.defineProperty(globalThis, "performance", { value: { now: () => now += 1000 } });
const find = (e, f) => !(e instanceof El) ? [] : [...(f(e) ? [e] : []), ...e.kids.flatMap(k => find(k, f))];
const buttons = () => find(all.main, e => e.tag === "button");
const words = e => e.textContent ?? e.kids.map(k => k instanceof El ? words(k) : k).join("");
"""
DRIVE = """
const asked = [];
buttons().find(b => b.textContent === "Start").onclick();
for (let n = 0; n < 500 && buttons().some(b => (b.className || "").startsWith("choice")); n++) {
  const { q, p } = steps[at];
  asked.push(p.place);
  if (STOP && asked.length > STOP) { all.stop.onclick(); break; }
  if (BACK && asked.length === 3) { all.back.onclick(); }
  const on = steps[at].p, i = on.choices.findIndex(c => c.key === PICK[on.place]);
  if (!BACK) if (find(all.main, e => e.tag === "h1")[0].textContent !== q.text) throw new Error("other words");
  buttons().filter(b => (b.className || "").startsWith("choice"))[i].onclick();
}
console.log(JSON.stringify({ asked, file: find(all.main, e => e.tag === "textarea")[0].value, kept: Object.keys(store).length }));
"""


def lower(x):
    """A saved storey, DOWN metres down the sheet."""
    x = d.copy(x)
    for w in x["walls"].values():
        for f in ("face_a", "face_b"):
            w[f] = [[p, q - DOWN] for p, q in w[f]]
    for e in (e for r in x["rooms"].values() for loop in r["loops"] for e in loop):
        e.update({k: [e[k][0], e[k][1] - DOWN] for k in ("from", "to")})
    for n in x["names_read"]:
        n["at"] = [n["at"][0], n["at"][1] + DOWN * 20]
    return x


@pytest.fixture
def job(tmp_path: Path):
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "a plan")
    doc.save(tmp_path / "plan.pdf")

    def saved(name, x):
        (tmp_path / name).write_text(json.dumps(x))
        return tmp_path / name
    first, second = lower(d.ground()), lower(d.ground())
    for a in (first, second):
        a["questions"] = [{"id": "Q1", "cause": "G1, an open line: where does it stand?", "elements": ["RG1", "RG2"]}]
        a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    for e, x in zip(second["rooms"]["R3"]["loops"][0], ((5.1, 0), (8.0, 0), (8.0, 5.0), (5.1, 5.0)), strict=True):       # a garage 1 m short
        e["from"] = [x[0], x[1] - DOWN]
    loop = second["rooms"]["R3"]["loops"][0]
    for e, after in zip(loop, loop[1:] + loop[:1], strict=True):
        e["to"] = after["from"]
    loop[2].update(kind="open", id=None, face=None)
    second["rooms"]["R3"]["outline_m2"] = 14.5
    doors = {n: d.doors(d.door(1, "P", (5.05, 3.0 - DOWN), mark=f"{n[0]}1", doubts=["two tags"])) for n in (G, F)}
    upper = lower(d.upper())
    return saved("house.json", {"job": "drawn", "sheet": "P-1", "page": 1, "storeys": [
        {"name": n, "plan": str(tmp_path / "plan.pdf"), "box_mm": [0, 0, 200, 200], "scale": 50, "readings": [
            [str(saved(f"{n[0]}{k}.json", a)), str(saved(f"{n[0]}d.json", doors[n]))] for k, a in enumerate(pair)]} for n, pair in ((G, (first, second)), (F, (upper, upper)))],
        "asks": [{"number": 1, "kind": "scaling", "text": "May we?", "says": {"yes": "Yes", "no": "No"}, "meanwhile": "yes"}]}), saved


def made(path: Path, out: Path, answers: Path | None = None) -> tuple[str, dict]:
    page.main(path, out, answers)
    text = (out / "drawn questions.html").read_text()
    return text, json.loads(re.search(r"const DATA = (.*);\n", text)[1].replace("<\\/", "</"))


def pressed(text: str, pick: dict[str, str], stop: int = 0, back: bool = False) -> dict:
    """What the page's own script gives when these choices are pressed."""
    if not shutil.which("node"):
        pytest.skip("no node")
    script = re.search(r"<script>(.*)</script>", text, re.DOTALL)[1]
    got = subprocess.run(["node", "-"], input=f"{STUB}\nconst PICK = {json.dumps(pick)}, STOP = {stop}, BACK = {json.dumps(back)};\n{script}\n{DRIVE}", capture_output=True, text=True, timeout=60, check=False)
    assert got.returncode == 0, got.stderr[-1500:]
    out = json.loads(got.stdout)
    return {**out, "file": json.loads(out["file"])}


def test_every_question_and_place_is_on_the_page_and_nothing_comes_from_outside(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    setting = json.loads(job[0].read_text())
    open_ = an.work(house.pair(setting), house.questions(setting, {})).open
    assert [(q["id"], q["text"], [p["place"] for p in q["places"]]) for q in data["questions"]] == [(q.id, q.text, [s.place for s in q.spots]) for q in open_]
    assert {"ask 1", "differ", "door", "joined", "no_name", "ceiling"} <= {q["id"] for q in data["questions"]}
    for q in data["questions"]:
        for p in q["places"]:
            assert p["choices"][-1]["words"] == "I don't know" and all(c["then"] for c in p["choices"])
            assert p["pictures"] or q["id"] in (*page.NO_PICTURE, "ask 1"), p["place"]
            assert all(x["img"].startswith("data:image/") and all(-0.2 < v < 1.2 for v in x["where"]) for x in p["pictures"])
    shell = re.sub(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", "", text)
    assert "default-src 'none'" in shell and not re.search(r"https?:|//[a-z]+\.|\bfetch\(|XMLHttp|WebSocket|<link|<iframe|src=\"(?!\")", shell)


def test_the_file_the_page_gives_is_read_back_whole(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick = {p["place"]: p["choices"][0]["key"] for q in data["questions"] for p in q["places"]} | {"ask 1": qs.UNKNOWN}
    got = pressed(text, pick)
    assert sorted(got["asked"]) == sorted(pick) and got["kept"] == 1
    assert {k: v for a in got["file"]["answers"] for k, v in a["spots"].items()} == pick
    assert all(a["seconds"] > 0 and a["date"] and set(a) == {"question", "spots", "seconds", "date"} for a in got["file"]["answers"])          # never who
    house.main(job[0], tmp_path / "list", job[1]("answers.json", got["file"]))
    after = json.loads((tmp_path / "list" / "list.json").read_text())
    assert after["missed_marks"] == [] and [x["question"] for x in after["steps"]] == [q["id"] for q in data["questions"]]
    assert not any(a == "" for q in after["questions"] for a in q["answers"] if q["who"] != "us")


def test_the_page_skips_what_an_answer_has_settled_and_goes_back(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick = {p["place"]: p["choices"][0]["key"] for q in data["questions"] for p in q["places"]}
    joined = next(k for k in pick if k.startswith("joined"))
    names = {k for k in pick if k.startswith("no_name")}
    got = pressed(text, pick | {joined: "one"})
    assert names and set(pick) - set(got["asked"]) == names and not names & {k for a in got["file"]["answers"] for k in a["spots"]}
    back = pressed(text, pick, back=True)
    assert {k: v for a in back["file"]["answers"] for k, v in a["spots"].items()} == pick


def test_stopping_early_gives_what_there_is_and_the_next_page_holds_it_too(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick = {p["place"]: p["choices"][0]["key"] for q in data["questions"] for p in q["places"]}
    part = pressed(text, pick, stop=3)["file"]
    assert sum(len(a["spots"]) for a in part["answers"]) == 3
    text, rest = made(job[0], tmp_path / "next", job[1]("part.json", part))
    left = {p["place"]: p["choices"][0]["key"] for q in rest["questions"] for p in q["places"]}
    assert not set(left) & {k for a in part["answers"] for k in a["spots"]}
    whole = pressed(text, left)["file"]["answers"]
    assert whole[:len(part["answers"])] == part["answers"] and {k for a in whole for k in a["spots"]} == {k for a in part["answers"] for k in a["spots"]} | set(left)
    setting = json.loads(job[0].read_text())
    given = house.given(job[1]("whole.json", {"answers": whole}))[0]
    assert not an.play(house.pair(setting), house.questions(setting, {}), (), given)[1][-1].work.open
