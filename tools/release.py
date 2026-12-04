"""Release check (W1.25; ADR 0013 section 1, ADR 0014). Plain code, standard library, no model.

  python tools/release.py check BEFORE AFTER --repo OWNER/NAME     # needs GH_TOKEN for the tag lookup

Run by .github/workflows/release.yml on a push to main. The version is pyproject.toml's at AFTER (the pushed
main commit). Prints the version to release, or nothing:
  - "X.Y.Z" (exit 0): tag vX.Y.Z is not on GitHub yet. This also releases a version that reached main
    before this workflow did (0.1.0).
  - nothing (exit 0): tag vX.Y.Z exists and the version is the same at BEFORE: released earlier, nothing new.
  - exit 1, reason on stderr: fail closed. pyproject.toml unreadable at AFTER, a version that is not X.Y.Z, or
    tag vX.Y.Z already on GitHub while the version changed since BEFORE (or BEFORE is missing): a release
    is never redone, bump the version again.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib

VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class Refuse(Exception):
    """No release: the reason says why."""


def _git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Refuse(f"git {' '.join(args)} failed: {r.stderr.strip()[:200]}")
    return r.stdout


def version_at(commit: str) -> str:
    """The [project] version in pyproject.toml at `commit`."""
    if not SHA_RE.match(commit) or set(commit) == {"0"}:
        raise Refuse(f"{commit!r} is not a commit to compare with")
    try:
        data = tomllib.loads(_git("show", f"{commit}:pyproject.toml"))
    except tomllib.TOMLDecodeError as e:
        raise Refuse(f"pyproject.toml at {commit[:12]} is not valid TOML: {e}")
    v = data.get("project", {}).get("version")
    if not isinstance(v, str) or not VERSION_RE.match(v):
        raise Refuse(f"pyproject.toml at {commit[:12]}: version {v!r} is not X.Y.Z")
    return v


REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def gh_api(path: str):
    """A gh api GET, parsed. Any failure raises Refuse. Reads GH_TOKEN from the environment, never from disk."""
    try:
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise Refuse(f"gh api {path}: {type(e).__name__}")
    if r.returncode != 0:
        raise Refuse(f"gh api {path} failed (exit {r.returncode}): {r.stderr.strip()[:200]}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise Refuse(f"gh api {path}: not JSON")


def tag_exists(version: str, repo: str) -> bool:
    """Is tag vX.Y.Z on GitHub? matching-refs matches by prefix (v0.1.0 also finds v0.1.01), so the exact ref
    must be in the answer."""
    if not REPO_RE.match(repo):
        raise Refuse(f"{repo!r} is not owner/name")
    refs = gh_api(f"repos/{repo}/git/matching-refs/tags/v{version}")
    if not isinstance(refs, list) or not all(isinstance(r, dict) and isinstance(r.get("ref"), str) for r in refs):
        raise Refuse("unexpected answer from git/matching-refs")
    return any(r["ref"] == f"refs/tags/v{version}" for r in refs)


def check(before: str, after: str, repo: str) -> str | None:
    """The version to release, None for nothing to do; raises Refuse to fail closed."""
    v = version_at(after)
    if not tag_exists(v, repo):
        return v
    try:
        same = version_at(before) == v
    except Refuse as e:
        raise Refuse(f"tag v{v} already exists and the earlier version cannot be read ({e})")
    if not same:
        raise Refuse(f"tag v{v} already exists on {repo}: bump the version again, a release is never redone")
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 5 or argv[0] != "check" or argv[3] != "--repo":
        print(__doc__, file=sys.stderr)
        return 1
    try:
        v = check(argv[1], argv[2], argv[4])
    except Refuse as e:
        print(f"no release: {e}", file=sys.stderr)
        return 1
    print(v or "")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:                       # fail closed: any crash means no release
        print(f"tools/release.py crashed, so no release: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
