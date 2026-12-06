"""A test repo on a named branch, for any git (P117): `git init -b` needs git 2.28; this laptop has 2.26."""
import subprocess
from pathlib import Path


def git_init(path: Path, branch: str = "main", bare: bool = False) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", *(["--bare"] if bare else []), str(path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "symbolic-ref", "HEAD", f"refs/heads/{branch}"], check=True,
                   capture_output=True)


def git_version() -> tuple[int, ...]:
    """(2, 26, 2) for "git version 2.26.2.windows.1"."""
    out = subprocess.run(["git", "--version"], check=True, capture_output=True, text=True).stdout
    return tuple(int(x) for x in out.split()[2].split(".")[:3] if x.isdigit())
