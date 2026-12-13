"""Code map (W1.12, ADR 0005 s4). Plain ast and regex, no model, deterministic: the same files give the same bytes.

  python tools/index.py        # writes index.json at the repo root (git-ignored, never committed)

What it holds: docs and their headings, ADRs and their status, Python modules with functions and classes and their
line ranges, skills, tests and the names they use, and the flow map (architecture/flows.md). `fingerprint` is the
sha256 of every indexed file's path and content: tools/where.py rebuilds when it no longer matches. `quick` is the
cheap key of the tree it was checked against (`quick_key`: one git status call, no file read): where.py reads the
fingerprint only when that key moved.
"""
from __future__ import annotations

import ast
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
INDEX = "index.json"
DOC_DIRS = ("architecture/", "context/", "decisions/", "requirements/", "plugin/", "tools/review/")
CODE_DIRS = ("takeoff/", "tools/", "plugin/", "tests/", "extract/", "evals/")
EXTRA = ("architecture/workspace.dsl", ".claude/settings.json", ".github/workflows/*.yml")
SKIP = ("plugin/skills/*/takeoff/*", "*/example/*")        # copies of the core, example data
HEADING = re.compile(r"^(#{1,4}) (.+?)\s*$")
FENCE = re.compile(r"^\s*```")
STATUS = re.compile(r"(?i)\bstatus:\s*\**\s*([a-z]+)")


def tracked(root: Path) -> list[str]:
    """Files git knows (tracked or new, not ignored), so samples/ and other ignored files never get in."""
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True,
                         text=True, timeout=60).stdout.splitlines()
    return sorted(p for p in set(out) if (root / p).is_file())


def wanted(p: str) -> bool:
    if any(fnmatch.fnmatchcase(p, g) for g in SKIP):
        return False
    if p.endswith(".md"):
        return "/" not in p or p.startswith(DOC_DIRS)
    if p.endswith(".py"):
        return p.startswith(CODE_DIRS)
    return any(fnmatch.fnmatchcase(p, g) for g in EXTRA)


def selected(root: Path) -> list[str]:
    return [p for p in tracked(root) if wanted(p)]


def file_hashes(root: Path, files: list[str]) -> tuple[str, dict[str, str]]:
    """(fingerprint, {path: sha256 of the file}) in one read of every file."""
    h, each = hashlib.sha256(), {}
    for p in files:
        b = (root / p).read_bytes()
        h.update(p.encode() + b"\0" + b + b"\0")
        each[p] = hashlib.sha256(b).hexdigest()
    return h.hexdigest(), each


def fingerprint(root: Path, files: list[str]) -> str:
    return file_hashes(root, files)[0]


def quick_key(root: Path) -> tuple[str | None, str | None]:
    """(key, branch) from one `git status` call: the commit, plus every changed or new file with its size and
    modification time. The same key means no indexed file changed since the index was written, so where.py skips
    the full fingerprint (reading every file). None when git fails: the caller falls back to the fingerprint."""
    try:
        out = subprocess.run(["git", "status", "--porcelain=v2", "--branch", "-uall", "-z"], cwd=root,
                             capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None, None
    if out.returncode != 0:
        return None, None
    h, branch = hashlib.sha256(), None
    for rec in out.stdout.decode("utf-8", "replace").split("\0"):
        if rec.startswith("# branch.head "):
            branch = rec[len("# branch.head "):]
            branch = "HEAD" if branch == "(detached)" else branch          # as git rev-parse --abbrev-ref says
        h.update(rec.encode() + b"\0")
        path = rec.split(" ")[-1] if rec[:2] in ("1 ", "2 ", "u ") else rec[2:] if rec[:2] == "? " else None
        if path:
            try:
                st = (root / path).stat()
                h.update(f"{st.st_size}:{st.st_mtime_ns}".encode() + b"\0")
            except OSError:
                h.update(b"gone\0")
    return h.hexdigest(), branch


def common_dir(root: Path) -> Path:
    """The git common dir (shared by all worktrees), read from .git as git does; `git rev-parse` when the layout is
    not the plain one."""
    try:
        g = root / ".git"
        if g.is_dir():
            return g.resolve()
        line = g.read_text(encoding="utf-8").strip()
        if line.startswith("gitdir:"):
            gd = (root / line[len("gitdir:"):].strip()).resolve()
            cd = gd / "commondir"
            return (gd / cd.read_text(encoding="utf-8").strip()).resolve() if cd.is_file() else gd
    except OSError:
        pass
    d = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True,
                       timeout=30).stdout.strip()
    return (root / (d or ".git")).resolve()


def doc_entry(text: str) -> dict:
    heads, fenced, title = [], False, ""
    for n, ln in enumerate(text.splitlines(), 1):
        if FENCE.match(ln):
            fenced = not fenced
        elif not fenced and (m := HEADING.match(ln)):
            heads.append({"line": n, "level": len(m.group(1)), "text": m.group(2)})
            title = title or m.group(2)
    return {"title": title, "headings": heads, "lines": len(text.splitlines())}


def py_entry(text: str) -> dict:
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return {"error": f"SyntaxError line {e.lineno}"}
    defs, imports, names = [], set(), set()
    for node in ast.walk(tree):                        # one walk (was two): half the cost of a rebuild
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = (ast.get_docstring(node) or "").strip().splitlines()
            defs.append({"name": node.name, "kind": "class" if isinstance(node, ast.ClassDef) else "def",
                         "line": node.lineno, "end": node.end_lineno, "doc": doc[0] if doc else ""})
        elif isinstance(node, ast.Import):
            imports.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.Name):
            names.add(node.id)
    doc = (ast.get_docstring(tree) or "").strip().splitlines()
    return {"doc": doc[0] if doc else "", "defs": sorted(defs, key=lambda d: (d["line"], d["name"])),
            "imports": sorted(imports), "names": sorted(names)}


def _entries(p: str, text: str) -> dict:
    """What one file adds to the index: its doc, adr, skill, test or module entry, or `other`."""
    out: dict = {}
    if p.endswith(".md"):
        e = doc_entry(text)
        out["docs"] = e
        if p.startswith("decisions/"):
            m = STATUS.search(text)
            out["adrs"] = {"title": e["title"], "status": m.group(1).strip().strip("*. ") if m else ""}
        if p.startswith("plugin/skills/") and p.endswith("/SKILL.md"):
            m = re.search(r"(?m)^description:\s*(.+)$", text)
            out["skills"] = {"path": p, "description": m.group(1).strip() if m else ""}
    elif p.endswith(".py"):
        e = py_entry(text)
        if p.startswith("tests/") and Path(p).name.startswith("test_"):
            out["tests"] = {"tests": [d for d in e.get("defs", []) if d["name"].startswith("test_")],
                            "imports": e.get("imports", []), "names": e.get("names", [])}
        else:
            out["modules"] = {k: v for k, v in e.items() if k != "names"}
    else:
        out["other"] = True
    return out


def _previous(prev: dict | None, p: str) -> dict | None:
    """The entries `prev` holds for p (a file unchanged since), in the shape `_entries` gives."""
    out: dict = {}
    for k in ("docs", "adrs", "tests", "modules"):
        if p in (prev or {}).get(k, {}):
            out[k] = prev[k][p]
    if p.startswith("plugin/skills/") and p.endswith("/SKILL.md") and p.split("/")[2] in (prev or {}).get("skills", {}):
        out["skills"] = prev["skills"][p.split("/")[2]]
    if p in (prev or {}).get("other", []):
        out["other"] = True
    return out or None


def build(root: Path = ROOT, prev: dict | None = None) -> dict:
    """The index. `prev`: an older index with its per-file hashes (`files`): a file whose hash is the same keeps
    its entries, so only changed files are parsed again (the result is the same as a full build)."""
    import gates
    files = selected(root)
    fp, each = file_hashes(root, files)
    old = (prev or {}).get("files") or {}
    idx: dict = {"version": 1, "fingerprint": fp, "docs": {}, "adrs": {}, "modules": {},
                 "tests": {}, "skills": {}, "other": [], "flows": [], "files": each}
    for p in files:
        e = _previous(prev, p) if old.get(p) == each[p] else None
        if e is None:
            e = _entries(p, (root / p).read_text(errors="replace"))
        for k in ("docs", "adrs", "tests", "modules"):
            if k in e:
                idx[k][p] = e[k]
        if "skills" in e:
            idx["skills"][p.split("/")[2]] = e["skills"]
        if e.get("other"):
            idx["other"].append(p)
    if (root / gates.FLOW_MAP).is_file():
        idx["flows"] = [{"code": c, "doc": d} for c, d in gates.flow_rows((root / gates.FLOW_MAP).read_text())]
    rows = [(f["code"], f["doc"]) for f in idx["flows"]]
    idx["flow_docs"] = {p: gates.docs_for(p, rows) for p in idx["modules"]}   # where.py then never imports gates
    return idx


def write(root: Path = ROOT, prev: dict | None = None) -> dict:
    idx = build(root, prev)
    (root / INDEX).write_text(json.dumps(idx, indent=1, sort_keys=True) + "\n")
    return idx


if __name__ == "__main__":
    i = write()
    print(f"{INDEX}: {len(i['docs'])} docs, {len(i['modules'])} modules, {len(i['tests'])} test files, "
          f"{len(i['adrs'])} ADRs, {len(i['skills'])} skills, {len(i['flows'])} flow rows")
