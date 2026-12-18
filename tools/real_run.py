"""Run the drawing reader, as it is, on each work-set job's ground floor plan; one result row per job.

Design: architecture/design/bim-reader.md, "Real-plan run". The frozen counts come from git
(`evals/real_plans.json`: F-id, page, external walls); the job list (F-id: the PDF, the page) is a local file or an
S3 object. Firm PDFs are read only when the job list names them on S3; they are copied to `--out`, which must be
outside git. Writes to S3 only under `takeoff/bt-cloud/real-run-`.

    python tools/real_run.py --jobs s3://.../real-run-w1.168/jobs.json --counts evals/real_plans.json \
        --out /tmp/real-run --upload s3://.../real-run-w1.168/2026-12-17/
    python tools/real_run.py --check RUN_A RUN_B         # the ratchet, two runs a side: code gate and AI gate
    python tools/real_run.py --update RUN_A RUN_B        # a new baseline, only when no gate fails
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WORK_SET = ("F-002", "F-005", "F-007", "F-008", "F-009", "F-011", "F-012", "F-013")
BUCKET = "s3://builders-estimate-jobs-090536882862/"
UPLOAD_UNDER = BUCKET + "takeoff/bt-cloud/real-run-"
STOREY = "ground floor"
AWS = os.environ.get("AWS_CLI", "aws")


def upload_allowed(prefix: str) -> bool:
    return prefix.startswith(UPLOAD_UNDER) and ".." not in prefix


def _aws(*args: str) -> None:
    subprocess.run([AWS, *args, "--region", "eu-west-2", "--only-show-errors"], check=True)


def _local(path_or_s3: str, into: Path) -> Path:
    """A local copy of a job file: S3 objects are copied into `into`; local paths are used as they are."""
    if path_or_s3.startswith("s3://"):
        if not path_or_s3.startswith(BUCKET):
            raise SystemExit(f"refused: {path_or_s3} is not in the firm bucket")
        into.mkdir(parents=True, exist_ok=True)
        dest = into / Path(path_or_s3).name
        _aws("s3", "cp", path_or_s3, str(dest))
        return dest
    return Path(path_or_s3)


def _one_page(pdf: Path, page: int, dest: Path) -> Path:
    """The chosen page (1-based) as a one-page PDF, so the drawing reader reads it as it is."""
    import pymupdf
    src = pymupdf.open(pdf)
    out = pymupdf.open()
    out.insert_pdf(src, from_page=page - 1, to_page=page - 1)
    out.save(dest)
    return dest


NO_OUTLINE = "no outline given"


def outline_for(spec: dict, into: Path):
    """The job's given outline (`spec["outline"]`: a local JSON file or an S3 object under the firm bucket), or None."""
    from bim.reader.outline import BuildingOutline
    if not spec.get("outline"):
        return None
    return BuildingOutline.load(_local(spec["outline"], into))


def _row(read, frozen: dict) -> dict:
    outcomes = read.outcomes
    causes = [q.cause for q in read.model.questions.values()]
    return {"external_walls": frozen["external_walls"], "page": frozen["page"], "scale": read.scale,
            "found": len(outcomes),
            "accepted": sum(o.id is not None and o.rounds == 1 for o in outcomes),
            "accepted_after_look_again": sum(o.id is not None and o.rounds > 1 for o in outcomes),
            "refused": sum(o.id is None or o.rounds > 1 for o in outcomes),
            "unresolved": sum(o.id is None for o in outcomes),
            "questions": len(causes), "closed": read.closed, "crash": None,
            "why": sorted(set(causes))}


def run(jobs_file: Path | str, counts_file: Path, out: Path) -> dict[str, dict]:
    """Read every job in the frozen counts; a crash is recorded and the run goes on. Writes per-job results and
    traces under `out`, and `out/summary.json` (numbers and causes only)."""
    from bim.reader.offer import read_storey

    counts = json.loads(Path(counts_file).read_text())
    bad = [j for j in counts["jobs"] if j not in WORK_SET]
    if bad:
        raise SystemExit(f"refused: not in the work set: {bad} (never the holdout)")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(_local(str(jobs_file), out / "_in").read_text())
    rows = {}
    for job, frozen in sorted(counts["jobs"].items()):
        d = out / job
        d.mkdir(parents=True, exist_ok=True)
        kind = None
        try:
            spec = jobs[job]
            pdf = _one_page(_local(spec["pdf"], out / "_in" / job), int(spec["page"]), d / "page.pdf")
            kind = page_kind(pdf)
            outline = outline_for(spec, out / "_in" / job)
            if outline is not None:          # kept beside the page, so code_of() reads the same outline
                (d / "outline.json").write_text(json.dumps({"points": [list(p) for p in outline.points],
                                                            "source": outline.source}, indent=1) + "\n")
            why = f"left out: {kind}" if kind != PERFECT else (f"left out: {NO_OUTLINE}" if outline is None else None)
            if why:                      # left out until OCR and the picture finder, or until an outline is given
                row = {"external_walls": frozen["external_walls"], "page": frozen["page"], "scale": None,
                       "found": 0, "accepted": 0, "accepted_after_look_again": 0, "refused": 0, "unresolved": 0,
                       "questions": 0, "closed": False, "crash": None, "why": [why], "kind": kind}
            else:
                row = {**_row(read_storey(pdf, STOREY, d / "trace.jsonl", run=f"real-{job}", outline=outline),
                              frozen), "kind": kind}
        except Exception as e:   # noqa: BLE001  (a crash is a result: recorded, the run goes on)
            row = {"external_walls": frozen["external_walls"], "page": frozen["page"], "scale": None, "found": 0,
                   "accepted": 0, "accepted_after_look_again": 0, "refused": 0, "unresolved": 0, "questions": 0,
                   "closed": False, "crash": type(e).__name__, "why": [type(e).__name__], "kind": kind}
            (d / "crash.txt").write_text(f"{type(e).__name__}: {e}\n")
        (d / "result.json").write_text(json.dumps(row, indent=1, sort_keys=True) + "\n")
        rows[job] = row
    (out / "summary.json").write_text(json.dumps({"frozen": counts.get("frozen"), "jobs": rows}, indent=1,
                                                 sort_keys=True) + "\n")
    return rows


def table(rows: dict[str, dict]) -> str:
    head = ("job", "on plan", "found", "accepted", "after look-again", "refused", "unresolved", "questions",
            "closed", "why")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for job, r in rows.items():
        lines.append("| " + " | ".join(str(v) for v in (
            job, r["external_walls"], r["found"], r["accepted"], r["accepted_after_look_again"], r["refused"],
            r["unresolved"], r["questions"], "yes" if r["closed"] else "no", "; ".join(r["why"]) or "-")) + " |")
    return "\n".join(lines)


# ---- which pages the run reads (design: bim-reader.md, "Which pages the real-plan run reads") ------------------

PERFECT, MIXED, PICTURE = "perfect vector", "mixed", "picture"
LOGO_SHARE = 0.02          # pictures up to 2% of the page (a logo in the title block) still leave a page perfect
PICTURE_SHARE = 0.5        # pictures over half the page: a picture page
TEXT_WORDS = 3             # fewer words in the text layer: no text layer (the text is drawn as outlines)
MIN_PATHS = 20             # fewer drawn paths: no usable vectors, a picture page (a scan with a text layer added)


def page_kind(pdf: Path, page: int = 0) -> str:
    """Perfect vector (lines and a text layer, pictures no more than a logo), picture (mostly pictures, or no usable
    vectors) or mixed
    (anything between: a picture over the drawing, or text with no text layer). Decided by code, before any run."""
    import pymupdf
    pg = pymupdf.open(pdf)[page]
    area = pg.rect.width * pg.rect.height
    shown = 0.0
    for i in pg.get_image_info():
        r = pymupdf.Rect(i["bbox"]) & pg.rect
        if not r.is_empty:
            shown += r.width * r.height
    share = min(shown / area, 1.0)
    if share >= PICTURE_SHARE or len(pg.get_drawings()) < MIN_PATHS:
        return PICTURE
    if share > LOGO_SHARE or len(pg.get_text("words")) < TEXT_WORDS:
        return MIXED
    return PERFECT


# ---- the ratchet on the real plans: two gates (design: bim-reader.md, "The loop that stops us going in circles") --

BASELINE = ROOT / "evals" / "real_baseline.json"
SHOWN = ("candidates", "labelled_outside", "accepted", "closed", "missed_here")
CODE = ("found", "candidates")                      # code alone: the finders' candidates, those after the resolver
HASHED = ("candidates", "bands", "externals")       # stage hashes (bim/reader/hashes.py): any move is a code change
HABITS_DIR = "bim/reader/habits/"
NOT_A_HABIT = ("__init__",)
AI_GATED = {"accepted": 1, "closed": 1, "missed_here": -1}      # +1: more is better; -1: fewer is better


def worse_in_band(base: list, new: list, sign: int) -> bool:
    """The noise band: worse only when BOTH new runs are worse than the WORSE of the two base runs."""
    if sign > 0:
        return max(new) < min(base)
    return min(new) > max(base)


def code_numbers(pdf: Path, outline=None) -> dict:
    """What code alone makes on a page: its kind, the finders' candidates, the candidates on the given outline (no
    outline: left out, `no_outline`)."""
    kind = page_kind(pdf)
    if kind != PERFECT:
        return {"kind": kind, "found": 0, "candidates": 0}
    if outline is None:
        return {"kind": kind, "found": 0, "candidates": 0, "no_outline": True}
    from bim.reader.sheet_vectors import read_vectors
    from bim.reader.wall_faces import candidates_of
    f = candidates_of(read_vectors(pdf), STOREY, outline=outline)
    return {"kind": kind, "found": f.shapes, "candidates": len(f.externals),
            "habits": sorted({e.habit for e in f.habits}), "hashes": f.hashes}


def changed_habits(since: str | None, root: Path = ROOT) -> set[str] | None:
    """The habits whose file changed since the baseline's commit (committed or not); None: no commit to compare."""
    if not since:
        return None
    def git(*a):
        return subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, text=True).stdout.split()
    names = git("diff", "--name-only", since, "--", HABITS_DIR) + git("ls-files", "--others", "--exclude-standard",
                                                                    HABITS_DIR)
    return {Path(n).stem for n in names if n.endswith(".py") and Path(n).stem not in NOT_A_HABIT}


def head_commit(root: Path = ROOT) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True,
                              text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def moved(base_code: dict, c: dict) -> list[str]:
    """The stages whose hash changed; none only when the baseline has no hashes yet. Fails closed: a job with
    baseline hashes and missing or fewer hashes now (it stops early: no scale, no title) has every stage moved."""
    b = base_code.get("hashes")
    if not b:
        return []
    now = c.get("hashes") or {}
    if set(now) != set(b):
        return list(HASHED)
    return [k for k in HASHED if b.get(k) != now.get(k)]


def habit_leaks(baseline: dict, code: dict[str, dict], changed: set[str] | None) -> list[str]:
    """A change under habits/H that moves a job where H is not detected (in the baseline or now) is a leak."""
    if not changed:
        return []
    out = []
    for job, base in sorted(baseline["jobs"].items()):
        c = code.get(job)
        if not c or c.get("kind") != PERFECT:
            continue
        m = moved(base["code"], c)
        if not m:
            continue
        seen = set(base["code"].get("habits", [])) | set(c.get("habits", []))
        for h in sorted(changed - seen):
            out.append(f"{job}: habit {h} changed and moved {', '.join(m)}, but {h} is not detected here")
    return out


def summary_of(out: Path) -> dict[str, dict]:
    """Per job of a drawing-expert run folder (`tools/expert_run.py apply`): the numbers of its last round."""
    rows = {}
    for d in sorted(p for p in Path(out).iterdir() if p.is_dir() and p.name in WORK_SET):
        results = sorted(d.glob("result_r*.json"), key=lambda p: int(p.stem.split("_r")[1]))
        if results:
            r = json.loads(results[-1].read_text())
            rows[d.name] = {k: r[k] for k in SHOWN}
    return rows


def code_of(out: Path) -> dict[str, dict]:
    """Per job of a run folder, the code numbers of its page (kept in `code.json` beside the page once worked out)."""
    rows = {}
    for d in sorted(p for p in Path(out).iterdir() if p.is_dir() and p.name in WORK_SET):
        keep = d / "code.json"
        if keep.exists():
            rows[d.name] = json.loads(keep.read_text())
        elif (d / "page.pdf").exists():
            from bim.reader.outline import BuildingOutline
            given = next((p for p in (d / "job" / "outline.json", d / "outline.json") if p.exists()), None)
            rows[d.name] = code_numbers(d / "page.pdf", BuildingOutline.load(given) if given else None)
            keep.write_text(json.dumps(rows[d.name], sort_keys=True) + "\n")
    return rows


def check(baseline: dict, runs: list[dict], code: dict[str, dict], changed: set[str] | None = None) -> list[str]:
    """Each counted job, both gates. Code gate: the page still perfect vector, the code numbers and stage hashes
    unchanged. AI gate: accepted, closed, missed-here not worse beyond the noise band of two runs a side. Isolation:
    a change under habits/H moves no job where H is not detected. Left-out jobs count neither way."""
    worse = habit_leaks(baseline, code, changed)
    checked = 0
    for job, base in sorted(baseline["jobs"].items()):
        c = code.get(job)
        if c is None or any(job not in r for r in runs):
            worse.append(f"{job}: not in the run")
            continue
        if c.get("kind") is None:                    # never assumed perfect: an unknown page fails
            worse.append(f"{job}: page kind unknown")
            continue
        if c["kind"] != PERFECT:
            worse.append(f"{job}: now left out: {c['kind']}")
            continue
        if c.get("no_outline"):                     # not read until its outline is given: counts neither way
            continue
        checked += 1
        for k in CODE:
            if c[k] != base["code"][k]:
                worse.append(f"{job}: code changed: {k} {base['code'][k]} -> {c[k]}")
        for k in moved(base["code"], c):
            worse.append(f"{job}: code changed: hash {k}")
        for k, sign in AI_GATED.items():
            b, n = [r[k] for r in base["ai"]], [r[job][k] for r in runs]
            if worse_in_band(b, n, sign):
                worse.append(f"{job}: {k} {b} -> {n}")
    if baseline["jobs"] and not checked:            # fail closed: a check that compared nothing never passes
        worse.append(f"no job checked: every job is left out ({NO_OUTLINE}, or not in the run)")
    return worse


def updated(baseline: dict, runs: list[dict], code: dict[str, dict], changed: set[str] | None = None,
            commit: str | None = None) -> dict:
    """The new baseline: code numbers, habits detected, stage hashes and the two runs for every perfect-vector job.
    Refused when the AI gate fails, a habit leaks or a page kind is unknown; a code change alone is what --update
    accepts. `commit`: the code it was made from (the isolation check's starting point)."""
    worse = [w for w in check(baseline, runs, code, changed) if ": code changed: " not in w]
    worse += [f"{j}: page kind unknown" for j, c in sorted(code.items())
              if c.get("kind") not in (PERFECT, MIXED, PICTURE) and f"{j}: page kind unknown" not in worse]
    if worse:
        raise ValueError("refused: " + "; ".join(worse))
    jobs = {j: {"code": {k: c[k] for k in (*CODE, "habits", "hashes") if k in c},
                "ai": [{k: r[j][k] for k in SHOWN} for r in runs]}
            for j, c in sorted(code.items()) if c["kind"] == PERFECT and not c.get("no_outline")
            and all(j in r for r in runs)}
    jobs = {**{j: b for j, b in baseline["jobs"].items() if code.get(j, {}).get("no_outline")}, **jobs}
    left = {**baseline.get("left_out", {}), **{j: c["kind"] for j, c in code.items() if c["kind"] != PERFECT}}
    out = {**baseline, "jobs": jobs, "left_out": {j: k for j, k in sorted(left.items()) if j not in jobs}}
    if commit:
        out["commit"] = commit
    return out


def ratchet_table(baseline: dict, runs: list[dict], code: dict[str, dict]) -> str:
    head = ["job", "kind", "found (base -> run)", "candidates (base -> run)"] + [
        f"{k} (base a, b -> run a, b)" for k in ("labelled_outside", "accepted", "closed", "missed_here")]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for job in sorted(set(baseline["jobs"]) | set(code)):
        base, c = baseline["jobs"].get(job), code.get(job, {})
        if base is None:
            kind = c.get("kind") or baseline.get("left_out", {}).get(job, "?")
            what = "new, not in the baseline" if kind == PERFECT else f"left out: {kind}"
            lines.append(f"| {job} | {what} |" + " |" * (len(head) - 2))
            continue
        cells = [job, c.get("kind", "-")] + [f"{base['code'][k]} -> {c.get(k, '-')}" for k in CODE]
        for k in ("labelled_outside", "accepted", "closed", "missed_here"):
            b = ", ".join(str(r[k]) for r in base["ai"])
            n = ", ".join(str(r.get(job, {}).get(k, "-")) for r in runs)
            cells.append(f"{b} -> {n}")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def ratchet(mode: str, run_dirs: list[Path], baseline_file: Path = BASELINE) -> int:
    if len(run_dirs) != 2:
        print("FAIL: the ratchet needs two runs a side (the noise band)")
        return 1
    baseline = json.loads(Path(baseline_file).read_text())
    runs = [summary_of(d) for d in run_dirs]
    code = code_of(run_dirs[0])
    print(ratchet_table(baseline, runs, code))
    for job in sorted(j for j, c in code.items() if c.get("no_outline")):
        print(f"{job}: left out: {NO_OUTLINE}")
    changed = changed_habits(baseline.get("commit"))
    if changed is None:
        print("note: the baseline names no commit, so the habit isolation check is off until the next --update")
    else:
        for job in sorted(code):
            print(f"{job}: habits detected {code[job].get('habits', [])}; moved {moved(baseline['jobs'].get(job, {}).get('code', {}), code[job]) or 'nothing'}")
    if mode == "update":
        try:
            new = updated(baseline, runs, code, changed, head_commit())
        except ValueError as e:
            print(f"FAIL: {e}")
            return 1
        Path(baseline_file).write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
        print(f"baseline updated: {baseline_file}")
        return 0
    worse = check(baseline, runs, code, changed)
    if worse:
        print("FAIL: " + "; ".join(worse))
        return 1
    print("PASS: both gates, every perfect-vector job")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", nargs=2, metavar="RUN_DIR", help="two drawing-expert runs against the baseline")
    mode.add_argument("--update", nargs=2, metavar="RUN_DIR", help="a new baseline from two runs, if no gate fails")
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--jobs", help="job list: a local JSON file or an s3:// object")
    ap.add_argument("--counts", default=str(ROOT / "evals" / "real_plans.json"))
    ap.add_argument("--out", help="a folder outside git")
    ap.add_argument("--upload", help="s3:// prefix under takeoff/bt-cloud/real-run-")
    a = ap.parse_args(argv)
    if a.check or a.update:
        return ratchet("check" if a.check else "update", [Path(d) for d in (a.check or a.update)], Path(a.baseline))
    if not (a.jobs and a.out):
        ap.error("--jobs and --out are needed for a run")
    if Path(a.out).resolve().is_relative_to(ROOT):
        raise SystemExit("refused: --out must be outside git (firm files)")
    if a.upload and not upload_allowed(a.upload):
        raise SystemExit(f"refused: uploads only under {UPLOAD_UNDER}")
    rows = run(a.jobs, Path(a.counts), Path(a.out))
    print(table(rows))
    if a.upload:
        _aws("s3", "cp", "--recursive", "--exclude", "_in/*", "--exclude", "*/page.pdf", a.out, a.upload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
