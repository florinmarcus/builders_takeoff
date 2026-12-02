"""Release check (W1.25; ADR 0013 section 1, ADR 0014). Plain code, standard library, no model.

  python tools/release.py check BEFORE AFTER [--remote origin]

Run by .github/workflows/release.yml on a push to main. The version is pyproject.toml's at AFTER (the pushed
main commit). Prints the version to release, or nothing:
  - "X.Y.Z" (exit 0): tag vX.Y.Z is not on the remote yet. This also releases a version that reached main
    before this workflow did (0.1.0).
  - nothing (exit 0): tag vX.Y.Z exists and the version is the same at BEFORE: released earlier, nothing new.
  - exit 1, reason on stderr: fail closed. pyproject.toml unreadable at AFTER, a version that is not X.Y.Z, or
    tag vX.Y.Z already on the remote while the version changed since BEFORE (or BEFORE is missing): a release
    is never redone, bump the version again.
"""
from __future__ import annotations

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


def tag_exists(version: str, remote: str = "origin") -> bool:
    return bool(_git("ls-remote", "--tags", remote, f"refs/tags/v{version}").strip())


def check(before: str, after: str, remote: str = "origin") -> str | None:
    """The version to release, None for nothing to do; raises Refuse to fail closed."""
    v = version_at(after)
    if not tag_exists(v, remote):
        return v
    try:
        same = version_at(before) == v
    except Refuse as e:
        raise Refuse(f"tag v{v} already exists and the earlier version cannot be read ({e})")
    if not same:
        raise Refuse(f"tag v{v} already exists on {remote}: bump the version again, a release is never redone")
    return None


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 5) or argv[0] != "check" or (len(argv) == 5 and argv[3] != "--remote"):
        print(__doc__, file=sys.stderr)
        return 1
    try:
        v = check(argv[1], argv[2], argv[4] if len(argv) == 5 else "origin")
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
