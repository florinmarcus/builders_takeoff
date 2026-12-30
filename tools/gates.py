"""Gates (W1.1, W1.8; ADR 0005 s3). Plain code, no model. Every gate fails closed: a crash, bad input or a
timeout exits 2 with a reason, and Claude Code blocks only on exit 2.

  python tools/gates.py hook            # PreToolUse hook (Bash, PowerShell, Edit, Write, MultiEdit, NotebookEdit, Read, Grep, Glob), JSON on stdin
  python tools/gates.py session-start   # SessionStart hook: brief, branch, rules; saves the start HEAD
  python tools/gates.py stop            # Stop hook: own commits unpushed or unreviewed keep the turn going
  python tools/gates.py ci BASE..HEAD   # CI: the plain-code checks on every commit, plus a review record
  python tools/gates.py install         # commit checks as git hooks, for clones outside Claude Code
  python tools/gates.py commit-msg FILE # git commit-msg hook
  python tools/gates.py pre-commit      # git pre-commit hook

What blocks (exit 2, reason on stderr):
  git commit  first line without an item ID; a blocked file; something that looks like a secret; a gate file
              changed off a claude/gates-* branch; a hand-made change under reviews/; --no-verify;
              requirements/parking-lot.md with an open row whose priority is not ship, next or later, or
              more than 10 ship rows (ADR 0069; also in the push gate and CI).
              git is found anywhere a command can start: after ; && || | ( $( and backticks, inside bash -c,
              eval, sh scripts, behind env/sudo/timeout/xargs, as /usr/bin/git, with --no-pager -C -c, and
              through git aliases. A -F message file is read; if it is not there yet, the git commit-msg hook
              (installed by session-start) must be.
  git push    a push sharing its Bash call with anything but read-only commands (git log/status/diff/show,
              tail, head) and one leading `cd /full/path`: the hook checks HEAD before the call runs, so a commit
              or merge in the same call would go out unreviewed (309bc5a). It is judged in the checkout it runs
              in, a helper agent's worktree too (W4.3). Also any other change of folder or repo with a push;
              anything other than HEAD to the current branch (other refspecs, --all, --tags, --delete,
              force); any pushed commit failing the commit checks;
              the sync gate (also in CI, sync_problems): a picture in architecture/img/ whose .src.sha256 is
              missing or no longer the sha256 of its diagram source; a code path in architecture/flows.md
              changed with its flow doc unchanged, unless a commit touching it says
              'Docs: no change, because <reason>' (logged);
              `uv run --locked pytest -n auto` failing in a git worktree at HEAD (1200 s, the whole process
              tree killed at the limit; no uv blocks);
              tools/review.py not giving "ship" (240 s). The push has 1770 s in all (PUSH_DEADLINE): a suite
              that uses most of its 1200 s leaves no time for a fresh review, so run `python tools/review.py`
              by hand first and the push uses the cached verdict for the same tree.
              Reviewer down blocks, except on claude/gates-* where the push goes through as "unreviewed".
  saved       claude/saved-* (W1.448, ADR 0210): unfinished work goes up with the commit checks (firm files, secrets,
              gate files, records) and the firm take-off scan, but no tests and no review. It never reaches main: the
              merge gate refuses it and its CI is always red. A new branch cut from it is reviewed in full.
  layers      (push gate and CI, layer_problems; W1.178, lists in tools/layers.json): bim/reader/core/ importing
              finders, habits, expert or labels; finders importing habits; a habit importing another habit; a
              commit changing core without a line 'Core change: <reason>', or changing core and habits together;
              a range changing core with no added or changed test under tests/ that builds Band objects by hand
              (no drawing, no PDF). Absent paths pass.
  firm take-offs (W1.196; design evals.md "Who reads what"): a Bash or PowerShell call, or a Read, Grep, Glob, Edit, Write or
              NotebookEdit path or pattern, that names a folder of firm take-off lines (ANSWER_KEY_S3: S3
              takeoff/answer-key/, takeoff/bt-cloud/drawn-set-v2/, takeoff/bt-cloud/ideal-tagged-v2/, s3://<bucket>/jobs/),
              a local folder of the same name, or copies a whole S3 folder above them, unless every command in the
              call is python -m ANSWER_KEY_MODULES (also behind uv run), aws s3 cp|sync|ls --profile bt-answer-key,
              or a cd to another folder.
              Push gate and CI (firm_raw_code_problems): code (*.py *.sh *.ps1 *.js *.ts *.mjs) at head naming them,
              outside those modules and the gate's own files. AWS is the real lock (tools/aws/, Florin applies it).
  PowerShell  anything but a short allowlist of reads (Get-ChildItem, Get-Content, Select-String, git log/
              status/diff/show...): the gate reads bash only, so the rest goes through the Bash tool (P117).
              Set-Location too: PowerShell keeps its folder between calls. No >, no & or . call operators.
  slow hook   gates_boot.py exits 2 at 1785 s, before Claude Code's 1800 s kill, which would let the command run;
              first it kills the live pytest or review tree and drops the push worktree (cleanup).
  paths       gate files, reviews/ and .git/bt-* are compared in any letter case (Windows opens either).
  git options any start of --output, --open-files-in-pager, --ext-diff, --textconv (quotes stripped, any case),
              and git grep -O: they run a command or write a file the gate cannot see. git-<sub> by any path,
              with or without .exe, counts as git <sub> (git-push, git-send-pack).
  git notes   any write (records are committed files, reviews/<tree>.json: the git proxy refuses notes refs).
  plumbing    git commit-tree, update-ref, filter-branch, fast-import, replace: reserved for the gates.
  gate files  Edit, Write or a Bash write to .claude/settings*.json, tools/gates.py, tools/gates_boot.py,
              tools/review.py or
              tools/review/, unless the branch is claude/gates-*. reviews/ and .git/bt-* are written only by
              the gates.
  gh api      writes to contents, git/refs, merges or pulls/*/merge; gh pr merge. One exception (ADR 0011):
              gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=merge [-f sha=<head sha>]
              alone in its Bash call, for this repo only, when the gate's own gh api reads show: the PR open,
              base main, head a claude/* branch of this repo, nothing under .github/, no gate file,
              nothing under bim/reader/core/ and no tools/layers.json changed (Florin merges such a PR), every check
              run on the head sha completed (success or skipped), with test and actionlint each present and
              green, and the head's push-gate record reviews/<review tree>.json saying ship or skipped for that
              tree (ADR 0072). Any error, pending, failed or missing check, or no such record: refused. Logged.
  main        no git push while on main: only the gated merge above writes it.
  where first Edit, Write, MultiEdit or NotebookEdit of a file in the repo, until this session has asked
              tools/where.py once (its line in .git/bt-where.log, or a Bash call to where.py seen here). W1.34.
              Not checked: files outside the repo; hook input without a session_id.
  big picture first (W4.2; big_picture) until this session, or this helper agent by its own agent_id, has opened the
              pages (Read, or a plain cat, sed, head; noted in .git/bt-opened.log by the `opened` hook, which never
              blocks): an edit of a repo file waits for architecture/ARCHITECTURE.md and the design page of its row in
              architecture/flows.md; a git commit, for the pages of every file in it, in the checkout it runs in
              (refused beside any change of folder but one leading `cd /full/path`: commit in its own call);
              starting a worker (Agent, Task, Workflow, create_session), for ARCHITECTURE.md, design/bim.md and
              design/bim-model.md, except the read-only helpers Explore, web-fetch, claude-code-guide,
              statusline-setup. It proves a page was opened, not that it was understood.
  open work   (W1.459; open_work) at most OPEN_CAP pieces of measuring work open: claude/* branches on GitHub, saved ones
              too, that change bim/ or proto/ and are not on main. A push of one more is refused, and so is a
              create_session for one more; its first message says `Work: measuring, <item>` or `Work: other, ...`.
  brief       (git commit-msg hook, push gate and CI, not on main; brief_problem) a commit that changes code
              (review.CODE_PREFIXES) whose item has no brief, or a brief without '## Principles that apply' naming a
              principle by number and how the task keeps it. Briefs on main before this rule are exempt; so are
              merges and git's own reverts.

Blocked files (the one list; architecture/design/loop.md must agree, tests/test_gates.py checks):
  - drawings and documents: .pdf .dwg .dxf .xlsx .xls .doc .docx .zip
  - take-off outputs outside tests/: review.v*.json review.md review.csv and any .csv,
    except the score ledgers evals/scores.csv, evals/totals.csv and evals/history.csv (numbers only, no firm
    lines; ADR 0030)
  - images (.png .jpg .jpeg .gif .tif .tiff .webp .bmp .heic) outside architecture/img/

See architecture/design/loop.md.
"""
from __future__ import annotations

import ast
import base64
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ID_RE = re.compile(r"^((W\d+\.\d+[a-z]?|P\d+)(, ?(W\d+\.\d+[a-z]?|P\d+))*: |Merge |Revert |Work plan: |Review: )")
BLOCKED_EXT = {".pdf", ".dwg", ".dxf", ".xlsx", ".xls", ".doc", ".docx", ".zip"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".webp", ".bmp", ".heic"}
IMAGE_OK_DIRS = ("architecture/img/",)
OUTPUT_OK_DIRS = ("tests/",)
LEDGERS = ("evals/scores.csv", "evals/totals.csv", "evals/history.csv")    # score ledgers (ADR 0030): numbers only, no firm lines
OUTPUT_NAMES = ("review.v*.json", "review.md", "review.csv", "*.csv")
GATE_PATHS = (".claude/settings", "tools/gates.py", "tools/gates_boot.py", "tools/review.py", "tools/review/")
RECORDS = "reviews/"
GATES_BRANCH = "claude/gates-"
SAVED_BRANCH = "claude/saved-"                          # kept safe, not reviewed, never into main (ADR 0210; tools/review.py too)
SECRET_RES = [
    re.compile(r"AKIA[0-9A-Z]{16}"),                                   # AWS access key id
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),                          # Anthropic key
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),                         # GitHub token
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),                       # Slack token
    re.compile(r"(?i)\b(password|passwd|secret|api_key|apikey|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
]
PYTEST_TIMEOUT = 1200                                    # full suite 364 s idle, 766 s in a fresh worktree under load, 12 Dec 2026
REVIEW_TIMEOUT = 240
PUSH_DEADLINE = 1770                                     # under the hook's 1800 s, so we decide, not the timeout
PASS_VERDICTS = ("ship", "skipped", "unreviewed")


class Block(Exception):
    """A gate said no."""


# ---------- files ----------

def file_problem(path: str) -> str | None:
    p = path.lower()
    name = Path(p).name
    ext = Path(p).suffix
    if ext in BLOCKED_EXT:
        return f"{path}: drawings and documents never go in git (AGENTS.md rule 1)"
    if ext in IMAGE_EXT and not p.startswith(IMAGE_OK_DIRS):
        return f"{path}: images only under architecture/img/ (drawings never go in git)"
    if p in LEDGERS:
        return None
    if not p.startswith(OUTPUT_OK_DIRS) and any(fnmatch.fnmatch(name, pat) for pat in OUTPUT_NAMES):
        return f"{path}: take-off outputs stay in the firm's storage; only tests/ may hold them"
    return None


def secret_problem(path: str, text: str) -> str | None:
    if path == "tools/gates.py" or path.startswith("tests/test_gates"):
        return None                                     # the patterns and their tests
    for rx in SECRET_RES:
        if rx.search(text):
            return f"{path}: looks like a secret ({rx.pattern[:30]}...). Secrets live in Parameter Store."
    return None


def is_gate_path(path: str) -> bool:
    return path.casefold().startswith(GATE_PATHS)   # Windows and macOS open .CLAUDE/Settings.json as .claude/settings.json


def is_gates_branch(branch: str) -> bool:
    return branch.startswith(GATES_BRANCH)


def is_saved_branch(branch: str) -> bool:
    return branch.startswith(SAVED_BRANCH)


def message_ok(msg: str) -> str | None:
    first = msg.strip().splitlines()[0] if msg.strip() else ""
    if ID_RE.match(first):
        return None
    return (f"commit message must start with an item ID, e.g. 'W1.2: ...' or 'P3: ...' "
            f"(or Merge, Revert, 'Work plan:'). Got: {first[:80]!r}")


PARKING = "requirements/parking-lot.md"
PRIORITIES = ("ship", "next", "later")
SHIP_CAP = 10                                            # Florin, 14 Dec 2026 (ADR 0069, rules register)
DROPPED = "\n## Dropped"
PARKING_ROW = re.compile(r"^\|\s*(P\d+)\s*\|([^|\n]*)\|", re.M)
PARKING_HEAD = re.compile(r"^\|\s*ID\s*\|\s*Priority\s*\|", re.M)   # the open table's header since W1.37


def parking_has_priorities(text: str) -> bool:
    """The open table uses the priority format (W1.37). Older lots had no Priority column."""
    return bool(PARKING_HEAD.search(text.split(DROPPED, 1)[0]))


def parking_rows(text: str) -> list[tuple[str, str]]:
    """(ID, priority) of every open parking-lot row, in order: the table rows above the Dropped section."""
    return [(m.group(1), m.group(2).strip()) for m in PARKING_ROW.finditer(text.split(DROPPED, 1)[0])]


def parking_problem(text: str) -> str | None:
    """A parking-lot row without a valid priority, or more than SHIP_CAP ship rows (ADR 0069)."""
    rows = parking_rows(text)
    probs = []
    bad = [f"{i} ({p or 'empty'})" for i, p in rows if p not in PRIORITIES]
    if bad:
        probs.append(f"rows need a priority (ship, next or later) in the second column; a dropped row moves to the "
                     f"Dropped section: {', '.join(bad[:10])}{' ...' if len(bad) > 10 else ''}")
    ships = [i for i, p in rows if p == "ship"]
    if len(ships) > SHIP_CAP:
        probs.append(f"{len(ships)} ship rows, at most {SHIP_CAP}: one in means one done or moved down to next "
                     f"(ADR 0069)")
    return f"{PARKING}: " + "; ".join(probs) if probs else None


# ---------- git ----------

def _git(*args: str, cwd: Path | None = None, check: bool = False, env: dict | None = None,
         inp: str | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, input=inp, timeout=60)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()[:300]}")
    return r.stdout


def name_status(*args: str) -> list[tuple[str, str]]:
    """(status, path) of each file in this git diff, by its real name. Without -z git puts a name with a dash or an
    accent in quotes and escapes, so "plan \u2013 a.pdf" ended in '.pdf"' and passed as no drawing (W1.449)."""
    parts = _git(args[0], "--no-renames", "--name-status", "-z", *args[1:]).split("\0")
    return list(zip(parts[0::2], parts[1::2]))


def names(*args: str, **kw) -> list[str]:
    """The paths a git command lists, by their real names: -z for the reason in name_status. args[0] is the command."""
    return [p for p in _git(args[0], "-z", *args[1:], **kw).split("\0") if p]


@contextmanager
def judging(top: Path):
    """Inside it every check reads the checkout `top` (W4.3): ROOT is the checkout being judged, not always the one this
    file is in. A helper agent works in a worktree, while its live hook runs from the main checkout."""
    global ROOT
    before, ROOT = ROOT, top
    try:
        yield
    finally:
        ROOT = before


def checkout(folder: Path) -> Path | None:
    """The checkout of this repo that git works on in `folder` (inside .git: the folder itself, its HEAD counts). None:
    no folder, no repo or another repo."""
    try:
        common = _git("rev-parse", "--git-common-dir", cwd=folder).strip()
        if not common or (folder / common).resolve() != git_dir():
            return None
        return Path(_git("rev-parse", "--show-toplevel", cwd=folder).strip() or folder).resolve()
    except OSError:
        return None


def _rc(*args: str) -> int:
    """The exit code of a git command (fail closed: a timeout counts as failure)."""
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120).returncode
    except subprocess.TimeoutExpired:
        return 1


def git_dir() -> Path:
    d = _git("rev-parse", "--git-common-dir", check=True).strip()
    return (ROOT / d).resolve()


def current_branch() -> str:
    return _git("rev-parse", "--abbrev-ref", "HEAD", check=True).strip()


def item_id(branch: str) -> str | None:
    m = re.search(r"(?i)\bw(\d+\.\d+[a-z]?)\b", branch)
    return f"W{m.group(1)}" if m else None


def changed_files(staged_only: bool) -> list[tuple[str, str]]:
    """(status, path). In the hook, 'git add' may run in the same command, so check every changed or untracked file."""
    if staged_only:
        return [(st[0], p) for st, p in name_status("diff", "--cached")]
    files = []
    for line in _git("status", "--porcelain", "-z", "-uall", "--no-renames").split("\0"):
        if not line:
            continue
        st = line[:2]
        files.append(("D" if "D" in st else "A" if st in ("??", "A ", "AM") else "M", line[3:]))
    return files


def files_check(staged_only: bool, branch: str | None = None) -> list[str]:
    problems = []
    branch = branch if branch is not None else current_branch()
    merging = bool(_git("rev-parse", "-q", "--verify", "MERGE_HEAD").strip())      # this checkout's own merge
    for status, f in changed_files(staged_only):
        if f.startswith(RECORDS) and not (merging and status == "A"):
            problems.append(f"{f}: reviews/ is written only by the push gate")
            continue
        if is_gate_path(f) and not is_gates_branch(branch):
            problems.append(f"{f}: gate files change only on a {GATES_BRANCH}* branch")
            continue
        if status == "D":
            continue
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
            if f == PARKING and (r := parking_problem(text)):
                problems.append(r)
    return problems


# ---------- a small shell lexer: find every command a Bash call can run ----------

class Cmd:
    def __init__(self) -> None:
        self.argv: list[str] = []
        self.redirects: list[str] = []                  # targets of > >> etc.


def _match_paren(s: str, i: int) -> int:
    """s[i] is just after '$(' or '<('. Return the index of the matching ')', skipping quotes and heredoc bodies."""
    depth, n = 1, len(s)
    heredocs: list[str] = []
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                i += 2 if s[i] == "\\" else 1
            i += 1
            continue
        if s.startswith("<<", i) and not s.startswith("<<<", i):
            m = re.match(r"<<-?\s*(['\"]?)([\w.-]+)\1", s[i:])
            if m:
                heredocs.append(m.group(2))
                i += m.end()
                continue
        if c == "\n" and heredocs:
            i += 1
            for tag in heredocs:
                while i < n:
                    j = s.find("\n", i)
                    line = s[i:] if j < 0 else s[i:j]
                    i = n if j < 0 else j + 1
                    if line.strip() == tag:
                        break
            heredocs = []
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def split_commands(s: str, _depth: int = 0) -> list[Cmd]:
    """Every simple command in a shell string, including those inside $( ), backticks and <( )."""
    if _depth > 8:
        raise Block("command nests too deep to check")
    cmds: list[Cmd] = []
    subs: list[str] = []
    cur = Cmd()
    word: list[str] | None = None
    redirect_next = False
    heredocs: list[tuple[str, bool]] = []
    i, n = 0, len(s)

    def end_word() -> None:
        nonlocal word, redirect_next
        if word is not None:
            w = "".join(word)
            (cur.redirects if redirect_next else cur.argv).append(w)
            redirect_next = False
        word = None

    def end_cmd() -> None:
        nonlocal cur
        end_word()
        if cur.argv or cur.redirects:
            cmds.append(cur)
        cur = Cmd()

    def add(t: str) -> None:
        nonlocal word
        if word is None:
            word = []
        word.append(t)

    while i < n:
        c = s[i]
        if c in " \t":
            end_word()
            i += 1
        elif c == "\n":
            end_cmd()
            i += 1
            for tag, quoted in heredocs:
                body = []
                while i < n:
                    j = s.find("\n", i)
                    line = s[i:] if j < 0 else s[i:j]
                    i = n if j < 0 else j + 1
                    if line.strip() == tag:
                        break
                    body.append(line)
                if not quoted:
                    subs += _subs_in("\n".join(body))
            heredocs = []
        elif c == "#" and word is None:
            j = s.find("\n", i)
            i = n if j < 0 else j
        elif c in ";&|()":
            if c == "&" and s.startswith("&>", i):
                end_word()
                i += 3 if s.startswith("&>>", i) else 2
                redirect_next = True
                continue
            end_cmd()
            i += 2 if s[i:i + 2] in ("&&", "||", ";;", "|&") else 1
        elif c in "<>":
            if c == "<" and s.startswith("<(", i) or c == ">" and s.startswith(">(", i):
                j = _match_paren(s, i + 2)
                subs.append(s[i + 2:j])
                add(s[i:j + 1])
                i = j + 1
                continue
            if word is not None and "".join(word).isdigit():
                word = None                              # 2>file: the fd, not an argument
            end_word()
            if s.startswith("<<<", i):
                i += 3
                continue
            if s.startswith("<<", i):
                m = re.match(r"<<-?\s*(['\"]?)([\w.-]+)\1", s[i:])
                if m:
                    heredocs.append((m.group(2), bool(m.group(1))))
                    i += m.end()
                    continue
            i += 2 if s[i:i + 2] in (">>", ">|", "<>") else 1
            if i < n and s[i] == "&":                    # >&2, <&0
                i += 1
                while i < n and (s[i].isdigit() or s[i] == "-"):
                    i += 1
                continue
            redirect_next = True
        elif c == "'":
            j = s.find("'", i + 1)
            if j < 0:
                raise Block("unclosed quote in command")
            add(s[i + 1:j])
            i = j + 1
        elif c == '"':
            i += 1
            buf = []
            while i < n and s[i] != '"':
                if s[i] == "\\" and i + 1 < n:
                    buf.append(s[i + 1] if s[i + 1] in '"\\$`\n' else s[i:i + 2])
                    i += 2
                elif s.startswith("$(", i) and not s.startswith("$((", i):
                    j = _match_paren(s, i + 2)
                    subs.append(s[i + 2:j])
                    buf.append(s[i:j + 1])
                    i = j + 1
                elif s[i] == "`":
                    j = s.find("`", i + 1)
                    j = n if j < 0 else j
                    subs.append(s[i + 1:j])
                    buf.append(s[i:j + 1])
                    i = j + 1
                else:
                    buf.append(s[i])
                    i += 1
            if i >= n:
                raise Block("unclosed quote in command")
            add("".join(buf))
            i += 1
        elif c == "\\":
            if i + 1 < n and s[i + 1] != "\n":
                add(s[i + 1])
            i += 2
        elif s.startswith("$((", i):
            j = s.find("))", i)
            j = n if j < 0 else j + 2
            add(s[i:j])
            i = j
        elif s.startswith("$(", i):
            j = _match_paren(s, i + 2)
            subs.append(s[i + 2:j])
            add(s[i:j + 1])
            i = j + 1
        elif c == "`":
            j = s.find("`", i + 1)
            j = n if j < 0 else j
            subs.append(s[i + 1:j])
            add(s[i:j + 1])
            i = j + 1
        else:
            add(c)
            i += 1
    end_cmd()
    for sub in subs:
        cmds += split_commands(sub, _depth + 1)
    return cmds


def _subs_in(text: str) -> list[str]:
    out = []
    for m in re.finditer(r"\$\(", text):
        j = _match_paren(text, m.end())
        out.append(text[m.end():j])
    out += re.findall(r"`([^`]*)`", text)
    return out


# ---------- what each command does ----------

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "ash"}
INTERPRETERS = {"python", "python3", "perl", "node", "ruby", "php"}
WRITERS = {"rm", "mv", "cp", "tee", "truncate", "chmod", "chown", "ln", "install", "touch", "dd", "patch",
           "rsync", "unlink", "shred"}
GIT_WRITE_SUBS = {"checkout", "restore", "rm", "mv", "apply", "am", "reset", "stash", "clean", "update-index",
                  "read-tree", "checkout-index", "switch"}
GIT_PLUMBING = {"commit-tree", "update-ref", "filter-branch", "fast-import", "replace", "filter-repo",
                "send-pack", "http-push"}   # these two push without git push (P117)
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix",
                  "--config-env", "--list-cmds", "--attr-source"}


def _unwrap(argv: list[str]) -> list[str]:
    """Drop VAR=value and wrappers (env, sudo, timeout, xargs...) to reach the real command."""
    for _ in range(10):
        while argv and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", argv[0]):
            argv = argv[1:]
        if not argv:
            return argv
        w = _cmd_name(argv[0])
        rest = argv[1:]
        if w in ("command", "builtin", "exec", "nohup", "time", "then", "do", "else", "!", "{", "if", "while",
                 "until"):
            argv = [a for a in rest if not (w in ("command", "exec", "time") and a in ("-p", "-v", "-V", "-a"))]
        elif w == "env":
            k = 0
            while k < len(rest) and (rest[k].startswith("-") or "=" in rest[k]):
                k += 2 if rest[k] in ("-u", "-C", "-S", "--unset", "--chdir") else 1
            argv = rest[k:]
        elif w in ("sudo", "doas", "nice", "stdbuf", "ionice", "chroot", "setsid"):
            k = 0
            while k < len(rest) and rest[k].startswith("-"):
                k += 2 if rest[k] in ("-u", "-g", "-n", "-c", "-C", "-D", "-p", "-U", "-h") else 1
            argv = rest[k:]
        elif w == "timeout":
            k = 0
            while k < len(rest) and rest[k].startswith("-"):
                k += 2 if rest[k] in ("-s", "-k", "--signal", "--kill-after") else 1
            argv = rest[k + 1:]
        elif w == "xargs":
            k = 0
            while k < len(rest) and rest[k].startswith("-"):
                k += 2 if rest[k] in ("-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a", "-i") else 1
            argv = rest[k:]
        else:
            return argv
    return argv


def _git_aliases() -> dict[str, str]:
    out = _git("config", "--get-regexp", r"^alias\.")
    return {ln.split(" ", 1)[0][6:]: ln.split(" ", 1)[1] for ln in out.splitlines() if " " in ln}


class Call:
    """One git, gh or file-writing call found in a Bash command. For the page gate (W4.2) also a plain read (cat, sed,
    head of a file) and a "move": anything that makes a command run in another folder or repo."""
    def __init__(self, kind: str, args: list[str], cfg: list[str] | None = None) -> None:
        self.kind, self.args, self.cfg = kind, args, cfg or []


READERS = {"cat", "sed", "head", "tail", "less", "more", "nl"}


GIT_RISKY_LONG = ("--output", "--open-files-in-pager", "--ext-diff", "--textconv")


def git_risky_option(sub: str, args: list[str]) -> str | None:
    """The first option of a git call that runs a command or writes a file the gate cannot see, else None (P117).
    git takes any unique start of a long option (--open-files-in=CMD runs CMD, --out=FILE writes FILE) and quotes
    can hide it, so quotes are stripped and any start of three letters or more counts, in any letter case.
    git grep -O runs a pager command, also inside a cluster (-iO)."""
    for a in args:
        w = a.replace('"', "").replace("'", "")
        if w == "--":
            break
        if w.startswith("--"):
            name = w.split("=", 1)[0].casefold()
            if len(name) >= 3 and any(long.startswith(name) for long in GIT_RISKY_LONG):
                return a
        elif sub == "grep" and re.match(r"^-[A-Za-z]*O", w):
            return a
    return None


def _cmd_name(word: str) -> str:
    """The program a word names: base name, lower case, no .exe (Windows runs GIT.EXE as git)."""
    w = os.path.basename(word.replace("\\", "/")).casefold()
    return w[:-4] if w.endswith(".exe") else w


def moves(words: list[str], argv: list[str]) -> bool:
    """Does this command (all its words; argv: without its wrappers) change folder or repo: cd, pushd, popd, a wrapper's
    -C, -D or --chdir (env, sudo), or GIT_DIR and its like set in any word? Yes or no only: nothing is followed. git's
    own -C, --git-dir and --work-tree are seen where find_calls reads git's options."""
    lead = words[:len(words) - len(argv)]
    return (any(re.match(r"GIT_(DIR|WORK_TREE|INDEX_FILE|COMMON_DIR|NAMESPACE)=", a) for a in words)
            or any(a.startswith(("-C", "-D", "--chdir")) for a in lead)
            or bool(argv) and _cmd_name(argv[0]) in ("cd", "pushd", "popd"))


def find_calls(cmd: str, _depth: int = 0) -> tuple[list[Call], list[str]]:
    """(calls, problems) for a whole Bash command string."""
    calls: list[Call] = []
    problems: list[str] = []
    aliases: dict[str, str] | None = None
    for c in split_commands(cmd, _depth):
        argv = _unwrap(c.argv)
        for t in c.redirects:
            calls.append(Call("write", [t]))
        if moves(c.argv, argv):
            calls.append(Call("move", []))
        if not argv:
            continue
        w = _cmd_name(argv[0])
        rest = argv[1:]
        if (m := re.match(r"^git-([a-z0-9][a-z0-9-]*)$", w)):   # git's own programs by path: git-push is git push
            w, rest = "git", [m.group(1), *rest]
        if w in SHELLS:
            script = None
            for k, a in enumerate(rest):
                if re.match(r"^-[a-zA-Z]*c[a-zA-Z]*$", a):
                    script = rest[k + 1] if k + 1 < len(rest) else ""
                    break
                if not a.startswith("-"):
                    p = Path(a) if os.path.isabs(a) else ROOT / a
                    if p.is_file() and p.stat().st_size < 200_000:
                        script = p.read_text(errors="ignore")
                    break
            if script is not None:
                sub_calls, sub_probs = find_calls(script, _depth + 1)
                calls += sub_calls
                problems += sub_probs
        elif w in ("eval", "source", "."):
            text = " ".join(rest)
            if w != "eval":
                p = Path(rest[0]) if rest and os.path.isabs(rest[0]) else ROOT / (rest[0] if rest else "")
                text = p.read_text(errors="ignore") if rest and p.is_file() else ""
            sub_calls, sub_probs = find_calls(text, _depth + 1)
            calls += sub_calls
            problems += sub_probs
        elif w in INTERPRETERS or re.match(r"^python3(\.\d+)?$", w):
            for k, a in enumerate(rest):
                if a in ("-c", "-e", "-E") and k + 1 < len(rest):
                    code = rest[k + 1]
                    if re.search(r"\bgit\b", code) and re.search(r"\b(commit|push|notes|update-ref|commit-tree)\b",
                                                                 code):
                        problems.append(f"run git directly in Bash, not from inside {w} {a}: the gates must see it")
                    if any(g in code for g in GATE_PATHS + (RECORDS,)):
                        # each name, and each time it stands in the code with the folder written before it
                        calls.append(Call("code", [m for g in GATE_PATHS + (RECORDS,) if g in code
                                                   for m in (g, *re.findall(r"[^\s'\"()]*" + re.escape(g), code))]))
        elif w == "git":
            i, cfg = 0, []
            while i < len(rest):
                a = rest[i]
                if a.startswith(("-C", "--git-dir", "--work-tree")):
                    calls.append(Call("move", []))
                if a in GIT_VALUE_OPTS:
                    if a == "-c" and i + 1 < len(rest):
                        cfg.append(rest[i + 1])
                    i += 2
                elif a.startswith("-"):
                    i += 1
                else:
                    break
            sub, args = (rest[i], rest[i + 1:]) if i < len(rest) else (None, [])
            for _ in range(5):
                if sub is None:
                    break
                local = {kv.split("=", 1)[0][6:]: kv.split("=", 1)[1] for kv in cfg
                         if kv.lower().startswith("alias.") and "=" in kv}
                if aliases is None:
                    aliases = _git_aliases()
                val = local.get(sub, aliases.get(sub))
                if val is None:
                    break
                if val.startswith("!"):
                    sub_calls, sub_probs = find_calls(val[1:] + " " + " ".join(shlex.quote(a) for a in args),
                                                      _depth + 1)
                    calls += sub_calls
                    problems += sub_probs
                    sub = None
                    break
                parts = shlex.split(val)
                sub, args = parts[0], parts[1:] + args
            if any(kv.lower().startswith("core.hookspath") for kv in cfg):
                problems.append("git -c core.hooksPath is not allowed: it turns off the commit checks")
            if sub and (bad := git_risky_option(sub, args)):
                problems.append(f"git {sub} {bad[:40]}: runs a command or writes a file the gate cannot see")
            if sub:
                calls.append(Call("git:" + sub, args, cfg))
        elif w == "gh":
            calls.append(Call("gh", rest))
        elif w in WRITERS:
            calls.append(Call("write", rest))
        elif w in ("sed", "perl") and any(re.match(r"^-[a-zA-Z]*i", a) or a.startswith("--in-place") for a in rest):
            calls.append(Call("write", rest))
        elif w in READERS and not c.redirects and any(not a.startswith("-") for a in rest):
            calls.append(Call("read", rest))
    return calls, problems


# ---------- commit ----------

HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([\w.-]+)\1[^\n]*\n(.*?)\n\s*\2\s*(\n|$)", re.S)


def commit_message(args: list[str]) -> tuple[str | None, str | None]:
    """(message or None, a -F path or None). None message means: we cannot see it here."""
    for k, a in enumerate(args):
        val = None
        if a in ("-m", "--message") and k + 1 < len(args):
            val = args[k + 1]
        elif a.startswith("--message="):
            val = a.split("=", 1)[1]
        elif a.startswith("-m") and len(a) > 2 and not a.startswith("--"):
            val = a[2:]
        elif a in ("-F", "--file") and k + 1 < len(args):
            return None, args[k + 1]
        elif a.startswith("--file="):
            return None, a.split("=", 1)[1]
        elif a.startswith("-F") and len(a) > 2:
            return None, a[2:]
        if val is not None:
            if "$(" in val or "`" in val:
                m = HEREDOC_RE.search(val)
                return (m.group(3), None) if m else (None, None)
            return val, None
    return None, None


def commit_msg_hook_installed() -> bool:
    h = git_dir() / "hooks" / "commit-msg"
    return h.is_file() and "gates.py" in h.read_text(errors="ignore")


def check_commit(call: Call) -> list[str]:
    problems = []
    if "--no-verify" in call.args or "-n" in call.args:
        problems.append("git commit --no-verify is not allowed")
    msg, fpath = commit_message(call.args)
    if fpath is not None and fpath != "-":
        p = Path(fpath) if os.path.isabs(fpath) else ROOT / fpath
        if p.is_file():
            msg = p.read_text(errors="ignore")
    if msg is not None:
        if (r := message_ok(msg)):
            problems.append(r)
    elif not commit_msg_hook_installed():
        problems.append("cannot see the commit message here and the git commit-msg hook is missing: "
                        "run python tools/gates.py install, or use -m")
    problems += files_check(staged_only=False)
    return problems


# ---------- push ----------

PUSH_BAD_FLAGS = {"--all", "--branches", "--mirror", "--tags", "--follow-tags", "--delete", "-d", "--prune",
                  "--no-verify", "-f", "--force"}
PUSH_VALUE_OPTS = {"--repo", "-o", "--push-option", "--receive-pack", "--exec"}


def push_args_problem(args: list[str], branch: str) -> str | None:
    pos = []
    k = 0
    while k < len(args):
        a = args[k]
        if a in PUSH_BAD_FLAGS or a.startswith(("--force", "--delete")):
            return f"git push {a} is not allowed: push HEAD to {branch} only"
        if a in PUSH_VALUE_OPTS:
            k += 2
            continue
        if a.startswith("-"):
            if re.match(r"^-[a-zA-Z]+$", a) and ("f" in a or "d" in a):
                return f"git push {a} is not allowed: push HEAD to {branch} only"
            k += 1
            continue
        pos.append(a)
        k += 1
    ok = {"HEAD", branch, f"refs/heads/{branch}"}
    for spec in pos[1:]:
        src, _, dst = spec.partition(":")
        if spec.startswith("+") or src not in ok or (dst and dst not in (branch, f"refs/heads/{branch}")):
            return f"git push {spec}: only HEAD to the current branch ({branch}) can be pushed"
    return None


def records_in(commit: str) -> list[dict]:
    records = [p for p in names("ls-tree", "--name-only", commit, RECORDS) if p.endswith(".json")]
    out = []
    for nm in records:
        try:
            out.append(json.loads(_git("show", f"{commit}:{nm}")))
        except json.JSONDecodeError:
            continue
    return out


def commit_problems(c: str, branch: str) -> list[str]:
    """The plain-code commit checks on one commit already made (push gate and CI)."""
    probs = []
    msg = _git("log", "-1", "--format=%B", c)
    parents = _git("log", "-1", "--format=%P", c).split()
    short = c[:9]
    if (r := message_ok(msg)):
        probs.append(f"{short}: {r}")
    base = parents[0] if parents else "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
    rows = name_status("diff-tree", "-r", base, c)
    paths = [p for _, p in rows]
    record_commit = bool(paths) and all(p.startswith(RECORDS) for p in paths)
    if msg.startswith("Review: ") and not record_commit:
        probs.append(f"{short}: 'Review:' commits may only add review records")
    for st, p in rows:
        if p.startswith(RECORDS):
            if st != "A":
                probs.append(f"{short}: {p}: review records are never changed or deleted")
            elif not (record_commit or len(parents) > 1):
                probs.append(f"{short}: {p}: review records come only from the push gate")
            continue
        if is_gate_path(p) and not is_gates_branch(branch):
            probs.append(f"{short}: {p}: gate file changed off a {GATES_BRANCH}* branch")
        if st == "D":
            continue
        if (r := file_problem(p)):
            probs.append(f"{short}: {r}")
            continue
        text = _git("show", f"{c}:{p}")
        if len(text) < 2_000_000 and (r := secret_problem(p, text)):
            probs.append(f"{short}: {r}")
        if p == PARKING and parking_judged(text, parents) and (r := parking_problem(text)):
            probs.append(f"{short}: {r}")
    return probs


def parking_judged(text: str, parents: list[str]) -> bool:
    """The transition rule (W1.40): a commit's parking lot is judged if it, or its first parent's, uses the priority
    format. A commit made on a base older than W1.37, in the old format on both sides, was valid there and passes, so
    an old branch can still be merged; the merge commit that brings it onto the new format is judged in full."""
    if parking_has_priorities(text):
        return True
    return bool(parents) and parking_has_priorities(_git("show", f"{parents[0]}:{PARKING}"))


def range_problems(commits: list[str], branch: str) -> list[str]:
    """Every check on a push or a CI range: the commits, and the briefs they name."""
    problems = commits_problems(commits, branch)
    if branch != "main":                                # a pull request's own CI judged its commits (as W1.157)
        problems += brief_problems(commits)
    return problems


def commits_problems(commits: list[str], branch: str) -> list[str]:
    """The commit checks on every commit in a push or a CI range. A gate-file change off a claude/gates-* branch
    passes only as a merge of origin/main that adds no gate change (main_merge), or, on main, as a commit a pull
    request merge brought in (pr_brought; W1.157). The push gate and CI both call this, so they always agree."""
    problems: list[str] = []
    gate_commits = []
    for c in commits:
        probs = commit_problems(c, branch)
        gate_off = [p for p in probs if "gate file changed off" in p]
        problems += [p for p in probs if "gate file changed off" not in p]
        if gate_off:
            gate_commits.append((c, gate_off))
    if gate_commits:
        first_parent = set(_git("rev-list", "--first-parent", commits[-1]).split()) if branch == "main" else set()
        for c, probs in gate_commits:
            if not (main_merge(c) or (branch == "main" and pr_brought(c, first_parent))):
                problems += [p + " (gate files change only on a claude/gates-* branch, and reach main only by "
                             "its pull request)" for p in probs]
    return problems


# ---------- the brief names the principles its task keeps (W4.2; architecture/design/loop.md) ----------

ARCH_PAGE = "architecture/ARCHITECTURE.md"
BRIEFS = "requirements/briefs/"
BRIEF_SECTION = "Principles that apply"
BRIEF_LINE = re.compile(r"^\s*[-*]\s+\**Principle (\d+)\**\s*:\**\s*(.*)$")
BRIEF_WORDS = 5                                          # a sentence, not a bare number (rules register)
BRIEF_RULE_LANDED = "decisions/0113-big-picture-first.md"     # the commit that brought it to main started the rule


def section(text: str, title: str) -> str | None:
    """The body under a Markdown heading, up to the next heading of the same or a higher level."""
    m = re.search(rf"(?m)^(#+)\s+{re.escape(title)}\s*$", text)
    if not m:
        return None
    body = text[m.end():]
    end = re.search(rf"(?m)^#{{1,{len(m.group(1))}}}\s", body)
    return body[:end.start()] if end else body


def principle_numbers(arch: str) -> set[int]:
    """The numbers of the list under "Principles" in ARCHITECTURE.md."""
    return {int(n) for n in re.findall(r"(?m)^(\d+)\. ", section(arch, "Principles") or "")}


def brief_text_problem(text: str, known: set[int]) -> str | None:
    """What is wrong with a brief's "Principles that apply" section, else None."""
    body = section(text, BRIEF_SECTION)
    if body is None:
        return f"has no section '## {BRIEF_SECTION}'"
    lines = [m for ln in body.splitlines() if (m := BRIEF_LINE.match(ln))]
    if not lines:
        return f"'{BRIEF_SECTION}' names no principle by number"
    for m in lines:
        if int(m.group(1)) not in known:
            return f"'{BRIEF_SECTION}' names Principle {m.group(1)}, which is not in {ARCH_PAGE}"
        if len(m.group(2).split()) < BRIEF_WORDS:
            return f"'{BRIEF_SECTION}' does not say in a sentence how the task keeps Principle {m.group(1)}"
    return None


def grandfathered(brief: str) -> bool:
    """The brief was on main before this rule was. The rule starts with the oldest commit on main's first-parent chain
    that touches BRIEF_RULE_LANDED (the merge that brought it); until then, with origin/main as it is now."""
    main = "refs/remotes/origin/main"
    landed = _git("log", "--first-parent", "--format=%H", main, "--", BRIEF_RULE_LANDED).split()
    return _rc("cat-file", "-e", f"{landed[-1] + '^1' if landed else main}:{brief}") == 0


def brief_of(item: str, ref: str) -> str | None:
    """review.brief_path, but in a commit (ref), or in the index (ref "")."""
    briefs = names("ls-tree", "--name-only", ref, BRIEFS) if ref else names("ls-files", BRIEFS)
    exact = f"{BRIEFS}{item}.md"
    return exact if exact in briefs else next((n for n in sorted(briefs) if item in Path(n).stem.split("-")), None)


def brief_problem(subject: str, paths: list[str], ref: str) -> str | None:
    """A commit that changes code needs a brief for each W item it names (for its P items when it names no W item),
    and each brief says which principles apply and how the task keeps them. ref: where the brief is read, a commit or
    "" for the index. git's own revert needs none. Repos that never had an ARCHITECTURE.md (tests) are not judged."""
    import review
    code = [p for p in paths if p.startswith(review.CODE_PREFIXES) and p not in LEDGERS]
    if not code or subject.startswith('Revert "'):
        return None
    arch = _git("show", f"{ref}:{ARCH_PAGE}")
    if not arch and not _git("log", "-1", "--format=%H", ref or "HEAD", "--", ARCH_PAGE).strip():
        return None
    m = review.SUBJECT_IDS.match(subject)
    ids = re.split(r"\s*,\s*", m.group(1)) if m else []
    ids = [i for i in ids if i.startswith("W")] or ids
    how = (f"Add '## {BRIEF_SECTION}' to the brief, with a line like '- Principle 4: <how this task keeps it>' "
           f"(the list: {ARCH_PAGE}, Principles)")
    if not ids:
        return f"changes code ({code[0]}) but names no item ID, so it has no brief. {how}"
    for i in ids:
        brief = brief_of(i, ref)
        if brief is None:
            return f"changes code ({code[0]}) but {i} has no brief {BRIEFS}{i}.md in git. {how}"
        if not grandfathered(brief) and (r := brief_text_problem(_git("show", f"{ref}:{brief}"), principle_numbers(arch))):
            return f"changes code ({code[0]}) but {brief} {r}. {how}"
    return None


def brief_problems(commits: list[str]) -> list[str]:
    """brief_problem for each commit of a range (merges aside), with the briefs as they are at its last commit: a
    brief put right by a later commit is right."""
    probs = []
    for c in commits:
        if len(_git("log", "-1", "--format=%P", c).split()) > 1:
            continue
        paths = _git("diff-tree", "-r", "--root", "--no-renames", "--no-commit-id", "--name-only", "-z", c,
                     check=True).split("\0")
        if (r := brief_problem(_git("log", "-1", "--format=%s", c).strip(), paths, commits[-1])):
            probs.append(f"{c[:9]}: {r}")
    return probs


def record_for(tree: str, commit: str = "HEAD") -> dict | None:
    out = subprocess.run(["git", "show", f"{commit}:{RECORDS}{tree}.json"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=60)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return None


def commit_record(rec: dict, branch: str) -> str:
    """Commit reviews/<tree>.json on top of HEAD without touching the user's staged changes."""
    path = f"{RECORDS}{rec['tree']}.json"
    body = json.dumps(rec, indent=2) + "\n"
    blob = _git("hash-object", "-w", "--stdin", inp=body, check=True).strip()
    old = _git("rev-parse", "HEAD", check=True).strip()
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(td) / "index"))
        _git("read-tree", "HEAD", env=env, check=True)
        _git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env, check=True)
        tree = _git("write-tree", env=env, check=True).strip()
    iid = item_id(branch)
    msg = f"{iid + ':' if iid else 'Review:'} review record {rec['tree'][:12]} ({rec['verdict']})\n"
    sign = ["-S"] if _git("config", "--bool", "commit.gpgsign").strip() == "true" else []   # signed like git commit
    new = _git("commit-tree", *sign, tree, "-p", old, inp=msg, check=True).strip()
    _git("update-ref", "-m", "review record", "HEAD", new, old, check=True)
    _git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", check=True)
    (ROOT / path).parent.mkdir(exist_ok=True)
    (ROOT / path).write_text(body)
    cache = git_dir() / "bt-reviews"
    cache.mkdir(exist_ok=True)
    (cache / f"{rec['tree']}.json").write_text(body)
    return new


PYTEST_CMD = ["uv", "run", "--locked", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-n", "auto"]   # ADR 0014; -n: xdist (P117)
# The gate's own tests (marker gate_suite, ~120 tests at up to 70 s each) run at push only when the push changes a
# gate file or those tests; CI runs everything on every push (12 Dec 2026: full suite 766 s in a fresh worktree).
GATE_SUITE_FILES = ("tests/test_gates.py", "tests/test_big_picture.py", "tests/test_sync.py",
                    "tests/test_worktree_gates.py", "tests/test_open_work.py", "pyproject.toml")     # tests/test_packaging.py: none is forgotten


def not_gate_suite(root: Path = ROOT) -> list[str]:
    """pytest -m for a push that changes no gate file: pyproject's addopts -m expression plus `not gate_suite`, so
    the push gate deselects what a plain pytest and CI deselect (W1.152: the hand-copied list had gone stale). No
    pyproject.toml or no addopts -m expression: ValueError, never a default (code guidelines rule 7)."""
    p = Path(root) / "pyproject.toml"
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise ValueError(f"{p}: cannot read it ({e})") from e
    m = re.search(r"""addopts\s*=\s*"-m '([^']*)'""", text)
    if not m:
        raise ValueError(f"{p}: no addopts \"-m '...'\" expression found")
    return ["-m", f"{m.group(1)} and not gate_suite"]


def touches_gate(paths: list[str]) -> bool:
    return any(p.startswith(GATE_PATHS) or p in GATE_SUITE_FILES for p in paths)


def wants_gate_suite(base: str) -> bool:
    """Run the gate's own tests at push? Yes when base..HEAD touches a gate file, and fail closed: yes on no base,
    a git error or timeout, or an empty file list."""
    import review
    if base == review.EMPTY_TREE:
        return True
    try:
        changed = names("diff", "--name-only", f"{base}..HEAD", check=True)
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return True
    return not changed or touches_gate(changed)


LIVE_PIDS: set[int] = set()            # children of run_bounded still running: the boot watchdog kills them
LIVE_WORKTREES: set[Path] = set()      # bt-push-* worktrees still registered: the boot watchdog removes them
KILL_SECONDS = 5                       # kill_tree and the drain after it, each: well inside the 1770-1785 s gap


def cleanup(seconds: float = KILL_SECONDS) -> None:
    """Kill every live child tree and drop every push worktree. The boot watchdog calls this before exit 2."""
    for pid in list(LIVE_PIDS):
        kill_tree(pid, seconds)
    for wt in list(LIVE_WORKTREES):
        try:
            subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, capture_output=True,
                           timeout=seconds)
        except (OSError, subprocess.SubprocessError):
            pass
        shutil.rmtree(wt, ignore_errors=True)


def run_bounded(cmd: list[str], cwd: Path, timeout: float) -> subprocess.CompletedProcess:
    """subprocess.run with a timeout that holds (P117). On Windows, killing `uv` left its pytest child alive with
    our pipes open, so subprocess.run waited for it past the hook's 600 s; Claude Code then killed the hook, and a
    killed hook lets the command through. So the child gets its own process group, and on timeout the whole tree
    is killed. Raises subprocess.TimeoutExpired like subprocess.run."""
    win = os.name == "nt"
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace",
                         **({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if win else
                            {"start_new_session": True}))
    LIVE_PIDS.add(p.pid)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(p.pid)
        try:
            p.communicate(timeout=KILL_SECONDS)
        except subprocess.TimeoutExpired:
            pass
        raise
    finally:
        LIVE_PIDS.discard(p.pid)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def kill_tree(pid: int, seconds: float = KILL_SECONDS) -> None:
    """Kill a process and all its children."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=seconds)
        else:
            import signal
            os.killpg(pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass


def run_pytest(cwd: Path, timeout: float, gate_suite: bool = True) -> str | None:
    """`uv run --locked pytest` in the worktree (ADR 0014): uv.lock must match pyproject.toml. No uv: blocked.
    gate_suite False: the gate's own tests are left to CI (the push changes no gate file)."""
    if not shutil.which("uv"):
        return "uv is not installed, so the push gate cannot run the tests (ADR 0014): install uv, push again"
    try:
        select = [] if gate_suite else not_gate_suite(cwd)
    except ValueError as e:
        return f"push gate cannot pick the tests: {e}"
    try:
        r = run_bounded(PYTEST_CMD + select, cwd, timeout)
    except subprocess.TimeoutExpired:
        return f"pytest took longer than {int(timeout)} s"
    if r.returncode not in (0, 5):                      # 5 = no tests collected
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
        return "pytest failed:\n" + tail
    return None


REVIEWER = Path(__file__).resolve().parent / "review.py"


def run_review(cwd: Path, branch: str, base: str, timeout: float) -> dict:
    """The review.py beside the running gate, on the worktree cwd, as a child process with a hard timeout: a branch in
    another checkout does not bring its own reviewer. Any failure is 'unavailable'."""
    try:
        r = run_bounded([sys.executable, str(REVIEWER), "--repo", str(cwd), "--branch",
                         branch, "--base", base, "--time-limit", str(max(int(timeout) - 15, 1)), "--no-save"],
                        ROOT, timeout)
    except subprocess.TimeoutExpired:
        return {"verdict": "unavailable", "reason": f"review.py took longer than {int(timeout)} s"}
    try:
        rec = json.loads(r.stdout)
        if r.returncode != 0 or not isinstance(rec, dict):
            raise ValueError
    except ValueError:
        return {"verdict": "unavailable", "reason": f"review.py exit {r.returncode}: {r.stderr.strip()[-300:]}"}
    return rec


def load_cached(tree: str, base: str, models: list[str]) -> dict | None:
    """A record review.py saved in .git/bt-reviews/: same tree, same base, the models the rule picks; ship,
    skipped or fix first only. Anything else: the push gate runs the review itself."""
    p = git_dir() / "bt-reviews" / f"{tree}.json"
    try:
        rec = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    ok = (isinstance(rec, dict) and rec.get("tree") == tree and rec.get("base") == base
          and sorted(rec.get("model") or []) == sorted(models) and rec.get("verdict") in ("ship", "skipped", "fix first"))
    return rec if ok else None


def findings_text(rec: dict) -> str:
    """What stops the change. Remarks are left out: they stay in the record (`python tools/review.py --remarks`)."""
    fs = [f for f in rec.get("findings", []) if f.get("kind") != "remark"]
    return "\n".join(f"  {f.get('file')}: {f.get('problem')} -> {f.get('fix')}" for f in fs)


# ---------- sync gate (W1.12, ADR 0005 s4): plain code, no renderer ----------

FLOW_MAP = "architecture/flows.md"
FLOW_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|\s*$", re.M)
IMG_DIR = "architecture/img/"
PICTURE_EXT = {".svg", ".png"}
WAIVER_RE = re.compile(r"(?m)^Docs: no change, because \S.*$")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def flow_rows(text: str) -> list[tuple[str, str]]:
    """(code path, flow doc) rows of the architecture/flows.md table. tools/index.py uses it too."""
    return [(a, b) for a, b in FLOW_ROW.findall(text) if a != "Code path"]


def docs_for(path: str, rows: list[tuple[str, str]]) -> list[str]:
    """The flow docs for one path. A row ending in / is a folder; * matches anything; a file row beats a folder
    row; several matches of the same kind: any one of their docs will do."""
    files = [d for p, d in rows if not p.endswith("/") and fnmatch.fnmatchcase(path, p)]
    if files:
        return sorted(set(files))
    return sorted({d for p, d in rows if p.endswith("/") and fnmatch.fnmatchcase(path, p + "*")})


def _blob(commit: str, path: str) -> bytes | None:
    """The file at commit, or None only when the path is not in that commit. Any other git failure (a bad commit,
    a crash) raises RuntimeError, so the sync gate fails closed."""
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, timeout=60)
    if r.returncode == 0:
        return r.stdout
    if _rc("cat-file", "-e", f"{commit}^{{commit}}") != 0:
        raise RuntimeError(f"no commit {commit}")
    if _rc("cat-file", "-e", f"{commit}:{path}") != 0:
        return None
    raise RuntimeError(f"git show {commit}:{path} failed: {r.stderr.decode(errors='replace').strip()[:200]}")


def picture_problems(head: str) -> list[str]:
    """Each picture in architecture/img/ has <name>.src.sha256: '<sha256>  <diagram source path>', and the hash
    matches the source at head. Hashes only: the gate never renders."""
    import hashlib
    files = names("ls-tree", "-r", "--name-only", head, IMG_DIR, check=True)
    have = set(files)
    probs = []
    for f in files:
        stem = f[: -len(Path(f).suffix)] if Path(f).suffix else f
        if Path(f).suffix.lower() in PICTURE_EXT and f"{stem}.src.sha256" not in have:
            probs.append(f"{f}: no {stem}.src.sha256 (the sha256 of its diagram source)")
        if not f.endswith(".src.sha256"):
            continue
        stem = f[: -len(".src.sha256")]
        if not any(f"{stem}{e}" in have for e in PICTURE_EXT):
            probs.append(f"{f}: no picture {stem}.svg or {stem}.png beside it")
        parts = (_blob(head, f) or b"").decode(errors="replace").split()
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            probs.append(f"{f}: must be one line '<sha256>  <diagram source path>' (sha256sum output)")
            continue
        src = _blob(head, parts[1].lstrip("*"))
        if src is None:
            probs.append(f"{f}: diagram source {parts[1]} is not in the commit")
        elif hashlib.sha256(src).hexdigest() != parts[0]:
            probs.append(f"{f}: {parts[1]} changed since the picture was made: render it again and update the hash")
    return probs


def drift_problems(base: str, head: str, commits: list[str]) -> tuple[list[str], list[str]]:
    """Path-scoped drift over base...head: a mapped code path changed with none of its flow docs changed blocks,
    unless a commit that changes the path says 'Docs: no change, because <reason>'. Returns (problems, waivers)."""
    rows = flow_rows((_blob(head, FLOW_MAP) or b"").decode(errors="replace"))
    if not rows:
        return [], []
    probs = [f"{FLOW_MAP}: {d} (row {p}) is not in the commit" for p, d in rows if _blob(head, d) is None]
    mb = base if base == EMPTY_TREE else (_git("merge-base", base, head).strip() or base)   # a PR base moves on
    changed = set(names("diff", "--name-only", "--no-renames", mb, head, check=True))
    missing = {p: ds for p in sorted(changed) if (ds := docs_for(p, rows)) and not changed.intersection(ds)}
    waivers = []
    for c in commits:
        m = WAIVER_RE.search(_git("log", "-1", "--format=%B", c, check=True))
        if not m or not missing:
            continue
        parents = _git("log", "-1", "--format=%P", c, check=True).split()
        touched = set(names("diff-tree", "-r", "--no-renames", "--name-only", "--no-commit-id",
                            parents[0] if parents else EMPTY_TREE, c, check=True))
        for p in sorted(touched.intersection(missing)):
            waivers.append(f"{c[:9]} {p}: {m.group(0)}")
            del missing[p]
    probs += [f"{p} changed but its flow doc {' or '.join(ds)} did not: update the doc, or say in that commit "
              f"'Docs: no change, because <reason>' ({FLOW_MAP})" for p, ds in missing.items()]
    return probs, waivers


def sync_problems(base: str, head: str, commits: list[str]) -> list[str]:
    """The sync gate, the same in the push gate and CI: picture hashes, then drift. Waivers are logged."""
    try:
        probs, waivers = drift_problems(base, head, commits)
        probs = picture_problems(head) + probs
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        return [f"sync gate could not read git: {e}"]
    for w in waivers:
        _log(f"docs waiver: {w}")
        print(f"docs waiver (logged): {w}", file=sys.stderr)
    return probs


# ---------- the drawing reader's layers (W1.178; architecture/design/testing.md) ----------

LAYERS_FILE = Path(__file__).resolve().parent / "layers.json"   # beside the gates: CI reads the head's own copy
CORE_LINE = re.compile(r"(?m)^Core change: \S")
IMPORT_FUNCS = {"import_module", "__import__"}


def load_layers() -> dict:
    """tools/layers.json, the one list of the layers. Missing or bad: raises, and the caller fails closed."""
    lay = json.loads(LAYERS_FILE.read_text())
    for k in ("core", "finders", "habits"):
        if not str(lay[k]["path"]).endswith("/") or not isinstance(lay[k]["may_not_import"], list):
            raise ValueError(f"layers.json: {k} needs a path ending in / and a may_not_import list")
    return lay


def _module_of(path: str) -> tuple[str, str]:
    """(module, package) of a .py path: bim/reader/core/x.py -> (bim.reader.core.x, bim.reader.core)."""
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
        return ".".join(parts), ".".join(parts)
    return ".".join(parts), ".".join(parts[:-1])


def imported_modules(path: str, text: str) -> list[str]:
    """Every module a file imports, absolute, anywhere in it: `import a.b`, `from a import b` (a and a.b, since b
    may be a module), relative imports resolved from the file's package, and importlib.import_module('a.b') or
    __import__('a.b') with a constant name. A SyntaxError propagates: the caller fails closed."""
    tree = ast.parse(text, filename=path)
    _, pkg = _module_of(path)
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                up = pkg.split(".")
                up = up[:len(up) - (node.level - 1)] if node.level > 1 else up
                mod = ".".join(up + ([node.module] if node.module else []))
            else:
                mod = node.module or ""
            out.append(mod)
            out += [f"{mod}.{a.name}" for a in node.names if a.name != "*"]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if name in IMPORT_FUNCS:
                out.append(node.args[0].value)
    return out


def _under(mod: str, prefix: str) -> bool:
    return mod == prefix or mod.startswith(prefix + ".")


def _habit_of(path: str, habits: str) -> str | None:
    """The habit a file belongs to: the first name under habits/ (a file's stem or a folder). The habits
    package's own __init__.py belongs to none (it may list them all)."""
    rest = path[len(habits):]
    if rest == "__init__.py":
        return None
    first = rest.split("/", 1)[0]
    return first[:-3] if first.endswith(".py") else first


def import_problems(head: str) -> list[str]:
    """The import gate: by AST, on every .py file under the layered paths at head. Absent paths pass."""
    lay = load_layers()
    habits = lay["habits"]["path"]
    habits_mod = habits.rstrip("/").replace("/", ".")
    probs: list[str] = []
    for key in ("core", "finders", "habits"):
        root = lay[key]["path"]
        files = [f for f in names("ls-tree", "-r", "--name-only", head, "--", root) if f.endswith(".py")]
        for f in files:
            try:
                mods = imported_modules(f, _git("show", f"{head}:{f}"))
            except (SyntaxError, ValueError) as e:
                probs.append(f"{f}: the import gate cannot parse it ({type(e).__name__}): fails closed")
                continue
            for m in mods:
                bad = next((x for x in lay[key]["may_not_import"] if _under(m, x)), None)
                if bad:
                    probs.append(f"{f}: {key} may not import {bad} (imports {m}; tools/layers.json)")
                elif key == "habits" and lay["habits"].get("no_imports_between") and _under(m, habits_mod) \
                        and m != habits_mod:
                    own, other = _habit_of(f, habits), m[len(habits_mod) + 1:].split(".", 1)[0]
                    if own is not None and other != own:
                        probs.append(f"{f}: habit {own} may not import another habit ({m}; tools/layers.json)")
    return probs


def own_changes(c: str) -> list[tuple[str, str]]:
    """(status, path) a commit changes itself. A merge's own change is a path whose result differs from every
    parent's: what a merge brings from one side was judged on that side (main's PR, or this branch's commit)."""
    parents = _git("log", "-1", "--format=%P", c).split()
    base = parents[0] if parents else EMPTY_TREE
    rows = name_status("diff-tree", "-r", base, c)
    if len(parents) < 2:
        return rows
    blob = lambda rev, p: _git("rev-parse", "-q", "--verify", f"{rev}:{p}").strip()
    return [(st, p) for st, p in rows if all(blob(c, p) != blob(q, p) for q in parents[1:])]


def builds_bands_by_hand(path: str, text: str, ct: dict) -> bool:
    """A test that calls Band(...) itself and touches no drawing: imports no PDF or sheet code, names no drawing or
    picture file."""
    try:
        tree = ast.parse(text, filename=path)
    except SyntaxError:
        return False
    name = ct["builds"]
    calls = any(isinstance(n, ast.Call) and ((isinstance(n.func, ast.Name) and n.func.id == name)
                                             or (isinstance(n.func, ast.Attribute) and n.func.attr == name))
                for n in ast.walk(tree))
    drawing = any(_under(m, d) for m in imported_modules(path, text) for d in ct["no_drawing_imports"]) or any(
        isinstance(n, ast.Constant) and isinstance(n.value, str)
        and n.value.casefold().endswith(tuple(ct["no_drawing_suffixes"])) for n in ast.walk(tree))
    return calls and not drawing


def layer_problems(commits: list[str], head: str) -> list[str]:
    """The layer gates, the same in the push gate and CI (W1.178): imports at head; each commit changing
    bim/reader/core/ says 'Core change: <reason>' and does not also change bim/reader/habits/; and a change to
    core comes with a test, added or changed in the same range, that builds Band objects by hand."""
    try:
        lay = load_layers()
        core, habits, ct = lay["core"]["path"], lay["habits"]["path"], lay["core_test"]
        probs = import_problems(head)
        core_commits, tests = [], set()
        for c in commits:
            paths = own_changes(c)
            short = c[:9]
            in_core = [p for _, p in paths if p.startswith(core)]
            if in_core and any(p.startswith(habits) for _, p in paths):
                probs.append(f"{short}: changes both {core} and {habits}: one commit may touch one of them, not both")
            if in_core:
                core_commits.append(c)
                if not CORE_LINE.search(_git("log", "-1", "--format=%B", c)):
                    probs.append(f"{short}: changes {in_core[0]}: the commit needs a line "
                                 f"'Core change: <reason>' (Florin merges core changes)")
            tests |= {p for st, p in paths if st != "D" and p.startswith("tests/") and p.endswith(".py")}
        if core_commits:
            have = set(names("ls-tree", "-r", "--name-only", head, "--", "tests/"))
            if not any(builds_bands_by_hand(t, _git("show", f"{head}:{t}"), ct) for t in sorted(tests & have)):
                probs.append(f"{core_commits[0][:9]}: a change to {core} needs, in the same change, an added or "
                             f"changed test under tests/ that builds {ct['builds']} objects by hand (no drawing, "
                             f"no PDF)")
        return probs
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired) as e:
        return [f"layer gate fails closed: {type(e).__name__}: {e}"]


def florin_paths(files: list[str]) -> list[str]:
    """Files whose PR Florin merges: .github/, gate files, and the drawing reader's core and layers file."""
    try:
        extra = tuple(load_layers()["florin_merges"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Block(f"tools/layers.json unreadable: {e}")
    return [f for f in files if f.startswith(".github/") or is_gate_path(f) or f.startswith(extra)]


RECORD_FILE = re.compile(r"^reviews/([0-9a-f]{40})\.json$")
SAVED_TO_MAIN = "bring it in on a new claude/* branch, through the push gate"
BRANCH_NAME = re.compile(r"^claude/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")


def saved_problems(branch: str) -> list[str]:
    """A claude/saved-* branch keeps unfinished work safe on GitHub (W1.448, ADR 0210). What must never be on GitHub is
    still looked for in every commit that main does not hold: firm files, secrets, gate files, and anything under
    reviews/ that is not a review record. No tests and no review: the branch can never be merged (merge_gate, ci)."""
    commits = _git("rev-list", "--reverse", "HEAD", *not_on_main(branch)).split()
    return commits_problems(commits, branch) + saved_record_problems(commits) + firm_raw_code_problems("HEAD")


def saved_record_problems(commits: list[str]) -> list[str]:
    """commit_problems lets a commit that only adds files under reviews/ pass unread, as the push gate makes those. No
    review follows a saved push, so each such file is read here: named after a tree, a record of that tree, no secret.
    A made-up record in the right form is not told apart (P17)."""
    probs = []
    for c in commits:
        for st, p in own_changes(c):
            if not p.startswith(RECORDS) or st == "D":
                continue
            text = _git("show", f"{c}:{p}")
            try:
                rec = json.loads(text)
            except ValueError:
                rec = None
            m = RECORD_FILE.match(p)
            if not (m and isinstance(rec, dict) and rec.get("tree") == m.group(1) and rec.get("verdict")):
                probs.append(f"{c[:9]}: {p}: not a review record of the push gate")
            if (r := secret_problem(p, text)):
                probs.append(f"{c[:9]}: {r}")
    return probs


# ---------- at most four pieces of measuring work open (W1.459, design gates.md "Open measuring work") ----------

MEASURING = ("bim/", "proto/")                          # the code that measures; everything else is free
OPEN_CAP = 4                                            # Florin, 30 Dec 2026 (ADR 0214, rules register)
OPEN_SINCE = 1798639200                                 # 2026-12-30T14:00Z: a branch last touched before it is old, not counted
STARTED_LOG = "bt-open-work.log"                        # one JSON line per measuring session let through, until its branch shows
STARTED_SECONDS = 24 * 3600
WORK_LINE = re.compile(r"^\s*Work: (?:other, .*\S|measuring, (W\d+\.\d+[a-z]?))\s*$", re.M)
WORK_SHAPE = ("its first message must say on a line of its own `Work: measuring, W1.2` (the item of its brief) or "
              "`Work: other, <what it is>`")


def measuring_change(ref: str) -> bool:
    """Whether ref changes the measuring code against main, since it left main. No merge base (a shallow clone): the
    history is fetched once, and then a failure blocks."""
    span = f"refs/remotes/origin/main...{ref}"
    if _rc("merge-base", "refs/remotes/origin/main", ref) and _git("rev-parse", "--is-shallow-repository").strip() == "true":
        _git("fetch", "-q", "--unshallow", "origin")
    try:
        return any(p.startswith(MEASURING) for p in names("diff", "--no-renames", "--name-only", span, check=True))
    except RuntimeError as e:
        raise Block(f"open measuring work: cannot compare {ref} with main ({e})")


def open_work() -> list[str]:
    """The claude/* branches on GitHub, saved ones too, that hold measuring work not on main. Read afresh: a branch
    deleted there is gone here. GitHub out of reach blocks."""
    try:
        _git("fetch", "-q", "origin", "+refs/heads/claude/*:refs/remotes/origin/claude/*",
             "+refs/heads/main:refs/remotes/origin/main", check=True)
        heads = [ln.split("\t") for ln in _git("ls-remote", "--heads", "origin", "refs/heads/claude/*", check=True).splitlines()]
        return sorted(ref.removeprefix("refs/heads/") for sha, ref in heads
                      if int(_git("log", "-1", "--format=%ct", sha, check=True)) >= OPEN_SINCE
                      and not is_ancestor(sha, "refs/remotes/origin/main") and measuring_change(sha))
    except (RuntimeError, ValueError, subprocess.SubprocessError) as e:
        raise Block(f"open measuring work: cannot read the branches on GitHub ({e})")


def too_many(what: str, taken: list[str]) -> str | None:
    if len(taken) < OPEN_CAP:
        return None
    _log(f"open-work: {what} blocked, open: {', '.join(taken)}")
    return (f"{what}: {len(taken)} pieces of measuring work are open and the limit is {OPEN_CAP}: {', '.join(taken)}. "
            f"Land one first: merge it, or Florin drops it. Saving it on claude/saved-* does not free its place "
            f"(architecture/design/gates.md, Open measuring work)")


def pieces(work: list[str]) -> list[str]:
    """The pieces these branches are: one for each item, so a branch and its saved copy are one."""
    return list(dict.fromkeys(item_id(b) or b for b in work))


def push_slot_problem(branch: str) -> str | None:
    """A branch that changes the measuring code needs a place. One that has its place already goes on to its end. A save
    is never refused, or work would be lost (ADR 0210): it goes up and holds a place."""
    if is_saved_branch(branch) or not measuring_change("HEAD"):
        return None
    have = pieces(open_work())
    return None if (item_id(branch) or branch) in have else too_many(f"push of {branch}", have)


def started_items(work: list[str]) -> list[str]:
    """The items let through in the last day with no branch on GitHub yet and no commit of theirs on main since: so
    five sessions started in one go do not all pass before the first of them pushes."""
    out: dict[str, None] = {}
    try:
        lines = (git_dir() / STARTED_LOG).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    for row in map(json.loads, lines):
        item, at = row["item"], int(row["at"])
        if (time.time() - at < STARTED_SECONDS and item not in map(item_id, work)
                and not re.search(rf"(?m)^{re.escape(item)}\b", _git("log", f"--since=@{at}", "--format=%s", "refs/remotes/origin/main"))):
            out[item] = None
    return list(out)


def session_problem(prompt: object) -> str | None:
    """A new session says in its first message what work it is. Measuring work needs its brief and a free place."""
    m = WORK_LINE.search(prompt if isinstance(prompt, str) else "")
    if not m:
        return f"start a session: {WORK_SHAPE} (architecture/design/gates.md, Open measuring work)"
    if not (item := m.group(1)):
        return None
    work = open_work()
    if not (brief_of(item, "HEAD") or brief_of(item, "refs/remotes/origin/main")):
        return f"start a session: no brief for {item} in {BRIEFS}, on this branch or on main"
    started = started_items(work)
    if item in started or item in map(item_id, work):
        return None                                     # another session on a piece that has its place
    if (r := too_many(f"start a session for {item}", pieces(work) + started)):
        return r
    with open(git_dir() / STARTED_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"item": item, "at": int(time.time())}) + "\n")
    return None


def push_gate(call: Call, t0: float) -> list[str]:
    import review
    branch = current_branch()
    if branch == "HEAD":
        return ["detached HEAD: check out your branch before pushing"]
    if branch == "main":
        return ["no direct pushes to main: only the gated pull request merge writes it (ADR 0011)"]
    if (r := push_args_problem(call.args, branch) or push_slot_problem(branch)):
        return [r]
    if is_saved_branch(branch):
        if not (probs := saved_problems(branch)):
            _log(f"push {branch}: saved, not reviewed")
        return probs
    base = review.default_base(ROOT, branch)
    commits = _git("rev-list", "--reverse", "HEAD" if base == review.EMPTY_TREE else f"{base}..HEAD",
                   *not_on_main(branch)).split()
    probs = range_problems(commits, branch) + sync_problems(base, "HEAD", commits) + layer_problems(commits, "HEAD")
    probs += firm_raw_code_problems("HEAD")
    if probs:
        return probs
    tree = review.review_tree(ROOT)
    rec = record_for(tree)
    if rec is not None:                                 # committed by an earlier push: pytest and review ran
        if rec.get("verdict") in PASS_VERDICTS:
            return []
        if rec.get("verdict") == "fix first":
            return [f"review said 'fix first' for this tree. Fix these, commit, push again:\n{findings_text(rec)}"]
    cached = load_cached(tree, base, review.planned_models(ROOT, base))   # a by-hand run: same tree, base, model
    if cached is not None and cached.get("verdict") == "fix first":
        commit_record(cached, branch)
        return [f"review said 'fix first' for this tree. Fix these, commit, push again:\n{findings_text(cached)}"]
    wt = Path(tempfile.mkdtemp(prefix="bt-push-"))
    LIVE_WORKTREES.add(wt)
    try:
        _git("worktree", "add", "--detach", str(wt), "HEAD", check=True)
        left = PUSH_DEADLINE - (time.monotonic() - t0)
        if (r := run_pytest(wt, min(PYTEST_TIMEOUT, left - 30), wants_gate_suite(base))):
            return [r]
        left = PUSH_DEADLINE - (time.monotonic() - t0)
        if cached is not None:
            rec = cached
        elif left < 30:
            return ["no time left for the review: push again (pytest results are not cached)"]
        else:
            rec = run_review(wt, branch, base, min(REVIEW_TIMEOUT, left - 2 * KILL_SECONDS))
    finally:
        _git("worktree", "remove", "--force", str(wt))
        shutil.rmtree(wt, ignore_errors=True)
        LIVE_WORKTREES.discard(wt)
    v = rec.get("verdict")
    if v in ("ship", "skipped"):
        commit_record(rec, branch)
        return []
    if v == "fix first":
        commit_record(rec, branch)
        return [f"review: fix first. Fix these, commit, push again:\n{findings_text(rec)}"]
    if v == "too big":
        return [f"review: {rec.get('reason')}"]
    reason = rec.get("reason", "no reason given")
    if is_gates_branch(branch):
        for k, val in (("tree", tree), ("head", _git("rev-parse", "HEAD").strip()), ("base", base),
                       ("branch", branch), ("created", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
                       ("findings", []), ("reason", reason)):
            rec.setdefault(k, val)
        rec["verdict"] = "unreviewed"
        commit_record(rec, branch)
        print(f"reviewer unavailable ({reason}); {branch} is a gates branch, so this push goes through as "
              f"'unreviewed'. The principal engineer reviews it before it is merged.", file=sys.stderr)
        return []
    return [f"reviewer unavailable: {reason}. Report 'BLOCKED: reviewer unavailable' to the manager."]


# ---------- gh, notes, gate files ----------

GH_WRITE_PATH = re.compile(r"(^|/)(contents|git/refs|merges)(/|$)|(^|/)pulls/[^/]+/merge(/|$)")


def gh_method_path(args: list[str]) -> tuple[str, str | None]:
    """(method, path) of a `gh api ...` call (args after `gh`)."""
    method, path, k = None, None, 1
    implied_post = False
    while k < len(args):
        a = args[k]
        if a in ("-X", "--method") and k + 1 < len(args):
            method = args[k + 1].upper()
            k += 2
        elif a.startswith("-X") and len(a) > 2:
            method = a[2:].upper()
            k += 1
        elif a.startswith("--method="):
            method = a.split("=", 1)[1].upper()
            k += 1
        elif a in ("-f", "-F", "--field", "--raw-field", "--input"):
            implied_post = True
            k += 2
        elif a.startswith(("--field=", "--raw-field=", "--input=")):
            implied_post = True
            k += 1
        elif a in ("-H", "--header", "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p", "--preview"):
            k += 2
        elif a.startswith("-"):
            k += 1
        else:
            path = path or a
            k += 1
    return method or ("POST" if implied_post else "GET"), path


def is_merge_request(args: list[str]) -> bool:
    """A gh api write to pulls/<n>/merge: the merge gate decides it (ADR 0011)."""
    if not args or args[0] != "api":
        return False
    method, path = gh_method_path(args)
    return method != "GET" and bool(path) and bool(PULL_MERGE.search(path.split("?")[0]))


def gh_problem(args: list[str]) -> str | None:
    if args[:2] == ["pr", "merge"]:
        return ("gh pr merge is not allowed: use `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge "
                "-f merge_method=merge` alone in its call (ADR 0011)")
    if not args or args[0] != "api":
        return None
    method, path = gh_method_path(args)
    if method != "GET" and path and GH_WRITE_PATH.search(path.split("?")[0]):
        return f"gh api {method} {path}: writes to contents, refs or merges are not allowed from a session"
    return None


# ---------- the one merge into main (ADR 0011) ----------

PULL_MERGE = re.compile(r"(^|/)pulls/[^/]+/merge(/|$)")
MERGE_PATH = re.compile(r"^repos/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pulls/([1-9][0-9]{0,6})/merge$")
MERGE_CHECKS = ("test", "actionlint")                # ci.yml's jobs; the review is the push gate's record (ADR 0072)
MERGE_VERDICTS = ("ship", "skipped")                 # the head's record; the same as gates.py ci off a gates branch
MERGE_SHAPE = ("only `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=merge` (optionally "
               "`-f sha=<head sha>`), alone in its Bash call, can merge a pull request (ADR 0011)")
MERGE_ALONE = "the merge must be its own Bash call: `gh api -X PUT ...` alone, nothing before, after or around it"
GH_TIMEOUT = 30


def origin_repo() -> str | None:
    """owner/name of origin, from its URL; None if it cannot be read."""
    url = _git("remote", "get-url", "origin").strip()
    m = re.search(r"[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def gh_get(path: str):
    """A gh api GET, parsed. Any failure raises Block."""
    try:
        p = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=GH_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as e:
        raise Block(f"gh api {path}: {type(e).__name__}")
    if p.returncode != 0:
        raise Block(f"gh api {path} failed (exit {p.returncode}): {p.stderr.strip()[:200]}")
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        raise Block(f"gh api {path}: not JSON")


def merge_alone_problem(cmd: str) -> str | None:
    cmds = split_commands(cmd)
    if len(cmds) != 1 or cmds[0].redirects or not cmds[0].argv or cmds[0].argv[0] != "gh":
        return MERGE_ALONE
    return None


def mktree_missing(entries: list[str]) -> str:
    """git mktree of these ls-tree lines (NUL-separated, objects need not be here). Any failure raises Block."""
    try:
        p = subprocess.run(["git", "mktree", "-z", "--missing"], cwd=ROOT, input="".join(e + "\0" for e in entries),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise Block(f"git mktree: {type(e).__name__}")
    if p.returncode != 0 or not re.match(r"^[0-9a-f]{40}$", p.stdout.strip()):
        raise Block(f"git mktree failed (exit {p.returncode})")
    return p.stdout.strip()


def head_record_problem(repo: str, sha: str) -> str | None:
    """ADR 0072: the PR head must hold the push gate's record for its own review tree (the head's tree without
    reviews/, as review.review_tree makes it), verdict ship, or skipped (only the work plan or parking lot changed,
    as CI's gates.py ci accepts). Read with gh api GETs; fails closed."""
    tree = gh_get(f"repos/{repo}/git/commits/{sha}")["tree"]["sha"]
    listing = gh_get(f"repos/{repo}/git/trees/{tree}")
    if listing.get("truncated"):
        raise Block(f"the tree of {sha[:12]} came back truncated")
    rtree = mktree_missing([f"{e['mode']} {e['type']} {e['sha']}\t{e['path']}" for e in listing["tree"]
                            if e["path"] != "reviews"])
    path = f"{RECORDS}{rtree}.json"
    try:
        f = gh_get(f"repos/{repo}/contents/{path}?ref={sha}")
    except Block:
        return f"merge refused: no push-gate review record {path} at {sha[:12]}: push the head through the push gate"
    try:
        rec = json.loads(base64.b64decode(f["content"]))
    except ValueError:
        return f"merge refused: {path} at {sha[:12]} is not readable JSON"
    if not isinstance(rec, dict) or rec.get("verdict") not in MERGE_VERDICTS or rec.get("tree") != rtree:
        v = rec.get("verdict") if isinstance(rec, dict) else None
        return f"merge refused: {path} at {sha[:12]} says {v!r}, not 'ship' (or 'skipped') for this tree"
    return None


MAX_PR_FILES = 3000                     # GitHub lists at most 3000 files of a pull request


def pr_files(repo: str, n: str, changed: int) -> list[str]:
    """Every file the PR changes, from its file list, 100 a page (W1.152: the compare API stops at 300, so a big
    clean-up could not be merged). Fails closed: a count over GitHub's 3000, or fewer or more names than the PR's
    own changed_files, raises Block."""
    if not isinstance(changed, int) or changed < 0 or changed > MAX_PR_FILES:
        raise Block(f"PR #{n} changes {changed} files; the gate reads at most {MAX_PR_FILES}")
    files: list[str] = []
    for page in range(1, MAX_PR_FILES // 100 + 1):
        got = gh_get(f"repos/{repo}/pulls/{n}/files?per_page=100&page={page}")
        files += [f["filename"] for f in got]
        if len(got) < 100:
            break
    if len(files) != changed:
        raise Block(f"could not read every changed file of PR #{n} ({len(files)} of {changed})")
    return files


def merge_gate(args: list[str]) -> list[str]:
    """Problems with merging this pull request (empty: allowed, and logged). Reads the PR, its changed files (page by page), the
    check runs on its head sha and the head's push-gate review record with gh api GETs. Fails closed on any error or
    doubt."""
    sha_pin = None
    if len(args) == 8 and args[6] == "-f" and re.match(r"^sha=[0-9a-f]{40}$", args[7]):
        sha_pin = args[7][4:]
    elif len(args) != 6:
        return [MERGE_SHAPE]
    m = MERGE_PATH.match(args[3]) if len(args) > 3 else None
    if args[:3] != ["api", "-X", "PUT"] or args[4:6] != ["-f", "merge_method=merge"] or not m:
        return [MERGE_SHAPE]
    repo, n = m.groups()
    own = origin_repo()
    if not own or repo.lower() != own.lower():
        return [f"merge refused: {repo} is not this repository ({own})"]
    try:
        pr = gh_get(f"repos/{repo}/pulls/{n}")
        base, head = pr["base"], pr["head"]
        sha = head["sha"]
        if pr.get("state") != "open":
            return [f"merge refused: PR #{n} is {pr.get('state')}, not open"]
        if base["ref"] != "main" or base["repo"]["full_name"].lower() != repo.lower():
            return [f"merge refused: PR #{n} goes into {base['ref']}, not main"]
        if not BRANCH_NAME.match(head["ref"]) or head["repo"]["full_name"].lower() != repo.lower():
            return [f"merge refused: PR #{n} head {head['ref']} is not a claude/* branch of {repo}"]
        if is_saved_branch(head["ref"]):
            return [f"merge refused: PR #{n} head {head['ref']} is saved work, never reviewed: {SAVED_TO_MAIN}"]
        if not isinstance(sha, str) or not re.match(r"^[0-9a-f]{40}$", sha):
            return [f"merge refused: PR #{n} has no head sha"]
        if sha_pin and sha_pin != sha:
            return [f"merge refused: the PR head is {sha}, not {sha_pin}"]
        files = pr_files(repo, n, pr["changed_files"])
        wf = florin_paths(files)
        if wf:
            return [f"merge refused: PR #{n} changes {', '.join(wf[:3])}: a PR that changes the checks "
                    f"themselves, or the drawing reader's core, is merged by Florin"]
        data = gh_get(f"repos/{repo}/commits/{sha}/check-runs?per_page=100")
        runs = data["check_runs"]
        if not isinstance(runs, list) or data["total_count"] != len(runs):
            return [f"merge refused: could not read every check run on {sha[:12]}"]
        bad = [f"{r['name']} ({r['status']}, {r.get('conclusion')})" for r in runs
               if r["status"] != "completed" or r.get("conclusion") not in ("success", "skipped")]
        if bad:
            return [f"merge refused: checks not green on {sha[:12]}: {', '.join(bad)}"]
        missing = [c for c in MERGE_CHECKS
                   if not any(r["name"] == c and r.get("conclusion") == "success"
                              and (r.get("app") or {}).get("slug") == "github-actions" for r in runs)]
        if missing:
            return [f"merge refused: no green {', '.join(missing)} check on {sha[:12]}"]
        rec_problem = head_record_problem(repo, sha)
        if rec_problem:
            return [rec_problem]
    except Block as e:
        return [f"merge refused, the gate fails closed: {e}"]
    except (KeyError, TypeError, AttributeError) as e:
        return [f"merge refused, the gate fails closed: unexpected API answer ({type(e).__name__}: {e})"]
    _log(f"merge PR #{n} {head['ref']} -> main at {sha} ({len(runs)} check runs green, record ship)")
    return []


def merged_head_problem(branch: str, sha: str) -> str | None:
    """CI, after a PR into main merged: may its head branch be deleted? Yes if it is a claude/* branch (ADR 0011)
    whose tip `sha` is on origin/main. The delete carries a lease on sha."""
    if branch == "main" or not BRANCH_NAME.match(branch):
        return f"{branch}: only claude/* branches are deleted"
    if not re.match(r"^[0-9a-f]{40}$", sha):
        return f"{sha}: not a full sha"
    if _rc("merge-base", "--is-ancestor", sha, "refs/remotes/origin/main") != 0:
        return f"{branch} at {sha} is not on origin/main: not deleted"
    return None


def _rel(p: str) -> str:
    """p relative to the repo, with / and in lower case on a case-blind file system (P117: resolve() does not fix
    the case of a file that does not exist yet, so .CLAUDE/SETTINGS.LOCAL.JSON passed as a new file)."""
    try:
        q = Path(p)
        q = os.path.normcase(str((q if q.is_absolute() else (ROOT / q)).resolve()))
        root = os.path.normcase(str(ROOT.resolve()))
        if q == root:
            return ""
        if not q.startswith(root.rstrip(os.sep) + os.sep):
            return p
        return q[len(root.rstrip(os.sep)) + 1:].replace(os.sep, "/")
    except (ValueError, OSError):
        return p


def protected_problem(paths: list[str], branch: str, what: str) -> str | None:
    for p in paths:
        r = _rel(p).casefold()
        if r.startswith(RECORDS) or r.rstrip("/") == "reviews":
            return f"{what} {r}: reviews/ is written only by the push gate"
        if r.startswith(".git/bt-") or "/.git/bt-" in r:
            return f"{what} {r}: the gates' own state (.git/bt-*) is written only by the gates"
        if (is_gate_path(r) or r.rstrip("/") == "tools/review") and not is_gates_branch(branch):
            return f"{what} {r}: gate files change only on a {GATES_BRANCH}* branch (you are on {branch})"
    return None


def writes_problem(paths: list[str], froms: list[Path], tops: list[Path]) -> str | None:
    """protected_problem for a shell write, each path judged by the checkout it is in, as seen from each of `froms`."""
    for p in paths:
        for at in froms:
            top, rel = locate(p, at, tops) or (ROOT, p)
            with judging(top):
                if protected_problem([rel], "", "") and (r := protected_problem([rel], current_branch(), "write to")):
                    return r                                # the first look asks no branch: rm of many files stays fast
    return None


PUSH_SIDE_OK = {"tail", "head", "cat", "echo", "printf", "true", "grep", "wc", "sort", "uniq", "less"}
PUSH_SIDE_GIT = {"log", "status", "show", "diff", "rev-parse"}


def push_alone_problem(cmd: str) -> str | None:
    """The hook runs before the command, so it gates the HEAD it sees now. Anything else in the same Bash call that
    can run first (a commit, a merge, a script) could change HEAD unseen: 309bc5a went out unreviewed that way. So a
    push shares its Bash call only with read-only commands (git log/status, tail...); bash_gates takes off one leading
    cd /full/path, and any other change of folder is refused."""
    pushes = 0
    for c in split_commands(cmd):
        argv = _unwrap(c.argv)
        if moves(c.argv, argv):
            return PUSH_ALONE
        if not argv:
            continue
        w = _cmd_name(argv[0])
        if (m := re.match(r"^git-([a-z0-9][a-z0-9-]*)$", w)):   # git-push by path is git push
            w, argv = "git", ["git", m.group(1), *argv[1:]]
        if w == "git":
            k, rest = 0, argv[1:]
            while k < len(rest) and rest[k].startswith("-"):
                if rest[k] in ("-C", "--git-dir", "--work-tree") or rest[k].startswith(("--git-dir=", "--work-tree=")):
                    return PUSH_ALONE
                k += 2 if rest[k] in GIT_VALUE_OPTS else 1
            sub = rest[k] if k < len(rest) else None
            if sub == "push":
                pushes += 1
                continue
            if sub in PUSH_SIDE_GIT:
                continue
        elif w in PUSH_SIDE_OK:
            continue
        return (f"git push must have its own Bash call (only read-only commands like git log or tail beside it): "
                f"'{' '.join(argv)[:60]}' could change HEAD after the push gate has checked it. Run it first, "
                f"then push alone")
    if pushes > 1:
        return "one git push per Bash call"
    return None


PUSH_ALONE = ("git push: push in its own call, from the checkout of the branch. This call also changes folder or repo (cd, "
              "git -C, env -C, GIT_DIR=), and the gate does not follow that. Allowed: one 'cd /full/path &&' at the very "
              "start, with the push right after it when that is another checkout")


def bash_gates(cmd: str, at: Path, t0: float) -> list[str]:
    """bash_gate in the checkout the call starts in, and in the one a leading cd /full/path goes to. The push gate runs in
    one only, as it commits the record: the last, and then the push must be sure to run there (cd ... && git push)."""
    here = checkout(at) or ROOT.resolve()
    folder, rest = leading_cd(cmd)
    to = step(at, folder) if folder else None
    there = checkout(to) if to else here
    if any(c.kind == "git:push" for c in find_calls(rest)[0]):
        first = shlex.join(next((c.argv for c in split_commands(rest)), []))
        sure = (cmd[:len(cmd) - len(rest)].rstrip().endswith("&&")
                and any(c.kind == "git:push" for c in find_calls(first)[0]))
        if there is None or (there != here and not sure):
            return [PUSH_ALONE]
    there = there or here
    froms, problems = list(dict.fromkeys([at, to or at, here, there])), []
    if there != here:
        with judging(here):
            problems = bash_gate(cmd, rest, froms, t0, push=False)
    with judging(there):
        return problems or bash_gate(cmd, rest, froms, t0)


def bash_gate(cmd: str, rest: str, froms: list[Path], t0: float, push: bool = True) -> list[str]:
    """Every check of one Bash call, on ROOT; rest: the call without its leading cd; froms: where its paths start."""
    calls, problems = find_calls(cmd)
    if problems:
        return problems
    if any(c.kind == "git:push" for c in calls) and (r := push_alone_problem(rest)):
        return [r]
    tops = checkouts() if any(c.kind in ("write", "code") or c.kind.startswith("git:") for c in calls) else []
    if any(c.kind == "move" for c in find_calls(rest)[0]):
        froms = [*froms, *tops]                             # which folder, plain code cannot tell: any checkout counts
    merges: list[Call] = []
    for c in calls:
        if c.kind in ("write", "code") or (c.kind.startswith("git:") and c.kind[4:] in GIT_WRITE_SUBS):
            at = [*froms, tops[0]] if c.kind == "code" else froms       # code can build any folder: the main checkout too
            if (r := writes_problem([a for a in c.args if not a.startswith("-")], at, tops)):
                problems.append(r)
        elif c.kind == "gh":
            if is_merge_request(c.args):
                merges.append(c)
            elif (r := gh_problem(c.args)):
                problems.append(r)
        elif c.kind == "git:notes":
            sub = next((a for a in c.args if not a.startswith("-") and "=" not in a), None)
            if sub not in (None, "list", "show", "get-ref"):
                problems.append("git notes writes are not allowed: review records are committed files")
        elif c.kind[4:] in GIT_PLUMBING and c.kind.startswith("git:"):
            problems.append(f"git {c.kind[4:]} is reserved for the gates")
        elif c.kind == "git:config" and any(a.lower().startswith("core.hookspath") for a in c.args):
            problems.append("git config core.hooksPath is not allowed: it turns off the commit checks")
    if problems:
        return problems
    if merges:
        r = MERGE_ALONE if len(calls) != 1 else merge_alone_problem(cmd)
        return [r] if r else merge_gate(merges[0].args)
    for c in calls:
        if c.kind == "git:commit":
            problems += check_commit(c)
    if problems:
        return problems
    for c in calls:
        if c.kind == "git:push" and push:
            problems += push_gate(c, t0)
            break
    return problems


WHERE_LOG = "bt-where.log"                                  # tools/where.py writes it, one JSON line a query
WHERE_CALL = re.compile(r"(^|[\s/\\'\"])where\.py\b")


def where_log() -> Path:
    return Path(os.environ["BT_WHERE_LOG"]) if os.environ.get("BT_WHERE_LOG") else git_dir() / WHERE_LOG


def where_asked(sid: str) -> bool:
    """This session asked tools/where.py at least once: a line of its own in the where log, or a Bash call to
    where.py seen by this hook (state 'where', for a session whose where.py could not read its id)."""
    if _load_state(sid).get("where"):
        return True
    try:
        with open(where_log(), encoding="utf-8") as f:
            for line in f:
                if sid in line:
                    try:
                        if json.loads(line).get("session") == sid:
                            return True
                    except ValueError:
                        continue
    except OSError:
        pass
    return False


def in_repo(path: str) -> bool:
    r = _rel(path)
    return not Path(r).is_absolute() and not r.startswith("..")


def where_problem(sid: str | None, path: str) -> str | None:
    """Where first (W1.34): the first Edit or Write to a file in the repo waits for a where.py query in this session.
    No session id (a caller other than Claude Code) is not checked; files outside the repo are not checked."""
    if not sid or not in_repo(path) or where_asked(sid):
        return None
    _log(f"where-first {sid}: edit of {_rel(path)} blocked, no where.py query yet")
    return (f"edit {_rel(path)}: this session has not run tools/where.py yet. Run `python tools/where.py <topic>` "
            f"first (Bash tool), e.g. `python tools/where.py judge`. It names the flow doc, doc sections, code lines, "
            f"tests and ADRs for the topic: read those, then edit. One query per session opens edits; every query "
            f"is logged to .git/{WHERE_LOG} (AGENTS.md, Read first; architecture/design/loop.md, Where first).")


def edit_gate(tool_input: dict, sid: str | None = None) -> list[str]:
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return ["Edit/Write call without a file path"]
    r = protected_problem([path], current_branch(), "edit") or where_problem(sid, path)
    return [r] if r else []


# ---------- big picture first (W4.2): pages opened before an edit, a commit or a worker ----------

OPENED_LOG = "bt-opened.log"                                # one JSON line per page a session or a helper agent opened
WORKER_PAGES = (ARCH_PAGE, "architecture/design/bim.md", "architecture/design/bim-model.md")
WORKER_TOOL = re.compile(r"Agent|Task|Workflow|mcp__.+__create_session")
READ_ONLY_HELPERS = {"Explore", "web-fetch", "claude-code-guide", "statusline-setup"}
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def checkouts() -> list[Path]:
    """This repo's checkouts: the main one and every worktree. The hook runs from the main one, also for a helper agent
    that works in a worktree, so a path is judged by the checkout it is in."""
    out = _git("worktree", "list", "--porcelain")
    return [Path(ln[9:]) for ln in out.splitlines() if ln.startswith("worktree ")] or [ROOT]


def step(at: Path, path: str) -> Path | None:
    """`path` as seen from the folder `at`; None when plain code cannot tell (a variable in it)."""
    if re.search(r"[$`]", path):
        return None
    if os.name == "nt" and (m := re.match(r"^/([A-Za-z])(/|$)", path)):
        path = f"{m.group(1)}:/{path[3:]}"                  # Git Bash writes C:/x as /c/x
    try:
        return at / Path(path).expanduser()                 # a full path replaces `at`
    except RuntimeError:                                    # ~name of a user that does not exist
        return None


def locate(path: str, at: Path, tops: list[Path] | None = None) -> tuple[Path, str] | None:
    """(checkout, path in it) of a path, or None outside this repo. The innermost checkout wins: worktrees lie inside
    the main one."""
    p = step(at, path)
    if p is None:
        return None
    full = os.path.normcase(os.path.realpath(p))
    best = None
    for top in checkouts() if tops is None else tops:
        root = os.path.normcase(os.path.realpath(top)).rstrip(os.sep)
        if (full == root or full.startswith(root + os.sep)) and (best is None or len(root) > len(best[2])):
            best = (top, full[len(root) + 1:].replace(os.sep, "/"), root)
    return best[:2] if best else None


def opened_pages(sid: str, agent: str) -> set[str]:
    """The pages this session opened, or this helper agent: an agent does not inherit its parent's reading."""
    pages = set()
    try:
        with open(git_dir() / OPENED_LOG, encoding="utf-8") as f:
            for line in f:
                if sid in line:
                    try:
                        row = json.loads(line)
                        if row.get("session") == sid and row.get("agent") == agent:
                            pages.add(str(row.get("page")))
                    except (ValueError, AttributeError):
                        continue
    except OSError:
        pass
    return pages


def note_opened(paths: list[str], at: Path, sid: str, agent: str) -> None:
    """Log each path that is a page under architecture/. It only takes notes: any failure is a warning, never a
    block, so reading is always open and nobody can be locked out."""
    try:
        for p in paths:
            hit = locate(p, at)
            page = hit[1].casefold() if hit else ""
            if (not re.fullmatch(r"architecture/.+\.md", page) or not (hit[0] / hit[1]).is_file()
                    or page in opened_pages(sid, agent)):
                continue
            row = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "session": sid, "agent": agent,
                   "page": page}
            with open(git_dir() / OPENED_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    except Exception as e:
        print(f"page not noted as opened: {type(e).__name__}: {e}", file=sys.stderr)


def design_pages(top: Path, rel: str) -> list[str]:
    """The pages to open before changing rel: ARCHITECTURE.md, then the design page of its row in flows.md. A file row
    beats a folder row and the longest row wins (bim/reader/ over bim/). A page not written yet is not asked for."""
    fm = top / FLOW_MAP
    rows = flow_rows(fm.read_text(encoding="utf-8")) if fm.is_file() else []
    rel = rel.casefold()
    hits = [(not p.endswith("/"), len(p), d) for p, d in rows
            if fnmatch.fnmatchcase(rel, p.casefold() + ("*" if p.endswith("/") else ""))]
    best = max(hits)[2] if hits else None
    return [ARCH_PAGE] + ([best] if best and (top / best).is_file() else [])


def commit_files(top: Path, amend: bool) -> list[str]:
    """Every file the commit in checkout `top` may hold: each changed or untracked one, since a git add may run in the
    same call; with --amend, the last commit's too. A merge leaves out what it takes unchanged from the other side."""
    rows = [e for e in _git("status", "--porcelain", "-z", "-uall", "--no-renames", cwd=top, check=True).split("\0") if e]
    files = [e[3:] for e in rows]
    if _git("rev-parse", "-q", "--verify", "MERGE_HEAD", cwd=top).strip():
        ours = set(_git("diff", "--name-only", "-z", "MERGE_HEAD", cwd=top, check=True).split("\0"))
        files = [e[3:] for e in rows if e.startswith("??") or e[3:] in ours]
    if amend:
        files += _git("show", "--format=", "--name-only", "-z", "HEAD", cwd=top, check=True).strip("\0\n").split("\0")
    return sorted({f for f in files if f})


def unopened(what: str, need: dict[str, str], sid: str, agent: str) -> list[str]:
    """The block message for the pages in `need` (page: a file that asks for it) that are not opened yet."""
    have = opened_pages(sid, agent)
    missing = {p: why for p, why in need.items() if p.casefold() not in have}
    if not missing:
        return []
    _log(f"big-picture-first {sid} {agent}: {what[:80]} blocked, not opened: {', '.join(missing)}")
    who = "this helper agent (its parent's reading does not count)" if agent else "this session"
    return [f"{what}: {who} has not opened " + ", ".join(p + (f" (for {w})" if w else "") for p, w in missing.items())
            + ". Open each with the Read tool, or a plain cat with no pipe, then try again "
              "(architecture/design/loop.md, Big picture first)."]


def cwd_of(data: dict) -> Path:
    """The folder the hook input says the call starts in; without one, the checkout this file is in."""
    return Path(data["cwd"]) if isinstance(data.get("cwd"), str) and data["cwd"] else ROOT


def big_picture(tool: str, tool_input: dict, data: dict) -> list[str]:
    """Big picture first (W4.2). An edit or a commit waits until ARCHITECTURE.md and the file's design page have been
    opened, a worker until WORKER_PAGES have. Hook input without a session_id (not Claude Code) is not checked, as in
    where_problem. It proves a page was opened, not that it was understood."""
    sid, agent = data.get("session_id"), str(data.get("agent_id") or "")
    if not isinstance(sid, str) or not sid:
        return []
    at = cwd_of(data)
    if WORKER_TOOL.fullmatch(tool):
        if tool in ("Agent", "Task") and tool_input.get("subagent_type") in READ_ONLY_HELPERS:
            return []
        return unopened("start a worker", dict.fromkeys(WORKER_PAGES, ""), sid, agent)
    if tool in EDIT_TOOLS:
        hit = locate(str(tool_input.get("file_path") or tool_input.get("notebook_path")), at)
        return unopened(f"edit {hit[1]}", dict.fromkeys(design_pages(*hit), ""), sid, agent) if hit else []
    if tool != "Bash":
        return []
    return bash_pages(tool_input["command"], at, sid, agent)


FULL_PATH = re.compile(r"/|[A-Za-z]:[/\\]")
LEADING_CD = re.compile(r"""\s*cd\s+("[^"$`\\]+"|'[^']+'|[^\s"'$`\\;&|()<>*?\[{]+)\s*(?:&&|;|\n)""")
COMMIT_ALONE = ("git commit: commit in its own call, from the folder. This call also changes folder (cd, pushd, git -C, "
                "--git-dir, env -C, GIT_DIR=, also in ( ) or bash -c), and the gate does not follow that. Allowed: one "
                "'cd /full/path &&' at the very start")


def leading_cd(cmd: str) -> tuple[str | None, str]:
    """(folder, the rest) when the call starts with a cd to a full path with no .. in it, else (None, cmd)."""
    m = LEADING_CD.match(cmd)
    folder = m.group(1).strip("'\"") if m else ""
    return (folder, cmd[m.end():]) if FULL_PATH.match(folder) and ".." not in folder else (None, cmd)


def bash_pages(cmd: str, at: Path, sid: str, agent: str) -> list[str]:
    """The Bash half of big_picture. No cd is followed through a shell line (two tries at that failed review): a commit
    is judged in the folder the call starts in, and also in the folder of one leading cd to a full path, so it does not
    matter which of the two it runs in; any other change of folder beside a commit is refused. Without a commit this
    never blocks, and it notes the pages read whose path is plain from there."""
    folder, rest = leading_cd(cmd)
    calls = find_calls(rest)[0]
    moved = any(c.kind == "move" for c in calls)
    commits = [c for c in calls if c.kind == "git:commit"]
    if commits:
        if moved:
            return [COMMIT_ALONE]
        amend = any(a.startswith("--am") for c in commits for a in c.args)      # git takes --am for --amend
        need: dict[str, str] = {}
        for where in [str(at)] + ([folder] if folder else []):
            hit = locate(where, at)
            for f in commit_files(hit[0], amend) if hit else []:
                for page in design_pages(hit[0], f):
                    need.setdefault(page, f)
        if (r := unopened("git commit", need, sid, agent)):
            return r                                        # the call does not run, so its reads do not count
    if "|" not in cmd:
        paths = [a for c in calls if c.kind == "read" for a in c.args if not a.startswith("-")]
        if moved:
            paths = [p for p in paths if FULL_PATH.match(p)]    # from which folder, plain code cannot tell
        note_opened(paths, step(at, folder) if folder else at, sid, agent)
    return []


def opened(stdin: str) -> int:
    """The note-taking hook on Read: logs a page under architecture/ as opened. Always 0: it never blocks a read."""
    try:
        data = json.loads(stdin)
        path, sid = data["tool_input"]["file_path"], data["session_id"]
        note_opened([path], Path(data.get("cwd") or ROOT), sid, str(data.get("agent_id") or ""))
    except Exception as e:
        print(f"page not noted as opened: {type(e).__name__}: {e}", file=sys.stderr)
    return 0


PS_READ = {c.casefold() for c in (
    "Get-ChildItem", "gci", "ls", "dir", "Get-Content", "gc", "cat", "type", "Select-String", "sls", "Get-Item", "gi",
    "Get-Location", "pwd", "Test-Path", "Measure-Object", "measure", "Select-Object", "select", "Where-Object",
    "where", "?", "Sort-Object", "sort", "Format-Table", "ft", "Format-List", "fl", "Write-Output", "echo",
    "Write-Host", "Get-Command", "gcm", "Get-Date", "Get-Process", "gps", "Get-FileHash", "Resolve-Path", "rvpa",
    "Split-Path", "Compare-Object", "Out-String", "ConvertFrom-Json", "ConvertTo-Json", "Group-Object", "group",
    "Get-Unique", "Get-Member", "gm", "Get-Help", "where.exe", "Get-Variable")}
PS_GIT_READ = {"log", "status", "show", "diff", "rev-parse", "ls-files", "ls-tree", "blame", "describe", "shortlog",
               "merge-base", "rev-list", "--version", "version"}   # not grep (-O runs a pager), not cat-file
PS_GIT_BAD_OPTS = ("--output", "-o", "-O", "--open-files-in-pager", "--ext-diff", "--textconv", "-c", "-C",
                   "--git-dir", "--work-tree", "--exec-path")


def powershell_problem(cmd: str) -> str | None:
    """The gate parses bash only, so the PowerShell tool gets a short allowlist of reads and nothing else (P117).
    Fails closed: any command not on the list (Set-Location too, since PowerShell keeps its folder between calls,
    and any git call that is not a listed read), the & and . call operators, redirection, a script block or
    subexpression whose first word is not a listed read. Use the Bash tool for everything else."""
    if ">" in cmd or "`" in cmd:
        return "PowerShell may only read: no redirection (>) or backtick escapes; use the Bash tool"
    for seg in re.split(r"[;|&\n\r{}()]+", cmd):
        words = seg.split()
        if not words:
            continue
        head = words[0].casefold()
        if head.endswith(".exe") and head[:-4] == "git":
            head = "git"
        if head == "git":
            rest = [w for w in words[1:] if w.casefold() != "--no-pager"]
            sub = rest[0] if rest else ""
            opts = [w.replace('"', "").replace("'", "") for w in rest[1:]]
            if (sub not in PS_GIT_READ or any(w.startswith(PS_GIT_BAD_OPTS) for w in opts)
                    or git_risky_option(sub, rest[1:])):
                return (f"PowerShell may only read git ({', '.join(sorted(PS_GIT_READ))}); "
                        f"'git {sub}' goes through the Bash tool, where the gate reads it")
            continue
        if head not in PS_READ:
            return (f"PowerShell may only run reads (Get-ChildItem, Get-Content, Select-String, git log...); "
                    f"'{words[0][:40]}' goes through the Bash, Edit or Write tool, where the gate reads it")
    return None


# ---------- firm take-offs: the answer-key builder only (W1.196, design evals.md "Who reads what") ----------
# The firm's raw take-offs, the ideal set and the drawings-only set hold firm lines. Everyday sessions and the
# runtime never read them: they score against the approved expected set (evals.expected_set.require). One named
# path may: the answer-key build commands below. AWS is the real lock (tools/aws/*.json, Florin applies it);
# these checks stop a session naming the prefixes by accident.
# Layout: architecture/design/data-map.md. The drawings-only and ideal sets sit inside our own outputs folder
# (takeoff/bt-cloud/), so a copy of a whole folder above them is refused too.
ANSWER_KEY_S3 = ("takeoff/answer-key/", "takeoff/bt-cloud/drawn-set-v2/", "takeoff/bt-cloud/ideal-tagged-v2/",
                 "jobs/")                                    # under the bucket; tools/aws/ policies deny them
ANSWER_KEY_PROFILE = "bt-answer-key"                        # the AWS profile of the answer-key builder role
ANSWER_KEY_MODULES = ("evals.expected_set", "evals.drawn_set", "evals.drawn", "evals.answer_key", "evals.team")
ANSWER_KEY_FILES = tuple(m.replace(".", "/") + ".py" for m in ANSWER_KEY_MODULES)
# A guarded folder as a path: answer-key/..., or .../answer-key at the end; prose ("the answer-key builder") and
# file names (drawn-set.json) pass. The same folder names guard a local copy. Also the drawings-only prefix by its
# name in evals/s3paths.py. One pattern, written so that Python re and git grep -E both read it.
_DIRS = r"(answer-key|drawn-set|ideal-tagged)(-v[0-9*?]*)?[*?]*"
FIRM_RAW_ERE = (r"(^|[^A-Za-z0-9_-])" + _DIRS + r"/|/" + _DIRS + r"([^A-Za-z0-9_.-]|$)"
                r"|s3://[^/ '\"]+/jobs([^A-Za-z0-9_.-]|$)|--(key|prefix)[ =]['\"]?jobs(/|$)"
                r"|(uri\(|PREFIXES\[) *['\"]drawn_set['\"]")
FIRM_RAW_RE = re.compile(FIRM_RAW_ERE, re.IGNORECASE | re.MULTILINE)
# the folder named bare, with no slash: a whole word of a command (cd answer-key, --golden=answer-key), or a whole
# string in code (Path("answer-key"))
FIRM_RAW_BARE_RE = re.compile(r"(^|[=:])" + _DIRS + r"$", re.IGNORECASE)
FIRM_RAW_CODE_ERE = FIRM_RAW_ERE + r"|['\"]" + _DIRS + r"['\"]"
# a folder above the guarded ones: the bucket, takeoff/ or takeoff/bt-cloud/ itself
FIRM_RAW_ABOVE_RE = re.compile(r"s3://[^/\s'\"]+(/(takeoff(/(bt-cloud/?)?)?)?)?(?=$|[\s'\";|&)])", re.IGNORECASE)
COPY_ALL_RE = re.compile(r"\bsync\b|\b(cp|mv)\b.*--recursive\b|--recursive\b.*\b(cp|mv)\b|\bpython[0-9.]*\b", re.DOTALL)
FIRM_RAW_CODE_OK = ANSWER_KEY_FILES + ("evals/s3paths.py", "tools/gates.py", "tests/test_gates.py")
FIRM_RAW_CODE_EXT = ("*.py", "*.sh", "*.ps1", "*.js", "*.ts", "*.mjs")
FIRM_RAW_MSG = ("names the firm's own take-off lines (S3 " + ", ".join(ANSWER_KEY_S3) + ", a folder above them copied "
                "whole, or a local folder of the same name): only the answer-key builder reads them, through python -m " +
                " | ".join(ANSWER_KEY_MODULES) + " or aws s3 with --profile " + ANSWER_KEY_PROFILE + ". Everyday work "
                "scores against our calibrated take-offs (evals.expected_judge without --golden). Design: "
                "architecture/design/evals.md, Who reads what")


def answer_key_command(cmd: str) -> bool:
    """True when every command in the Bash call is an answer-key build: python -m <answer-key module>, the same
    behind uv run, aws s3 cp|sync|ls with --profile bt-answer-key, or a cd. No redirects."""
    try:
        cmds = split_commands(cmd)
    except Block:
        return False
    if not cmds:
        return False
    for c in cmds:
        if c.redirects:
            return False
        argv = _unwrap(c.argv)
        if not argv:
            continue
        w = _cmd_name(argv[0])
        if w == "uv" and argv[1:2] == ["run"]:
            argv = [a for a in argv[2:] if a not in ("--locked", "--frozen", "--no-sync")]
            w = _cmd_name(argv[0]) if argv else ""
        if w == "cd" and len(argv) <= 2 and not any(FIRM_RAW_RE.search("/" + a) for a in argv[1:]):
            continue                                         # a cd into the folder would outlive this call
        if w.startswith("python") and len(argv) >= 3 and argv[1] == "-m" and argv[2] in ANSWER_KEY_MODULES:
            continue
        if (w == "aws" and argv[1:2] == ["s3"] and argv[2:3] and argv[2] in ("cp", "sync", "ls")
                and any(a == f"--profile={ANSWER_KEY_PROFILE}" or (a == "--profile" and argv[k + 1:k + 2] ==
                        [ANSWER_KEY_PROFILE]) for k, a in enumerate(argv))):
            continue
        return False
    return True


SEARCHERS = {"grep", "egrep", "fgrep", "rg", "ag", "ack"}
SEARCH_VALUE_OPTS = {"-A", "-B", "-C", "-m", "-g", "-t", "-T", "-d", "-D", "--include", "--exclude", "--exclude-dir",
                     "--glob", "--type"}


def _search_paths(args: list[str]) -> list[str]:
    """The arguments of a grep or rg call, less its search pattern (the pattern is text, not a path)."""
    out, k = [], 0
    given = any(a in ("--files", "--regexp", "--file") or a.startswith(("--regexp=", "--file="))
                or re.fullmatch(r"-[A-Za-z]*[ef]", a) for a in args)    # then every plain word is a path
    while k < len(args):
        a = args[k]
        if a == "--regexp" or re.fullmatch(r"-[A-Za-z]*e", a):
            k += 2
            continue
        if a.startswith("-") and a != "-":
            out.append(a)
            if a in SEARCH_VALUE_OPTS:
                out += args[k + 1:k + 2]
                k += 1
        elif not given:
            given = True                                    # the first plain word is the pattern
        else:
            out.append(a)
        k += 1
    return out


def firm_raw_bare_word(cmd: str, _depth: int = 0) -> bool:
    """A guarded folder named bare and relative (cd answer-key, cp -r answer-key x) as a word of any command. Words
    that are text, not paths, pass: a search pattern, echo and printf (unless xargs reads them), a git message or
    --grep value, a where.py topic."""
    if _depth > 8:
        raise Block("command nests too deep to check")
    cmds = split_commands(cmd)
    piped = any(_cmd_name(w) in ("xargs", "parallel") for c in cmds for w in c.argv)
    for c in cmds:
        argv = _unwrap(c.argv)
        lead = c.argv[:len(c.argv) - len(argv)]             # VAR=value and wrappers (env -C DIR ...)
        name, args = (_cmd_name(argv[0]), argv[1:]) if argv else ("", [])
        if name in SHELLS or name == "eval":
            if any(firm_raw_bare_word(a, _depth + 1) for a in args if not a.startswith("-")):
                return True
        if name in ("echo", "printf") and not piped:
            args = []
        elif name in SEARCHERS:
            args = _search_paths(args)
        elif name == "git" and "grep" in args:
            k = args.index("grep")
            args = args[:k] + _search_paths(args[k + 1:])
        elif name == "git":
            args = [a for k, a in enumerate(args) if not a.startswith(("--grep=", "--message=")) and
                    not (k and args[k - 1] in ("-m", "--message", "--grep", "-S", "-G"))]
        elif any(re.search(r"(^|[/\\])where\.py$", a) for a in args):
            args = []
        if any(FIRM_RAW_BARE_RE.search(w) for w in [*lead, *args, *c.redirects]):
            return True
    return False


def firm_raw_bash_problem(cmd: str) -> str | None:
    named = (FIRM_RAW_ABOVE_RE.search(cmd) and COPY_ALL_RE.search(cmd)) or FIRM_RAW_RE.search(cmd)
    if (named or firm_raw_bare_word(cmd)) and not answer_key_command(cmd):
        return "this command " + FIRM_RAW_MSG
    return None


def firm_raw_powershell_problem(cmd: str) -> str | None:
    """PowerShell: the same names, with either slash, or bare. The build commands run through Bash only."""
    words = [w for w in re.split(r"[\s'\",;|(){}]+", cmd) if w]
    bare = any(FIRM_RAW_BARE_RE.search(w) and not (k and words[k - 1].lower() == "-pattern") for k, w in enumerate(words))
    if bare or FIRM_RAW_RE.search(cmd.replace("\\", "/")):
        return "this PowerShell command " + FIRM_RAW_MSG
    return None


def firm_raw_path_problem(tool_input: dict, tool: str = "") -> str | None:
    """Read, Grep, Glob, Edit, Write, NotebookEdit: no path or pattern into the answer-key folders. A path may name
    the folder with no slash; so may a Glob pattern. A Grep pattern is text."""
    for k in ("file_path", "notebook_path", "path", "pattern", "glob"):
        v = tool_input.get(k)
        if not isinstance(v, str):
            continue
        is_path = k != "pattern" or tool == "Glob"
        if FIRM_RAW_RE.search(("/" if is_path else "") + v.replace("\\", "/")):
            return f"{k} {v!r} " + FIRM_RAW_MSG
    return None


def firm_raw_code_problems(head: str) -> list[str]:
    """Code at head outside the answer-key build modules that names the answer-key prefixes or folder."""
    r = subprocess.run(["git", "grep", "-n", "-I", "-i", "-E", FIRM_RAW_CODE_ERE, head, "--", *FIRM_RAW_CODE_EXT],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode not in (0, 1):
        return [f"firm take-off gate fails closed: git grep: {r.stderr.strip()[:200]}"]
    probs = []
    for line in r.stdout.splitlines():
        path = line.split(":", 2)[1] if line.count(":") >= 2 else line
        if path not in FIRM_RAW_CODE_OK:
            probs.append(f"{path}: {line.split(':', 3)[2] if line.count(':') >= 3 else '?'}: code {FIRM_RAW_MSG}")
    return probs


def hook(stdin: str) -> int:
    t0 = time.monotonic()
    try:
        data = json.loads(stdin)
        if not isinstance(data, dict):
            raise ValueError("not an object")
        tool = data.get("tool_name") or "Bash"
        sid = data.get("session_id") if isinstance(data.get("session_id"), str) else None
        ti = data.get("tool_input")
        if not isinstance(ti, dict):
            raise ValueError("no tool_input")
        if WORKER_TOOL.fullmatch(tool) and (hire := big_picture(tool, ti, data)):
            raise Block(hire[0])
        if tool.endswith("__create_session") and (r := session_problem(ti.get("prompt"))):
            raise Block(r)
        if tool == "Bash":
            cmd = ti.get("command")
            if not isinstance(cmd, str):
                raise ValueError("no command")
            problems = [r] if (r := firm_raw_bash_problem(cmd)) else bash_gates(cmd, cwd_of(data), t0)
            if not problems and sid and WHERE_CALL.search(cmd):
                st = _load_state(sid)
                if not st.get("where"):
                    st["where"] = True
                    _save_state(sid, st)
        elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            path = ti.get("file_path") or ti.get("notebook_path")
            hit = locate(path, cwd_of(data)) if isinstance(path, str) and path else None
            with judging(hit[0] if hit else ROOT):          # the checkout the file is in, whatever the cwd
                problems = ([r] if (r := firm_raw_path_problem(ti)) else
                            edit_gate({"file_path": hit[1] if hit else path}, sid))
        elif tool in ("Read", "Grep", "Glob"):
            problems = [r] if (r := firm_raw_path_problem(ti, tool)) else []
        elif tool == "PowerShell":
            cmd = ti.get("command")
            if not isinstance(cmd, str):
                raise ValueError("no command")
            problems = [r] if (r := firm_raw_powershell_problem(cmd) or powershell_problem(cmd)) else []
        else:
            return 0
        problems = problems or big_picture(tool, ti, data)
    except Block as e:
        problems = [str(e)]
    except (ValueError, json.JSONDecodeError) as e:
        problems = [f"bad hook input ({e}): the gate fails closed"]
    if problems:
        print("Blocked by tools/gates.py:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 2
    return 0


# ---------- SessionStart and Stop ----------

RULES_DIGEST = """Rules digest (AGENTS.md): no firm files, drawings or NRM text in git; drafts only; never invent a
quantity; no model on our server; no personal data; secrets never printed; plain English; small steps, the manager
says yes. Commit messages start with the item ID. Every push runs pytest and a headless review: verdict 'ship' or
'fix first'. Blocked? Say 'BLOCKED: <reason>' and stop."""


def principles_digest() -> str:
    """The route in one line and the principles, read from ARCHITECTURE.md: its links are cut to their text."""
    page = ROOT / ARCH_PAGE
    body = section(page.read_text(encoding="utf-8"), "Principles") if page.is_file() else None
    lines = [ln for ln in (body or "").splitlines() if re.match(r"The route: |\d+\. ", ln)]
    if not lines:
        return f"Big picture: {ARCH_PAGE} has no 'Principles' section. Tell the manager."
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", "\n".join(lines)).replace("**", "")
    return (f"Big picture ({ARCH_PAGE}, Principles):\n{text}\nBefore an edit or a commit, open that page and the "
            f"design page of the code you touch; before starting a worker, that page, design/bim.md and "
            f"design/bim-model.md. The gate blocks until you have.").encode("ascii", "replace").decode()


def _session_file(sid: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", sid or "unknown")
    return git_dir() / f"bt-session-{safe}"


def _log(msg: str) -> None:
    with open(git_dir() / "bt-loop.log", "a") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + msg + "\n")


def _load_state(sid: str) -> dict:
    p = _session_file(sid)
    if p.is_file():
        try:
            st = json.loads(p.read_text())
            if isinstance(st, dict):
                return st
        except json.JSONDecodeError:
            pass
    return {}


def _save_state(sid: str, st: dict) -> None:
    _session_file(sid).write_text(json.dumps(st))


def session_start(stdin: str) -> int:
    try:
        data = json.loads(stdin) if stdin.strip() else {}
    except json.JSONDecodeError:
        data = {}
    sid = str(data.get("session_id") or "unknown")
    branch = current_branch()
    head = _git("rev-parse", "HEAD").strip()
    st = _load_state(sid)
    if "start" not in st:
        st["start"] = head
        _save_state(sid, st)
    install(quiet=True)
    iid = item_id(branch)
    out = [f"Branch: {branch}. Start HEAD: {st['start'][:12]}."]
    import review
    rel = review.brief_path(ROOT, iid) if iid else None
    if rel:
        out.append(f"Brief {iid} ({rel}):\n" + (ROOT / rel).read_text())
    else:
        out.append(f"No brief found for this branch ({iid or 'no item ID in the branch name'}).")
    out += [principles_digest(), RULES_DIGEST]
    print("\n\n".join(out))
    _log(f"session-start {sid} {branch} {head[:12]}")
    return 0


def _last_assistant_text(path: str | None) -> str:
    if not path or not Path(path).is_file():
        return ""
    text = ""
    for line in Path(path).read_text(errors="ignore").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") != "assistant":
            continue
        content = (ev.get("message") or {}).get("content")
        parts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"] \
            if isinstance(content, list) else [str(content or "")]
        if any(parts):
            text = "\n".join(parts)
    return text


def stop_reasons(st: dict) -> list[str]:
    import review
    start = st.get("start")
    if not start or not review.rev(ROOT, start):
        return []
    own = _git("rev-list", f"{start}..HEAD", *not_on_main(current_branch())).split()       # main's own work is not "yours"
    if not own:
        return []
    branch = current_branch()
    up = f"refs/remotes/origin/{branch}"
    unpushed = own if not review.rev(ROOT, up) else _git("rev-list", f"{up}..HEAD", *not_on_main(branch)).split()
    if unpushed:
        return [f"{len(unpushed)} commit(s) of yours on {branch} are not pushed. Run git push: the push gate "
                f"tests and reviews them. If you cannot, write 'BLOCKED: <reason>'."]
    if is_saved_branch(branch):
        return []                                       # saved is all it is for: no review to wait for
    rec = record_for(review.review_tree(ROOT))
    if rec is None or rec.get("verdict") not in PASS_VERDICTS:
        return [f"HEAD on {branch} has no passing review record. Push through the gate, or write "
                f"'BLOCKED: <reason>'."]
    return []


def stop(stdin: str) -> int:
    """Stop hook. Never loops for ever: a crash, or a second try in a row (stop_hook_active), ends the turn."""
    try:
        return _stop(stdin)
    except Exception as e:
        try:
            _log(f"stop: crashed, turn ends, left unreviewed: {type(e).__name__}: {e}")
        except Exception:
            pass
        print(f"tools/gates.py stop crashed, so the turn ends: {type(e).__name__}: {e}", file=sys.stderr)
        return 0


def _stop(stdin: str) -> int:
    try:
        data = json.loads(stdin)
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        data = None
    sid = str((data or {}).get("session_id") or "unknown")
    st = _load_state(sid)
    if data is None:
        reasons = ["bad Stop hook input: the gate fails closed"]
    elif data.get("stop_hook_active") is True:
        _log(f"stop {sid}: stop_hook_active, turn ends, left unreviewed")
        st["stop_blocks"] = 0
        _save_state(sid, st)
        return 0
    elif "BLOCKED:" in _last_assistant_text(data.get("transcript_path")):
        _log(f"stop {sid}: worker wrote BLOCKED, turn ends")
        st["stop_blocks"] = 0
        _save_state(sid, st)
        return 0
    else:
        reasons = []
        for top in dict.fromkeys((ROOT.resolve(), checkout(cwd_of(data)) or ROOT.resolve())):
            with judging(top):
                reasons += stop_reasons(st)
    if not reasons:
        st["stop_blocks"] = 0
        _save_state(sid, st)
        _log(f"stop {sid}: clean")
        return 0
    n = int(st.get("stop_blocks", 0))
    if n >= 2:
        st["stop_blocks"] = 0
        _save_state(sid, st)
        _log(f"stop {sid}: left unreviewed after 2 blocks: {reasons[0][:120]}")
        return 0
    st["stop_blocks"] = n + 1
    _save_state(sid, st)
    _log(f"stop {sid}: block {n + 1}/2: {reasons[0][:120]}")
    print("Not done yet (tools/gates.py stop):\n- " + "\n- ".join(reasons), file=sys.stderr)
    return 2


# ---------- CI ----------

ZERO = "0" * 40


def is_ancestor(a: str, b: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT, timeout=60).returncode == 0


def not_on_main(branch: str) -> list[str]:
    """rev-list arguments that leave out commits already on origin/main (W1.43). Only the gated pull request merge
    writes main (ADR 0011), so what is on main has passed; a branch that merges main is judged on its own commits.
    On main itself nothing is left out: CI there judges its whole range."""
    mref = "refs/remotes/origin/main"
    if branch == "main" or not _git("rev-parse", "--verify", "-q", mref).strip():
        return []
    return ["--not", mref]


def main_merge(c: str) -> bool:
    """A merge that brings origin/main in and adds no gate change of its own (W1.43): each gate file it changes
    (against its first parent) is byte for byte the one in a parent that is on origin/main. A gate file the merge
    resolves to anything else, or no origin/main: not counted. A merge already on main is not judged here (its
    parents are on main because it is): not_on_main leaves it out of a branch's range, and CI on main judges it."""
    parents = _git("log", "-1", "--format=%P", c).split()
    mref = "refs/remotes/origin/main"
    if len(parents) < 2 or not _git("rev-parse", "--verify", "-q", mref).strip() or is_ancestor(c, mref):
        return False
    on_main = [p for p in parents[1:] if is_ancestor(p, mref)]
    if not on_main:
        return False
    changed = [p for _, p in name_status("diff", parents[0], c) if is_gate_path(p)]
    return all(any(_git("rev-parse", f"{c}:{f}") == _git("rev-parse", f"{q}:{f}") for q in on_main)
               for f in changed)


def pr_brought(c: str, first_parent: set[str]) -> bool:
    """CI on main (W1.157): only pull request merges write main (ADR 0011), and each PR's own CI judged its commits
    under its head branch's name. So a commit off main's first-parent chain passes here (a PR brought it), and so
    does a merge on that chain whose gate files each equal the file in one of its parents (the merge adds no gate
    change of its own). A plain commit on the chain is a gate change made on main itself: refused."""
    if c not in first_parent:
        return True
    parents = _git("log", "-1", "--format=%P", c).split()
    if len(parents) < 2:
        return False
    changed = [p for _, p in name_status("diff", parents[0], c) if is_gate_path(p)]
    return all(any(_git("rev-parse", f"{c}:{f}") == _git("rev-parse", f"{q}:{f}") for q in parents[1:])
               for f in changed)


def ci(rng: str, branch: str) -> int:
    import review
    base, _, head = rng.partition("..")
    head = review.rev(ROOT, head or "HEAD")
    if not head:
        print(f"ci: cannot resolve {rng}", file=sys.stderr)
        return 1
    if not base or base == ZERO or not review.rev(ROOT, base):
        base = None
        mref = "refs/remotes/origin/main"
        if review.rev(ROOT, mref) and branch != "main":
            base = _git("merge-base", head, mref).strip() or None
    commits = _git("rev-list", "--reverse", f"{base}..{head}", *not_on_main(branch)).split() if base else [head]
    if not commits:
        print(f"ci: range on main: skipped ({branch})")         # what is on main has passed (W1.43, L10)
        return 0
    if is_saved_branch(branch):                         # always red, so nobody merges it by hand by mistake
        problems = commits_problems(commits, branch) + saved_record_problems(commits) + firm_raw_code_problems(head)
        problems.append(f"{branch} is saved work, never reviewed: {SAVED_TO_MAIN}")
        print("ci failed:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 1
    problems = range_problems(commits, branch)
    first = _git("log", "-1", "--format=%P", commits[0]).split() if commits else []
    problems += sync_problems(base or (first[0] if first else EMPTY_TREE), head, commits)
    problems += layer_problems(commits, head)
    problems += firm_raw_code_problems(head)
    warnings: list[str] = []
    if branch != "main":
        tree = review.review_tree(ROOT, head)
        rec = record_for(tree, head)
        if rec is None:
            problems.append(f"no review record reviews/{tree}.json for the pushed tree: push through the push gate")
        elif rec.get("verdict") == "unreviewed":
            if is_gates_branch(branch):
                warnings.append(f"reviews/{tree}.json is 'unreviewed' (reviewer was down): the principal engineer "
                                f"must review before merge")
            else:
                problems.append(f"reviews/{tree}.json is 'unreviewed', allowed only on {GATES_BRANCH}*")
        elif rec.get("verdict") not in ("ship", "skipped"):
            problems.append(f"reviews/{tree}.json verdict is {rec.get('verdict')!r}, not 'ship'")
    for w in warnings:
        print(f"::warning::{w}")
    print(f"ci: checked {len(commits)} commit(s) on {branch}")
    if problems:
        print("ci failed:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 1
    return 0


# ---------- git hooks for clones ----------

def install(quiet: bool = False) -> int:
    hooks = git_dir() / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    for name, arg in (("commit-msg", 'commit-msg "$1"'), ("pre-commit", "pre-commit")):
        h = hooks / name
        h.write_text('#!/bin/sh\nP=python3; $P -c "" 2>/dev/null || P=python   # python3 can be a Windows Store stub\n'
                     f'exec $P "$(git rev-parse --show-toplevel)/tools/gates.py" {arg}\n')
        h.chmod(0o755)
    if not quiet:
        print("installed commit-msg and pre-commit hooks")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    cmd = argv[0]
    if cmd == "hook":
        return hook(sys.stdin.read())
    if cmd == "opened":
        return opened(sys.stdin.read())
    if cmd == "session-start":
        return session_start(sys.stdin.read())
    if cmd == "stop":
        return stop(sys.stdin.read())
    if cmd == "ci":
        if len(argv) < 2 or ".." not in argv[1]:
            print("usage: gates.py ci BASE..HEAD [--branch NAME]", file=sys.stderr)
            return 1
        branch = argv[argv.index("--branch") + 1] if "--branch" in argv else (
            os.environ.get("GITHUB_HEAD_REF") or os.environ.get("GITHUB_REF_NAME") or current_branch())
        return ci(argv[1], branch)
    if cmd == "merged-head":                           # CI after a PR into main merged: BRANCH SHA, exit 1 if not
        r = merged_head_problem(argv[1], argv[2]) if len(argv) == 3 else "usage: gates.py merged-head BRANCH SHA"
        if r:
            print(r, file=sys.stderr)
        return 1 if r else 0
    if cmd == "install":
        return install()
    if cmd == "commit-msg":
        msg = Path(argv[1]).read_text()
        msg = "\n".join(ln for ln in msg.splitlines() if not ln.startswith("#"))
        r = message_ok(msg)
        if not r and not _git("rev-parse", "-q", "--verify", "MERGE_HEAD").strip():   # a merge is judged by its parts
            staged = _git("diff", "--cached", "--name-only", "--no-renames", "-z", check=True).split("\0")
            if (r := brief_problem(msg.strip().splitlines()[0], staged, "")):
                r = f"this commit {r}"
        if r:
            print(r, file=sys.stderr)
        return 1 if r else 0
    if cmd == "pre-commit":
        problems = files_check(staged_only=True)
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    print(__doc__)
    return 1


def cli(argv: list[str]) -> int:
    """main() with the fail-closed rule: any crash exits 2 with a reason."""
    try:
        return main(argv)
    except Exception as e:
        print(f"tools/gates.py crashed, so the gate blocks: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
