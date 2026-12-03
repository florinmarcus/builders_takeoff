"""Step 2: read a job folder, or save the builder's answers as the next version (W1.14). Standard library only.

  python save_answers.py FOLDER                        # check, then: job, open questions, sections in review order
  python save_answers.py FOLDER ANSWERS.json [--date YYYY-MM-DD]
        # make review.v(N+1).json from the latest version and the actions in ANSWERS.json, check the whole
        # folder (each version, and each one against the one before), then write review.xlsx, review.md and review.csv

ANSWERS.json is a list of actions; see `apply` in the core (takeoff/step2.py). Nothing is written if any action
or check fails. Earlier versions are never touched.
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                       # this skill's own copy of the core (kept in step by a test)

from takeoff.files import check_folder, latest, versions    # noqa: E402
from takeoff.step2 import apply, next_version, open_questions, review_order  # noqa: E402
from takeoff.views import to_csv, to_markdown, to_xlsx     # noqa: E402


def status(folder: Path) -> int:
    problems = check_folder(folder)
    if problems:
        print("\n".join(problems))
        return 1
    doc = latest(folder)
    job = doc["header"]["job"]
    print(f"ok. {job['title']} ({job.get('planning_reference', job['id'])}), version {doc['version']}.")
    lines = sum(len(s["lines"]) for s in doc["sections"])
    opened = open_questions(doc)
    print(f"{lines} lines, {len(opened)} open questions of {len(doc['questions'])}.")
    print("Review order (weakest confidence first):")
    for sid, level in review_order(doc):
        qs = [q["id"] for q in opened if q["section"] == sid]
        print(f"  {sid}: {level}" + (f"; open {', '.join(qs)}" if qs else ""))
    return 0


def save(folder: Path, answers: Path, saved_at: str) -> int:
    problems = check_folder(folder)
    if problems:
        print("The folder does not pass its check; nothing saved:\n" + "\n".join(problems))
        return 1
    doc = next_version(latest(folder), saved_at)
    target = folder / f"review.v{doc['version']}.json"
    if target.exists() or max(versions(folder)) != doc["version"] - 1:
        print(f"{target.name} exists already; nothing saved")
        return 1
    problems = apply(doc, json.loads(answers.read_text(encoding="utf-8")))
    if problems:
        print("Nothing saved:\n" + "\n".join(problems))
        return 1
    target.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    problems = check_folder(folder)
    if problems:
        target.unlink()
        print("The new version fails the check; nothing saved:\n" + "\n".join(problems))
        return 1
    (folder / "review.md").write_text(to_markdown(doc), encoding="utf-8")
    (folder / "review.csv").write_text(to_csv(doc), encoding="utf-8")
    (folder / "review.xlsx").write_bytes(to_xlsx(doc))
    print(f"ok. Saved {target.name}, review.xlsx, review.md and review.csv.")
    return 0


def main(argv: list[str]) -> int:
    saved_at = datetime.date.today().isoformat()
    if "--date" in argv:
        i = argv.index("--date")
        saved_at = argv[i + 1] if i + 1 < len(argv) else ""
        argv = argv[:i] + argv[i + 2:]
    if len(argv) == 1:
        return status(Path(argv[0]))
    if len(argv) == 2 and saved_at:
        return save(Path(argv[0]), Path(argv[1]), saved_at)
    print(__doc__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
