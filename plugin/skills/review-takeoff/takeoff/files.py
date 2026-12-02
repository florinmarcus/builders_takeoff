"""Review files on disk: read a job folder of review.vN.json files (W1.7, moved here by W1.24, ADR 0013 section 3).

For our own tools and the plugin runners only. Not part of the public API (takeoff.api), which never reads files.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .review import ReviewError, compare_versions, validate

FILE_RE = re.compile(r"^review\.v(\d+)\.json$")


def load(path: Path | str) -> dict:
    return json.loads(Path(path).read_text())


def versions(folder: Path | str) -> dict[int, Path]:
    found = {}
    for p in Path(folder).iterdir():
        if (m := FILE_RE.match(p.name)):
            found[int(m.group(1))] = p
    return dict(sorted(found.items()))


def check_folder(folder: Path | str) -> list[str]:
    """All versions 1..N there, each valid, each one append-only on the one before."""
    found = versions(folder)
    if not found:
        return [f"{folder}: no review.vN.json files"]
    if list(found) != list(range(1, len(found) + 1)):
        return [f"{folder}: versions must run 1..N with no gaps, found {list(found)}"]
    docs = {}
    problems: list[str] = []
    for num, p in found.items():
        try:
            docs[num] = load(p)
        except json.JSONDecodeError as e:
            problems.append(f"{p.name}: not valid JSON ({e})")
    if problems:
        return problems
    for num, doc in docs.items():
        if doc.get("version") != num:
            problems.append(f"review.v{num}.json: says version {doc.get('version')}")
        problems += [f"review.v{num}.json: {p}" for p in validate(doc)]
    if problems:
        return problems
    for num in list(docs)[1:]:
        problems += [f"v{num - 1} -> v{num}: {p}" for p in compare_versions(docs[num - 1], docs[num])]
    return problems


def latest(folder: Path | str) -> dict:
    """The latest version, after the whole folder passes its checks."""
    if (problems := check_folder(folder)):
        raise ReviewError(problems)
    found = versions(folder)
    return load(found[max(found)])
