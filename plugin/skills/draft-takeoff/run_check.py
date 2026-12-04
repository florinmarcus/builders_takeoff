"""Run the review file check on a job folder, with the Python standard library only (W1.5a, ADR 0006).

  python run_check.py            # the bundled example (a made-up rear extension)
  python run_check.py FOLDER     # a folder of review.v1.json, review.v2.json, ... (or NAME.v1.json, NAME.v2.json)
  python run_check.py FOLDER --views   # check, then write review.xlsx, review.md and review.csv
                                       # of the latest version into FOLDER
  python run_check.py --sync     # (in the repo only) refresh the bundled copies in every skill that carries one

Prints 'ok', or one problem per line. Exit code 0 for ok, 1 for problems.

The bundled example is named rear-extension.vN.json, not review.vN.json: our repo's commit gate keeps files named
review.v*.json to examples/ and tests/ (AGENTS.md rule 1). Before checking, such files are copied to a temporary
folder under their review.vN.json names.
"""
from __future__ import annotations

import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                       # the bundled copy of takeoff/, next to this file

COPIES = ["takeoff/__init__.py", "takeoff/review.py", "takeoff/schema.py", "takeoff/views.py", "takeoff/files.py",
          "takeoff/step2.py", "takeoff/api.py", "takeoff/review.schema.v0.json"]
EXAMPLES = {"rear-extension.v1.json": "review.v1.json", "rear-extension.v2.json": "review.v2.json"}
OTHER_NAME = re.compile(r"^[A-Za-z0-9_-]+\.v(\d+)\.json$")


# Skill folders that carry their own copy of the core, so each runs when uploaded alone (W1.19).
BUNDLES = {"review-check": {"example": True, "runner": False},
           "draft-takeoff": {"example": True, "runner": True},
           "review-takeoff": {"example": False, "runner": False},
           "planning-takeoff": {"example": False, "runner": True}}


def sync() -> int:
    root = HERE.parents[2]
    if not (root / "takeoff" / "review.py").exists():
        print("--sync works only inside the builders-takeoff repo", file=sys.stderr)
        return 1
    skills = root / "plugin" / "skills"
    for name, opts in BUNDLES.items():
        target = skills / name
        for rel in COPIES:
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, target / rel)
        if opts["example"]:
            (target / "example").mkdir(exist_ok=True)
            for kit_name, name_in_repo in EXAMPLES.items():
                shutil.copyfile(root / "examples" / "rear-extension" / name_in_repo, target / "example" / kit_name)
        if opts["runner"]:
            shutil.copyfile(skills / "review-check" / "run_check.py", target / "run_check.py")
    print("synced")
    return 0


def as_review_files(folder: Path, tmp: Path) -> Path:
    """The folder itself if it holds review.vN.json files; else a temporary copy of its NAME.vN.json files."""
    if not folder.is_dir() or any(folder.glob("review.v*.json")):
        return folder
    for p in folder.iterdir():
        if (m := OTHER_NAME.match(p.name)):
            shutil.copyfile(p, tmp / f"review.v{m.group(1)}.json")
    return tmp


def main(argv: list[str]) -> int:
    if argv == ["--sync"]:
        return sync()
    views = "--views" in argv
    args = [a for a in argv if a != "--views"]
    if len(args) > 1 or (views and not args):
        print(__doc__, file=sys.stderr)
        return 1
    from takeoff.files import check_folder, latest
    from takeoff.views import to_csv, to_markdown, to_xlsx

    folder = Path(args[0]) if args else HERE / "example"
    print(f"review-check: Python {platform.python_version()}, standard library only, folder {folder.name}")
    with tempfile.TemporaryDirectory() as tmp:
        checked = as_review_files(folder, Path(tmp))
        problems = check_folder(checked)
        doc = latest(checked) if views and not problems else None
    for p in problems:
        print(p)
    if not problems:
        print("ok")
    if doc is not None:
        (folder / "review.md").write_text(to_markdown(doc), encoding="utf-8")
        (folder / "review.csv").write_text(to_csv(doc), encoding="utf-8")
        (folder / "review.xlsx").write_bytes(to_xlsx(doc))
        print(f"wrote review.xlsx, review.md and review.csv (version {doc['version']})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
