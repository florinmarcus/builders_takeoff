"""Commit and push gates (W1.1). Plain code, no model.

  python tools/gates.py hook            # Claude Code PreToolUse hook: reads the tool call as JSON on stdin
  python tools/gates.py install         # the same commit checks as git hooks, for clones outside Claude Code
  python tools/gates.py commit-msg FILE # git commit-msg hook
  python tools/gates.py pre-commit      # git pre-commit hook

Blocks (exit 2, reason on stderr):
  git commit  - first line without an item ID; a firm file or a drawing; something that looks like a secret.
  git push    - pytest fails or takes longer than 600 s.
See architecture/design/loop.md.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ID_RE = re.compile(r"^((W\d+\.\d+[a-z]?|P\d+)(, ?(W\d+\.\d+[a-z]?|P\d+))*: |Merge |Revert |Work plan: )")
BLOCKED_EXT = {".pdf", ".dwg", ".dxf", ".xlsx", ".xls", ".doc", ".docx", ".zip"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".webp"}
IMAGE_OK_DIRS = ("architecture/img/", "plugin/")
SECRET_RES = [
    re.compile(r"AKIA[0-9A-Z]{16}"),                                   # AWS access key id
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),                          # Anthropic key
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),                         # GitHub token
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),                       # Slack token
    re.compile(r"(?i)\b(password|passwd|secret|api_key|apikey|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
]
PUSH_TIMEOUT = 600


def message_ok(msg: str) -> str | None:
    first = msg.strip().splitlines()[0] if msg.strip() else ""
    if ID_RE.match(first):
        return None
    return (f"commit message must start with an item ID, e.g. 'W1.2: ...' or 'P3: ...' "
            f"(or Merge, Revert, 'Work plan:'). Got: {first[:80]!r}")


def file_problem(path: str) -> str | None:
    p = path.lower()
    ext = Path(p).suffix
    if p.startswith("samples/"):
        return f"{path}: samples/ is for local test inputs only, never git"
    if ext in BLOCKED_EXT:
        return f"{path}: drawings and documents never go in git (AGENTS.md rule 1)"
    if ext in IMAGE_EXT and not p.startswith(IMAGE_OK_DIRS):
        return f"{path}: images only under architecture/img/ or plugin/ (drawings never go in git)"
    return None


def secret_problem(path: str, text: str) -> str | None:
    if path == "tools/gates.py" or path.startswith("tests/test_gates"):
        return None                                     # the patterns and their tests
    for rx in SECRET_RES:
        if rx.search(text):
            return f"{path}: looks like a secret ({rx.pattern[:30]}...). Secrets live in Parameter Store."
    return None


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout


def changed_files(staged_only: bool) -> list[str]:
    if staged_only:
        out = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
        return [line for line in out.splitlines() if line]
    # In the hook, 'git add' may run in the same command, so check every changed or untracked, non-ignored file.
    files = []
    for line in _git("status", "--porcelain", "-uall").splitlines():
        if line[:2].strip() == "D":
            continue
        files.append(line[3:].split(" -> ")[-1].strip('"'))
    return files


def files_check(staged_only: bool) -> list[str]:
    problems = []
    for f in changed_files(staged_only):
        if (r := file_problem(f)):
            problems.append(r)
            continue
        fp = ROOT / f
        if fp.is_file() and fp.stat().st_size < 2_000_000:
            try:
                text = fp.read_text(errors="ignore")
            except OSError:
                continue
            if (r := secret_problem(f, text)):
                problems.append(r)
    return problems


def commit_message_from(cmd: str) -> str | None:
    try:
        parts = shlex.split(cmd)
    except ValueError:
        return None
    for i, tok in enumerate(parts):
        if tok in ("-m", "--message") and i + 1 < len(parts):
            return parts[i + 1]
        if tok.startswith("--message="):
            return tok.split("=", 1)[1]
    return None                                         # -F or an editor: let the git hook check it


def run_tests() -> str | None:
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x"], cwd=ROOT, capture_output=True,
                           text=True, timeout=PUSH_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"pytest took longer than {PUSH_TIMEOUT} s"
    if r.returncode not in (0, 5):                      # 5 = no tests collected
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
        return "pytest failed:\n" + tail
    return None


def _is_git(cmd: str, sub: str) -> bool:
    return re.search(rf"(^|[;&|]\s*|\s)git(\s+-C\s+\S+)?(\s+-c\s+\S+)*\s+{sub}\b", cmd) is not None


def hook(stdin: str) -> int:
    try:
        cmd = json.loads(stdin).get("tool_input", {}).get("command", "")
    except (json.JSONDecodeError, AttributeError):
        return 0
    problems: list[str] = []
    if _is_git(cmd, "commit"):
        msg = commit_message_from(cmd)
        if msg is not None and (r := message_ok(msg)):
            problems.append(r)
        problems += files_check(staged_only=False)
    if _is_git(cmd, "push") and not problems:
        if (r := run_tests()):
            problems.append(r)
    if problems:
        print("Blocked by tools/gates.py:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 2
    return 0


def install() -> int:
    hooks = ROOT / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    for name, arg in (("commit-msg", 'commit-msg "$1"'), ("pre-commit", "pre-commit")):
        h = hooks / name
        h.write_text(f'#!/bin/sh\nexec python3 "$(git rev-parse --show-toplevel)/tools/gates.py" {arg}\n')
        h.chmod(0o755)
    print("installed commit-msg and pre-commit hooks")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    if argv[0] == "hook":
        return hook(sys.stdin.read())
    if argv[0] == "install":
        return install()
    if argv[0] == "commit-msg":
        r = message_ok(Path(argv[1]).read_text())
        if r:
            print(r, file=sys.stderr)
        return 1 if r else 0
    if argv[0] == "pre-commit":
        problems = files_check(staged_only=True)
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
