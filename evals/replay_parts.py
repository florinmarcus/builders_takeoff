"""What a replay has done already: put away house by house, taken up again by the same command, and put together from two machines (W1.557, issue 438).
Design: architecture/design/evals.md, "Replay". A play is taken up only where all that it stood on is the same; nothing is ever deleted."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import shutil
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import asdict
from importlib import metadata
from pathlib import Path

PLAY, DONE, ROWS, ASIDE, BUSY = "play.json", "done.json", "rows.json", "broken", "playing"
TOOL = ("evals/replay*.py", "bim/bimmodel/**/*.py")           # this checkout's own: the stand-in for the AI lays spaces over each other by the geometry of it
CODE = ("ai", "bim", "proto", "takeoff")                      # what a version is, where it is given as a folder
LIBRARIES = ("pymupdf", "numpy", "ifcopenshell", "openpyxl")                     # of this checkout: every version is played with them
STANDS_ON = ("gate1/answer.json", "gate2/*/*.json", "list/**/house.json", "floors/**/*.json", "floors/**/*.pdf", "floors/**/*_raw.json")           # of a saved run


def _hash(files: Iterable[tuple[str, Path]]) -> str:
    h = hashlib.sha256()
    for name, p in sorted(files):
        h.update(f"{name}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\0".encode())
    return h.hexdigest()[:16]


def _below(root: Path, patterns: Iterable[str]) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for x in patterns for p in root.glob(x) if p.is_file() and p.suffix != ".pyc"}


def saved_mark(run: Path) -> str:
    """Of the saved run: its answers, its settings and its sheets."""
    return _hash(_below(run, STANDS_ON).items())


def made_by(versions: Mapping[str, str]) -> dict:
    """All that the plays of one command have in common. `versions`: a commit each, or a folder, whose files speak for it."""
    folders = {v: _hash(_below(Path(v), (f"{part}/**/*" for part in CODE)).items()) for v in set(versions.values()) if Path(v).is_dir()}
    library = {x: metadata.version(x) for x in LIBRARIES if importlib.util.find_spec(x.lower())}
    return {"versions": {k: folders.get(v, v) for k, v in versions.items()}, "tool": _hash(_below(Path(__file__).resolve().parents[1], TOOL).items()),
            "with": {"python": sys.version.split()[0], **library}}


def _save(at: Path, what: object) -> None:
    """Whole or not at all."""
    at.parent.mkdir(parents=True, exist_ok=True)
    new = at.with_suffix(".new")
    new.write_text(json.dumps(what, indent=1), encoding="utf-8")
    new.replace(at)


def _read(at: Path) -> dict | None:
    try:
        return json.loads(at.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _whole(work: Path) -> dict | None:
    """The mark of a play that was put away whole; None: it is not there, or half written."""
    done = _read(work / DONE)
    return done if done and (work / ROWS).exists() and done["rows"] == _hash([(ROWS, work / ROWS)]) else None


@contextlib.contextmanager
def alone(out: Path) -> Iterator[None]:
    """One command at a time plays into a folder: what another has half written is no broken play. The lock goes with its process, however that ends."""
    import fcntl
    out.mkdir(parents=True, exist_ok=True)
    with (out / BUSY).open("w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("Stopped: another replay is still playing into this folder. Nothing was changed.") from None
        yield


def may_begin(out: Path, by: dict, houses: Sequence[str]) -> None:
    """A folder holds the plays of one pair of versions. Another pair, or a folder whose plays say nothing of it, is refused; nothing is written. So is one in use."""
    if (out / BUSY).exists():
        with alone(out):
            pass
    was = _read(out / PLAY)
    if there := [h for h in houses if (out / h).exists()] if was is None else [] if was["by"] == by else ["another version, or one made by another tool,"]:
        raise SystemExit(f"Stopped: a replay of {', '.join(there)} is there already under --out, and every run is kept. Nothing was changed. Give a new folder.")


def begin(out: Path, by: dict, names: Mapping[str, str], houses: Sequence[str], roles: Sequence[str]) -> None:
    """What this folder holds, written down."""
    was = _read(out / PLAY)
    _save(out / PLAY, {"by": by, "names": dict(names), "roles": list(roles), "houses": list(dict.fromkeys((*(was["houses"] if was else ()), *houses)))})


def put_aside(out: Path, works: Iterable[tuple[Path, Callable[[], dict]]]) -> None:
    """Before anything is played: every play that is half written, ended in a fault or stands on something else goes aside, so that no old one is taken for this
    command's. In the order they are played, and each mark is made when its turn comes: without its first play no other fits."""
    for work, mark in works:
        done = _whole(work)
        if work.exists() and (done is None or done["fault"] or done["stands_on"] != mark()):
            n = sum(1 for _ in (out / ASIDE).glob("*")) + 1
            (out / ASIDE).mkdir(exist_ok=True)
            shutil.move(work, out / ASIDE / f"{n} {work.parent.name} {work.name}")


def once(work: Path, mark: Callable[[], dict], play: Callable[[], object], back: Callable[[dict], object]) -> object:
    """A play that is there, or played now. Both ways it is read off the disk."""
    if not work.exists():
        x = play()
        _save(work / ROWS, asdict(x))
        _save(work / DONE, {"stands_on": mark(), "fault": bool(x.fault), "rows": _hash([(ROWS, work / ROWS)])})
    return back(_read(work / ROWS))


def joined(folders: Sequence[Path], where: Callable[[Path, str, str, str], Path], back: Callable[[dict], object]) -> tuple[dict, list[str], dict]:
    """The versions, the houses and the plays of several folders as one. Refused, in words: parts of other versions, a house in two, and one that is not done."""
    plays = [_read(f / PLAY) for f in folders]
    if none := [str(f) for f, x in zip(folders, plays, strict=True) if x is None]:
        raise SystemExit(f"Stopped: {', '.join(none)} holds no replay with a {PLAY}.")
    if any(x["by"] != plays[0]["by"] or x["roles"] != plays[0]["roles"] for x in plays):
        raise SystemExit("Stopped: the parts are of other versions, or were made by another version of this tool, of Python or of the PDF library. They make no one page.")
    got, houses, first = {}, [], None
    for f, x in zip(folders, plays, strict=True):
        for h in x["houses"]:
            if h in houses:
                raise SystemExit(f"Stopped: {h} is in two parts.")
            houses.append(h)
            for role in x["roles"]:
                done = _whole(work := where(f, h, role, x["names"]["new"]))
                first = done if role == "first" else first
                if not done or not first or done["stands_on"] != mark(h, role, x["by"], first["stands_on"]["saved"], where(f, h, "first", "")):
                    raise SystemExit(f"Stopped: {h} is not done. Start its part again with the command it was begun with.")
                got[h, role] = back(_read(work / ROWS))
    return plays[0]["names"], houses, got


def mark(house: str, role: str, by: dict, saved: str, first: Path) -> dict:
    """All that one play stands on; the others find each answer by the calls of the first."""
    return {"house": house, "role": role, "by": by, "saved": saved, "calls": _hash([(at.name, at)]) if role != "first" and (at := first / "calls.json").exists() else ""}


__all__ = ["alone", "begin", "joined", "made_by", "mark", "may_begin", "once", "put_aside", "saved_mark"]
