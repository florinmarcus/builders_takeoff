"""What build.py works out from the drawing alone, kept between its runs (W1.387): a reading runs it eight times on one plan, and most of the work
is the same each time. Kept beside the config, outside git, never in the reading: each piece under a hash of all that it is made from, so
a changed input is another piece, not an old answer. Deleting the folder costs time only.
"""
from __future__ import annotations

import hashlib
import pickle
import platform
import tempfile
import time
import zlib
from collections.abc import Callable
from contextlib import suppress
from importlib import metadata
from pathlib import Path
from typing import TypeVar

ROOT = Path(__file__).resolve().parents[2]
CODE = ("bim", "proto/w1228", "proto/w1232")                  # any change in these, code or settings, may change any piece: nothing kept before it is used
DAYS = 2                                                      # a piece nobody asked for in this long is deleted
T = TypeVar("T")


class Kept:
    """`folder`: where; `plan`: the drawing every piece is made from."""

    def __init__(self, folder: Path, plan: Path):
        self.folder = folder
        self.made_from = hashlib.sha256(repr((_code(), _versions())).encode() + plan.read_bytes()).hexdigest()
        for old in folder.glob("*.piece"):
            if _age_days(old) > DAYS:
                old.unlink(missing_ok=True)

    def __call__(self, name: str, make: Callable[[], T], *by) -> T:
        """What `make` gives, made once. `by`: everything it goes by but the drawing and the code, as plain values: `repr` must tell two of them apart."""
        key = hashlib.sha256(repr((self.made_from, name, by)).encode()).hexdigest()
        file = self.folder / f"{name}-{key}.piece"
        with suppress(Exception):                             # not there, or cut short: made again
            its_own, got = pickle.loads(zlib.decompress(file.read_bytes()))          # written by this class only; `decompress` checks its sum
            if its_own == key:
                file.touch()
                return got
        got = make()
        self._write(file, zlib.compress(pickle.dumps((key, got), pickle.HIGHEST_PROTOCOL), 1))
        return got

    def _write(self, file: Path, what: bytes) -> None:
        """Whole or not at all: two builds may run at once."""
        try:
            self.folder.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.folder, suffix=".piece", delete=False) as f:
                f.write(what)
            Path(f.name).replace(file)
        except OSError:                                       # no room, or no right to write: the next run makes it again
            return


def _code() -> str:
    """Every file of the reader, its settings (`tolerances.json`) as well as its code."""
    whole = hashlib.sha256()
    for f in sorted(f for part in CODE for f in (ROOT / part).rglob("*") if f.is_file() and "__pycache__" not in f.parts):
        whole.update(str(f.relative_to(ROOT)).encode() + b"\0" + f.read_bytes() + b"\0")
    return whole.hexdigest()


def _versions() -> list[str]:
    """Python and every package installed: a new one may read other lines from the same PDF."""
    return [platform.python_version(), *sorted(f"{d.metadata['Name']} {d.version}" for d in metadata.distributions())]


def _age_days(file: Path) -> float:
    try:
        return (time.time() - file.stat().st_mtime) / 86400
    except OSError:                                           # another run has just deleted it
        return 0.0
