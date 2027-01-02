"""W1.494: every run keeps itself (design: architecture/design/data-map.md, "Every run keeps itself"). No network: `aws` is a stand-in that keeps files in a
folder, and refuses a second write to a name as S3 does. The runs are a drawn house, or a small script in place of the run command."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

pytest.importorskip("pymupdf")
from evals import keep, s3paths
from tests import run_house

AWS = """#!{python}
import json, os, shutil, sys
from pathlib import Path
at, a = Path({at!r}), sys.argv[1:]
def of(name):
    return a[a.index(name) + 1]
with (at / "asked.jsonl").open("a") as f:
    f.write(json.dumps(a) + "\\n")
down = at / "down"
if (at / "old").exists() and "--if-none-match" in a:
    sys.exit("Unknown options: --if-none-match, *")
if down.exists() and (down.read_text() == "all" or down.read_text() in " ".join(a)):
    sys.exit("Unable to locate credentials")
assert a[0] == "s3api" and of("--bucket") == {bucket!r}
if a[1] == "put-object":
    to = at / "s3" / of("--key")
    if to.exists() and "--if-none-match" in a and not (at / "careless").exists():
        sys.exit("An error occurred (PreconditionFailed) when calling the PutObject operation: At least one of the pre-conditions you specified did not hold")
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(of("--body"), to)
elif a[1] == "get-object":
    shutil.copy(at / "s3" / of("--key"), a[-1])
elif a[1] == "list-objects-v2":
    some = sorted(p.relative_to(at / "s3").as_posix() for p in (at / "s3").rglob("*") if p.is_file())
    print(json.dumps({{"Contents": [{{"Key": k}} for k in some if k.startswith(of("--prefix"))]}}))
else:
    sys.exit("no such command")
"""
# in place of the run command: does as the files beside it say
RUN = """import json, os, sys, time
from pathlib import Path
folder, home = Path(sys.argv[1]), Path(sys.argv[2])
home.mkdir(exist_ok=True)
do = (folder.parent / "do").read_text()
(home / "status.jsonl").open("a").write("{}\\n")
(home / "args.json").write_text(json.dumps(sys.argv[3:]))
at = home / "floors" / "ground-floor" / "abc" / "run"
at.mkdir(parents=True, exist_ok=True)
(at / "trace_raw.json").write_text(json.dumps({"result": "{}", "modelUsage": {"claude-x-1": {}}}))
(at / "trace_refused_raw.json").write_text("not an answer")
(at / "plan.png").write_bytes(b"a picture")
(at.parent / "plan.pdf").write_bytes(b"a drawing")
if do == "waits":
    (home / "gate1").mkdir(exist_ok=True)
    (home / "gate1" / "question.json").write_text("{}")
if do == "draft":
    (home / "draft").mkdir(exist_ok=True)
    (home / "draft" / "draft take-off.xlsx").write_bytes(b"a draft")
if do == "sleeps":
    (folder.parent / "asleep").write_text("")
    time.sleep(60)
sys.exit("Stopped: a fault" if do == "fails" else 0)
"""


class Clock:
    """It stands still but for the waits."""

    def __init__(self):
        self.now = datetime(2026, 5, 4, 10, 0, 5, tzinfo=UTC)

    def __call__(self):
        return self.now

    def sleep(self, s):
        from datetime import timedelta
        self.now += timedelta(seconds=s)


class Desk:
    def __init__(self, home: Path, monkeypatch):
        import pymupdf
        self.home, self.run, self.s3, self.clock = home, home / "run", home / "aws" / "s3", Clock()
        (home / "aws").mkdir()
        (home / "in").mkdir()
        (home / "script").mkdir()
        (at := home / "aws" / "aws").write_text(AWS.format(python=sys.executable, at=str(home / "aws"), bucket=s3paths.BUCKET))
        at.chmod(0o755)
        for name in ("plan.pdf", "shut.pdf"):
            pdf = pymupdf.open()
            pdf.new_page()
            pdf.save(home / "in" / name)
        (home / "in" / "never_open.txt").write_text("shut.pdf\n")
        (home / "script" / "run.py").write_text(RUN)
        monkeypatch.setattr(s3paths, "AWS", str(at))
        monkeypatch.setattr(keep, "command", lambda code: home / "script" / "run.py")
        monkeypatch.setattr(keep, "now", self.clock)
        monkeypatch.setattr(keep, "sleep", self.clock.sleep)
        monkeypatch.setattr(keep, "_claude", lambda: "9.9.9")
        self.does("draft")

    def does(self, what: str) -> None:
        (self.home / "do").write_text(what)

    def go(self, *more: str) -> int:
        return keep.main(["run", str(self.home / "in"), str(self.run), "--house", "P-901", *more])

    def down(self, what: str = "") -> None:
        (self.home / "aws" / "down").write_text(what) if what else (self.home / "aws" / "down").unlink()

    @property
    def kept(self) -> list[Path]:
        at = self.s3 / s3paths.PREFIXES["runs"]
        return sorted(p for p in at.glob("*/*") if p.is_dir()) if at.exists() else []


@pytest.fixture
def desk(tmp_path, monkeypatch):
    return Desk(tmp_path, monkeypatch)


def record(folder: Path) -> dict:
    (at,) = folder.glob("record-*.json")
    return json.loads(at.read_text())


def test_a_run_to_its_draft_is_kept_whole_and_no_drawing_goes_along(desk):
    assert desk.go("--no-answer", "--model", "claude-x-1") == 0
    (at,) = desk.kept
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=keep.ROOT, capture_output=True, text=True, check=True).stdout.strip()
    assert at.name == f"2026-05-04-100005-{commit[:8]}-reading-1" and at.parent.name == "P-901"
    assert json.loads((desk.run / "args.json").read_text()) == ["--no-answer", "--model", "claude-x-1"]
    mine = {p.relative_to(at / "run").as_posix(): p.read_bytes() for p in (at / "run").rglob("*") if p.is_file()}
    assert set(mine) == {"status.jsonl", "draft/draft take-off.xlsx", *(f"floors/ground-floor/abc/run/{x}.json" for x in ("trace_raw", "trace_refused_raw"))}
    assert all((desk.run / k).read_bytes() == v for k, v in mine.items())
    files = json.loads((at / "files.json").read_text())
    assert files["floors/ground-floor/abc/run/plan.png"] == {"sha256": hashlib.sha256(b"a picture").hexdigest(), "bytes": 9, "kept": False}
    assert files["floors/ground-floor/abc/plan.pdf"]["kept"] is False and files["status.jsonl"]["kept"] is True
    got = record(at)
    assert got["state"] == "finished" and got["ended_with"] == 0 and got["code"]["commit"] == commit
    assert [(x["file"], x["pages"]) for x in got["drawings"]] == [("plan.pdf", 1)] and got["shut"] == 1
    assert set(got["made_with"]) == {"python", "pymupdf", "mupdf"} and all(got["made_with"].values())
    assert got["drawings"][0]["sha256"] == hashlib.sha256((desk.home / "in" / "plan.pdf").read_bytes()).hexdigest()
    assert got["ai"]["answers"] == {"floors/ground-floor/abc/run/trace_raw.json": "claude-x-1", "floors/ground-floor/abc/run/trace_refused_raw.json": "not told"}
    assert any(k.startswith("bim/reader/floor/prompts/") for k in got["prompts"])


def test_the_record_is_the_last_file_written(desk):
    desk.go()
    puts = [a[a.index("--key") + 1] for a in map(json.loads, (desk.home / "aws" / "asked.jsonl").read_text().splitlines()) if a[1] == "put-object"]
    assert puts[0].endswith("/begun.json") and puts[-1].endswith("/record-finished.json")
    assert all("--if-none-match" in a for a in map(json.loads, (desk.home / "aws" / "asked.jsonl").read_text().splitlines()) if a[1] == "put-object")


def test_one_that_waits_and_one_that_failed_are_kept_and_the_list_says_which(desk, capsys):
    desk.does("waits")
    assert desk.go() == 0
    desk.does("fails")
    assert desk.go("--reading", "1") == 1
    one, two = desk.kept
    assert [record(x)["state"] for x in (one, two)] == ["waiting", "failed"]
    assert record(one)["goes_on_from"] is None and record(two)["goes_on_from"] == one.name
    assert record(one)["stops"] == [{"at": "gate1", "answer": None, "by": "nobody"}]
    capsys.readouterr()
    assert keep.main(["list"]) == 0
    said = [x for x in capsys.readouterr().out.splitlines() if "P-901" in x]
    assert "waiting" in said[0] and "failed" in said[1] and all("reading-1" in x and f"| {one.name.split('-')[4]} |" in x for x in said)


def test_a_start_in_the_same_second_waits_for_the_next_and_shares_no_folder(desk):
    desk.go()
    desk.go()
    assert [x.name[:17] for x in desk.kept] == ["2026-05-04-100005", "2026-05-04-100006"]


def test_a_folder_named_by_the_minute_is_read_as_ever_beside_a_new_one(desk, capsys):
    """Those kept before the seconds stood in the name: in the storage, and beside RUN on the machine that made them."""
    desk.does("waits")
    desk.go()
    (new,) = desk.kept
    old = new.name.replace("-100005-", "-1000-")
    beside = desk.home / "run kept" / "P-901"
    for x in (desk.s3 / s3paths.PREFIXES["runs"] / "P-901", beside):
        (x / new.name).rename(x / old)
    (beside / f"{new.name}.sent").rename(beside / f"{old}.sent")
    desk.does("draft")
    assert desk.go() == 0 and record(desk.kept[-1])["goes_on_from"] == old
    capsys.readouterr()
    assert keep.main(["check", str(desk.run)]) == 0 and capsys.readouterr().out.count("all fetched back equal") == 2
    assert keep.main(["again", str(desk.run)]) == 0 and "All 2 starts" in capsys.readouterr().out
    keep.main(["list"])
    said = capsys.readouterr().out
    one, two = (x for x in said.splitlines() if "P-901" in x)
    assert "| 2026-05-04 10:00 | P-901 |" in one and "| waiting |" in one and "| 2026-05-04 10:00:05 | P-901 |" in two and "| finished |" in two
    assert "The start that holds a run whole, to its draft, is the last one \"finished\"" in said


def test_who_answered_is_said_or_nothing_begins(desk):
    desk.does("waits")
    desk.go()
    (desk.run / "gate1" / "answer.json").write_text('{"floors": []}')
    with pytest.raises(SystemExit, match="--answered-by"):
        desk.go()
    assert len(desk.kept) == 1
    desk.go("--answered-by", "test")
    desk.go()                                                 # nothing new was answered: nothing to say, and it stays known
    for at in desk.kept[1:]:
        assert record(at)["stops"] == [{"at": "gate1", "answer": hashlib.sha256(b'{"floors": []}').hexdigest(), "by": "test"}]


def test_no_storage_no_run(desk):
    desk.down("all")
    with pytest.raises(SystemExit, match="not begun"):
        desk.go()
    assert not desk.run.exists()
    desk.down()
    assert desk.go() == 0


def test_storage_lost_on_the_way_is_said_loudly_and_sent_after(desk, capsys):
    desk.down("/run/floors/")
    assert desk.go() == 3
    assert "NOT KEPT" in capsys.readouterr().out
    (at,) = desk.kept
    assert not list(at.glob("record-*.json"))
    keep.main(["list"])
    assert "not kept" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="again"):            # no new run over one that is not kept
        desk.go()
    before = {p: p.read_bytes() for p in at.rglob("*") if p.is_file()}
    desk.down()
    assert keep.main(["again", str(desk.run)]) == 0
    assert record(at)["state"] == "finished" and all(p.read_bytes() == b for p, b in before.items())
    assert desk.go() == 0


def test_another_file_under_the_same_name_is_never_written_over(desk, capsys):
    desk.down("record-")
    assert desk.go() == 3
    desk.down()
    (at,) = desk.kept
    (at / "files.json").write_text("of somebody else")
    assert keep.main(["again", str(desk.run)]) == 3
    assert (at / "files.json").read_text() == "of somebody else" and "another file" in capsys.readouterr().out


def test_over_the_limit_nothing_of_the_run_is_sent_till_somebody_said_yes(desk, capsys, monkeypatch):
    monkeypatch.setattr(keep, "MOST_MB", 0.0001)
    assert desk.go() == 3
    (at,) = desk.kept
    assert [p.name for p in at.iterdir()] == ["begun.json"] and "architect" in capsys.readouterr().out
    assert keep.main(["again", str(desk.run)]) == 3
    assert keep.main(["again", str(desk.run), "--up-to", "5"]) == 0
    assert record(at)["state"] == "finished"


def test_a_file_that_the_run_did_not_write_is_not_sent_and_is_named(desk, capsys):
    desk.run.mkdir()
    (desk.run / "score.json").write_text("a score")
    (desk.run / "reference").mkdir()
    (desk.run / "reference" / "x.json").write_text("{}")
    (desk.run / "job" / "abc").mkdir(parents=True)
    (desk.run / "job" / "abc" / "shown.txt").write_text("/tmp/somewhere")
    os.symlink(desk.run / "score.json", desk.run / "job" / "abc" / "link.json")
    desk.go()
    (at,) = desk.kept
    names = {p.name for p in at.rglob("*")}
    assert not names & {"score.json", "x.json", "shown.txt", "link.json"}
    said = capsys.readouterr().out
    assert "score.json" in said and "reference" in said


def test_code_that_kept_words_of_the_papers_has_its_answers_on_the_job_left_out(desk, monkeypatch, tmp_path):
    old = tmp_path / "old"
    (old / "bim" / "run").mkdir(parents=True)
    (old / "bim" / "run" / "ask_job.py").write_text("def what_job(): ...\n")
    for x in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", *x], cwd=old, check=True)
    (desk.run / "job" / "abc").mkdir(parents=True)
    (desk.run / "job" / "abc" / "look.json").write_text("words")
    desk.go("--code", str(old))
    (at,) = desk.kept
    files = json.loads((at / "files.json").read_text())
    assert files["job/abc/look.json"]["kept"] is False and not (at / "run" / "job").exists()
    assert record(at)["code"]["committed"] is True


@pytest.mark.parametrize("held, says", [
    ({"answers": [{"answered_by": ["claude-x-1"]}, {"answered_by": ["claude-x-1"]}]}, "claude-x-1"),          # refused once, and asked again
    ({"answers": [{"answered_by": ["claude-x-1"]}, {"answered_by": ["claude-x-2"]}]}, "claude-x-1, claude-x-2"),
    ({"answers": [{"answered_by": ["claude-x-1"]}, {"answered_by": []}]}, "claude-x-1, not told"),
    ({"answers": [{"letters": 9, "answer": {}}]}, "not told"), ({"answers": []}, "not told"), ({"modelUsage": {"claude-x-1": {}}}, "claude-x-1"), ([], "not told")])
def test_the_version_is_read_where_each_answer_says_it_and_never_guessed(desk, held, says):
    (at := desk.run / "job" / "abc").mkdir(parents=True)
    (at / "look_1_raw.json").write_text(json.dumps(held))
    desk.go()
    assert record(desk.kept[0])["ai"]["answers"]["job/abc/look_1_raw.json"] == says


def test_what_stands_beside_the_commit_is_kept(desk, tmp_path):
    code = tmp_path / "code"
    (code / "bim" / "run").mkdir(parents=True)
    (code / "bim" / "run" / "ask_job.py").write_text("def bare(): ...\n")
    for x in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", *x], cwd=code, check=True)
    (code / "bim" / "run" / "ask_job.py").write_text("def bare(): 1\n")
    (code / "bim" / "new.py").write_text("x = 1\n")
    desk.go("--code", str(code))
    (at,) = desk.kept
    assert record(at)["code"]["committed"] is False
    assert "+def bare(): 1" in (at / "changes.diff").read_text() and (at / "changes" / "bim" / "new.py").read_text() == "x = 1\n"


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_one_broken_off_is_kept_as_failed(desk, how):
    """Red for Ctrl-C alone where the suite was started behind a shell's "&": what such a shell starts does not hear it."""
    p = apart(desk)
    p.send_signal(how)
    assert p.wait(60) not in (0, 3)
    (at,) = desk.kept
    assert record(at)["state"] == "failed" and record(at)["broken_off"] is True


def apart(desk) -> subprocess.Popen:
    """A run kept by a process of its own, in the middle of its work."""
    desk.does("sleeps")
    text = (f"import sys; sys.path.insert(0, {str(keep.ROOT)!r})\nfrom pathlib import Path\nfrom evals import keep\n"
            f"keep.command = lambda code: Path({str(desk.home / 'script' / 'run.py')!r})\nsys.exit(keep.main(sys.argv[1:]))")
    p = subprocess.Popen([sys.executable, "-c", text, "run", str(desk.home / "in"), str(desk.run), "--house", "P-901"], cwd=keep.ROOT, env={**os.environ, "AWS_CLI": s3paths.AWS})
    for _ in range(300):
        if (desk.home / "asleep").exists():
            break
        time.sleep(0.1)
    return p


def test_a_run_that_goes_on_after_its_keeper_was_killed_is_not_sent_half_written(desk, monkeypatch):
    p = apart(desk)
    p.kill()
    p.wait(60)
    (at,) = desk.kept
    (note,) = (desk.home / "run kept" / "P-901").glob("*.running")
    try:
        for more in ([], ["--up-to", "5"]):
            with pytest.raises(SystemExit, match="still running"):
                keep.main(["again", str(desk.run), *more])
        with pytest.raises(SystemExit, match="again"):
            desk.go()
        assert [x.name for x in at.iterdir()] == ["begun.json"]
    finally:
        os.killpg(json.loads(note.read_text())["runs"], signal.SIGKILL)
    for _ in range(100):
        if not keep.alive(desk.home / "run kept" / "P-901" / at.name):
            break
        time.sleep(0.1)
    assert keep.main(["again", str(desk.run)]) == 0 and record(at)["state"] == "failed"


def test_where_nobody_can_tell_whether_it_runs_it_is_not_sent_till_a_person_looked(desk, monkeypatch):
    folder = desk.home / "x" / "P-901" / "2026"
    folder.mkdir(parents=True)
    assert keep.alive(folder)                                 # no note of it at all
    keep._running(folder, None)
    assert keep.alive(folder)                                 # this very process
    note = folder.parent / "2026.running"
    note.write_text(json.dumps({**json.loads(note.read_text()), "boot": "an earlier start of the machine"}))
    assert not keep.alive(folder)
    monkeypatch.setattr(keep, "_boot", lambda: "not told")
    assert keep.alive(folder)


def test_one_killed_outright_is_sent_as_failed_before_the_next(desk, monkeypatch):
    class Killed(BaseException):
        pass

    def dies(*_a):
        raise Killed
    with monkeypatch.context() as m:
        m.setattr(keep, "start", dies)
        with pytest.raises(Killed):
            desk.go()
    with pytest.raises(SystemExit, match="again"):
        desk.go()
    assert keep.main(["again", str(desk.run), "--ended"]) == 0
    assert record(desk.kept[0])["state"] == "failed" and record(desk.kept[0])["ended_with"] is None


@pytest.mark.parametrize("house", ["12 High Street", "P-9", "p-901"])
def test_a_house_goes_by_its_id(desk, house):
    with pytest.raises(SystemExit):
        keep.main(["run", str(desk.home / "in"), str(desk.run), "--house", house])
    assert not desk.kept


def test_a_drawing_that_cannot_be_opened_is_no_reason_not_to_keep_the_run(desk):
    (desk.home / "in" / "broken.pdf").write_bytes(b"no pdf")
    desk.does("fails")
    assert desk.go() == 1
    assert record(desk.kept[0])["state"] == "failed" and "not told" in record(desk.kept[0])["drawings"]


def test_code_that_changed_while_it_ran_is_told(desk, tmp_path, monkeypatch):
    code = tmp_path / "code"
    (code / "bim").mkdir(parents=True)
    (code / "bim" / "a.py").write_text("x = 1\n")
    for x in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", *x], cwd=code, check=True)
    desk.go("--code", str(code))
    was = keep.start
    monkeypatch.setattr(keep, "start", lambda *a: ((code / "bim" / "a.py").write_text("x = 2\n"), was(*a))[1])
    desk.go("--code", str(code))
    assert [record(x)["code_changed_while_it_ran"] for x in desk.kept] == [False, True]


SHUT = [*("F-003", "F-006", "F-010"),
        *(f"P-{n:03}" for n in (2, *range(4, 9), 13, 16, 18, 27, 28, 29, 33, 35, 37, *range(41, 46), 47, 48, *range(50, 70)))]


@pytest.mark.parametrize("house", SHUT)
def test_a_shut_house_is_neither_run_nor_played(desk, house):
    for x in (["run", str(desk.home / "in"), str(desk.run), "--house", house], ["replay", f"{house}={desk.run}", "--of", f"{house}=x", "--out", str(desk.home / "out")]):
        with pytest.raises(SystemExit, match="shut"):
            keep.main(x)
    assert not desk.kept and not desk.run.exists()


def test_the_page_and_the_code_name_the_same_shut_houses_and_no_open_one():
    page = (keep.ROOT / "architecture" / "design" / "evals.md").read_text(encoding="utf-8")
    (said,) = re.findall(r"^\*\*Shut today:\*\* (.*)\.$", page, re.MULTILINE)
    assert set(said.split(", ")) == set(SHUT) == keep.SHUT
    for x in ("P-001", "P-003", "P-014", "P-030", "P-036", "F-012", "B-001", "B-002", "B-003"):
        assert keep.house(x) == x


def test_nothing_is_kept_in_a_checkout(desk):
    with pytest.raises(SystemExit, match="outside"):
        keep.main(["run", str(desk.home / "in"), str(keep.ROOT / "somewhere"), "--house", "P-901"])
    assert not (keep.ROOT / "somewhere kept").exists() and not desk.kept


# ---- a replay --------------------------------------------------------------------------------------------------------------------------------------

REPLAY = """import json, sys
from pathlib import Path
out = Path(sys.argv[sys.argv.index("--out") + 1])
if "--may-begin" in sys.argv:
    sys.exit((out / "play.json").read_text() != "{}")
for x in sys.argv[1:]:
    if "=" in x:
        for part in ("first", "was aaaaaaaa", "new bbbbbbbb"):
            at = out / x.split("=")[0] / part
            (at / "run" / "list").mkdir(parents=True)
            (at / "run" / "list" / "list.json").write_text(part)
            (at / "run" / "list" / "p.png").write_bytes(b"p")
            (at / "run" / "job").mkdir()
            (at / "run" / "job" / "question.json").write_text("words, of old code")
            (at / "in").mkdir()
            (at / "in" / "ground-floor plan.pdf").write_bytes(b"d")
            (at / "saved").mkdir()
            (at / "saved" / "trace_raw.json").write_text("{}")
            (at / "rows.json").write_text(json.dumps({"fault": "broke off" if "P-902" in x else ""}))
            (at / "calls.json").write_text("{}")
            (at / "said.txt").write_text("said")
sys.exit(1)
"""


def test_a_replay_is_a_folder_a_house_that_names_the_reading_it_played(desk, monkeypatch, capsys):
    (desk.home / "script" / "replay.py").write_text(REPLAY)
    monkeypatch.setattr(keep, "REPLAY", [str(desk.home / "script" / "replay.py")])
    desk.go()
    (reading,) = desk.kept
    out = desk.home / "out"
    assert keep.main(["replay", f"P-901={desk.run}", f"P-902={desk.home / 'elsewhere'}", "--of", "P-902=2026-01-02-0304-abcdef12-reading-2", "--out", str(out), "--known", "18"]) == 1
    of = {x.parent.name: x for x in desk.kept if "replay-of" in x.name}
    assert of["P-901"].name.endswith(f"-replay-of-{reading.name}") and of["P-902"].name.endswith("-replay-of-2026-01-02-0304-abcdef12-reading-2")
    got = record(of["P-901"])
    assert got["state"] == "finished" and got["versions"] == ["first", "new bbbbbbbb", "was aaaaaaaa"] and record(of["P-902"])["state"] == "failed"
    names = {p.relative_to(of["P-901"] / "run").as_posix() for p in (of["P-901"] / "run").rglob("*") if p.is_file()}
    assert names == {f"{v}/{x}" for v in got["versions"] for x in ("run/list/list.json", "rows.json", "calls.json", "said.txt")}
    assert "first/in/ground-floor plan.pdf" in json.loads((of["P-901"] / "files.json").read_text())
    capsys.readouterr()
    keep.main(["list"])
    assert sum("replay-of" in x for x in capsys.readouterr().out.splitlines()) == 2


@pytest.mark.parametrize("says, why", [("{}", ""), ("of another version", "does not go on in that folder"), (None, "P-902 is there already")])
def test_a_replay_goes_on_in_a_folder_only_where_the_replay_says_so(desk, monkeypatch, says, why):
    """W1.557: else the rooms of the older version would be kept as the newer one's."""
    (desk.home / "script" / "replay.py").write_text(REPLAY)
    monkeypatch.setattr(keep, "REPLAY", [str(desk.home / "script" / "replay.py")])
    out = desk.home / "out"
    (out / "P-902").mkdir(parents=True)
    if says:
        (out / "play.json").write_text(says)
    ask = ["replay", f"P-902={desk.home / 'elsewhere'}", "--of", "P-902=2026-01-02-0304-abcdef12-reading-2", "--out", str(out)]
    if not why:
        assert keep.main(ask) == 1 and [x for x in desk.kept if "replay-of" in x.name]
    else:
        with pytest.raises(SystemExit, match=why):
            keep.main(ask)
        assert not desk.kept


def test_a_replay_that_was_killed_is_not_kept_as_finished(desk, monkeypatch):
    """W1.557: whole rows beside it may be an older play's."""
    (desk.home / "script" / "replay.py").write_text(REPLAY.replace("sys.exit(1)", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"))
    monkeypatch.setattr(keep, "REPLAY", [str(desk.home / "script" / "replay.py")])
    keep.main(["replay", f"P-901={desk.home / 'elsewhere'}", "--of", "P-901=2026-01-02-0304-abcdef12-reading-2", "--out", str(desk.home / "out")])
    assert {p.name for x in desk.kept for p in x.glob("record-*.json")} == {"record-failed.json"}


def test_a_replay_of_a_reading_nobody_names_does_not_begin(desk, monkeypatch):
    monkeypatch.setattr(keep, "REPLAY", ["no.py"])
    with pytest.raises(SystemExit, match="--of"):
        keep.main(["replay", f"P-902={desk.home / 'elsewhere'}", "--out", str(desk.home / "out")])
    assert not desk.kept


def test_a_copy_that_cannot_be_made_is_said_as_loudly(desk, monkeypatch, capsys):
    def full(*_a):
        raise OSError("no space left")
    with monkeypatch.context() as m:
        m.setattr(keep.shutil, "copy", full)
        m.setattr(keep, "begin", lambda *a, was=keep.begin: _begun(m, was, full, a))
        assert desk.go() == 3
    assert "NOT KEPT" in capsys.readouterr().out
    assert keep.main(["again", str(desk.run), "--ended"]) == 0


def _begun(m, was, full, a):
    """The folder is taken as ever; only then is the disk full."""
    m.undo()
    out = was(*a)
    m.setattr(keep.shutil, "copy", full)
    return out


def test_an_aws_command_that_cannot_refuse_a_second_write_stops_the_run_and_nothing_is_written_without(desk):
    (desk.home / "aws" / "old").write_text("")
    with pytest.raises(SystemExit, match="not begun(.|\n)*Unknown options: --if-none-match"):
        desk.go()
    assert not desk.kept and not desk.run.exists()
    with pytest.raises(SystemExit, match="Unknown options"):
        keep.main(["try"])
    assert not desk.s3.exists()


def test_one_harmless_try_shows_that_the_storage_refuses_a_second_write(desk, capsys):
    assert keep.main(["try"]) == 0
    assert "refuses a second write" in capsys.readouterr().out
    (at,) = (p for p in desk.s3.rglob("*") if p.is_file())
    assert at.read_text() == "the first" and at.relative_to(desk.s3).as_posix().startswith(s3paths.PREFIXES["runs"] + "_try/")
    with pytest.raises(SystemExit, match="names no run"):     # the try is no run
        keep.main(["list"])
    (desk.home / "aws" / "careless").write_text("")
    with pytest.raises(SystemExit, match="took a second write"):
        keep.main(["try"])


def test_what_was_kept_is_fetched_back_and_laid_beside_the_copy(desk, capsys):
    desk.go()
    assert keep.main(["check", str(desk.run)]) == 0 and "all fetched back equal" in capsys.readouterr().out
    (at,) = desk.kept
    (at / "files.json").write_text("another")
    (at / "run" / "status.jsonl").unlink()
    assert keep.main(["check", str(desk.run)]) == 1
    assert "2 missing or unlike: run/status.jsonl, files.json" in capsys.readouterr().out


def test_no_command_says_yes_to_nothing(desk, monkeypatch, capsys):
    for x in ("check", "again"):
        with pytest.raises(SystemExit, match="nothing was"):
            keep.main([x, str(desk.home / "mistyped")])
    with pytest.raises(SystemExit, match="names no run"):
        keep.main(["list"])
    desk.go()
    capsys.readouterr()
    assert keep.main(["again", str(desk.run)]) == 0 and "All 1 starts of it are kept already" in capsys.readouterr().out
    (desk.home / "script" / "nothing.py").write_text("")
    monkeypatch.setattr(keep, "REPLAY", [str(desk.home / "script" / "nothing.py")])
    out = desk.home / "out"
    with pytest.raises(SystemExit, match="named twice"):
        keep.main(["replay", f"P-901={desk.run}", f"P-901={desk.home}", "--out", str(out)])
    assert len(desk.kept) == 1
    assert keep.main(["replay", f"P-901={desk.run}", "--out", str(out)]) == 1             # it ended with 0, and made no rooms
    assert record(desk.kept[-1])["state"] == "failed"


def test_the_list_knows_those_kept_by_hand(desk, capsys):
    at = desk.s3 / s3paths.PREFIXES["runs"]
    (at / "P-003" / "2026-12-31-1101-dcd6f546-reading-1").mkdir(parents=True)
    (at / "P-003" / "2026-12-31-1101-dcd6f546-reading-1" / "README.md").write_text("by hand")
    (at / "LIST-2026-12-31.md").write_text("a list")
    assert keep.main(["list"]) == 0
    (said,) = [x for x in capsys.readouterr().out.splitlines() if "P-003" in x]
    assert "by hand" in said and "2026-12-31 11:01" in said and "dcd6f546" in said


# ---- the run command itself, on a drawn house ----------------------------------------------------------------------------------------------------

def test_a_drawn_house_from_its_first_stop_to_its_draft_keeps_every_start(tmp_path, monkeypatch):
    (tmp_path / "desk").mkdir()
    desk = Desk(tmp_path / "desk", monkeypatch)
    monkeypatch.undo()
    monkeypatch.setattr(s3paths, "AWS", str(desk.home / "aws" / "aws"))
    monkeypatch.setattr(keep, "now", desk.clock)
    monkeypatch.setattr(keep, "sleep", desk.clock.sleep)
    monkeypatch.setattr(keep, "_claude", lambda: "9.9.9")     # the house's stand-in for the AI knows no such question
    (tmp_path / "house").mkdir()
    job = run_house.Job(tmp_path / "house")
    for k in ("PATH", "TMPDIR", "RUN_HOUSE_AI"):
        monkeypatch.setenv(k, job.env[k])

    def go(*more):
        return keep.main(["run", str(job.home / "in"), str(job.run), "--house", "P-901", *more])
    assert go() == 0
    job.sheets()
    assert go("--answered-by", "test") == 0
    job.yes()
    assert go("--answered-by", "test", "--no-answer") == 0
    kept = desk.kept
    assert [record(x)["state"] for x in kept] == ["waiting", "waiting", "finished"]
    assert [record(x)["goes_on_from"] for x in kept] == [None, kept[0].name, kept[1].name]
    last = kept[-1] / "run"
    answers = sorted(job.run.rglob("*_raw.json"))
    assert len(answers) >= 4 and all((last / p.relative_to(job.run)).read_bytes() == p.read_bytes() for p in answers)
    rooms = json.loads((last / "list" / "list.json").read_text())["rooms"]
    assert rooms and all(r["loops"] and r["storey"] for r in rooms.values())
    assert list((last / "draft").glob("*.xlsx")) and not [p for x in kept for p in x.rglob("*") if p.suffix in (".pdf", ".png")]
    assert {x["by"] for x in record(kept[-1])["stops"]} == {"test"}
    assert not [p for x in kept for p in x.rglob("shown.txt")]

    # what a kept run stands on: the same code, drawings and answers ask every question again in the same words, and draw every picture the same
    def asked(at):
        return sorted((x["at"], x["question"], x["options"]) for x in map(json.loads, (p.read_text() for p in (at / "questions").glob("*.json"))))
    whole = kept[1]                                           # the start that read the floor
    assert len(asked(whole)) == len(answers) == record(whole)["ai"]["questions"] and all(x[1] and x[0].startswith("floors/") for x in asked(whole))
    second = tmp_path / "second"
    for p in (whole / "run").rglob("answer.json"):
        (to := second / p.relative_to(whole / "run")).parent.mkdir(parents=True)
        to.write_bytes(p.read_bytes())
    shown = next((whole / "run" / "job").glob("*/question.json"))
    (second / shown.relative_to(whole / "run")).write_bytes(shown.read_bytes())
    assert keep.main(["run", str(job.home / "in"), str(second), "--house", "P-901", "--reading", "2", "--answered-by", "test"]) == 0
    again = desk.kept[-1]
    assert again.name.endswith("reading-2") and asked(again) == asked(whole)
    was, now = ({k: v["sha256"] for k, v in json.loads((x / "files.json").read_text()).items() if k.endswith((".png", "_raw.json"))} for x in (whole, again))
    assert was == now and sum(k.endswith(".png") for k in was) > 50


def test_a_question_that_goes_with_the_papers_is_kept_by_its_hash_alone_and_the_real_program_gets_it_as_it_was(tmp_path, monkeypatch):
    (real := tmp_path / "bin" / "claude").parent.mkdir()
    real.write_text(f"#!{sys.executable}\nimport json, os, sys\nprint(json.dumps([sys.argv[1:], os.environ['PATH']]))\nsys.exit(4)\n")
    real.chmod(0o755)
    monkeypatch.setenv("PATH", f"{real.parent}{os.pathsep}{os.environ['PATH']}")
    (home := tmp_path / "run").mkdir()
    (folder := tmp_path / "copy").mkdir()
    before = dict(os.environ)
    with keep.asking(folder, home) as env:
        assert dict(os.environ) == before and shutil.which("claude") == str(real)          # only the run it was made for finds it
        for at in (home, tmp_path):
            r = subprocess.run(["claude", "-p", "--model", "x", "What is it?\nSay."], cwd=at, env=env, capture_output=True, text=True, check=False)
            assert r.returncode == 4 and json.loads(r.stdout) == [["-p", "--model", "x", "What is it?\nSay."], os.environ["PATH"]]
        got = [json.loads(p.read_text()) for p in sorted((folder / "questions").iterdir())]
        assert [(x["at"], x["question"]) for x in got] == [(".", "What is it?\nSay."), (None, None)] and got[0]["sha256"] == got[1]["sha256"]
        r = subprocess.run(["claude", "--version"], cwd=home, env=env, capture_output=True, text=True, check=False)
        assert json.loads(r.stdout)[0] == ["--version"] and len(list((folder / "questions").iterdir())) == 2              # of the program, and no question
        shutil.rmtree(folder)                                 # it cannot be written down: the question goes on all the same
        assert subprocess.run(["claude", "x"], cwd=home, env=env, capture_output=True, text=True, check=False).returncode == 4
    assert shutil.which("claude", path=env["PATH"]) == str(real)


@pytest.mark.parametrize("folder", ["ai", "bim", "proto", "takeoff"])
def test_a_change_not_committed_in_any_code_that_a_run_goes_through_stands_in_its_version(tmp_path, folder):
    """W1.514: the reading asks the AI through `ai/`."""
    def git(*words):
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@b", *words], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / folder).mkdir()
    (tmp_path / folder / "a.py").write_text("1")
    git("add", "."), git("commit", "-qm", "a")
    was = keep._version_of(tmp_path)
    (tmp_path / folder / "a.py").write_text("2")
    (tmp_path / folder / "new.py").write_text("3")
    now = keep._version_of(tmp_path)
    assert was[1:] == ("", {}) and f"{folder}/a.py" in now[1] and list(now[2]) == [f"{folder}/new.py"]
