"""Run the review file check on a job folder, with the Python standard library only (W1.5a, ADR 0006).

  python run_check.py            # the bundled example (a made-up rear extension)
  python run_check.py FOLDER     # a folder of review.v1.json, review.v2.json, ...
  python run_check.py --sync     # (in the repo only) refresh the bundled copies from takeoff/ and examples/

Prints 'ok', or one problem per line. Exit code 0 for ok, 1 for problems.
"""
from __future__ import annotations

import platform
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                       # the bundled copy of takeoff/, next to this file

COPIES = ["takeoff/__init__.py", "takeoff/review.py", "takeoff/schema.py", "takeoff/review.schema.v0.json"]
EXAMPLES = ["review.v1.json", "review.v2.json"]


def sync() -> int:
    root = HERE.parents[2]
    if not (root / "takeoff" / "review.py").exists():
        print("--sync works only inside the builders-takeoff repo", file=sys.stderr)
        return 1
    for rel in COPIES:
        (HERE / rel).parent.mkdir(exist_ok=True)
        shutil.copyfile(root / rel, HERE / rel)
    (HERE / "example").mkdir(exist_ok=True)
    for name in EXAMPLES:
        shutil.copyfile(root / "examples" / "rear-extension" / name, HERE / "example" / name)
    print("synced")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--sync"]:
        return sync()
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 1
    from takeoff.review import check_folder

    folder = Path(argv[0]) if argv else HERE / "example"
    print(f"review-check: Python {platform.python_version()}, standard library only, folder {folder.name}")
    problems = check_folder(folder)
    for p in problems:
        print(p)
    if not problems:
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
