"""A fault planted in a copy of the code, by what a step writes and never by a line of its source (W1.528): a branch that only moves code changes nothing here.

A plant is (step, when, Python): the step's name as `proto/w1451/steps.py` runs it; `before` or `after` it, or at each `question` it asks the AI. The Python sees
`args`, what the step is started with (`before` may change them), `json`, `Path`, `read(path)` and `write(path, what)`; at a question `said`, which it may change,
and `ask(words)`, which asks the real one. The step named "the list" is the last: `after` it, its list stands in `args[0]`. "the scale": `after` it, `how` may be given,
and then no scale was found."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LIST, SCALE = "the list", "the scale"


def read(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path: Path, what: object) -> None:
    Path(path).write_text(json.dumps(what), encoding="utf-8")


def _do(plants: list, step: str, when: str, **known) -> dict:
    here = {"json": json, "Path": Path, "read": read, "write": write, **known}
    for of, at, what in plants:
        if (of, at) == (step, when):
            exec(what, here)                                  # noqa: S102  the test's own words, in its own copy of the code
    return here


# what stands at the end of the copy's `steps.py`: each step is started by way of this file, and the last two of them are no process of their own
HOOK = """

# planted by tests/planted.py
sys.path.insert(0, {tests!r})
import planted as _planted
_plants, _script_of, _check_of, _scale_of = json.loads({plants!r}), _script, Scripts.check, drawing_scale


def _script(name):
    return [_planted.__file__, json.dumps(_plants), name, str(len(_script_of(name))), *_script_of(name)]


def _check(self, floors, answers, to):
    out = _check_of(self, floors, answers, to)
    _planted._do(_plants, _planted.LIST, "after", args=[to / "list.json"])
    return out


def drawing_scale(*args, **more):
    how = _planted._do(_plants, _planted.SCALE, "after").get("how")
    return replace(_scale_of(*args, **more), scale=None, how=how) if how else _scale_of(*args, **more)


Scripts.check = _check
"""


def plant(code: Path, plants: list[tuple[str, str, str]]) -> None:
    steps = code / "proto" / "w1451" / "steps.py"
    known = {LIST, SCALE, *(s for s in ("find", "trace_walls", "label names", "label gaps", "label rooms", "build", "look_again", "glass", "doors", "stairs"))}
    assert {p[0] for p in plants} <= known and {p[1] for p in plants} <= {"before", "after", "question"}, plants
    steps.write_text(steps.read_text(encoding="utf-8") + HOOK.format(tests=str(Path(__file__).parent), plants=json.dumps(plants)), encoding="utf-8")


ASKED = """#!{python}
import os, subprocess, sys
sys.path.insert(0, {tests!r})
import planted
os.environ["PATH"] = {path!r}
if sys.argv[1:] == ["--version"]:                             # of the program: no question
    sys.exit(subprocess.run(["claude", "--version"], check=False).returncode)


def ask(words):
    r = subprocess.run(["claude", *sys.argv[1:-1], words], check=False)
    if r.returncode:
        sys.exit(r.returncode)


ask(planted._do({plants!r}, {step!r}, "question", said=sys.argv[-1], ask=ask)["said"])
"""


def main() -> None:
    plants, step, n = json.loads(sys.argv[1]), sys.argv[2], 4 + int(sys.argv[3])
    script, args = sys.argv[4:n], sys.argv[n:]
    args = list(map(str, _do(plants, step, "before", args=args)["args"]))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        if any(p[:2] == [step, "question"] for p in plants):
            (at := Path(tmp) / "claude").write_text(ASKED.format(python=sys.executable, tests=str(Path(__file__).parent), path=env["PATH"], plants=plants, step=step))
            at.chmod(0o755)
            env["PATH"] = f"{tmp}{os.pathsep}{env['PATH']}"
        ended = subprocess.run([sys.executable, *script, *args], env=env, check=False).returncode
    if ended:
        sys.exit(ended)
    _do(plants, step, "after", args=args)


if __name__ == "__main__":
    main()
