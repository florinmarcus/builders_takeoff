"""Every run keeps itself (W1.494, issue 464): round the run command, and round a replay, a new folder in S3 for each start. Design:
architecture/design/data-map.md, "Every run keeps itself".

    uv run python -m evals.keep run FOLDER RUN --house P-009 [--reading 2] [--answered-by person|test] [--code CHECKOUT]
        [--no-answer] [--read-again FLOOR] [--model NAME]
    uv run python -m evals.keep replay P-009=SAVED_RUN ... --out OUT [--of P-009=KEPT_FOLDER] [what evals.replay takes]
    uv run python -m evals.keep again RUN      | check RUN | list | try

The folder is taken before the run: no storage, no run. Ends with 3 where a run is not kept; else as the run command does. Our own test runs only."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from time import sleep

from evals import s3paths
from evals.replay_parts import PLAY
from evals.run import HOLDOUT

ROOT = Path(__file__).resolve().parents[1]
MOST_MB = 10                              # a run; more goes to the architect (ADR 0241)
NOT_KEPT = 3
GRACE_S = 20                              # how long what was broken off may take to end
AT_ONCE = 8                               # files on their way at the same time
# what a run writes in RUN, and nothing else goes along
PARTS = {"job", "gate1", "gate2", "gate3", "floors", "list", "draft", "earlier", "clock.json", "status.jsonl"}
OF_REPLAY = {"rows.json", "calls.json", "said.txt"}
KINDS = {".json", ".jsonl", ".txt", ".xlsx"}          # the rest, pages and pictures, by hash alone
PASSING = "shown.txt"                     # only says where a picture of the papers passed through
CODE = ("ai", "bim", "proto", "takeoff")
HOUSE, FOLDER = re.compile(r"[A-Z]-\d{3}"), re.compile(r"(\d{4}-\d\d-\d\d)-(\d\d)(\d\d)(\d\d)?-([0-9a-f]{8})-([\w-]+)")
# no run here opens one of these. This is the one list; architecture/design/evals.md shows it, and a test holds the two together. A blind test opens a
# house by a commit that takes it off. Of P-016 and P-018 nobody knows what they are: shut until somebody does. P-050 to P-069: a new set, shut until it
# is shared out by lot
# B-001 and B-003 are run (ADR 0279); they stay in HOLDOUT, which guards the firm's own take-offs
SHUT = HOLDOUT - {"B-001", "B-003"} | {"P-002", "P-004", "P-005", "P-006", "P-007", "P-008", "P-013", "P-016", "P-018", "P-027", "P-028", "P-029",
                  "P-033", "P-035", "P-037", "P-041", "P-042", "P-043", "P-044", "P-045", "P-047", "P-048",
                  *(f"P-{n:03}" for n in range(50, 70))}
REPLAY = ["-m", "evals.replay"]
NOT_TOLD = "not told"
QUESTIONS = "questions"
BEGUN, FILES, SENT, WHO, RUNNING = "begun.json", "files.json", "sent", "who.json", "running"


def now() -> datetime:
    return datetime.now(UTC)


def command(code: Path) -> Path:
    return code / "proto" / "w1451" / "run.py"


def _save(to: Path, what: object) -> None:
    """Whole or not at all."""
    (new := to.parent.with_name(f"{to.parent.name} {to.name}.new")).write_text(json.dumps(what, indent=1), encoding="utf-8")
    new.replace(to)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---- where a run's copies stand before they are sent: beside RUN -------------------------------------------------------------------------------------

def beside(home: Path) -> Path:
    """The folder of this RUN's copies, one for each start. In it `sent` marks one that is in S3, whole."""
    home = home.resolve()
    if any((p / ".git").exists() for p in (home, *home.parents)):
        raise SystemExit("Stopped: RUN must be outside every checkout. It holds a firm's drawings.")
    return home.with_name(f"{home.name} kept")


def starts(at: Path) -> list[Path]:
    return sorted((p.parent for p in at.glob(f"*/*/{BEGUN}")), key=lambda p: p.name)


def begun_here(home: Path, what: str) -> list[Path]:
    """The starts of this RUN. None: it is mistyped, or another machine's, and a command that finds nothing never says yes."""
    if not (some := starts(beside(home))):
        raise SystemExit(f"Stopped: no run was kept from {home} on this machine, so nothing was {what}. Of a replay, give its --out folder.")
    return some


def unsent(at: Path) -> list[Path]:
    return [p for p in starts(at) if not (p.parent / f"{p.name}.{SENT}").exists()]


# ---- the code it runs on -----------------------------------------------------------------------------------------------------------------------------

def _git(code: Path, *more: str) -> str:
    r = subprocess.run(["git", *more], cwd=code, capture_output=True, text=True, check=False)
    if r.returncode:
        raise SystemExit(f"Stopped: which version of the code {code} holds is not known (git {more[0]} ended with {r.returncode}).")
    return r.stdout


def _new_files(code: Path) -> list[str]:
    return [x for x in _git(code, "ls-files", "--others", "--exclude-standard", "-z", "--", *CODE).split("\0") if x]


def _version_of(code: Path) -> tuple[str, str, dict[str, str]]:
    """The commit, and what stands beside it in the code that runs: the changes, and each new file by its hash."""
    return _git(code, "rev-parse", "HEAD").strip(), _git(code, "diff", "HEAD", "--binary", "--", *CODE), {x: _hash(code / x) for x in _new_files(code)}


# ---- begun: a folder of its own in S3, before anything is run ----------------------------------------------------------------------------------------

def key(folder: Path) -> str:
    return f"{s3paths.PREFIXES['runs']}{folder.parent.name}/{folder.name}/"


def begin(at: Path, house: str, what: str, code: Path, more: Mapping) -> Path:
    """The folder's local copy, once S3 holds its first file. One that is there already is somebody else's: the next second is ours."""
    commit, diff, new = _version_of(code)
    while True:
        t = now()
        folder = at / house / f"{t:%Y-%m-%d-%H%M%S}-{commit[:8]}-{what}"
        if not folder.exists():
            with tempfile.TemporaryDirectory() as tmp:
                _save(first := Path(tmp) / BEGUN, {
                    "house": house, "what": what, "began": t.isoformat(timespec="seconds"), "id": os.urandom(16).hex(),
                    "code": {"commit": commit, "committed": not diff and not new, "folder": str(code)}, **more})
                try:
                    send(key(folder) + BEGUN, first)
                except s3paths.There:
                    pass
                except s3paths.NotDone as x:
                    raise SystemExit(f"Stopped: the run was not begun, as it could not be kept. The storage said: {x}\n"
                                     f"Log in (aws login --remote --region {s3paths.REGION}), then start it again.") from None
                else:
                    folder.mkdir(parents=True)
                    _running(folder)
                    shutil.copy(first, folder / BEGUN)
                    break
        print("A run of this second is there already: this one begins with the next.", flush=True)
        sleep(1 - t.microsecond / 1e6)
    if diff:
        (folder / "changes.diff").write_text(diff, encoding="utf-8")
    for x in new:
        (to := folder / "changes" / x).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(code / x, to)
    return folder


def send(to: str, path: Path) -> None:
    """One file. There already with the same bytes: the answer to an earlier try was lost, and it is as good as sent."""
    try:
        s3paths.put_new(to, path)
    except s3paths.There:
        with tempfile.TemporaryDirectory() as tmp:
            s3paths.get(to, Path(tmp) / "there")
            if (Path(tmp) / "there").read_bytes() != path.read_bytes():
                raise s3paths.There(f"another file stands there already, and it was not touched: {path.name}") from None


# ---- the questions to the AI ---------------------------------------------------------------------------------------------------------------------------

# stands before the `claude` program: writes the question down as it was sent, and hands over to it. Whatever goes wrong with the writing, the question goes on.
# One asked outside RUN is of the job's papers, which may name people: only its hash
ASKED = """#!{python} -I
import hashlib, json, os, sys, time
try:
    at, said = os.path.relpath(os.getcwd(), {home!r}), sys.argv[-1]
    ours = at.split(os.sep)[0] != os.pardir
    if sys.argv[1:] != ["--version"]:                         # that is of the program, and no question
        with open(os.path.join({to!r}, f"{{time.time_ns()}}-{{os.getpid()}}.json"), "x", encoding="utf-8") as f:
            json.dump({{"at": at if ours else None, "options": sys.argv[1:-1],
                       "sha256": hashlib.sha256(said.encode()).hexdigest(), "question": said if ours else None}}, f)
except Exception:
    pass
os.environ["PATH"] = {path!r}
os.execv({real!r}, [{real!r}, *sys.argv[1:]])
"""


@contextlib.contextmanager
def asking(folder: Path, home: Path) -> Iterator[dict[str, str]]:
    """The surroundings in which each question to the AI is kept, in `questions/`. No other run can find them."""
    env, real = dict(os.environ), shutil.which("claude")
    if not real:
        yield env
        return
    (folder / QUESTIONS).mkdir()
    with tempfile.TemporaryDirectory(prefix="bt-asked-") as tmp:
        (at := Path(tmp) / "claude").write_text(ASKED.format(
            python=sys.executable, home=str(home), to=str(folder / QUESTIONS), path=env.get("PATH", ""), real=os.path.abspath(real)))
        at.chmod(0o755)
        yield {**env, "PATH": f"{tmp}{os.pathsep}{env.get('PATH', '')}"}


# ---- the run -----------------------------------------------------------------------------------------------------------------------------------------

def start(cmd: Sequence[str], folders: Sequence[Path], env: Mapping[str, str] | None = None) -> tuple[int, bool]:
    """What it ended with, and whether it was broken off. A stop by hand, or a terminal that closes, goes on to it and to all it started, and then it is kept
    as any other. Were this one killed outright, the run would go on alone: so which processes they are is written down beside each folder."""
    broken = []
    p = subprocess.Popen([sys.executable, *cmd], cwd=ROOT, env=env, start_new_session=True)
    for f in folders:
        _running(f, p.pid)

    def off(how: int, _frame: object) -> None:
        broken.append(how)
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, how)
    before = {s: signal.signal(s, off) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        ended = p.wait()
        if broken:                                            # all it started stops with it, before a file is copied
            _gone(p.pid)
        return ended, bool(broken)
    finally:
        for s, was in before.items():
            signal.signal(s, was)


def _gone(group: int) -> None:
    with contextlib.suppress(ProcessLookupError):
        for _ in range(GRACE_S * 10):
            os.killpg(group, 0)
            sleep(0.1)
        os.killpg(group, signal.SIGKILL)


def _boot() -> str:
    """Which start of the machine this is: a process of an earlier one is over, whatever has its number now."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return NOT_TOLD


def _running(folder: Path, run: int | None = None) -> None:
    _save(folder.parent / f"{folder.name}.{RUNNING}", {"boot": _boot(), "keeps": os.getpid(), "runs": run})


def alive(folder: Path) -> bool:
    """Whether the one that keeps it is at work, or the run or anything it started. Where that cannot be told: yes."""
    at = folder.parent / f"{folder.name}.{RUNNING}"
    if not at.exists():
        return True
    x = _read(at)
    if NOT_TOLD not in (x["boot"], here := _boot()) and x["boot"] != here:
        return False

    def there(ask: Callable[[int, int], None], number: int | None) -> bool:
        try:
            return number is not None and ask(number, 0) is None
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
    return there(os.kill, x["keeps"]) or there(os.killpg, x["runs"])


def questions(home: Path) -> list[Path]:
    return sorted(p.parent for part in ("job", "gate1", "gate2", "gate3") for p in (home / part).rglob("question.json"))


def answers(home: Path) -> dict[str, str]:
    """Each answer on file at a stop, by its folder and its bytes: one that was changed is a new one."""
    return {f"{p.parent.relative_to(home).as_posix()} {_hash(p)}": ""
            for part in ("job", "gate1", "gate2", "gate3") for p in sorted((home / part).rglob("answer.json"))}


def who(home: Path, at: Path, by: str | None) -> dict[str, str]:
    known = _read(at / WHO) if (at / WHO).exists() else {}
    new = [k for k in answers(home) if k not in known]
    if new and not by:
        raise SystemExit(f"Stopped: {len(new)} answers in RUN are new, and who gave them is not said. Add --answered-by person, or --answered-by test.")
    return {**known, **dict.fromkeys(new, by)}


def run(a: argparse.Namespace) -> int:
    from proto.w1451.steps import Scripts
    home, at, code = a.run.resolve(), beside(a.run), a.code.resolve()
    _free(at, a.run)
    if not a.folder.is_dir():
        raise SystemExit(f"Stopped: there is no folder {a.folder}.")
    earlier = starts(at)
    if other := {p.parent.name for p in earlier} - {a.house}:
        raise SystemExit(f"Stopped: this RUN was kept as {', '.join(sorted(other))} before.")
    by = who(home, at, a.answered_by)
    of = Scripts(a.folder.resolve())
    try:
        pages = [p.file for p in of.pages()]
        drawings = [{"file": f, "sha256": _hash(a.folder / f), "pages": pages.count(f)} for f in dict.fromkeys(pages)]
    except (RuntimeError, ValueError) as x:                   # a PDF that cannot be opened: the run command says so itself, and that is kept too
        drawings = f"not told: a file could not be opened ({type(x).__name__})"
    more = [*(["--no-answer"] if a.no_answer else []), *(["--read-again", a.read_again] if a.read_again else []), *(["--model", a.model] if a.model else [])]
    from_ = earlier[-1].name if earlier else "a start that was not kept" if (home / "status.jsonl").exists() else None
    more_of = {"claude": _claude(), "effort": _effort(), "made_with": _made_with()}
    _free(at, a.run)                                          # again, as all this took its time
    folder = begin(at, a.house, f"reading-{a.reading}", code, {
        "asked": more, "goes_on_from": from_, "drawings": drawings, "shut": of.shut(), **more_of})
    _save(at / WHO, by)
    with asking(folder, home) as env:
        ended, broken = start([str(command(code)), str(a.folder.resolve()), str(home), *more], [folder], env)
    return (ended or int(broken)) if _kept(folder, a.run, lambda: pack(folder, home, ended, broken)) else NOT_KEPT


def _free(at: Path, home: Path) -> None:
    if left := unsent(at):
        raise SystemExit(f"Stopped: {len(left)} earlier runs here are not kept yet. First type: python -m evals.keep again '{home}'")


def _claude() -> str:
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        r = subprocess.run(["claude", "--version"], capture_output=True, text=True, check=False, timeout=60, stdin=subprocess.DEVNULL)
        return r.stdout.strip() or NOT_TOLD
    return NOT_TOLD


def _made_with() -> dict[str, str]:
    """What draws the pictures, beside the code: another version of it may draw a dot otherwise."""
    import pymupdf
    return {"python": sys.version.split()[0], "pymupdf": pymupdf.VersionBind, "mupdf": pymupdf.VersionFitz}


def _effort() -> dict[str, str] | str:
    """No answer of the AI tells it, and the run command asks for none: what the machine sets for the `claude` program."""
    return {k: v for k, v in sorted(os.environ.items()) if k.startswith("CLAUDE") and "EFFORT" in k} or NOT_TOLD


# ---- what is kept of it ------------------------------------------------------------------------------------------------------------------------------

def pack(folder: Path, home: Path, ended: int | None, broken: bool) -> None:
    """The copy of one start, as it ended, its record last: `home` goes on changing at the next start, the copy does not."""
    begun = _read(folder / BEGUN)
    code = Path(begun["code"]["folder"])
    (folder / "run").mkdir(exist_ok=True)
    if "versions_of" in begun:
        roots, shut = {p.name: p for p in sorted(home.glob("*")) if p.is_dir()}, set()
        state = "finished" if _whole(roots.values()) and not broken and (ended or 0) >= 0 else "failed"         # below 0: it was killed, with an older play beside it, maybe
        its = {"versions": list(roots)}
        found = {f"{n}/{k}": p for n, r in roots.items() for k, p in _files(r).items()
                 if k in OF_REPLAY or k.startswith("in/") or k.startswith("run/") and k.split("/")[1] in PARTS}
    else:
        asks = code / "bim" / "run" / "ask_job.py"            # code that did not take the papers' words out of what the AI said of the job
        shut = set() if asks.exists() and "def bare(" in asks.read_text(encoding="utf-8") else {"job"}
        state = "failed" if ended != 0 or broken else "finished" if list((home / "draft").glob("*.xlsx")) else "waiting"
        its = _of_reading(folder, home)
        every = _files(home)
        found = {k: p for k, p in every.items() if k.split("/")[0] in PARTS}
        if other := sorted({k.split("/")[0] for k in every} - PARTS):
            its["other_parts_of_run"] = len(other)
            print(f"Not kept, as the run command does not write it: {', '.join(other)}")
    files = {}
    for k, p in found.items():
        is_kept = p.suffix in KINDS and p.name != PASSING and k.split("/")[0] not in shut and "/in/" not in k and "/run/job/" not in k
        if is_kept:
            (to := folder / "run" / k).parent.mkdir(parents=True, exist_ok=True)
            p = shutil.copy(p, to)
        files[k] = {"sha256": _hash(p), "bytes": p.stat().st_size, "kept": is_kept}
    _save(folder / FILES, files)
    before = (folder / "changes.diff").read_text(encoding="utf-8") if (folder / "changes.diff").exists() else ""
    was = {p.relative_to(folder / "changes").as_posix(): _hash(p) for p in (folder / "changes").rglob("*") if p.is_file()}
    _save(folder / f"record-{state}.json", {
        **begun, "ended": now().isoformat(timespec="seconds"), "state": state, "ended_with": ended, "broken_off": broken,
        "code_changed_while_it_ran": _version_of(code) != (begun["code"]["commit"], before, was) if code.is_dir() else NOT_TOLD,
        "prompts": _prompts(code), **its})


def _files(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file() and not p.is_symlink()}


def _whole(parts: Iterator[Path]) -> bool:
    """A replay is finished where each version it played has its rooms, the new one among them, and none broke off."""
    rows = {p.name: _read(p / "rows.json") if (p / "rows.json").exists() else None for p in parts}
    return any(k.startswith("new ") for k in rows) and all(x is not None and not x["fault"] for x in rows.values())


def _prompts(code: Path) -> dict[str, str]:
    return {p.relative_to(code).as_posix(): _hash(p) for part in CODE for p in sorted((code / part).rglob("prompts/*")) if p.is_file()}


def _of_reading(folder: Path, home: Path) -> dict:
    from bim.reader.floor.asked import programs
    at = folder.parents[1]
    by = _read(at / WHO) if (at / WHO).exists() else {}
    stops = []
    for q in questions(home):
        name, answer = q.relative_to(home).as_posix(), q / "answer.json"
        got = _hash(answer) if answer.exists() else None
        stops.append({"at": name, "answer": got, "by": by.get(f"{name} {got}", NOT_TOLD) if got else "nobody"})
    raw = [p for part in ("job", "floors") for p in sorted((home / part).rglob("*_raw.json"))]
    return {"stops": stops, "ai": {"questions": len(list((folder / QUESTIONS).glob("*.json"))),
                                   "answers": {p.relative_to(home).as_posix(): _version(p) for p in raw},
                                   "programs": programs(sorted(p.parent for part in ("job", "floors") for p in (home / part).rglob("ai.jsonl"))) or [NOT_TOLD]}}


def _version(raw: Path) -> str:
    """Which version gave an answer, as the answer itself says; of what the job is, as each of the answers kept there says, for no more of them is kept."""
    from bim.reader.floor.ask import answered_by
    printed = raw.read_text(encoding="utf-8")
    with contextlib.suppress(ValueError, KeyError, TypeError):
        each = [x.get("answered_by") or [NOT_TOLD] for x in json.loads(printed)["answers"]]
        return ", ".join(sorted({v for by in each for v in by})) or NOT_TOLD
    return ", ".join(answered_by(printed)) or NOT_TOLD


# ---- sent, or said loudly ----------------------------------------------------------------------------------------------------------------------------

def _kept(folder: Path, home: Path, copy: Callable[[], None] = lambda: None, most_mb: float | None = None) -> bool:
    """Copied, where it is not yet, and sent. Whatever goes wrong with either is said, and never taken for done."""
    try:
        copy()
        ship(folder, MOST_MB if most_mb is None else most_mb)
    except (OSError, ValueError, SystemExit) as x:
        print(f"\n{'!' * 80}\nNOT KEPT: {folder.parent.name}/{folder.name}. This run does not count as done.\nWhy: {x}\n"
              f"It stands in {folder}. Delete nothing. To send it, type: python -m evals.keep again '{home}'\n{'!' * 80}", flush=True)
        return False
    print(f"\nKept: {folder.parent.name}/{folder.name}", flush=True)
    return True


def ship(folder: Path, most_mb: float) -> None:
    """Every file of the copy, the record last: a folder with a record is whole."""
    (record,) = folder.glob("record-*.json")
    some = {k: p for k, p in _files(folder).items() if p != record}
    if (mb := sum(p.stat().st_size for p in (*some.values(), record)) / 1e6) > most_mb:
        raise s3paths.NotDone(f"it is {mb:.1f} MB, and {most_mb:g} MB is the most. Ask the architect, then add --up-to {int(mb) + 1}")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(lambda k: send(key(folder) + k, some[k]), some))
    send(key(folder) + record.name, record)
    (folder.parent / f"{folder.name}.{SENT}").write_text("")


def again(a: argparse.Namespace) -> int:
    some, left, bad = begun_here(a.run, "sent"), unsent(beside(a.run)), 0
    if not left:
        print(f"All {len(some)} starts of it are kept already.")

    def ended(folder: Path) -> None:
        begun = _read(folder / BEGUN)
        pack(folder, a.run.resolve() / begun["house"] if "versions_of" in begun else a.run.resolve(), None, True)
    for folder in left:
        copied = list(folder.glob("record-*.json"))
        if not copied and not a.ended and alive(folder):      # killed outright, before it could say how it ended
            raise SystemExit(f"Stopped: {folder.name} is still running, or that cannot be told. Wait for it. "
                             "Where you looked and nothing of it runs, add --ended.")
        bad += not _kept(folder, a.run, (lambda: None) if copied else (lambda folder=folder: ended(folder)), a.up_to)
    return NOT_KEPT if bad else 0


def check(a: argparse.Namespace) -> int:
    """Every kept file of this RUN fetched back, and laid beside its copy."""
    some = begun_here(a.run, "checked")
    bad = len(left := unsent(beside(a.run)))
    print(*(f"{f.name}: not kept yet" for f in left), sep="\n", end="\n" if left else "")
    for folder in (f for f in some if f not in left):
        mine, there = _files(folder), {k.removeprefix(key(folder)) for k in s3paths.keys(key(folder))}
        unlike = sorted(set(mine) ^ there)
        with tempfile.TemporaryDirectory() as tmp:
            for n, k in enumerate(sorted(set(mine) & there)):
                s3paths.get(key(folder) + k, to := Path(tmp) / str(n))
                unlike += [k] if to.read_bytes() != mine[k].read_bytes() else []
        bad += bool(unlike)
        said = f"{len(unlike)} missing or unlike: {', '.join(unlike)}" if unlike else "all fetched back equal"
        print(f"{folder.parent.name}/{folder.name}: {len(mine)} files, {said}")
    return int(bool(bad))


def attempt() -> int:
    """One harmless try of the storage, in a new folder of its own: a second write to a name is refused, and the first is fetched back as it was."""
    to = f"{s3paths.PREFIXES['runs']}_try/{now():%Y-%m-%d-%H%M%S}-{os.urandom(4).hex()}/try.txt"
    with tempfile.TemporaryDirectory() as tmp:
        (one := Path(tmp) / "one").write_text("the first")
        (two := Path(tmp) / "two").write_text("the second")
        s3paths.put_new(to, one)
        try:
            s3paths.put_new(to, two)
        except s3paths.There as x:
            s3paths.get(to, back := Path(tmp) / "back")
            if back.read_bytes() != one.read_bytes():
                raise SystemExit("Stopped: what was fetched back is not what was written. Keep no run before that is settled.") from None
            print(f"The storage refuses a second write to a name ({x}), and gave the first back as it was. Written: {to}")
            return 0
    raise SystemExit("Stopped: the storage took a second write to the same name. Keep no run before that is settled.")


# ---- a replay ----------------------------------------------------------------------------------------------------------------------------------------

def replay(a: argparse.Namespace, more: Sequence[str]) -> int:
    for x in a.houses:
        house(x.partition("=")[0])
    if REPLAY[0] == "-m" and not (ROOT / "evals" / "replay.py").exists():
        raise SystemExit("Stopped: evals/replay.py is not in this checkout.")
    at, out, said = beside(a.out), a.out.resolve(), dict(x.split("=", 1) for x in a.of)
    _free(at, a.out)
    houses, of = dict(x.partition("=")[::2] for x in a.houses), {}
    if len(houses) < len(a.houses):
        raise SystemExit("Stopped: a house is named twice, and only one of the two would be kept.")
    for h, saved in houses.items():
        mine = [p.name for p in starts(beside(Path(saved))) if p.parent.name == h]
        of[h] = said.get(h) or (mine[-1] if mine else "")
        if not re.fullmatch(r"[\w-]+", of[h]):
            raise SystemExit(f"Stopped: which kept reading of {h} is played is not known. Add --of {h}=KEPT_FOLDER, as `python -m evals.keep list` names it.")
        if (out / h).exists() and not (out / PLAY).exists():
            raise SystemExit(f"Stopped: a replay of {h} is there already under --out, and every run is kept. Give a new folder.")
    asked = [*REPLAY, *a.houses, "--out", str(out), "--new", a.new, *more]
    if (out / PLAY).exists() and subprocess.run([sys.executable, *asked, "--may-begin"], cwd=ROOT, check=False).returncode:          # one broken off goes on (W1.557)
        raise SystemExit("Stopped: the replay does not go on in that folder, as it says above. Nothing was begun, and nothing kept.")
    with _code_of(a.new) as code:
        its = {"asked": [*more, "--new", a.new], "claude": "none: a stand-in gives the saved answers", "made_with": _made_with()}
        folders = {h: begin(at, h, f"replay-of-{of[h]}", code, {**its, "versions_of": of[h]}) for h in houses}
        ended, broken = start(asked, list(folders.values()))
        done = [_kept(f, a.out, lambda h=h, f=f: pack(f, out / h, ended, broken)) for h, f in folders.items()]          # every one is tried
    if not all(done):
        return NOT_KEPT
    return ended or int(not all(list(f.glob("record-finished.json")) for f in folders.values()))          # one that made no rooms is not done


@contextlib.contextmanager
def _code_of(version: str) -> Iterator[Path]:
    """The new version's code: a folder that holds it, this checkout, or that commit in a checkout for as long as this lasts."""
    if Path(version).is_dir():
        yield Path(version).resolve()
    elif _git(ROOT, "rev-parse", f"{version}^{{commit}}") == _git(ROOT, "rev-parse", "HEAD"):
        yield ROOT
    else:
        with tempfile.TemporaryDirectory(prefix="bt-keep-") as tmp:
            _git(ROOT, "worktree", "add", "--detach", "--quiet", f"{tmp}/code", version)
            try:
                yield Path(tmp) / "code"
            finally:
                _git(ROOT, "worktree", "remove", "--force", f"{tmp}/code")


# ---- the list ----------------------------------------------------------------------------------------------------------------------------------------

def listed(keys: Sequence[str]) -> list[str]:
    """Every run, oldest first, out of the names in the storage alone: nothing has to be opened, and no list has to be kept."""
    runs: dict[tuple[str, str], set[str]] = {}
    for k in keys:
        at, _, rest = k.removeprefix(s3paths.PREFIXES["runs"]).partition("/")
        name, _, file = rest.partition("/")
        if HOUSE.fullmatch(at) and file:
            runs.setdefault((name, at), set()).add(file)
    out = ["| Began, UTC | House | Version | What | How it ended |", "|---|---|---|---|---|"]
    for (name, at), files in sorted(runs.items()):
        none = "begun, and not kept: still running, or lost" if BEGUN in files else "kept by hand"
        ended = next((f[7:-5] for f in files if re.fullmatch(r"record-\w+\.json", f)), none)
        m = FOLDER.fullmatch(name)
        when = f"{m[1]} {m[2]}:{m[3]}{f':{m[4]}' if m[4] else ''}" if m else NOT_TOLD
        out.append(f"| {when} | {at} | {m[5] if m else NOT_TOLD} | {m[6] if m else name} | {ended} |")
    if not runs:
        raise SystemExit("Stopped: the storage names no run. There are some, so this is the wrong place or the wrong login.")
    return [*out, "", f"{len(runs)} starts and replays.",
            "The start that holds a run whole, to its draft, is the last one \"finished\"; those \"waiting\" before it hold less."]


# ---- the command -------------------------------------------------------------------------------------------------------------------------------------

def house(x: str) -> str:
    if not HOUSE.fullmatch(x) or x in SHUT:
        raise SystemExit("Stopped: a house goes by an id like P-014, never by a name, and the shut ones are not run.")
    return x


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="A run, or a replay, that keeps itself in our storage.", allow_abbrev=False)
    sub = ap.add_subparsers(dest="do", required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    r.add_argument("folder", type=Path)
    r.add_argument("run", type=Path)
    r.add_argument("--house", required=True)
    r.add_argument("--reading", type=int, default=1, help="1, or 2 for a second reading of the same house by the same version")
    r.add_argument("--answered-by", choices=("person", "test"), help="who gave the answers at the stops that are new since the last start")
    r.add_argument("--code", type=Path, default=ROOT, help="another checkout, whose run command is started")
    r.add_argument("--no-answer", action="store_true")
    r.add_argument("--read-again", metavar="FLOOR")
    r.add_argument("--model")
    p = sub.add_parser("replay", allow_abbrev=False)
    p.add_argument("houses", nargs="+", metavar="ID=SAVED_RUN")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--of", action="append", default=[], metavar="ID=KEPT_FOLDER", help="which kept reading is played, where SAVED_RUN was not kept from here")
    p.add_argument("--new", default="HEAD")
    g = sub.add_parser("again", allow_abbrev=False)
    g.add_argument("run", type=Path)
    g.add_argument("--up-to", type=float, metavar="MB", help="more than the most, with the architect's yes")
    g.add_argument("--ended", action="store_true", help="you looked: nothing of that run is at work any more")
    sub.add_parser("check", allow_abbrev=False).add_argument("run", type=Path)
    sub.add_parser("try", allow_abbrev=False)
    sub.add_parser("list", allow_abbrev=False)
    a, more = ap.parse_known_args(argv)
    if more and a.do != "replay":
        ap.error(f"not known: {' '.join(more)}")
    if a.do == "run":
        house(a.house)
        return run(a)
    if a.do == "replay":
        return replay(a, more)
    if a.do == "again":
        return again(a)
    try:
        if a.do == "check":
            return check(a)
        if a.do == "try":
            return attempt()
        print("\n".join(listed(s3paths.keys(s3paths.PREFIXES["runs"]))))
    except s3paths.NotDone as x:
        raise SystemExit(f"Stopped: the storage did not answer: {x}") from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
