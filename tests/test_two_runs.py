"""W1.536: two kept runs of a house on one page (evals/two_runs.py; design: architecture/design/evals.md, "Two kept runs"). No network: `aws` is the stand-in of
tests/test_keep.py. Every size, name and hash is invented."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

from evals import keep, s3paths
from evals import two_runs as two
from tests.test_keep import AWS

G, AAA, BBB = "Ground floor", "a" * 8, "b" * 8
MADE = {"python": "3.12.1", "pymupdf": "1.2", "mupdf": "1.3"}


class Store:
    def __init__(self, home: Path, monkeypatch):
        (home / "aws").mkdir()
        (at := home / "aws" / "aws").write_text(AWS.format(python=sys.executable, at=str(home / "aws"), bucket=s3paths.BUCKET))
        at.chmod(0o755)
        monkeypatch.setattr(s3paths, "AWS", str(at))
        self.at = home / "aws" / "s3" / s3paths.PREFIXES["runs"]

    def put(self, folder: str, files: dict[str, object], house="P-901") -> Path:
        for k, v in files.items():
            (to := self.at / house / folder / k).parent.mkdir(parents=True, exist_ok=True)
            to.write_text(v if isinstance(v, str) else json.dumps(v))
        return self.at / house / folder


@pytest.fixture
def store(tmp_path, monkeypatch):
    return Store(tmp_path, monkeypatch)


def rooms(*wide, storey=G):
    """Rooms of 4 m deep in a row, 0.1 m apart, each this wide."""
    out, x = {}, 0.0
    for n, w in enumerate(wide, 1):
        out[f"R{n}"] = {"storey": storey, "name": f"Secret room {n}", "loops": [[[x, 0], [x + w, 0], [x + w, 4], [x, 4]]], "clear": True, "eye": False, "listed": True}
        x += w + 0.1
    return out


def lines(of):
    def line(i, r, item):
        w = r["loops"][0][1][0] - r["loops"][0][0][0]
        return {"storey": r["storey"], "what": r["name"], "item": item, "elements": [i], "quantity": round(w * 4, 3), "asked": [], "status": "readings agree"}
    each = [line(i, r, item) for i, r in of.items() for item in ("Floor area", "Ceiling area")]
    return [*each, {"storey": G, "what": "All rooms listed", "item": "Floor area", "elements": [], "quantity": 0, "asked": ["stairs"], "status": "readings agree"}]


def house(of, mark="m1", scale=50.0, page=1, answer="wall", says=None, gate1=None, floor=G):
    """The files of a run of one floor, as `run.py` leaves them."""
    s = floor.lower().replace(" ", "-")
    return {"gate1/answer.json": {"shown": "x", "answered": "y", "pauses": [], "floors": [{"name": floor, "file": "plan.pdf", "page": page, "box_mm": [1, 2, 3, 4], **(gate1 or {})}]},
            f"gate2/{s}-{mark}/question.json": {"floor": floor, "scale": scale}, f"gate2/{s}-{mark}/answer.json": {"shown": "x", "answered": "z", "pauses": [], **(says or {"says": "yes"})},
            f"floors/{s}/{mark}/steps.json": {"scale": scale, "how": "", "done": [], "failed": ""}, f"floors/{s}/{mark}/config.json": {"storey": floor},
            f"floors/{s}/{mark}/run/trace_raw.json": {"result": answer}, "list/list.json": {"lines": lines(of), "rooms": of, "not_measured": []}}


def sha(x) -> str:
    return hashlib.sha256((x if isinstance(x, str) else json.dumps(x)).encode()).hexdigest()


def record(**more):
    return {"state": "finished", "code": {"commit": AAA, "committed": True}, "made_with": MADE, "claude": "9.9.9", "effort": {"CLAUDE_EFFORT": "high"}, "prompts": {"a.v1.md": "1"},
            "ai": {"answers": {"x_raw.json": "claude-x-1"}}, "drawings": [{"file": "plan.pdf", "sha256": "d1", "pages": 2}], **more}


def kept(store, folder, files, hashes=(), **more):
    """As `evals.keep` leaves one."""
    return store.put(folder, {"begun.json": {}, **{f"run/{k}": v for k, v in files.items()}, "record-finished.json": record(**more),
                              "files.json": {**{k: {"sha256": sha(v), "bytes": 1, "kept": True} for k, v in files.items()}, **{k: {"sha256": v, "bytes": 1, "kept": False} for k, v in dict(hashes).items()}}})


def by_hand(store, folder, files, readme=f"Code: {AAA}, clean.", sums=()):
    return store.put(folder, {"README.md": readme, **files, "SHA256SUMS": "".join(f"{sha(v)}  ./{k}\n" for k, v in files.items()),
                              "pictures-and-drawings.sha256": "".join(f"{v}  {k}\n" for k, v in dict(sums).items())})


OLD, NEW = f"2026-05-01-100000-{AAA}-reading-1", f"2026-05-02-100000-{BBB}-reading-1"


def laid(capsys, *which, ends=0):
    assert two.main(list(which) or [f"P-901={OLD},{NEW}"]) == ends
    return capsys.readouterr().out


def first(said, of="P-901"):
    """The first line on a pair."""
    return said.split(f"## {of}\n\n", 1)[1].split("\n")[0]


def test_a_room_lost_won_and_moved_is_named_and_the_same_answers_say_it_is_our_code(store, capsys):
    kept(store, OLD, house(rooms(3, 4)))
    kept(store, NEW, house(rooms(3, 4.5, 2)))
    said = laid(capsys)
    assert first(said) == "The same AI answers through two versions: what moved is our code's doing."
    assert "| P-901 | Ground floor | R2 | R2 | 16.00 | 18.00 | moved: outline 16.00 to 18.00 m2" in said and "| P-901 | Ground floor | - | R3 | 0.00 | 8.00 | moved: new |" in said
    assert said.startswith("1 of 1 pairs of kept runs compared: 1 rooms the same, 2 moved, 0 not comparable.")
    said = laid(capsys, f"P-901={NEW},{OLD}")
    assert "| R3 | - | 8.00 | 0.00 | moved: gone |" in said
    assert "Secret" not in said and "plan.pdf" not in said


def test_other_answers_are_two_readings_and_the_page_says_it_may_be_luck(store, capsys):
    kept(store, OLD, house(rooms(3)))
    kept(store, NEW, house(rooms(3.5), answer="no wall"))
    assert first(laid(capsys)) == "Two readings, each with its own answers of the AI: what moved may be the AI's luck."


def test_one_run_beside_itself_moves_nothing(store, capsys):
    kept(store, OLD, house(rooms(3, 4)))
    said = laid(capsys, f"P-901={OLD},{OLD}")
    assert "2 rooms the same, 0 moved, 0 not comparable" in said and "No room moved." in said and "Of these nothing moved." in said
    assert first(said) == "The same AI answers through one version twice: nothing should have moved."


@pytest.mark.parametrize("files, more, says", [
    ({"says": {"says": "yes", "spaces": {"5.0 m2": {"floor": 2}}}}, {}, "another thing was said at stop 2"),
    ({"gate1": {"scale": 50}}, {}, "another thing was said at stop 1"),
    ({}, {"made_with": {**MADE, "pymupdf": "1.9"}}, "another version of Python or of the PDF library"),
    ({}, {"made_with": None}, "the versions of Python and of the PDF library are not told of both")])
def test_our_code_is_not_blamed_where_something_else_differs(store, capsys, files, more, says):
    kept(store, OLD, house(rooms(3)))
    kept(store, NEW, house(rooms(3.5), **files), **more)
    assert first(laid(capsys)) == f"The same AI answers, but not the code alone differs; {says}."


def doubt(n, question, choice, *places):
    return {f"gate3/0{n}/question.json": {"question": question, "places": list(places), "text": "x"}, f"gate3/0{n}/answer.json": {"shown": str(n), **choice}}


def job(says, found="new"):
    return {"job/k/question.json": {"found": {"kind": found}}, "job/k/answer.json": says}


@pytest.mark.parametrize("was, now, says", [
    ({}, doubt(1, "status", {"choice": "new"}, "R1"), "another thing was said at stop 3"),
    # the two answers the other way round; and one choice for two places, or for one of them
    ({**doubt(1, "q1", {"choice": "new"}, "R1"), **doubt(2, "q2", {"choice": "old"}, "R1")}, {**doubt(1, "q1", {"choice": "old"}, "R1"), **doubt(2, "q2", {"choice": "new"}, "R1")}, "another thing was said at stop 3"),
    ({**doubt(1, "q1", {"choice": "new"}, "R1"), **doubt(2, "q2", {"choice": "new"}, "R1")}, doubt(1, "q1", {"choice": "new"}, "R1"), "another thing was said at stop 3"),
    (doubt(1, "q1", {"choice": "new", "m2": {"R1": 2}}, "R1"), doubt(1, "q1", {"choice": "new", "m2": {"R1": 3}}, "R1"), "another thing was said at stop 3"),
    ({}, job({"says": "put right", "kind": "new"}), "another thing was said of what the job is"),
    (job({"says": "yes"}, "new"), job({"says": "yes"}, "altered"), "another thing was said of what the job is"),
    # the question is not there: nobody knows what was answered
    ({"gate3/01/answer.json": {"choice": "new"}}, {"gate3/01/answer.json": {"choice": "new"}}, "what was said at stop 3 is not told"),
    (job({"says": "yes"}), {"job/k/answer.json": {"says": "yes"}}, "what was said of what the job is is not told")])
def test_an_answer_goes_by_the_question_it_was_given_to(store, capsys, was, now, says):
    kept(store, OLD, {**house(rooms(3)), **was})
    kept(store, NEW, {**house(rooms(3.5)), **now})
    assert first(laid(capsys)) == f"The same AI answers, but not the code alone differs; {says}."


def test_the_same_answers_asked_in_another_order_or_place_by_place_are_the_same(store, capsys):
    kept(store, OLD, {**house(rooms(3)), **doubt(1, "q1", {"choice": "new"}, "R1", "R2"), **doubt(2, "q2", {"choice": "old"}, "R1")})
    kept(store, NEW, {**house(rooms(3)), **doubt(1, "q2", {"choice": "old"}, "R1"), **doubt(2, "q1", {"places": {"R2": "new", "R1": "new"}}, "R1", "R2")})
    assert "what moved is our code's doing" in first(laid(capsys))


def test_an_answer_on_the_job_that_was_left_out_of_the_copy_is_not_told(store, capsys):
    """Code from before the papers' words were taken out: the hash of the answer is kept, and not the answer."""
    kept(store, OLD, house(rooms(3)), {"job/k/answer.json": "h"})
    kept(store, NEW, house(rooms(3)))
    assert "what was said of what the job is is not told" in first(laid(capsys))


def test_code_beside_the_commit_is_compared_with_a_warning_on_the_first_line(store, capsys):
    kept(store, OLD, house(rooms(3)), code={"committed": False})
    kept(store, NEW, house(rooms(3)))
    said = laid(capsys)
    assert "not a version of ours alone: code stood beside the commit of the older run" in first(said) and "1 rooms the same" in said


# ---- the page ----------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("new, more, why", [
    ({"page": 2}, {}, "Read off page 1 before, and page 2 now."),
    ({}, {"drawings": [{"file": "plan.pdf", "sha256": "d2", "pages": 2}]}, "Read off another drawing."),
    ({"scale": 100.0}, {}, "Its scale was 1:50, and is 1:100.")])
def test_a_floor_off_another_page_or_at_another_scale_is_not_compared_and_loses_no_room(store, capsys, new, more, why):
    kept(store, OLD, house(rooms(3, 4)))
    kept(store, NEW, house(rooms(6, 8), mark="m2", **new), **more)
    said = laid(capsys, ends=1)
    assert f"- Not comparable: Ground floor, and with it what is said of the whole house. {why}" in said
    assert "0 of 1 pairs" in said and "gone" not in said and "moved:" not in said


def test_another_page_is_the_same_one_where_its_own_file_is_the_same(store, capsys):
    """The papers came again with a page more in front: the hash of the page itself proves it."""
    kept(store, OLD, house(rooms(3)), {"floors/ground-floor/m1/plan.pdf": "p1"})
    kept(store, NEW, house(rooms(3), mark="m2", page=2), {"floors/ground-floor/m2/plan.pdf": "p1"})
    assert "1 rooms the same" in laid(capsys)


def test_with_no_hash_of_the_page_it_is_compared_and_said_not_to_be_proved(store, capsys):
    kept(store, OLD, house(rooms(3)), drawings="not told")
    kept(store, NEW, house(rooms(3), mark="m2"))
    said = laid(capsys)
    assert "not proved that both read the same page" in first(said) and "1 rooms the same" in said


def test_with_no_hash_and_another_file_name_it_is_not_compared_and_no_name_is_printed(store, capsys):
    files = house(rooms(4), mark="m2", gate1={"file": "12 Made-up Road.pdf"})
    kept(store, OLD, house(rooms(3)), drawings="not told")
    kept(store, NEW, files, drawings="not told")
    said = laid(capsys, ends=1)
    assert "Read off a file of another name, and no hash tells whether it is the same drawing." in said and "Made-up" not in said and "plan.pdf" not in said and "moved:" not in said


def test_with_equal_hashes_the_name_of_the_file_does_not_matter(store, capsys):
    kept(store, OLD, house(rooms(3)))
    kept(store, NEW, house(rooms(3), mark="m2", gate1={"file": "again.pdf"}), drawings=[{"file": "again.pdf", "sha256": "d1", "pages": 2}])
    assert "1 rooms the same" in (said := laid(capsys)) and "proved" not in said


def test_another_picture_of_the_same_page_is_a_difference_and_no_reason_to_refuse(store, capsys):
    at = "floors/ground-floor/m1/run/plan.png"
    kept(store, OLD, house(rooms(3)), {at: "x1"})
    kept(store, NEW, house(rooms(3)), {at: "x2"})
    said = laid(capsys)
    assert "| Pictures our code made | 1 | 1; 1 of the 1 in both are other ones |" in said and "1 rooms the same" in said and "proved" not in said


def test_a_floor_in_one_run_alone_is_told_and_its_rooms_are_not_lost(store, capsys):
    two_floors = house(rooms(3))
    other = house({}, floor="First floor")
    two_floors |= {k: v for k, v in other.items() if k.startswith(("floors/", "gate2/"))}
    two_floors["gate1/answer.json"] = {"floors": [*two_floors["gate1/answer.json"]["floors"], *other["gate1/answer.json"]["floors"]]}
    two_floors["list/list.json"] = {"lines": lines(rooms(3)), "rooms": {**rooms(3), "R9": {**rooms(3)["R1"], "storey": "First floor"}}, "not_measured": []}
    kept(store, OLD, two_floors)
    kept(store, NEW, house(rooms(3)))
    said = laid(capsys)
    assert "- Not comparable: First floor, and with it what is said of the whole house. It is in the older run alone." in said and "gone" not in said and "1 rooms the same" in said


# ---- what cannot be read -----------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change, why", [
    (lambda f: f.pop("list/list.json"), "has no list"),
    (lambda f: f["list/list.json"].pop("not_measured"), "in a form this tool does not know"),
    (lambda f: f["list/list.json"]["rooms"]["R1"].pop("clear"), "in a form this tool does not know"),
    (lambda f: f["list/list.json"]["rooms"]["R1"].update(loops=[]), "1 rooms of .* have no outline")])
def test_a_run_whose_rooms_cannot_be_read_is_not_compared_and_says_why(store, capsys, change, why):
    change(files := json.loads(json.dumps(house(rooms(3)))))
    kept(store, OLD, files)
    kept(store, NEW, house(rooms(3)))
    said = laid(capsys, ends=1)
    assert re.search(f"Not compared: .*{why}", said) and "0 of 1 pairs" in said and "moved:" not in said


def test_a_file_that_is_not_the_one_that_was_kept_stops_the_pair(store, capsys):
    at = kept(store, OLD, house(rooms(3)))
    kept(store, NEW, house(rooms(3)))
    (at / "run" / "list" / "list.json").write_text(json.dumps({"lines": [], "rooms": {}, "not_measured": []}))
    assert "1 files of" in (said := laid(capsys, ends=1)) and "by their hash" in said


def test_a_shut_house_and_a_run_that_is_not_there_are_refused(store):
    kept(store, OLD, house(rooms(3)))
    for which in (["P-002=x,y"], [AAA, BBB, "--house", "F-003"]):
        with pytest.raises(SystemExit, match="shut ones"):
            two.main(which)
    with pytest.raises(SystemExit, match="holds no run"):
        two.main([f"P-901={OLD},{NEW}"])


def test_a_shut_house_in_the_storage_is_not_opened_by_two_versions(store, capsys):
    for folder in (OLD, NEW):
        store.put(folder, {f"list/{k}": v for k, v in {"list.json": "{}"}.items()}, house="P-002")
        kept(store, folder, house(rooms(3)))
    assert "P-002" not in laid(capsys, AAA, BBB)


# ---- those kept by hand, and replays -----------------------------------------------------------------------------------------------------------------

def test_one_kept_by_hand_is_read_as_it_lies(store, capsys):
    by_hand(store, f"2026-12-31-1936-{AAA}-reading-1-for-a-trial", house(rooms(3, 4)))
    kept(store, NEW, house(rooms(3)))
    said = laid(capsys, AAA, BBB)
    assert "| R2 | - | 16.00 | 0.00 | moved: gone |" in said and "are not told of both" in first(said) and "code stood" not in first(said)


@pytest.mark.parametrize("readme, says", [(f"Code: {AAA}, with changes beside it", "code stood beside the commit of the older run"), ("By hand.", "whether code stood beside the commit of the older run is not told")])
def test_of_one_kept_by_hand_the_readme_says_whether_its_code_was_committed(store, capsys, readme, says):
    by_hand(store, OLD, house(rooms(3)), readme)
    kept(store, NEW, house(rooms(3)))
    assert says in first(laid(capsys))


def test_two_replays_kept_by_hand_go_by_the_reading_they_name(store, capsys):
    """Such a one holds no answer of the AI, nor what it asked the stand-in."""
    some = {k: v for k, v in house(rooms(3)).items() if "_raw" not in k}
    for when, v in ((1, AAA), (2, BBB)):
        by_hand(store, f"2026-12-31-120{when}-{v}-replay-of-a-trial-P-901_r1", some, readme=f"Code: {v}, clean")
    said = first(laid(capsys, AAA, BBB))
    assert said.startswith("The same AI answers") and "told apart by the folders' names alone" in said and "never asked about is not told of the older run" in said


def replayed(store, folder, of, **calls):
    at = "new cccccccc"
    rows = {"fault": "", "answers": "", "seconds": 3, "floors": {"ground-floor": {"unsaid": 0, "asked": ""}}}
    files = {f"{at}/run/{k}": v for k, v in of.items() if "_raw" not in k}
    return kept(store, folder, {**files, f"{at}/rows.json": {**rows, **calls.get("rows", {})}, f"{at}/calls.json": calls.get("calls", {}), "first/rows.json": {**rows, **calls.get("first", {})}})


def test_a_replay_that_broke_off_is_not_compared_and_one_whose_answers_do_not_fit_says_so(store, capsys):
    a, b = f"2026-05-03-100000-{AAA}-replay-of-x", f"2026-05-03-100000-{BBB}-replay-of-x"
    replayed(store, a, house(rooms(3)))
    replayed(store, b, house(rooms(3)), rows={"fault": "the run itself broke off"})
    assert "the run itself broke off" in laid(capsys, AAA, BBB, ends=1)
    c = f"2026-05-04-100000-{BBB}-replay-of-x"
    replayed(store, c, house(rooms(3)), first={"floors": {"ground-floor": {"unsaid": 0, "asked": "trace_raw"}}})
    assert "a call failed in the version its answers were given to" in laid(capsys, AAA, BBB)


def test_what_the_ai_was_never_shown_makes_its_room_not_comparable(store, capsys):
    a, b = f"2026-05-03-100000-{AAA}-replay-of-x", f"2026-05-03-100000-{BBB}-replay-of-x"
    replayed(store, a, house(rooms(3, 4)))
    replayed(store, b, house(rooms(3, 4.5)), calls={"k": {"floor": "ground-floor", "call": "run/trace_raw", "failed": False, "never_shown": ["H1"], "items": {"H1": {"points": [[6, 1], [6, 2]]}}}})
    said = laid(capsys, AAA, BBB)
    assert "1 rooms the same, 0 moved, 1 not comparable" in said


# ---- which goes beside which -------------------------------------------------------------------------------------------------------------------------

def test_the_same_answers_go_first_else_one_beside_one_and_two_beside_two():
    f = ["record-finished.json", "begun.json"]
    r1, r2, s1, s2 = (f"2026-05-0{d}-100000-{v}-reading-{n}" for d, v, n in ((1, AAA, 1), (1, AAA, 2), (2, BBB, 1), (2, BBB, 2)))
    assert two.pairs(dict.fromkeys((r1, r2, s1, s2), f), AAA, BBB) == ([(r1, s1), (r2, s2)], [])
    of = f"2026-05-03-100000-{BBB}-replay-of-{r1}"
    assert two.pairs(dict.fromkeys((r1, r2, s1, of), f), AAA, BBB) == ([(r1, of)], [r2, s1])
    later = f"2026-05-01-110000-{AAA}-reading-1"                               # a run started again: the last one finished holds it whole
    assert two.pairs({**dict.fromkeys((r1, later, s1), f), r2: ["begun.json", "record-waiting.json"]}, AAA, BBB) == ([(later, s1)], [r1])


def test_a_house_with_no_run_of_todays_version_says_how_to_make_one(store, capsys):
    kept(store, OLD, house(rooms(3)))
    said = laid(capsys, AAA, BBB, ends=1)
    assert f"- P-901: no finished run of {BBB} is kept." in said and "evals.keep replay P-901=" in said


def test_no_storage_is_said(store, tmp_path):
    (tmp_path / "aws" / "down").write_text("all")
    with pytest.raises(SystemExit, match="did not answer"):
        two.main([AAA, BBB])


def test_what_is_needed_is_fetched_and_no_more(store, capsys, tmp_path):
    kept(store, OLD, {**house(rooms(3)), "floors/ground-floor/m1/run/words.json": {}, "draft/P-901.xlsx": "x", "floors/ground-floor/m1/log 01.txt": "x"})
    kept(store, NEW, house(rooms(3)))
    laid(capsys)
    got = [x for x in map(json.loads, (tmp_path / "aws" / "asked.jsonl").read_text().splitlines()) if x[1] == "get-object"]
    assert got and not [x for x in got if "words.json" in str(x) or "xlsx" in str(x) or "log 01" in str(x)]


# ---- the run command and the replay themselves, on a drawn house -------------------------------------------------------------------------------------

FAULT = """
got = read(args[0])
(west, _), (east, _) = sorted(got["rooms"].items(), key=lambda x: x[1]["loops"][0][0][0])
next(x for x in got["lines"] if x["item"] == "Floor area" and x["elements"] == [west])["quantity"] -= 0.3
got["rooms"]["R9"] = {**got["rooms"].pop(east), "loops": [[[50, 0], [54, 0], [54, 5], [50, 5]]]}
got["lines"] = [x for x in got["lines"] if x["item"] != "Inside door"]
write(args[0], got)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="a replay does not run on Windows")
def test_two_kept_replays_say_the_same_as_the_replay_that_plays_both(store, tmp_path, monkeypatch, capfd):
    """One reading, kept; played by our code and by a copy with a fault in it, each kept: the page has the very rows that `evals.replay` prints of the two."""
    pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    import shutil
    import subprocess

    from tests.planted import LIST, plant
    from tests.run_house import Job
    monkeypatch.setattr(keep, "_claude", lambda: "9.9.9")
    (tmp_path / "made").mkdir()
    job = Job(tmp_path / "made")
    for k in ("PATH", "TMPDIR", "RUN_HOUSE_AI"):
        monkeypatch.setenv(k, job.env[k])
    job.sheets()
    job.go()
    job.yes()
    assert keep.main(["run", str(job.home / "in"), str(job.run), "--house", "P-901", "--answered-by", "test", "--no-answer"]) == 0
    planted = tmp_path / "planted"
    for part in ("bim", "proto", "takeoff"):
        shutil.copytree(keep.ROOT / part, planted / part, ignore=shutil.ignore_patterns("__pycache__"))
    plant(planted, [(LIST, "after", FAULT)])
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--no-verify", "-m", "x"]):
        subprocess.run(["git", *c], cwd=planted, check=True, capture_output=True)
    ours = ["--against", str(keep.ROOT), "--baseline", str(keep.ROOT)]
    assert keep.main(["replay", f"P-901={job.run}", "--out", str(tmp_path / "one"), "--new", str(keep.ROOT), *ours]) == 0
    capfd.readouterr()
    assert keep.main(["replay", f"P-901={job.run}", "--out", str(tmp_path / "two"), "--new", str(planted), *ours]) == 1
    of_replay = capfd.readouterr().out.split("**")[2]
    reading, one, other = sorted((p.name for p in (store.at / "P-901").iterdir()), key=lambda x: ("replay" in x, x))

    def rows(text):
        return [x for x in text.splitlines() if re.match(r"\| (P-901 \| (?!.*\d \| \d+ \| \d+ \| \d+ \| \d+)|outside|inside|doubts|not measured)", x)]
    said = laid(capfd, f"P-901={one},{other}")
    assert rows(said.split("**")[2]) == rows(of_replay) and "moved: gone" in said and "| inside doors | 1 | 0 | moved: 1 less |" in said, (said, of_replay)
    assert first(said).startswith("The same AI answers through two versions: what moved is our code's doing")
    said = laid(capfd, f"P-901={reading},{one}")                               # a reading, and our own code on its answers
    assert "No room moved." in said and "proved" not in said and first(said).startswith("The same AI answers, but not the code alone differs; another thing was said of what the job is")
