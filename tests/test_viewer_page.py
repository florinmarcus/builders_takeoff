"""The BIM model viewer's page in a real browser, with nobody's help (W1.573; design: architecture/design/viewer.md, "The page"). Python starts the browser itself, opens the
page from a folder as a person would, and holds what stands on it, and what is drawn, against the file. Where there is no browser this is red, never skipped."""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import struct
import subprocess
import zlib
from base64 import b64encode
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from bim.bimmodel.geometry import shoelace_area
from bim.run.view import as_script
from tests import joblist_house as d
from tests.test_viewer_scene import F, fits, made, read

PAGE, DATA = Path(__file__).parents[1] / "bim" / "viewer" / "page", Path(__file__).parent / "data" / "viewer"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "/opt/pw-browsers/chromium")


def browser():
    found = next((at for b in BROWSERS if (at := shutil.which(b))), None)
    assert found, f"No browser on this machine, and the page is tested in a real one: install one of {', '.join(BROWSERS[:4])}"
    return found


def png(wide, high):
    """A picture drawn here: white, with a black line round it."""
    rows = b"".join(b"\0" + bytes(0 if y in (0, high - 1) or x in (0, wide - 1) else 255 for x in range(wide)) for y in range(high))

    def part(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
    return "data:image/png;base64," + b64encode(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 0, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")).decode()


def example(name):
    got = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    for f in (f for f in got["floors"] if f["drawing"]):
        x0, y0, x1, y1 = f["drawing"]["box"]
        f["drawing"]["picture"] = png(round((x1 - x0) * 10), round((y1 - y0) * 10))
    return got


def a_run():
    """What the run itself writes of a house drawn by code."""
    return made(read(d.ground(), doors=d.doors(d.door(1, "P", (5.05, 3.0)))), read(d.upper(), F))[0]


def read_file(path):
    text = path.read_text(encoding="utf-8")
    return json.loads(text[len("house("):-len(");\n")])


def opened(tmp_path, file, folder=PAGE):
    """The page with this file in its folder, walked through by `steps.js`: what was read on it. `file` None: no house came with it."""
    at = tmp_path / "page"
    shutil.copytree(folder, at)
    shutil.copy(DATA / "steps.js", at)
    (at / "the-house.js").write_text("" if file is None else as_script(file) + as_script(file).replace("house(", "window.FILE = (", 1), encoding="utf-8")
    page = (at / "index.html").read_text(encoding="utf-8")
    (at / "index.html").write_text(page.replace('<script src="three.js">', '<script src="steps.js"></script>\n<script src="three.js">'), encoding="utf-8")
    got = subprocess.run([browser(), "--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--force-prefers-reduced-motion", "--no-first-run", f"--user-data-dir={tmp_path / 'profile'}", "--window-size=1366,768", "--virtual-time-budget=20000",
                          "--dump-dom", (at / "index.html").as_uri()], capture_output=True, encoding="utf-8", timeout=120, check=False)
    said = re.search(r'<pre id="said">(.*?)</pre>', got.stdout, re.DOTALL)
    assert said, f"the page did not come to its end: {got.stdout[-300:]} {got.stderr[-600:]}"
    said = json.loads(html.unescape(said[1]))
    assert said["errors"] == [] and said["asked"] == [] and said["before"] == 0, said
    assert said["stopped"] == ["http://example.invalid/asked.png"], "the page's own line did not stop a request that the test made"
    return said


def flat(words):
    return " ".join(words.split())


def number(x):
    """A line's number as the draft's own cell shows it: two decimals, and a count whole."""
    unit, n = x["unit"], x["number"]
    whole = float(n).is_integer() and not unit.startswith("m")
    return f"{int(n) if whole else Decimal(n).quantize(Decimal('0.01'), ROUND_HALF_UP)} {unit.replace('m2', 'm²')}"


HOUSES = {"whole": lambda: example("whole"), "hard": lambda: example("hard"), "a run": a_run}


@pytest.mark.parametrize("name", HOUSES)
def test_the_page_says_what_the_file_says_and_every_number_is_the_files_own(tmp_path, name):
    file = HOUSES[name]()
    said = opened(tmp_path, file)
    rows, things = said["rows"], {t["id"]: t for t in file["things"]}
    for x in file["lines"]:
        if x["of"]:
            assert number(x) in said["cards"][x["of"]], (x, said["cards"][x["of"]])
        else:
            assert any(r.startswith(flat(x["item"])) and flat(x["text"]) in r and r.endswith(number(x)) for _, r in rows), x
    for t in things.values():
        if t["kind"] == "room" and t["held"] != "thrown out" or t["no_place"]:
            assert t["id"] in {i for i, _ in rows}, t
    tour = " ".join(said["tour"])
    assert all(flat(q["text"]) in tour for q in file["questions"] if q["answer"] is None)
    assert all(f["name"] in said["tour"][0] for f in file["floors"]) and file["job"] in said["title"] and f"Edition {file['edition']['number']}" in said["body"]
    assert ("We have not worked out what is missing" in said["tour"][0]) == (file["gaps"] is None)


def test_a_small_number_is_no_nought_and_a_room_is_found_by_what_a_person_types(tmp_path):
    """0.04 m2 is not "0.0". And a name with an apostrophe or an "and" sign is found; the numbers by which a browser knows those signs find nothing."""
    file = a_run()
    rooms = [t for t in file["things"] if t["kind"] == "room"]
    rooms[0]["name"], rooms[1]["name"] = "Children's room", "Kitchen & dining"
    line = next(x for x in file["lines"] if x["id"] == rooms[0]["main_line"])
    line["number"] = 0.04
    said = opened(tmp_path, file)
    assert "0.04 m²" in said["cards"][rooms[0]["id"]] and any("0.04 m²" in t for t in said["tags"])
    assert {k: v for k, v in said["found"].items()} == {"children's": [rooms[0]["id"]], " KITCHEN & d": [rooms[1]["id"]], "38": [], "39": []}


LONG = "A question with very many words, which names one place after the other of every floor. " * 45


def asked_much():
    """A house with thirty long questions: on each room of the ground floor ten of its own, and twenty on all its rooms."""
    file = a_run()
    rooms = [t for t in file["things"] if t["kind"] == "room" and t["floor"] == "f0"]
    file["questions"] = [{"id": f"Q{n}", "text": f"Number {n}, asked in one line that is a good deal longer than a hundred and twenty letters, so that it would once have been cut off before its end?\n{LONG}", "answer": None, "whole": [] if n <= 10 else [{"floor": "f0", "kind": "room", "text": "the same of each"}]} for n in range(1, 31)]
    for t in file["things"]:
        t["questions"], t["doubts"], t["floor_only"] = [], [], False
    file["questions"].append({"id": "A1", "text": "An answered one.", "answer": "Yes, flat", "whole": []})
    for t in rooms:
        t["sure"], t["questions"] = "in doubt", [q["id"] for q in file["questions"]]
        t["doubts"] = [{"question": f"Q{n}", "text": f"case {n} of this room alone"} for n in range(1, 11)] + [{"question": "A1", "text": "your answer on this room"}]
    rooms[0]["doubts"], rooms[0]["questions"] = [], rooms[0]["questions"][10:-1]
    rooms[0]["floor_only"] = True
    fits(file)
    return file, rooms


def test_a_card_is_short_and_what_is_asked_of_the_whole_floor_is_told_once_there(tmp_path):
    """On the first real house a card had some 3,900 letters, and every thing was in doubt."""
    file, (calm, room, *_) = asked_much()
    said = opened(tmp_path, file)
    assert len(said["cards"][room["id"]]) < 900 and all(LONG[:60] not in x for x in said["cards"].values())
    assert "In doubt. Case 1 of this room alone" in said["cards"][room["id"]] and "And 4 more" in said["cards"][room["id"]] and "20 questions are about the whole floor" in said["cards"][room["id"]]
    assert "In doubt only as its whole floor is." in said["cards"][calm["id"]] and "20 questions are about the whole floor" in said["cards"][calm["id"]] and "No doubt found" not in said["cards"][calm["id"]]
    assert "By your answer: Your answer on this room You said: Yes, flat" in said["cards"][room["id"]] and all(f"Case {n} of this room alone" in said["rest"][room["id"]] for n in (7, 10))
    stop, = (t for t in said["tour"] if "Ground floor: the rooms" in t)
    assert "Asked about the whole floor:" in stop and stop.count("before its end? About the rooms") == 20
    assert not any("Asked about the whole floor:" in t for t in said["tour"] if "First floor: " in t)
    floor = said["wide"]["f0"]
    assert [floor.count(f"Number {n}, asked") for n in (10, 11, 30)] == [0, 1, 1] and floor.count("before its end? About the rooms") == 20 and LONG[:60] not in floor
    assert set(said["asks"]) == {f"Q{n}" for n in range(11, 31)} and all(x.startswith(f"Back to {calm['name']} Question") or x.startswith("Back to Ground floor Question") for x in said["asks"].values()) and all(flat(LONG) in x and "Ground floor, the rooms (the same of each)" in x for x in said["asks"].values())
    assert "Ground floor?" in " ".join(said["tags"]) and "First floor?" not in " ".join(said["tags"])
    marked = {t for t in said["tags"] if t.endswith("?")}
    assert any(room["name"].split(" + ")[0] in t for t in marked) and not any(calm["name"].split(" + ")[0] in t for t in marked)


def test_a_room_in_doubt_with_no_question_to_tell_keeps_its_mark(tmp_path):
    """On a floor that is asked about too: what the floor is asked is not why."""
    file, (room, *_) = asked_much()
    room["floor_only"] = False
    said = opened(tmp_path, file)
    assert "In doubt." in said["cards"][room["id"]] and "only as its whole floor" not in said["cards"][room["id"]]
    assert any(room["name"] in t and t.endswith("?") for t in said["tags"])


WALL_COLOURS = {"new": "#ea8a18", "stands already": "#612c06", "screen": "#2982e9", "not known": "#929292"}


def coloured():
    """On the ground floor one wall is new for its first two metres, then a screen; the others of the floor stand. Of the first floor nobody said a word."""
    file = a_run()
    walls = [t for t in file["things"] if "parts" in t and t["floor"] == "f0"]
    for t in walls:
        t["parts"][0] |= {"state": "stands already", "by": "by your answer"}
    one = next(t for t in walls if t["kind"] == "inside wall" and t["parts"][0]["to"] == 6.0)
    (x0, y0), (x1, _) = one["middle"][0], one["middle"][1]
    assert x0 == x1
    half = one["sizes"][1]["number"] / 2

    def part(a, b, state):
        return {"from": a, "to": b, "state": state, "by": "by your answer", "outline": [[[x0 - half, y0 + a], [x0 + half, y0 + a], [x0 + half, y0 + b], [x0 - half, y0 + b]]]}
    one["parts"] = [part(0, 2.0, "new"), part(2.0, 6.0, "screen")]
    fits(file)
    return file, one


def test_a_wall_has_the_colour_of_what_is_said_of_it_part_by_part_and_its_card_says_it_in_words(tmp_path):
    file, one = coloured()
    said = opened(tmp_path, file)
    ground, first = ({s: near(seen, c) for s, c in WALL_COLOURS.items()} for seen in said["walled"])
    assert ground["new"] > 0 and ground["screen"] > 1.1 * ground["new"] and ground["stands already"] > ground["screen"]
    assert first["not known"] > 4 * ground["not known"] and first["new"] == 0 and first["screen"] == 0          # a line's soft edge is as grey
    assert "New, or there already 0.00 to 2.00 m: new by your answer 2.00 to 6.00 m: screen by your answer" in said["walls"][one["id"]]
    assert all("New, or there already" in x for x in said["walls"].values()) and sum("Not known" in x for x in said["walls"].values()) == 5
    ground, rooms = (next(k for t, k in zip(said["tour"], said["kindsAt"], strict=True) if f"Ground floor: {w}" in t) for w in ("walls and doors", "the rooms"))
    assert ground == "Wall: new Wall: stands already Wall: screen Wall: not known" and "Wall" not in rooms and "Kitchen" in rooms


def test_a_glass_screen_is_drawn_where_it_stands_in_the_screens_blue(tmp_path):
    file = a_run()
    base = {k: None for k in file["things"][0]} | {"floor": "f0", "kind": "glass screen", "held": "not counted", "why": "It is glass.", "sizes": [], "questions": [], "doubts": [], "floor_only": False}
    for k in ("main_line", "parts", "in_wall", "along"):
        base.pop(k, None)
    file["things"].append({**base, "id": "f0-glassS1", "middle": [[5.1, 3.0], [8.0, 3.0]], "at": [6.55, 3.0]})
    fits(file)
    said = opened(tmp_path, file)
    stop = next(n for n, t in enumerate(said["tour"]) if "Ground floor: not counted" in t)
    assert "Glass screen, Ground floor" in said["tour"][stop] and "Glass screen not counted" in " ".join(said["tags"]).replace("Glass screennot", "Glass screen not")
    assert said["blue"] > 20 * opened(tmp_path / "without", a_run())["blue"] + 0.00005


def test_a_house_that_says_nothing_of_new_or_old_keeps_its_two_browns(tmp_path):
    """A whole house in grey would look broken; the card says it all the same."""
    said = opened(tmp_path, a_run())
    assert "Wall:" not in said["kinds"] and all("New, or there already Not known" in x for x in said["walls"].values())
    for seen in said["walled"]:                               # as the browns look from above, in the page's light
        assert near(seen, "#886f5f") > 0.01 and not any(near(seen, WALL_COLOURS[s]) for s in ("new", "screen")) and near(seen, WALL_COLOURS["not known"]) < 0.005


def test_what_is_not_counted_is_one_stop_a_floor_which_counts_it_and_shows_each(tmp_path):
    """On the first real house 25 of the 37 stops were one space each."""
    file = a_run()
    room = next(t for t in file["things"] if t["kind"] == "room" and t["floor"] == "f0")
    for n in range(5):
        file["things"].append({**room, "id": f"f{n // 4}-space{n}", "floor": f"f{n // 4}", "kind": "space", "name": None, "use": None, "main_line": None, "held": "not counted", "sure": None, "outline": None, "at": [1.0 + n, 1.0],
                               "questions": [], "doubts": [], "floor_only": False, "why": f"Reason {n}.", "sizes": [{"what": "area", "number": 2.5 + n, "unit": "m2", "from": "scaled off the drawing"}]})
    fits(file)
    said = opened(tmp_path, file)
    ground, first = (t for t in said["tour"] if ": not counted" in t)
    assert "Ground floor: not counted" in ground and "We saw 4 things here and did not count them." in ground and "First floor: not counted" in first and "We saw one thing here" in first
    assert all(f"area: {2.5 + n:.2f} m². Reason {n}." in (ground if n < 4 else first) for n in range(5))
    assert len(said["tour"]) == len(opened(tmp_path / "without", a_run())["tour"]) + 2


def test_on_a_card_what_a_person_said_and_what_is_still_open_are_told_apart(tmp_path):
    file = a_run()
    room = next(t for t in file["things"] if t["kind"] == "room")
    file["questions"].append({"id": "A1", "text": "Is the ceiling flat?", "answer": "Yes, flat", "whole": []})
    room["sure"], room["floor_only"], room["questions"] = "by your answer", False, [*room["questions"], "A1"]
    room["doubts"] = [room["doubts"][0], {"question": "A1", "text": "the ceiling is taken as flat"}]
    fits(file)
    card = opened(tmp_path, file)["cards"][room["id"]]
    assert "By your answer. The ceiling is taken as flat You said: Yes, flat Still asked: " in card and card.index("Still asked:") < card.lower().index(room["doubts"][0]["text"])


def test_a_question_that_makes_a_room_no_less_sure_is_a_remark_and_no_doubt(tmp_path):
    """"In doubt only as its whole floor is", and under it "a room with no name read", read as a contradiction."""
    file = a_run()
    ground = [t for t in file["things"] if t["kind"] == "room" and t["floor"] == "f0"]
    garage = next(t for t in ground if t["floor_only"])
    garage["questions"] = [*garage["questions"], ground[0]["doubts"][0]["question"]]
    garage["doubts"] = [{"question": ground[0]["doubts"][0]["question"], "text": "a room with no name read"}]
    fits(file)
    said = opened(tmp_path, file)
    assert "In doubt only as its whole floor is. 3 questions are about the whole floor, and so about this too To note: A room with no name read" in said["cards"][garage["id"]]
    assert said["kindsAt"][1].endswith("? In doubt")           # one sign, and the key says what it is


def test_every_question_stands_in_full_in_the_tour_with_all_that_it_is_about(tmp_path):
    file, (calm, *others) = asked_much()
    tour = " ".join(opened(tmp_path, file)["tour"])
    assert tour.count(flat(LONG)) == 30
    of, = (x for x in re.split(r"(?=Number \d+, )", tour) if x.startswith("Number 5, "))
    assert all(f"{x['name']}, Ground floor" in of for x in others) and "case 5 of this room alone" in of and f"{calm['name']}, Ground floor" not in of


def test_a_file_of_the_first_contract_still_opens_with_its_questions_on_the_cards(tmp_path):
    file = a_run()
    for x in (*file["things"], *file["questions"]):
        x.pop("doubts", None), x.pop("whole", None)
    file["contract"] = "1.0"
    fits(file)
    said = opened(tmp_path, file)
    room = next(t for t in file["things"] if t["kind"] == "room")
    first = next(q["text"] for q in file["questions"] if q["id"] == room["questions"][0])
    assert flat(first)[:60] in said["cards"][room["id"]] and "whole floor" not in said["cards"][room["id"]]


def test_the_doors_of_a_floor_are_the_drafts_own_lines_also_one_with_no_wall(tmp_path):
    """One door in a wall, and one that stands with no wall held, two leaves side by side: the draft's lines say 1 and 2, and the page adds up nothing."""
    file = a_run()
    door, line = next(t for t in file["things"] if t["kind"] == "inside door"), next(x for x in file["lines"] if x["item"].startswith("Inside door"))
    file["things"].append({**door, "id": "f0-L1", "kind": "door with no wall held", "name": "D9", "outline": None, "at": [2.0, 2.0], "in_wall": None, "along": None})
    file["lines"].append({**line, "id": "24.9", "text": "single leaf, no wall held", "number": 2, "things": ["f0-L1"]})
    fits(file)
    said = opened(tmp_path, file)
    ground, = (t for t in said["tour"] if "Ground floor: walls and doors" in t)
    assert flat(f"{line['item']}, {line['text']} 1 nr") in ground and flat(f"{line['item']}, single leaf, no wall held 2 nr") in ground
    first, = (t for t in said["tour"] if "First floor: walls and doors" in t)
    assert "No inside door is counted on this floor." in first


def test_a_hole_is_called_a_hole_and_no_other_thing(tmp_path):
    """Counted, as it comes off a floor or a ceiling, and so it has its own tick and its own label; with no hole in the house there is no such tick."""
    file = a_run()
    assert not any("Holes" in x or "Other" in x for x in opened(tmp_path, file)["layers"])
    shutil.rmtree(tmp_path / "page")
    room = next(t for t in file["things"] if t["kind"] == "room" and t["floor"] == "f0")
    for i, kind, name, y in (("f0-H1", "hole in a floor", None, 1.5), ("f0-H2", "hole in a ceiling", "rooflight", 3.0)):
        file["things"].append({**room, "id": i, "kind": kind, "name": name, "use": None, "outline": [[[1.0, y], [2.0, y], [2.0, y + 1], [1.0, y + 1]]], "sizes": [], "main_line": None, "top": None, "questions": []})
    fits(file)
    said = opened(tmp_path, file)
    assert any(x.endswith("Holes in floors and ceilings") for x in said["layers"]) and not any("Other" in x for x in said["layers"])
    assert {"Hole in a floor", "Hole in a ceiling rooflight"} <= set(said["tags"])


def test_a_total_that_lacks_a_floor_is_shown_with_its_own_words_and_never_as_the_whole_house(tmp_path):
    """Among the numbers, and where it has no place to show."""
    file = a_run()
    line = next(x for x in file["lines"] if x["floor"] is None)
    line["text"], line["things"], line["no_place"] = "total of the floors measured, without Loft", [], "None of its parts has a place."
    said = opened(tmp_path, file)
    assert any("without Loft" in r for _, r in said["rows"])
    stop, = (t for t in said["tour"] if t.startswith("We can not show where") or "We can not show where" in t)
    assert "total of the floors measured, without Loft, All floors together" in stop
    assert not any("whole house" in t.lower() for t in (stop, *(r for _, r in said["rows"] if "without Loft" in r)))


def test_a_wall_whose_foot_is_not_known_has_no_height(tmp_path):
    """All walls inside are 2.40 m high but one, whose top is known and its foot is not."""
    file = a_run()
    walls = [t for t in file["things"] if t["kind"] == "inside wall" and t["floor"] == "f0"]
    for w in walls:
        w["foot"], w["top"] = {"m": 0, "from": "the floor"}, {"m": 2.4, "from": "you typed it"}
    said = opened(tmp_path, file)
    assert "Inside walls: 2.40 m high (you typed it)." in " ".join(said["tour"])
    walls[0]["foot"] = None
    shutil.rmtree(tmp_path / "page")
    said = opened(tmp_path, file)
    tour = " ".join(said["tour"])
    assert "Inside walls: some heights are known, some not." in tour and "2.40 m high" not in tour


def test_a_run_leaves_the_page_beside_its_house_and_it_opens(tmp_path):
    """What a person gets: the folder `viewer/` of the run, and `index.html` in it."""
    from tests.test_run_parts import Fake, G, Job, house
    job = Job(tmp_path, Fake({G: house()[G]}))
    job.look()
    _, done = job.doubts()
    assert {p.name for p in PAGE.iterdir()} <= {p.name for p in done.view.parent.iterdir()}
    said = opened(tmp_path / "again", read_file(done.view), done.view.parent)
    assert said["rows"] and "A made-up house" in said["title"]


THREE = "8d4def2c659f7678b0ba2f706e30d13061fb43db8dd4abe7018ea38f17d83e0e"


def test_three_js_is_the_very_file_that_its_recipe_makes_and_has_its_licence():
    """`tools/three/`: version 0.188.0 from the npm registry. Another hash: made anew, and this line with it, or changed by hand, which nobody may."""
    text = (PAGE / "three.js").read_bytes()
    assert hashlib.sha256(text).hexdigest() == THREE and b"three.js 0.188.0" in text[:60] and b"The MIT License" in text[:120]
    names = text.decode("utf-8")[:6000]                       # the file begins with the names it gives on
    used = {n for f in ("draw.js", "page.js") for n in re.findall(r"\bT\.([A-Z]\w+)", (PAGE / f).read_text(encoding="utf-8"))}
    assert not {n for n in used if f"{n}:()=>" not in names}, "the page uses a part of three.js that the file does not hold: make it anew, by tools/three/"


def near(seen, colour):
    """How much of the picture has about this colour, as a share."""
    want = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    return sum(n for c, n in seen["colours"].items() if all(abs(int(v) - w) <= 12 for v, w in zip(c.split(","), want, strict=True))) / seen["of"]


def test_the_house_is_drawn_floor_by_floor_in_its_colours_and_the_drawing_under_it(tmp_path):
    """From above, one floor at a time: each colour has its share of the picture, by the outlines of its rooms. Fade our colours, and the sheet is under them."""
    file = example("whole")
    said, colours = opened(tmp_path, file), {"living": "#ffd665", "kitchen": "#a6e2a4", "sleeping": "#d3c0ff", "wet": "#a3f3fb", "hall": "#fff3c6", "storage": "#c495f1"}
    floors = [f for f in file["floors"] if f["measured"]]
    assert len(said["drawn"]) == len(floors) == 3
    for f, seen in zip(floors, said["drawn"], strict=True):
        rooms = [t for t in file["things"] if t["floor"] == f["id"] and t["kind"] == "room" and t["held"] == "counted"]
        m2 = {use: sum(abs(shoelace_area(ring)) for t in rooms if t["use"] == use for ring in t["outline"]) for use in colours}
        drawn = {use: near(seen["all"], colour) for use, colour in colours.items()}
        scale = sum(m2.values()) / sum(drawn.values())                                         # how large a picture's pixel is, the page's own matter
        off = {use: (round(m2[use], 1), round(drawn[use] * scale, 1)) for use in colours if abs(drawn[use] * scale - m2[use]) > max(1.5, 0.2 * m2[use])}                # a dark edge runs round each room
        assert not off, (f["name"], off)
        assert near(seen["bare"], "#ffffff") > 1.5 * near(seen["all"], "#ffffff")              # our colours faded: the white sheet under them


def test_the_examples_fit_the_contract_and_the_hard_one_fails_where_it_should():
    import jsonschema

    from tests.test_viewer_scene import SCHEMA
    fits(example("whole"))
    bad = list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(example("hard")))
    assert len(bad) == 2                                      # a thing on no floor, and a use that the contract does not know


HOSTILE = ("<script>window.ran=1</script>", "<img src=x onerror=\"window.ran=1\">", "\" onmouseover=\"window.ran=1\" x=\"", "' onmouseover='window.ran=1' x='", "&lt;u&gt;WC&lt;/u&gt;", "WC & <u>bath</u>", "`${window.ran=1}`")


@pytest.mark.parametrize("words", HOSTILE)
def test_a_name_that_looks_like_a_page_is_shown_as_it_stands_and_runs_nothing(tmp_path, words):
    """As a room, as the kind of a door, as the job, in a question, and as a name of a field."""
    file = a_run()
    room, door = (next(t for t in file["things"] if t["kind"] == k) for k in ("room", "inside door"))
    room["name"], door["kind"], file["job"], file[words] = words, words, words, words
    next(x for x in file["lines"] if x["of"] == room["id"])["text"] = words
    file["questions"][0]["text"] = words
    said = opened(tmp_path, file)
    shown = flat(words)
    assert shown in said["cards"][room["id"]] and any(shown in r for _, r in said["rows"]) and shown in " ".join(said["tour"]) and shown in flat(said["title"])
    assert any(shown in flat(t) for t in said["tags"])
    assert said["key"] == "&#60;u&#62;&#34;"                  # no name is a key today; the door is shut for one all the same
    assert not said["ran"] and said["tagsMade"] == [] and None not in said["scripts"]


@pytest.mark.parametrize("picture", ["javascript:window.ran=1", "http://example.invalid/plan.png", "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=", "data:image/png;base64,AA\" onerror=\"window.ran=1", 7])
def test_a_picture_that_is_no_png_inside_the_file_is_not_shown(tmp_path, picture):
    file = deepcopy(example("whole"))
    file["floors"][0]["drawing"]["picture"] = picture
    said = opened(tmp_path, file)
    assert not said["ran"] and len(said["shown"]) == 3 and str(picture) not in said["shown"] and all(x.startswith("data:image/png;base64,") for x in said["shown"])


def test_no_browser_is_red_and_says_what_to_do(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(AssertionError, match="No browser on this machine"):
        browser()


@pytest.mark.parametrize(("change", "words"), [
    ({"contract": "2.0"}, "newer version of the tool"), ({"contract": None}, "not a house that this page can read"), ({"things": None}, "not a house that this page can read"), (None, "No house to show"),
])
def test_a_newer_contract_a_file_that_is_none_and_no_file_are_told_and_nothing_is_drawn(tmp_path, change, words):
    said = opened(tmp_path, None if change is None else {**a_run(), **change})
    assert words in said["body"] and "rows" not in said and "Kitchen" not in said["body"]
