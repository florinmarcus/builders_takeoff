"""Where the run stands, as plain facts in one file that is only added to (design: architecture/design/run.md, "The status file"). For whoever wants to look; the run
never reads it, never waits for a reader, and goes on where it cannot be written."""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

STARTED, DONE, FAILED, WAITING = "started", "done", "failed", "waiting"


class Status:
    def __init__(self, path: Path) -> None:
        self.path, self.fault, self._one = path, "", threading.Lock()              # floors are read side by side; a fact is one line

    def tell(self, step: str, state: str, floor: str = "", **more: object) -> None:
        """One fact. `more`: `at`, where its result stands in the run's folder; `why` it failed."""
        fact = json.dumps({"time": datetime.now(UTC).isoformat(timespec="seconds"), "floor": floor, "step": step, "state": state, **more})
        with self._one:
            try:
                if self.path.exists() and not self.path.is_file():
                    raise OSError(f"{self.path.name} is no file")                  # a pipe would hold the run until somebody reads it
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a+b") as f:
                    if f.tell() and (f.seek(-1, 2), f.read(1))[1] != b"\n":        # a line cut short when a run was stopped: this one starts its own
                        fact = "\n" + fact
                    f.write(f"{fact}\n".encode())
            except OSError as e:
                self.fault = self.fault or f"The status file could not be written ({e}), so it does not show all that was done. The run itself is not touched by that."


__all__ = ["DONE", "FAILED", "STARTED", "WAITING", "Status"]
