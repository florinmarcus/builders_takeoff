"""Code map (W1.12, ADR 0005 s4). Plain ast and regex, no model, deterministic: the same files give the same bytes.

  python tools/index.py        # writes index.json at the repo root (git-ignored, never committed)

What it holds: docs and their headings, ADRs and their status, Python modules with functions and classes and their
line ranges, skills, tests and the names they use, and the flow map (architecture/flows.md). `fingerprint` is the
sha256 of every indexed file's path and content: tools/where.py rebuilds when it no longer matches.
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


def fingerprint(root: Path, files: list[str]) -> str:
    h = hashlib.sha256()
    for p in files:
        h.update(p.encode() + b"\0" + (root / p).read_bytes() + b"\0")
    return h.hexdigest()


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
    defs = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = (ast.get_docstring(node) or "").strip().splitlines()
            defs.append({"name": node.name, "kind": "class" if isinstance(node, ast.ClassDef) else "def",
                         "line": node.lineno, "end": node.end_lineno, "doc": doc[0] if doc else ""})
    imports, names = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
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


def build(root: Path = ROOT) -> dict:
    import gates
    files = selected(root)
    idx: dict = {"version": 1, "fingerprint": fingerprint(root, files), "docs": {}, "adrs": {}, "modules": {},
                 "tests": {}, "skills": {}, "other": [], "flows": []}
    for p in files:
        text = (root / p).read_text(errors="replace")
        if p.endswith(".md"):
            e = doc_entry(text)
            idx["docs"][p] = e
            if p.startswith("decisions/"):
                m = STATUS.search(text)
                idx["adrs"][p] = {"title": e["title"], "status": m.group(1).strip().strip("*. ") if m else ""}
            if p.startswith("plugin/skills/") and p.endswith("/SKILL.md"):
                m = re.search(r"(?m)^description:\s*(.+)$", text)
                idx["skills"][p.split("/")[2]] = {"path": p, "description": m.group(1).strip() if m else ""}
        elif p.endswith(".py"):
            e = py_entry(text)
            if p.startswith("tests/") and Path(p).name.startswith("test_"):
                idx["tests"][p] = {"tests": [d for d in e.get("defs", []) if d["name"].startswith("test_")],
                                   "imports": e.get("imports", []), "names": e.get("names", [])}
            else:
                idx["modules"][p] = {k: v for k, v in e.items() if k != "names"}
        else:
            idx["other"].append(p)
    if (root / gates.FLOW_MAP).is_file():
        idx["flows"] = [{"code": c, "doc": d} for c, d in gates.flow_rows((root / gates.FLOW_MAP).read_text())]
    return idx


def write(root: Path = ROOT) -> dict:
    idx = build(root)
    (root / INDEX).write_text(json.dumps(idx, indent=1, sort_keys=True) + "\n")
    return idx


if __name__ == "__main__":
    i = write()
    print(f"{INDEX}: {len(i['docs'])} docs, {len(i['modules'])} modules, {len(i['tests'])} test files, "
          f"{len(i['adrs'])} ADRs, {len(i['skills'])} skills, {len(i['flows'])} flow rows")
