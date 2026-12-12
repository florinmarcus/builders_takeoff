"""Boot for the gates (W1.8). Standard library only, kept tiny so it does not break.

  python tools/gates_boot.py hook|session-start|stop   # what .claude/settings.json calls

It imports tools/gates.py and runs it. If gates.py does not import (a SyntaxError or ImportError while someone
edits it), the session must still be able to fix it:
  - on a claude/gates-* branch, the hook allows only Edit, Write or MultiEdit of a gate file, and
    `git checkout -- <gate files>` or `git restore <gate files>`; everything else exits 2.
  - on any other branch, the hook blocks everything.
  - stop lets the turn end (exit 0), so it never loops; session-start exits 2 with the reason.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE_PATHS = (".claude/settings", "tools/gates.py", "tools/gates_boot.py", "tools/review.py", "tools/review/")


def _branch() -> str:
    try:
        return subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=30).stdout.strip()
    except Exception:
        return ""


def _gate_file(p: str) -> bool:
    try:
        q = Path(p)
        rel = (q if q.is_absolute() else ROOT / q).resolve()
        rel = os.path.relpath(os.path.normcase(str(rel)), os.path.normcase(str(ROOT.resolve())))
    except (ValueError, OSError):
        return False
    rel = rel.replace(os.sep, "/").casefold()      # / and any case on Windows: NTFS opens either (P117)
    return not rel.startswith("../") and rel.startswith(GATE_PATHS)


def repair_allowed(stdin: str) -> bool:
    """While gates.py is broken: only edits or restores of gate files."""
    try:
        data = json.loads(stdin)
        tool, ti = data.get("tool_name"), data.get("tool_input") or {}
    except Exception:
        return False
    if tool in ("Edit", "Write", "MultiEdit"):
        return isinstance(ti.get("file_path"), str) and _gate_file(ti["file_path"])
    if tool != "Bash" or not isinstance(ti.get("command"), str):
        return False
    cmd = ti["command"]
    if any(c in cmd for c in ";&|`$<>()\n\\"):
        return False
    try:
        argv = shlex.split(cmd)
    except ValueError:
        return False
    if argv[:3] == ["git", "checkout", "--"]:
        files = argv[3:]
    elif argv[:2] == ["git", "restore"]:
        files = [a for a in argv[2:] if a not in ("--staged", "--worktree", "-S", "-W", "--")]
    else:
        return False
    return bool(files) and all(not f.startswith("-") and _gate_file(f) for f in files)


HOOK_DEADLINE = 1785     # s; .claude/settings.json gives the hook 1800
CLEANUP_SECONDS = 10     # the watchdog's cleanup, at most: 1785 + 10 < 1800


def watchdog(seconds: float) -> None:
    """Exit 2 before Claude Code's hook timeout. A hook that Claude Code kills for time is not a block: the
    command runs (P117: a push went out that way with no tests and no review). So the hook ends itself first,
    always with a block, whatever it is waiting on, after killing the gate's live children (gates.cleanup)."""
    import os
    import threading

    def clean() -> None:
        try:
            gates = sys.modules.get("gates")
            if gates is not None:
                gates.cleanup()                     # kill the pytest or review tree, drop the push worktree
        except Exception:
            pass

    def fire() -> None:
        print(f"Blocked: the gate did not finish within {int(seconds)} s, so it blocks (a hook killed for time "
              f"would let the command through). Find what is slow, then try again.", file=sys.stderr, flush=True)
        c = threading.Thread(target=clean, daemon=True)
        c.start()
        c.join(CLEANUP_SECONDS)                     # never past Claude Code's limit, even if cleanup hangs
        os._exit(2)

    t = threading.Timer(seconds, fire)
    t.daemon = True
    t.start()


def main(argv: list[str]) -> int:
    if argv[:1] == ["hook"]:
        watchdog(HOOK_DEADLINE)
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        import gates
    except Exception as e:                                  # SyntaxError, ImportError, anything at import time
        mode = argv[0] if argv else ""
        why = f"tools/gates.py does not import ({type(e).__name__}: {e})"
        if mode == "stop":
            print(f"{why}; the turn ends", file=sys.stderr)
            return 0
        if mode == "hook" and _branch().startswith("claude/gates-") and repair_allowed(sys.stdin.read()):
            return 0
        print(f"Blocked: {why}. On a claude/gates-* branch you may only Edit or Write a gate file, or run "
              f"git checkout -- <gate file> / git restore <gate file>. See architecture/design/loop.md.",
              file=sys.stderr)
        return 2
    return gates.cli(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
