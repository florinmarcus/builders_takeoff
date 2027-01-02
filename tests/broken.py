"""An error planted in any function of ours, in this process or in every one that a run starts, with no line of the code changed (W1.575).

It is raised as the function begins, by Python's own `sys.monitoring`, so what the log says of it can be held against the very line. In another process: this file
stands as `sitecustomize.py` on its path, and `BT_BROKEN` says which function, and where to write what is called. It imports nothing of ours."""
from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import FrameType

ENV, TOOL = "BT_BROKEN", 4
OURS = ("ai/", "bim/", "proto/")
NO_NAME = ("<lambda>", "<listcomp>", "<genexpr>", "<dictcomp>", "<setcomp>")
CO_OPTIMIZED = 1                          # of a function alone: not of a file or a class, which run as the program is loaded


class Planted(Exception):
    """Of no kind that our code knows, so only what catches everything can catch it."""


def _is_loading(f: FrameType | None, base: str) -> bool:
    """Whether a file of ours is being imported above this call."""
    while f is not None:
        if f.f_code.co_name == "<module>" and f.f_globals.get("__name__") != "__main__" and f.f_code.co_filename.startswith(tuple(base + x for x in OURS)):
            return True
        f = f.f_back
    return False


def watch(root: Path, at: str, seen: Callable[[str], None], hit: Callable[[str], None]) -> None:
    """From now on, in every thread: each function of ours that begins is `seen`, by "FILE:LINE NAME" of where it stands; the one that is `at` breaks."""
    m, base = sys.monitoring, f"{root}/"

    def begins(code, _):
        if not code.co_filename.startswith(base) or not code.co_flags & CO_OPTIMIZED or code.co_name.startswith(NO_NAME):
            return m.DISABLE
        if _is_loading(sys._getframe(1), base):               # no log can be open yet: it is looked at when it begins again
            return None
        its = f"{code.co_filename[len(base):]}:{code.co_firstlineno} {code.co_name}"
        if its != at:
            if its.startswith(OURS):
                seen(its)
            return m.DISABLE
        f = sys._getframe(1)
        hit(f"{code.co_filename[len(base):]}:{f.f_lineno} {code.co_name}")
        raise Planted("here")
    m.use_tool_id(TOOL, "broken")
    m.register_callback(TOOL, m.events.PY_START, begins)
    m.set_events(TOOL, m.events.PY_START)
    m.restart_events()


def stop() -> None:
    sys.monitoring.set_events(TOOL, 0)
    sys.monitoring.free_tool_id(TOOL)


@contextmanager
def broken(root: Path, at: str = "") -> Iterator[tuple[set[str], set[str]]]:
    """In this process: the functions that began, and the line of the one that broke."""
    seen, hit = set(), set()
    watch(root, at, seen.add, hit.add)
    try:
        yield seen, hit
    finally:
        stop()


def _say(to: str) -> Callable[[str], None]:
    def say(x: str) -> None:
        with open(to, "a", encoding="utf-8") as f:            # one short line at once, by whichever process
            f.write(f"{x}\n")
    return say


if __name__ == "sitecustomize" and (_its := os.environ.get(ENV)):
    _its = json.loads(_its)
    watch(Path(_its["root"]), _its["at"], _say(_its["seen"]) if _its["seen"] else lambda _: None, _say(_its["hit"]))
