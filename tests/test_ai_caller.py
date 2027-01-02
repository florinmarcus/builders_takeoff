"""W1.514: one place starts the AI, it waits when the AI is busy, and a run says its minutes and its questions (design: architecture/design/model-calls.md, "The one caller")."""
import ast
import json
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai import caller, slots
from bim import faults
from bim.reader.floor import ask as a
from bim.reader.floor import asked
from bim.run import run as runner
from bim.run import worked
from bim.run.clock import Clock

ROOT = Path(__file__).resolve().parents[1]
BUSY = {"is_error": True, "result": "API Error: 529 overloaded"}


def good(text='{"ok": 1}'):
    return {"result": text, "modelUsage": {a.AI: {}}}


@pytest.fixture
def says(monkeypatch):
    """The AI, saying these in turn; what it was asked."""
    monkeypatch.setenv(slots.ENV_WAITS, "0.01,0.02")

    def of(*answers):
        left, seen = list(answers), []

        def run(cmd, **how):
            if cmd == ["claude", "--version"]:                # of the program: no question
                return subprocess.CompletedProcess(cmd, 0, "9.9.9 (Claude Code)\n", "")
            seen.append((cmd, how))
            return subprocess.CompletedProcess(cmd, int(bool(left[0].get("is_error"))), json.dumps(left.pop(0)), "")
        monkeypatch.setattr(slots.subprocess, "run", run)
        return seen
    return of


def imports(p):
    return {n for x in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) for n in (
        [x.module or ""] if isinstance(x, ast.ImportFrom) else [y.name for y in x.names] if isinstance(x, ast.Import) else [])}


def test_the_bim_model_the_lists_and_the_draft_have_no_way_to_the_ai_and_the_caller_knows_no_drawing():
    """Principle 3. Only the reader and the run may import `ai/`, and `ai/` nothing of `bim/`."""
    def those(folder, of):
        return {p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob("*.py") if any(n.split(".")[0] == of for n in imports(p))}
    assert those("bim", "ai") == {"bim/reader/floor/ask.py"} and those("ai", "bim") == set()
    asks = ("bim.reader.floor.ask", "bim.reader.floor", "bim.run.ask_job")
    assert not [p for of in ("bimmodel", "joblist", "draft") for p in (ROOT / "bim" / of).rglob("*.py") if imports(p) & set(asks)]


def test_the_command_is_the_one_that_a_reading_has_always_given(tmp_path, says):
    seen = says(good())
    assert caller.call(tmp_path, "the question", "a version").printed
    (cmd, how), = seen
    assert cmd == ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", "Read",
                   "--no-session-persistence", "--model", "a version", "--output-format", "json", "the question"]
    assert how["stdin"] == subprocess.DEVNULL and "input" not in how and how["cwd"] == tmp_path and how["timeout"] == 1700


def test_a_question_on_standard_input_goes_there_as_before(says):
    seen = says(good())
    slots.run(["claude"], "the question", 9)
    assert seen[0][0] == ["claude"] and seen[0][1]["input"] == "the question" and "stdin" not in seen[0][1]


def test_when_the_ai_is_busy_the_same_is_asked_again_and_it_is_no_second_try(tmp_path, says, capsys):
    seen = says(BUSY, BUSY, good())
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md") == {"ok": 1}
    assert len(seen) == 3 and {c[-1] for c, _ in seen} == {"p"} and "asked twice" not in capsys.readouterr().out
    x, = asked.questions(tmp_path)
    assert (x["waited"], x["waited_seconds"], x["second"], x["how"]) == (2, pytest.approx(0.03), False, asked.GOOD) and not list(tmp_path.glob("*refused*"))


def test_busy_to_the_end_stops_the_step_with_that_reason_and_it_goes_on_later(tmp_path, says):
    seen = says(BUSY, BUSY, BUSY)
    with pytest.raises(faults.Refused) as e:
        a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md")
    assert str(e.value) == "trace: the AI was busy for about 1 minute. The same start may well do later" and "refused" not in str(e.value) and len(seen) == 3
    assert [x["how"] for x in asked.questions(tmp_path)] == [asked.BUSY] and not (tmp_path / "trace.json").exists()
    says(good())
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md") == {"ok": 1}


def test_busy_at_the_second_try_is_busy_too(tmp_path, says):
    says(good('{"no": 1}'), BUSY, BUSY, BUSY)
    with pytest.raises(faults.Refused, match="busy"):
        a.ask(tmp_path, "p", a.AI, "trace", a.lacks("ok"), "a.v1.md")
    assert [(x["how"], x["second"]) for x in asked.questions(tmp_path)] == [(asked.REFUSED, False), (asked.BUSY, True)]


# ---- the program that carries the question (W1.548) -----------------------------------------------------------------------------------------------

USES = {"inputTokens": 2, "outputTokens": 400, "cacheReadInputTokens": 649, "cacheCreationInputTokens": 2921, "costUSD": 0.1}


def test_the_record_of_an_answer_says_which_program_carried_it_and_how_much_went_in(tmp_path, says):
    says({"result": '{"ok": 1}', "modelUsage": {a.AI: USES}})
    a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md")
    x, = asked.questions(tmp_path)
    assert (x["program"], x["tokens_in"]) == ("9.9.9", 3572) and "0.1" not in (tmp_path / asked.NAME).read_text()


@pytest.mark.parametrize("uses", [{}, {"inputTokens": 2}, {**USES, "inputTokens": "many"}, None])
def test_an_answer_that_does_not_say_how_much_went_in_is_as_good_and_the_record_says_not_told(tmp_path, says, uses):
    says({"result": '{"ok": 1}', "modelUsage": {a.AI: uses}})
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md") == {"ok": 1}
    assert asked.questions(tmp_path)[0]["tokens_in"] == asked.NOT_TOLD


@pytest.mark.parametrize("fault", ["ended", "words", "late", "missing", "letters"])
def test_a_program_that_does_not_say_its_version_stops_nothing(tmp_path, monkeypatch, fault):
    def run(cmd, **_):
        if cmd != ["claude", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, json.dumps(good()), "")
        if fault in ("late", "missing", "letters"):
            raise {"late": subprocess.TimeoutExpired(cmd, 1), "missing": FileNotFoundError(), "letters": UnicodeDecodeError("utf-8", b"x", 0, 1, "")}[fault]
        return subprocess.CompletedProcess(cmd, int(fault == "ended"), "9.9.9" if fault == "ended" else "who knows", "")
    monkeypatch.setattr(slots.subprocess, "run", run)
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md") == {"ok": 1}
    assert asked.questions(tmp_path)[0]["program"] == asked.NOT_TOLD


def test_after_a_wait_the_program_is_the_one_that_was_there_then(tmp_path, monkeypatch):
    """Four minutes are enough for it to change itself."""
    monkeypatch.setenv(slots.ENV_WAITS, "0.01")
    programs, out = ["1.0.0", "1.0.1"], [BUSY, good()]
    monkeypatch.setattr(slots.subprocess, "run", lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, programs.pop(0) if cmd[-1] == "--version" else json.dumps(out.pop(0)), ""))
    assert caller.call(tmp_path, "p", a.AI).program == "1.0.1"


def test_a_program_that_changed_while_the_question_stood_in_line_for_a_slot_is_the_new_one(tmp_path, monkeypatch):
    monkeypatch.setenv(slots.ENV_N, "1")
    monkeypatch.setenv(slots.ENV_DIR, str(tmp_path / "slots"))
    now = ["1.0.0"]
    monkeypatch.setattr(slots.subprocess, "run", lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, now[0] if cmd[-1] == "--version" else json.dumps(good()), ""))
    got = []
    t = threading.Thread(target=lambda: got.append(caller.call(tmp_path, "p", a.AI)))
    with slots.slot():
        t.start()
        time.sleep(0.3)
        now[0] = "1.0.1"
    t.join()
    assert got[0].program == "1.0.1"


def carried(at, *programs):
    for p in programs:
        at.mkdir(parents=True, exist_ok=True)
        told = asked.put(at, at / "x", "a.v1.md", a.AI, False)
        asked.came(at, told, asked.GOOD, [a.AI], 60, (), p, 5)


@pytest.mark.parametrize(("ground", "job", "says_so"), [
    (("1.0.0", "1.0.1"), (), "1.0.0 and 1.0.1"), (("1.0.0",), ("1.0.10", "1.0.9"), "1.0.0, 1.0.9 and 1.0.10"), (("1.0.0", "1.0.0"), ("1.0.0",), None), (("1.0.0", ""), (), None), (("", ""), (), None)])
def test_a_house_read_through_two_versions_of_the_program_says_so_in_one_line(tmp_path, ground, job, says_so):
    carried(tmp_path / "g", *ground)
    carried(tmp_path / "job", *job)
    got = worked.said(clock(tmp_path, ("09:00", "09:40")), [tmp_path / "job"], {"Ground": [tmp_path / "g"]})
    its = [x for x in got if "program" in x]
    assert its == ([f"The AI's answers came through more than one version of the program that carries our questions: {says_so}. That alone may make an answer another one."] if says_so else [])
    assert asked.programs([tmp_path / "g"]) == sorted({p or asked.NOT_TOLD for p in ground})


def test_standing_in_line_for_a_slot_is_no_time_of_the_ai(tmp_path, says, monkeypatch):
    monkeypatch.setenv(slots.ENV_N, "1")
    monkeypatch.setenv(slots.ENV_DIR, str(tmp_path / "slots"))
    says(good())
    began, off = threading.Event(), []

    def first():
        with slots.slot():
            began.set()
            time.sleep(1.2)
            off.append(time.monotonic())
    (t := threading.Thread(target=first)).start()
    began.wait(5)
    took = caller.call(tmp_path, "p", a.AI).seconds
    assert off and took < 0.5                                                    # it waited for the first one, and says none of it
    t.join()


def test_the_waits_are_those_it_says(monkeypatch):
    monkeypatch.delenv(slots.ENV_WAITS, raising=False)
    assert slots.waits() == (30, 60, 120, 240) and caller.Call("", 1, 0, slots.waits()).was_busy == "the AI was busy for about 8 minutes"


def test_a_good_answer_that_speaks_of_429_is_no_busy_minute(tmp_path, says):
    seen = says(good('{"ok": "a door 429 wide, rate limit"}'))
    a.ask(tmp_path, "p", a.AI, "trace", lambda _: None, "a.v1.md")
    assert len(seen) == 1 and asked.questions(tmp_path)[0]["waited"] == 0


def test_the_record_holds_no_word_of_the_sheet_no_path_and_no_money(tmp_path, says):
    says({**good('{"Quillfeather": 1}'), "total_cost_usd": 1.25}, good())
    a.ask(tmp_path, "Mrs Quillfeather's kitchen", a.AI, "trace", a.lacks("ok"), "a.v1.md")
    got = (tmp_path / asked.NAME).read_text()
    assert "Quillfeather" not in got and str(tmp_path) not in got and "cost" not in got and "1.25" not in got


# ---- a question that was answered already, in the single run ----------------------------------------------------------------------------------------

@pytest.fixture
def reading(tmp_path):
    (tmp_path / "steps.json").write_text("{}")
    for look in ("look1", "look2"):
        (tmp_path / look).mkdir()
        (tmp_path / look / "plan.png").write_bytes(b"the same dots")
    return tmp_path


def put(at, words="p", refused=lambda _: None, version=a.AI):
    return a.ask(at, words, version, "said", refused, "a.v1.md")


def test_an_answered_question_is_taken_from_before_and_is_no_call(reading, says):
    seen = says(good(), good('{"ok": 2}'))
    assert put(reading / "look1") == put(reading / "look1") == {"ok": 1} and len(seen) == 1 == len(asked.questions(reading))
    assert json.loads((reading / asked.NAME).read_text().splitlines()[-1])["state"] == "taken from before"


def test_two_looks_with_the_same_words_and_pictures_are_two_calls(reading, says):
    seen = says(good(), good('{"ok": 2}'))
    assert (put(reading / "look1"), put(reading / "look2"), len(seen)) == ({"ok": 1}, {"ok": 2}, 2)


@pytest.mark.parametrize("change", ["words", "picture", "one more picture", "effort", "check", "gone", "cut short", "by hand", "another reading", "stopped"])
def test_anything_that_differs_is_a_call(reading, says, monkeypatch, change):
    seen, at, how = says(good(), good('{"ok": 2}')), reading / "look1", {}
    put(at)
    match change:
        case "words":
            how = {"words": "p."}
        case "picture":
            (at / "plan.png").write_bytes(b"another dot")
        case "one more picture":
            (at / "more.png").write_bytes(b"dots")
        case "effort":
            monkeypatch.setenv("CLAUDE_CODE_EFFORT_LEVEL", "low")
        case "check":
            how = {"refused": lambda y: "not that" if y == {"ok": 1} else None}
        case "gone":
            (at / "said.json").unlink()
        case "cut short":
            (at / "said.json").write_text('{"ok"')
        case "by hand":
            (reading / "steps.json").unlink()
        case "another reading":                                                   # a floor read again has a folder of its own
            at = reading / "of its own" / "look1"
            at.mkdir(parents=True)
            (at / "plan.png").write_bytes(b"the same dots")
            (at.parent / "steps.json").write_text("{}")
        case "stopped":
            asked.put(reading, at / "said", "a.v1.md", a.AI, False, "x")
    assert put(at, **how) == {"ok": 2} and len(seen) == 2


def test_a_refused_answer_is_asked_again_and_another_version_still_stops(reading, says):
    seen = says(good('{"no": 1}'), good('{"no": 1}'), good())
    with pytest.raises(faults.Refused, match="refused twice"):
        put(reading / "look1", refused=a.lacks("ok"))
    assert put(reading / "look1", refused=a.lacks("ok")) == {"ok": 1} and len(seen) == 3
    with pytest.raises(faults.Refused, match="begun by"):
        put(reading / "look1", version="claude-made-0")


# ---- the words on the first sheet ----------------------------------------------------------------------------------------------------------------

def line(at, seconds, how=asked.GOOD):
    at.mkdir(parents=True, exist_ok=True)
    told = asked.put(at, at / "x", "a.v1.md", a.AI, False)
    if how:
        asked.came(at, told, how, [a.AI], seconds, ())


def clock(tmp_path, *starts):
    c = Clock(tmp_path / "clock.json")
    c.starts = [{"from": f and f"2027-01-01T{f}:00+00:00", "to": t and f"2027-01-01T{t}:00+00:00"} for f, t in starts]
    return c


def test_the_minutes_say_which_they_are_and_the_time_at_the_stops_is_in_none(tmp_path):
    for s in (600, 720):
        line(tmp_path / "g" / "one", s)
    line(tmp_path / "g" / "another scale", 1500)
    line(tmp_path / "f", 30, asked.REFUSED)                                      # half a minute is not "0 minutes"
    line(tmp_path / "job", 30)
    c = clock(tmp_path, ("09:00", "09:40"), ("11:00", "11:12"))
    assert worked.said(c, [tmp_path / "job"], {"Ground": [tmp_path / "g" / "one", tmp_path / "g" / "another scale"], "First": [tmp_path / "f"], "Loft": []}) == [
        "Ground: the AI worked 47 minutes on this floor, and was asked 3 times.", "First: the AI worked less than a minute on this floor, and was asked once.",
        "The house took 52 minutes, waiting at the stops left out. The AI was asked 5 times."]


def test_what_nobody_timed_is_said_and_is_no_zero(tmp_path):
    line(tmp_path / "g", 600)
    line(tmp_path / "g", 0, how="")                                              # put when the run was killed
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "trace_raw.json").write_text("{}")
    got = worked.said(clock(tmp_path, ("09:00", None), ("10:00", "10:30")), [tmp_path / "job"], {"Ground": [tmp_path / "g"], "First": [tmp_path / "old"]})
    assert got == ["Ground: the AI worked at least 10 minutes on this floor, and was asked 2 times.", "First: how long the AI worked on this floor was not kept.",
                   "The house took at least 30 minutes, waiting at the stops left out. The AI was asked at least 2 times."]


def test_a_reading_or_a_job_question_begun_before_this_was_kept_says_at_least(tmp_path):
    for of in ("g", "job"):
        (tmp_path / of).mkdir()
        (tmp_path / of / "trace_raw.json").write_text("{}")
    c, job, floors = clock(tmp_path, ("09:00", "09:40")), tmp_path / "job", {"Ground": [tmp_path / "g"]}
    line(tmp_path / "f", 600)
    assert worked.said(c, [job], {"First": [tmp_path / "f"]})[-1].endswith("The AI was asked at least once.")
    line(tmp_path / "g", 600)                                                    # it went on since: its line does not hide what was before
    assert worked.said(c, [], floors) == ["Ground: the AI worked at least 10 minutes on this floor, and was asked at least once.",
                                                         "The house took 40 minutes, waiting at the stops left out. The AI was asked at least once."]


def test_the_house_counts_what_was_asked_under_an_earlier_name_of_a_floor_and_of_earlier_papers(tmp_path):
    """Gate 1 was answered again, and the floor has another name; the papers changed, and the job was asked about again."""
    for at in ("floors/ground/k1", "floors/ground/k1", "floors/ground-floor/k2", "job/old", "job/new"):
        line(tmp_path / at, 600)
    (tmp_path / "floors" / "ground AGAIN").write_text("k1")
    floor, c = SimpleNamespace(name="Ground floor"), clock(tmp_path, ("09:00", "09:40"))
    assert runner._took(tmp_path, [floor], c) == ["Ground floor: the AI worked 10 minutes on this floor, and was asked once.",
                                                  "The house took 40 minutes, waiting at the stops left out. The AI was asked 5 times."]
    (tmp_path / "floors" / "ground" / "k1" / "ai.jsonl").unlink()
    (tmp_path / "floors" / "ground" / "k1" / "trace_raw.json").write_text("{}")
    assert runner._took(tmp_path, [floor], c)[-1].endswith("The AI was asked at least 3 times.")


def test_a_question_in_a_passing_folder_is_told_at_once_where_it_stays(tmp_path, monkeypatch):
    """What the job is: a run that is killed while it waits leaves nothing of the passing folder."""
    (tmp_path / "passing").mkdir()
    (tmp_path / "job").mkdir()

    def killed(*_, **__):
        assert [x["question"] for x in asked.questions(tmp_path / "job")] == ["look_1/job"]
        raise KeyboardInterrupt
    monkeypatch.setattr(slots.subprocess, "run", killed)
    with pytest.raises(KeyboardInterrupt):
        a.ask(tmp_path / "passing", "p", a.AI, "job", lambda _: None, "a.v1.md", tmp_path / "job" / "look_1" / "job")
    assert len(asked.questions(tmp_path / "job")) == 1 and not list((tmp_path / "passing").iterdir())


def test_a_run_that_kept_no_clock_says_nothing_of_it(tmp_path):
    """Files of before the clock was kept: "asked at least 0 times" denies the whole reading."""
    (tmp_path / "g" / "run").mkdir(parents=True)
    (tmp_path / "g" / "run" / "walls_raw.json").write_text("{}")
    got = worked.said(clock(tmp_path, ("09:00", "09:01")), [], {"Ground": [tmp_path / "g"]})
    assert got == ["Ground: how long the AI worked on this floor was not kept."]


def test_a_short_time_that_is_not_all_is_never_at_least_less_than_a_minute(tmp_path):
    line(tmp_path / "g", 0, how="")
    line(tmp_path / "f", 5)
    line(tmp_path / "f", 0, how="")
    got = worked.said(clock(tmp_path, ("09:00", None), ("10:00", "10:00")), [tmp_path / "job"], {"Ground": [tmp_path / "g"], "First": [tmp_path / "f"]})
    assert got == ["Ground: the AI worked a time that was not kept on this floor, and was asked once.", "First: the AI worked a time that was not kept in full on this floor, and was asked 2 times.",
                   "The house took a time that was not kept in full, waiting at the stops left out. The AI was asked 3 times."]


def test_each_start_is_written_when_it_begins_and_a_run_begun_before_that_was_not_timed(tmp_path):
    c = Clock(tmp_path / "clock.json")
    c.begin()
    assert json.loads(c.path.read_text())["starts"][0]["to"] is None
    again = Clock(c.path)                                                        # the first was killed
    again.begin()
    again.end()
    assert [x["to"] is None for x in Clock(c.path).starts] == [True, False] and again.worked()[1] is False
    c.path.write_text(json.dumps({"answers": []}))
    old = Clock(c.path)
    old.begin()
    assert old.worked()[1] is False and "starts" in json.loads(c.path.read_text())


# ---- through the whole run -----------------------------------------------------------------------------------------------------------------------

def test_a_drawn_floor_is_read_through_busy_minutes_and_one_busy_too_long_goes_on_later(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.run_house import Job
    job = Job(tmp_path)
    job.env |= {slots.ENV_WAITS: "0,0"}
    (job.ai / "busy trace").write_text("2")
    (job.ai / "busy doors").write_text("3")
    job.go()
    job.sheets()
    job.go()
    (log,) = job.run.rglob("steps.json")
    got = json.loads(log.read_text())
    assert "doors: words: the AI was busy for about 1 minute" in got["failed"] and "refused" not in got["failed"] and "02 trace_walls" in got["done"]
    calls = len(job.asked)
    job.go("--read-again", "Ground floor")
    job.yes()
    job.doubts()
    of = asked.questions(log.parent)
    assert [x["waited"] for x in of if x["question"] == "run/trace"] == [2] and [x["how"] for x in of if x["question"] == "run/doors/words"] == [asked.BUSY, asked.GOOD]
    assert job.asked[calls][1] == "doors" and len([x for x in job.asked if x[1] == "trace"]) == 3              # what was answered is not asked again
    first = job.draft()["first"]
    assert f"Ground floor: the AI worked less than a minute on this floor, and was asked {len(of)} times." in first
    assert "The house took less than a minute, waiting at the stops left out. The AI was asked" in first or "The house took 1 minute, waiting" in first


def test_a_drawn_house_whose_program_changed_in_the_middle_says_so_on_the_first_sheet_and_nothing_else_moves(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.run_house import Job
    sheets, asked_for, kept = [], [], []
    for name, programs in (("one", ["9.9.9"]), ("two", ["9.9.9", "9.9.9", "9.9.10"])):
        (tmp_path / name).mkdir()
        job = Job(tmp_path / name)
        said = job.ai / "said.json"
        said.write_text(json.dumps({**json.loads(said.read_text()), "programs": programs}))
        job.go()
        job.sheets()
        job.go()
        job.yes()
        job.doubts()
        sheets.append(job.draft())
        asked_for.append(job.asked)
        kept.append(asked.programs([p.parent for p in job.run.rglob(asked.NAME)]))
    told = "through more than one version of the program that carries our questions: 9.9.9 and 9.9.10."
    assert kept == [["9.9.9"], ["9.9.9", "9.9.10"]] and [told in x["first"] for x in sheets] == [False, True]
    assert sorted(asked_for[0]) == sorted(asked_for[1]) and [{k: v for k, v in x.items() if k != "first"} for x in sheets][0] == {k: v for k, v in sheets[1].items() if k != "first"}


# ---- whose fault it is (W1.574) ---------------------------------------------------------------------------------------------------------------------

SHAPE = {"H": {"*": str}, "K?": {"*": {"what": str}}, "walls": [{"id": str}]}
GOOD_ONE = {"H": {"H1": "a"}, "walls": [{"id": "T1", "more": 1}]}


@pytest.mark.parametrize(("got", "fits"), [
    (GOOD_ONE, True), ({**GOOD_ONE, "K": {"K1": {"what": "door"}}}, True), ({**GOOD_ONE, "H": {}, "walls": []}, True), ({"walls": []}, False), ({**GOOD_ONE, "H": ["H1"]}, False),
    ({**GOOD_ONE, "H": {"H1": {"is": "a"}}}, False), ({**GOOD_ONE, "walls": [{}]}, False), ({**GOOD_ONE, "walls": None}, False), ({**GOOD_ONE, "K": {"K1": {}}}, False), (None, False)])
def test_the_shape_a_check_counts_on(got, fits):
    assert a.fits(got, SHAPE) is fits


@pytest.mark.parametrize("bug", [KeyError("x"), TypeError("x"), AttributeError("x"), ValueError("x")])
def test_a_bug_in_our_check_is_never_told_as_the_ais_fault_and_the_ai_is_not_asked_again(tmp_path, says, bug):
    seen = says(good(json.dumps(GOOD_ONE)), good(json.dumps(GOOD_ONE)))

    def check(_):
        raise bug
    with pytest.raises(type(bug)) as e:
        a.ask(tmp_path, "p", a.AI, "trace", check, "a.v1.md", shape=SHAPE)
    assert e.value is bug and len(seen) == 1 and faults.told(e.value).kind == faults.OURS


def test_an_answer_of_another_shape_is_still_refused_in_the_same_words(tmp_path, says, capsys):
    seen = says(good('{"walls": []}'), good(json.dumps(GOOD_ONE)))
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda x: a.wrong(x["H"], ["H1"]), "a.v1.md", shape=SHAPE) == GOOD_ONE
    assert len(seen) == 2 and "refused: not in the shape asked for (KeyError: 'H')" in capsys.readouterr().out
