"""python -m takeoff check|markdown|csv FOLDER   (W1.7; see architecture/design/review-file.md)"""
from __future__ import annotations

import sys

from .files import check_folder, latest
from .review import ReviewError
from .views import to_csv, to_markdown


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("check", "markdown", "csv"):
        print(__doc__, file=sys.stderr)
        return 1
    cmd, folder = argv
    if cmd == "check":
        problems = check_folder(folder)
        for p in problems:
            print(p, file=sys.stderr)
        if not problems:
            print("ok")
        return 1 if problems else 0
    try:
        doc = latest(folder)
    except ReviewError as e:
        print(e, file=sys.stderr)
        return 1
    sys.stdout.write(to_markdown(doc) if cmd == "markdown" else to_csv(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
