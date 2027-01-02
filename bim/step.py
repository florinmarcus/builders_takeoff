"""One step of the run in a process of its own: the top of a step (design: architecture/design/faults.md).

    python -P -m bim.step FILE SCRIPT.py ARGS...
    python -P -m bim.step FILE [-P] -m MODULE ARGS...

The step runs as if it had been started by itself: the same words, the same way it ends. What stops it goes into the run's log first, then into FILE,
for the one who started it. Beside FILE stand what it has in hand, and where it was if a library broke it. No step knows of this.
"""
from __future__ import annotations

import faulthandler
import json
import os
import runpy
import sys
from dataclasses import asdict
from pathlib import Path

from bim import faults

HAND, STACK = ".hand", ".stack"           # beside FILE
OF = "BT_STEP"                            # the floor and the step, for the log


def main(argv: list[str]) -> None:
    to, args = Path(argv[0]), argv[2:] if argv[1] == "-P" else argv[1:]
    faults.show_in(to.with_suffix(HAND))
    with to.with_suffix(STACK).open("w", encoding="utf-8") as stack:
        faulthandler.enable(stack)
        try:
            if args[0] == "-m":
                sys.argv = args[1:]
                runpy.run_module(args[1], run_name="__main__", alter_sys=True)
            else:
                sys.argv = args
                sys.path.insert(0, str(Path(args[0]).resolve().parent))      # where Python itself looks first for a script
                runpy.run_path(args[0], run_name="__main__")
        except (Exception, SystemExit) as e:                  # one stopped by hand is no fault
            if not isinstance(e, SystemExit) or e.code not in (None, 0):
                floor, _, step = os.environ.get(OF, "").partition("\t")
                got = asdict(faults.log(e, faults.STEP, floor, step))
                to.write_text(json.dumps({**got, "missed": faults.missed}), encoding="utf-8")
            raise
        finally:
            faulthandler.disable()                            # its file is closed next


if __name__ == "__main__":
    main(sys.argv[1:])
