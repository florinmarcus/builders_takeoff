"""tools/night.py (ADR 0039): the loop around the night manager, with a fake manager and fake workers."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import night  # noqa: E402


class Proc:
    def __init__(self, rc=0):
        self.rc, self.returncode, self.killed = rc, None, False

    def poll(self):
        return self.returncode

    def kill(self):
        self.killed, self.returncode = True, -9


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def make(tmp_path, manager, spawn, clock=None, until=None):
    now = dt.datetime(2026, 12, 8, 22, 0)
    return night.Night(tmp_path, "bypassPermissions", until, manager=manager,
                       spawn=spawn, clock=clock or Clock(), now=lambda: now)


def test_open_questions_skips_answered(tmp_path):
    q = tmp_path / "questions"
    q.mkdir()
    (q / "a.md").write_text("?")
    (q / "b.md").write_text("?")
    (q / "b.answer.md").write_text("yes")
    assert [p.name for p in night.open_questions(tmp_path)] == ["a.md"]


def test_limited_and_until():
    assert night.limited("Claude usage limit reached, resets 3am") and not night.limited("all done")
    now = dt.datetime(2026, 12, 8, 22, 0)
    assert night.until_time("07:30", now) == dt.datetime(2026, 12, 9, 7, 30)
    assert night.until_time("23:00", now) == dt.datetime(2026, 12, 8, 23, 0)


def test_brief_worker_result_done(tmp_path):
    calls, procs = [], []

    def manager(state, mode, reason):
        calls.append(reason)
        if len(calls) == 1:
            (state / "next-brief.md").write_text("W1.33 step 2")
        else:
            (state / "DONE").write_text("")    # a manager that tries to end the run
        return 0, "ok"

    def spawn(state, brief, mode):
        assert brief.name == "brief-1.md" and brief.read_text() == "W1.33 step 2"
        procs.append(Proc())
        return procs[-1]

    n = make(tmp_path, manager, spawn)
    n.tick()                                   # idle: manager writes a brief
    n.tick()                                   # loop starts the worker
    assert n.worker is procs[0] and not (tmp_path / "next-brief.md").exists()
    (tmp_path / "worker" / "result.md").write_text("done")
    procs[0].returncode = 0
    n.tick()                                   # worker finished: manager woken, writes DONE
    assert "finished" in calls[1] and n.done() is None   # ADR 0040: the manager cannot end the run


def test_question_wakes_manager_at_most_every_10_minutes(tmp_path):
    calls = []
    clock = Clock()

    def manager(state, mode, reason):
        calls.append(reason)
        return 0, ""

    n = make(tmp_path, manager, lambda *a: Proc(), clock)
    n.worker = Proc()                          # a worker is running
    (tmp_path / "questions" / "scale.md").write_text("two scales on P12?")
    n.tick()
    clock.t += 60
    n.tick()
    assert len(calls) == 1 and "scale.md" in calls[0]
    clock.t += night.QUESTION_EVERY
    n.tick()
    assert len(calls) == 2


def test_worker_without_result_is_blocked_and_limit_reruns(tmp_path):
    clock = Clock()
    n = make(tmp_path, lambda *a: (0, ""), lambda *a: Proc(), clock)
    (tmp_path / "next-brief.md").write_text("task")
    n.tick()
    n.worker.returncode = 1
    n.tick()
    assert (tmp_path / "worker" / "result.md").read_text().startswith("blocked: worker exited 1")
    (tmp_path / "next-brief.md").write_text("task 2")
    n.tick()
    (tmp_path / "worker" / "log.txt").write_text("Error: usage limit reached")
    n.worker.returncode = 1
    n.tick()                                   # limit: same brief back, loop pauses
    assert (tmp_path / "next-brief.md").read_text() == "task 2" and n.worker is None
    calls = []
    n.manager = lambda *a: calls.append(a) or (0, "")
    n.tick()
    assert calls == [] and not (tmp_path / "worker" / "brief-3.md").exists()


def test_long_worker_is_stopped(tmp_path):
    clock = Clock()
    n = make(tmp_path, lambda *a: (0, ""), lambda *a: Proc(), clock)
    (tmp_path / "next-brief.md").write_text("task")
    n.tick()
    clock.t += night.WORKER_HOURS * 3600 + 1
    n.tick()
    assert n.worker.killed


def test_stop_file_and_morning(tmp_path):
    n = make(tmp_path, lambda *a: (0, ""), lambda *a: Proc(), until=dt.datetime(2026, 12, 8, 21, 0))
    assert n.done() == "until time"
    forever = make(tmp_path / "x", lambda *a: (0, ""), lambda *a: Proc())
    assert forever.until is None and forever.done() is None   # no --until: only STOP ends the run
    n2 = make(tmp_path, lambda *a: (0, ""), lambda *a: Proc())
    (tmp_path / "STOP").write_text("")
    assert n2.run(sleep=lambda s: None) == "STOP file"


def test_worker_that_cannot_start_wakes_manager(tmp_path):
    calls = []

    def spawn(*a):
        raise BrokenPipeError("claude exited")

    n = make(tmp_path, lambda s, m, r: calls.append(r) or (0, ""), spawn)
    (tmp_path / "next-brief.md").write_text("task")
    n.tick()
    assert n.worker is None and "could not start" in calls[0]
    assert (tmp_path / "worker" / "result.md").read_text().startswith("blocked: could not start worker 1")


def test_limit_words_in_the_middle_of_a_log_are_not_a_limit_and_reruns_are_capped(tmp_path):
    assert not night.limited("reading takeoff code about rate limit handling\n" + "line\n" * 10 + "Error: tests fail")
    clock = Clock()
    woken = []
    n = make(tmp_path, lambda s, m, r: woken.append(r) or (0, ""), lambda *a: Proc(), clock)
    for _ in range(night.LIMIT_RERUNS + 1):
        if not (tmp_path / "next-brief.md").exists():
            (tmp_path / "next-brief.md").write_text("task")
        clock.t = n.paused_until
        n.tick()                               # start
        (tmp_path / "worker" / "log.txt").write_text("Error: usage limit reached")
        n.worker.returncode = 1
        n.tick()                               # finished with a limit
    assert not (tmp_path / "next-brief.md").exists() and any("finished" in r for r in woken)
    assert (tmp_path / "worker" / "result.md").read_text().startswith("blocked: worker exited 1")


def test_a_failing_tick_does_not_end_the_run(tmp_path):
    n = make(tmp_path, lambda *a: (0, ""), lambda *a: Proc())
    seen = []

    def bad_tick():
        seen.append(1)
        if len(seen) == 2:
            (tmp_path / "STOP").write_text("")
        raise RuntimeError("boom")

    n.tick = bad_tick
    assert n.run(sleep=lambda s: None) == "STOP file" and len(seen) == 2
    assert "tick failed: RuntimeError" in (tmp_path / "loop.log").read_text()


def test_manager_usage_limit_pauses_the_loop(tmp_path):
    clock = Clock()
    calls = []
    n = make(tmp_path, lambda s, m, r: calls.append(r) or (1, "Claude usage limit reached"), lambda *a: Proc(),
             clock)
    n.tick()                                   # idle: manager woken, hits the limit
    assert len(calls) == 1 and n.paused_until == clock.t + night.LIMIT_WAIT
    clock.t += night.LIMIT_WAIT - 1
    (tmp_path / "questions" / "q.md").write_text("?")
    n.tick()                                   # still paused: no call
    assert len(calls) == 1
    clock.t += 1
    n.tick()
    assert len(calls) == 2
