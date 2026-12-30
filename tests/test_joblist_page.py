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
# a stand-in for the browser: just enough of a document for the page's own script.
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
let now = 0, tick = 1000; Object.defineProperty(globalThis, "performance", { value: { now: () => now += tick } });
const find = (e, f) => !(e instanceof El) ? [] : [...(f(e) ? [e] : []), ...e.kids.flatMap(k => find(k, f))];
const buttons = () => find(all.main, e => e.tag === "button");
const words = e => e.textContent ?? e.kids.map(k => k instanceof El ? words(k) : k).join("");
"""
DRIVE = """
const asked = [];
const press = text => { const b = buttons().find(b => words(b) === text); if (!b) throw new Error("no button " + text); b.onclick(); };
const asking = () => buttons().some(b => (b.className || "").startsWith("choice"));
const choose = key => buttons().filter(b => (b.className || "").startsWith("choice"))[steps[at].p.choices.findIndex(c => c.key === key)].onclick();
const place = () => steps[at].p.place;
const answer = () => {                                       // the answer picked for the place on screen, and the place written down
  if (find(all.main, e => e.tag === "h1")[0].textContent !== steps[at].q.text) throw new Error("other words");
  asked.push(place());
  choose(PICK[place()]);
};
const on = (most = 500) => { for (let n = 0; n < most && asking(); n++) answer(); };
const file = () => JSON.parse(find(all.main, e => e.tag === "textarea")[0].value);
const out = {};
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
    doors = {n: d.doors(d.door(1, "P", (5.05, 3.0 - DOWN), mark=f"{n[0]}1", doubts=["two tags"], hole_w=[0.9, "assumed" if n == G else "schedule"])) for n in (G, F)}
    upper = lower(d.upper())
    return saved("house.json", {"job": "drawn", "sheet": "P-1", "page": 1, "storeys": [
        {"name": n, "plan": str(tmp_path / "plan.pdf"), "box_mm": [0, 0, 200, 200], "scale": 50, "readings": [
            [str(saved(f"{n[0]}{k}.json", a)), str(saved(f"{n[0]}d.json", doors[n]))] for k, a in enumerate(pair)]} for n, pair in ((G, (first, second)), (F, (upper, upper)))],
        "asks": [{"number": 1, "kind": "skirting", "text": "Is there skirting in the garage?", "says": {"all": "Yes", "not wet": "No", "not wet, not behind units": "Not behind units"}, "meanwhile": "all",
                  "rooms": [[G, "Garage"]]}]}), saved


def made(path: Path, out: Path, answers: Path | None = None) -> tuple[str, dict]:
    page.main(path, out, answers)
    text = (out / "drawn questions.html").read_text()
    return text, json.loads(re.search(r"const DATA = (.*);\n", text)[1].replace("<\\/", "</"))


def pressed(text: str, pick: dict[str, str], moves: str = 'press("Start"); on();') -> dict:
    """What the page's own script gives when a person makes these moves: `asked`, the places answered one by one, the `file`, and what the moves put in `out`."""
    if not shutil.which("node"):
        pytest.skip("no node")
    script = re.search(r"<script>(.*)</script>", text, re.DOTALL)[1]
    code = f"{STUB}\nconst PICK = {json.dumps(pick)};\n{script}\n{DRIVE}\n{moves}\nconsole.log(JSON.stringify({{ ...out, asked, file: file(), kept: Object.keys(store).length }}));"
    got = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, timeout=60, check=False)
    assert got.returncode == 0, got.stderr[-1500:]
    return json.loads(got.stdout)


def in_file(got: dict) -> dict[str, str]:
    return {k: v for a in got["file"]["answers"] for k, v in a["spots"].items()}


def firsts(data: dict) -> dict[str, str]:
    """The first choice at every place, in the order of the page."""
    return {p["place"]: p["choices"][0]["key"] for q in data["questions"] for p in q["places"]}


def test_every_question_and_place_is_on_the_page_and_nothing_comes_from_outside(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    setting = json.loads(job[0].read_text())
    open_ = an.work(house.pair(setting), house.questions(setting, {})).open
    assert [(q["id"], q["text"], [p["place"] for p in q["places"]]) for q in data["questions"]] == [(q.id, q.text, [s.place for s in q.spots]) for q in open_]
    assert {"ask 1", "differ", "door", "joined", "no_name", "ceiling"} <= {q["id"] for q in data["questions"]}
    told = [any("Its size is not sure either." in x for x in p["why"]) for q in data["questions"] if q["id"] == "door" for p in q["places"]]
    assert sorted(told) == [False, True]                      # the size of one of the two doors is held as a guess
    for q in data["questions"]:
        for p in q["places"]:
            assert p["choices"][-1]["words"] == "I don't know" and all(c["then"] for c in p["choices"])
            assert p["pictures"] or q["id"] in (*page.NO_PICTURE, "ask 1"), p["place"]
            assert all(x["img"].startswith("data:image/") and all(-0.2 < v < 1.2 for v in x["where"]) for x in p["pictures"])
    shell = re.sub(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", "", text)
    assert "default-src 'none'" in shell and not re.search(r"https?:|//[a-z]+\.|\bfetch\(|XMLHttp|WebSocket|<link|<iframe|src=\"(?!\")", shell)


def test_the_file_the_page_gives_is_read_back_whole(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick = firsts(data) | {"ask 1": qs.UNKNOWN}
    got = pressed(text, pick)
    assert got["asked"] == list(pick) and in_file(got) == pick
    assert all(a["seconds"] > 0 and a["date"] and set(a) == {"question", "spots", "seconds", "date"} for a in got["file"]["answers"])          # never who
    house.main(job[0], tmp_path / "list", job[1]("answers.json", got["file"]))
    after = json.loads((tmp_path / "list" / "list.json").read_text())
    assert after["missed_marks"] == [] and [x["question"] for x in after["steps"]] == [q["id"] for q in data["questions"]]
    assert not any(a == "" for q in after["questions"] for a in q["answers"] if q["who"] != "us")


def test_the_page_skips_what_an_answer_has_settled_until_that_answer_is_changed(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick = firsts(data)
    joined = next(k for k in pick if k.startswith("joined"))
    names = {k for k in pick if k.startswith("no_name")}
    got = pressed(text, pick | {joined: "one"})
    assert names and set(pick) - set(got["asked"]) == names and not names & set(in_file(got))
    got = pressed(text, pick, f"""press("Start"); while (place() !== {json.dumps(joined)}) answer(); choose("one"); out.after = live().length;
        all.back.onclick(); out.back = place(); on(); out.all = live().length;""")
    assert got["back"] == joined and got["all"] - got["after"] == len(names) and in_file(got) == pick


def test_back_goes_one_place_back_and_a_new_answer_there_counts(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick, order = firsts(data), list(firsts(data))
    got = pressed(text, pick, """press("Start"); on(3); out.at = place(); all.back.onclick(); out.back = place();
        out.shown = buttons().filter(b => (b.className || "").endsWith(" on")).length; choose("unknown"); out.next = place(); on();""")
    assert (got["at"], got["back"], got["next"], got["shown"]) == (order[3], order[2], order[3], 1)
    assert in_file(got) == pick | {order[2]: qs.UNKNOWN}
    got = pressed(text, pick, 'press("Start"); all.back.onclick(); out.start = !asking(); press("Start"); on(); all.back.onclick(); out.back = place(); on();')
    assert got["start"] and got["back"] == order[-1] and in_file(got) == pick


def test_one_answer_for_all_the_places_left_of_a_question(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    q = next(q for q in data["questions"] if q["id"] == "ceiling")
    places, pick = [p["place"] for p in q["places"]], firsts(data)
    assert len(places) > 2
    got = pressed(text, pick, f"""const box = () => find(all.main, e => e.type === "checkbox")[0];
        press("Start"); while (place() !== {json.dumps(places[1])}) answer(); box().checked = true; choose("slopes"); out.next = asking() ? place() : ""; on();""")
    assert in_file(got) == pick | dict.fromkeys(places[1:], "slopes") and not set(places[1:]) & set(got["asked"]) and got["next"] not in places
    got = pressed(text, pick, f'press("Start"); while (place() !== {json.dumps(places[-1])}) answer(); out.box = find(all.main, e => e.type === "checkbox").length; on();')
    assert got["box"] == 0                                    # the last place has none after it


def test_the_tick_for_all_places_left_carries_no_answer_that_takes_a_door_off(job, tmp_path: Path):
    """W1.388: a doubtful door on each floor. "Yes" goes to both; "No door there" to the one on the screen, and the next is asked."""
    text, data = made(job[0], tmp_path / "out")
    (first, second), pick = [p["place"] for p in next(q for q in data["questions"] if q["id"] == "door")["places"]], firsts(data)
    for key, both in (("no", False), ("yes", True)):
        got = pressed(text, pick | {second: "size"}, f"""const box = () => find(all.main, e => e.type === "checkbox")[0];
            press("Start"); while (place() !== {json.dumps(first)}) answer(); box().checked = true; choose({json.dumps(key)}); on();""")
        assert in_file(got)[first] == key and in_file(got)[second] == (key if both else "size") and (second in got["asked"]) != both


def test_a_page_closed_half_way_goes_on_where_it_stopped(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick, order = firsts(data), list(firsts(data))
    again = "said = {}; seconds = {}; order = []; start();"     # what a page opened anew knows: nothing but what the browser kept
    got = pressed(text, pick, f'press("Start"); on(4); {again} press("Go on where I stopped"); out.at = place(); on();')
    assert got["at"] == order[4] and in_file(got) == pick and got["asked"] == order and got["kept"] == 1
    got = pressed(text, pick, f'press("Start"); on(4); {again} press("Start again"); out.at = place(); on(1); all.stop.onclick();')
    assert got["at"] == order[0] and in_file(got) == {order[0]: pick[order[0]]}
    got = pressed(text, pick, f'press("Start"); on(); {again} press("Go on where I stopped"); out.done = !asking();')
    assert got["done"] and in_file(got) == pick
    other = made(job[0], tmp_path / "next", job[1]("one.json", {"answers": [{"question": "ask 1", "spots": {"ask 1": "all"}, "seconds": 2, "date": "2026-01-05"}]}))[0]
    assert re.search(r"const KEY = .*", text)[0] == re.search(r"const KEY = .*", other)[0]
    keys = [pressed(x, pick, 'press("Start"); on(1); all.stop.onclick(); out.key = KEY;')["key"] for x in (text, other)]
    assert keys[0] != keys[1]                                 # answers begun on one page never come up on another


def test_a_double_press_answers_one_place(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    pick, order = firsts(data), list(firsts(data))
    got = pressed(text, pick, 'press("Start"); tick = 10; const was = place(); answer(); out.at = place(); choose("unknown"); out.still = place(); tick = 1000; on();')
    assert (got["at"], got["still"]) == (order[1], order[1]) and in_file(got) == pick


def test_stopping_early_gives_what_there_is_and_the_next_page_holds_it_too(job, tmp_path: Path):
    text, data = made(job[0], tmp_path / "out")
    part = pressed(text, firsts(data), 'press("Start"); on(3); all.stop.onclick();')
    assert len(in_file(part)) == 3
    on = pressed(text, firsts(data), 'press("Start"); on(3); all.stop.onclick(); press("Go on"); on();')
    assert in_file(on) == firsts(data) and on["asked"] == list(firsts(data))
    text, rest = made(job[0], tmp_path / "next", job[1]("part.json", part["file"]))
    left = firsts(rest)
    assert not set(left) & set(in_file(part))
    whole = pressed(text, left)
    early, answers = part["file"]["answers"], whole["file"]["answers"]
    assert answers[:len(early)] == early and set(in_file(whole)) == set(in_file(part)) | set(left)
    setting = json.loads(job[0].read_text())
    given = house.given(job[1]("whole.json", {"answers": answers}))[0]
    assert not an.play(house.pair(setting), house.questions(setting, {}), (), given)[1][-1].work.open


def test_a_height_is_typed_beside_its_choice_and_a_wrong_one_is_not_taken(job, tmp_path: Path):
    """W1.382."""
    from bim.bimmodel import Basis
    from tests.test_joblist_printed import PLACES, file, guess
    setting = json.loads(job[0].read_text())
    setting["heights"] = str(job[1]("heights.json", file((G, PLACES[G], guess(2.4, "Garage"))) | {"job": "drawn"}))
    path = job[1]("house.json", setting)
    text, data = made(path, tmp_path / "out")
    (q,) = (q for q in data["questions"] if q["id"] == "height_none")
    (p,) = q["places"]
    assert [("takes" in c, c["key"]) for c in p["choices"]] == [(False, "so"), (True, "other"), (False, qs.UNKNOWN)] and "metres" in p["choices"][1]["then"]
    moves = """
press("Start");
while (place() !== %s) answer();
const type = v => { find(all.main, e => e.tag === "input" && e.inputMode === "decimal")[0].value = v; choose("other"); };
const here = place();
type("24"); out.wrong = [place() === here, words(find(all.main, e => e.className === "wrong")[0]), here in said];
type("2550"); out.long = place() === here;
type("2,55"); out.on = place() !== here;
$("back").onclick(); out.back = find(all.main, e => e.tag === "input" && e.inputMode === "decimal")[0].value;
type("2.55"); on(); out.table = words(all.main);
""" % json.dumps(p["place"])
    got = pressed(text, firsts(data) | {"ask 1": qs.UNKNOWN}, moves)
    assert got["wrong"][0] and not got["wrong"][2] and "a room is 1.8 to 6 m high" in got["wrong"][1] and got["long"] and got["on"] and got["back"] == "2.55"
    assert in_file(got)[p["place"]] == "other=2.55" and "Another height: 2.55 m" in got["table"]
    house.main(path, tmp_path / "list", job[1]("answers.json", got["file"]))
    out = json.loads((tmp_path / "list" / "list.json").read_text())
    assert out["missed_marks"] == [] and Basis.SAID.value in next(x["how"] for x in out["lines"] if x["what"] == "Garage" and x["item"] == "Room wall area, less its doors")
