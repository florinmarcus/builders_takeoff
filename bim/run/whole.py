"""A file written whole or not at all, also where two starts of one run write it at the same moment (design: architecture/design/run.md, "How it runs")."""
from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path


def write(path: Path, text: str) -> None:
    """A reader finds the file it had or the new one, never half of one."""
    by_way_of(path, lambda new: new.write_text(text, encoding="utf-8"))


def by_way_of(path: Path, make: Callable[[Path], object]) -> None:
    """`make` writes into a passing file beside it, of this start alone: with one name for all, a start takes the file from under the other."""
    last = path.suffix if path.suffix == ".png" else ""       # what draws a picture goes by its suffix
    new = path.with_name(f"{path.name} {os.getpid()} {threading.get_ident()}.new{last}")
    make(new)
    new.replace(path)


__all__ = ["by_way_of", "write"]
