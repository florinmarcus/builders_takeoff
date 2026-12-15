"""The route for one job, every step in order, with fixed page choices (ADR 0028, ADR 0030, ADR 0057).

Scan: pages -> scrapbook -> transcribe -> specs (+ spec documents read whole, W1.45) -> symbols -> room sizes ->
outlines. Then the house route (W1.50): key set -> test 1 -> house v8 -> draft v13 -> review file. Each step is
skipped when its output is already there, so a stopped run picks up where it stopped. Page choices are rules, not
hand-picked, so a baseline is the same for every job:
- transcribe: drawing pages the scrapbook marks take-off "yes" or "maybe";
- specs: the text pages marked "yes" or "maybe", then every other page of a spec document (E58, extract.keyset_specs
  --digest-only): no model call when there is none, so a key set built on this scan reads every spec page;
- symbols: every one of those whose title or summary names services in any common form (M&E, mechanical, electrical,
  lighting, power, data, AV, heating, plumbing...) or whose transcript holds a services key; no limit, and a storey
  with rooms but no services sheet naming it is a problem in OUT/symbol_sheets.json (W1.91, extract.symbol_sheets);
- room sizes: those of kind plan (ADR 0044: scaled sizes of walled rooms, used only where nothing is printed).

`--fix-turn` (W1.75, opt-in): between the key set and test 1, one model turn on test 1's misses
(extract.keyset_fix): an entry only with page evidence code finds on the page, else a question; refrozen as the next
version. What remains goes to test 1 as before.

Fail early (extract.md, "The route end to end"): test 1 misses stop the run before the house, a refused house stops
it before the draft; each stop writes its reasons as questions to OUT/route.stopped.json and the live page's trace.
`--accept-test1 FILE` (a person's choice, each miss named with a reason) is the only way past a test 1 miss.
`--older` runs the older tail instead (whole house, draft v5 and its review pass) for evals.live and the grill.

While it runs, OUT/progress.json says which step is running and how many sheets are done (extract/progress.py).

    python -m extract.route JOB_PDF_DIR --out OUT_DIR --run RUN_DIR --job F-0xx [--accept-test1 FILE] [--fix-turn]

Exit codes: 0 review file written; 1 a step failed; 2 house refused; 3 a model answer still wrong after its fixes;
4 key set refused by test 1; 5 key set not frozen (its checks failed); 6 the draft's key check failed; 7 review file
refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from extract import progress

POLL_S = 5
DRAFT_PROMPT = Path(__file__).with_name("prompts") / "draft.v13.md"
TRANSCRIBE_JOBS = 12        # sessions at once: 12 concurrent sessions finished in 76 s, no errors (was 3)


def transcribe_refs(entries: list[dict]) -> list[str]:
    return [e["ref"] for e in entries if e.get("drawing") and str(e.get("takeoff")).lower() in ("yes", "maybe")]


def symbol_refs(entries: list[dict], out: Path | None = None) -> list[str]:
    """Every services sheet (extract.symbol_sheets.pick, W1.91): no limit, so none is cut silently."""
    from extract import symbol_sheets
    return [p["ref"] for p in symbol_sheets.pick(entries, out)["picked"]]


def symbol_sheet_problems(out: Path, entries: list[dict], log: Path) -> list[str]:
    """Pick the services sheets, save OUT/symbol_sheets.json, and show each problem in route.log and on the live
    page (W1.91: never silent). Returns the problems."""
    from extract import symbol_sheets, trace
    res = symbol_sheets.pick(entries, out)
    symbol_sheets.save(out, res)
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"# symbols: {len(res['picked'])} services sheets picked: "
                f"{', '.join(p['ref'] for p in res['picked']) or 'none'}\n")
        for q in res["problems"]:
            f.write(f"# symbols problem: {q}\n")
    t = trace.folder()
    if t and res["problems"]:
        trace.event(t, trace.STATION["symbols"], trace.SPAN["symbols"][0], f"Services sheets: {len(res['problems'])} question"
                    f"{'' if len(res['problems']) == 1 else 's'}", questions=res["problems"])
    return res["problems"]


def spec_pages_unsent(out: Path) -> bool:
    from extract.keyset_specs import unsent_pages
    return bool(unsent_pages(out))


def _run(name: str, args: list[str], log: Path, out: Path, job: str, total: int | None = None) -> int:
    """One step as its own process (`python -m args...`), its output in route.log; returns its exit code."""
    progress.update(out, job, name, "running", total)
    t0 = time.monotonic()
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(args)}\n# start {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.flush()
        p = subprocess.Popen([sys.executable, "-m", *args], stdout=f, stderr=subprocess.STDOUT,
                             cwd=Path(__file__).resolve().parents[1])
        while True:
            try:
                p.wait(timeout=POLL_S)
                break
            except subprocess.TimeoutExpired:
                progress.update(out, job)          # live counts while the step runs
        f.write(f"# end {name}: exit {p.returncode}, {time.monotonic() - t0:.0f} s\n")
    progress.update(out, job, name, "failed" if p.returncode else "done")
    return p.returncode


def _step(name: str, args: list[str], log: Path, out: Path, job: str, total: int | None = None) -> None:
    code = _run(name, args, log, out, job, total)
    if code:
        raise SystemExit(f"{args[0]} failed (exit {code}); see {log}")


def scan(a: argparse.Namespace, log: Path) -> tuple[list[dict], list[str]]:
    """Pages to outlines: the drawings read once. Returns the scrapbook entries and the transcribed refs."""
    o, j = str(a.out), str(a.job_dir)
    if not (a.out / "pages.json").exists():
        _step("pages", ["extract.pages", j, "--out", o, "--render"], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "pages", "done")
    if not (a.out / "scrapbook.json").exists():
        _step("scrapbook", ["extract.scrapbook", o, j], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "scrapbook", "done")
    entries = json.loads((a.out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    refs = transcribe_refs(entries)
    todo = [r for r in refs if not progress.is_done(a.out / "transcripts" / f"{r}.md")]   # failed or empty: again
    if todo:
        _step("transcribe", ["extract.transcribe", o, "--jobs", str(TRANSCRIBE_JOBS), "--refs", *todo], log, a.out, a.job,
              total=len(refs))
    else:
        progress.update(a.out, a.job, "transcribe", "done", total=len(refs))
    if not (a.out / "specs.json").exists():
        _step("specs", ["extract.specs", o, j], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "specs", "done")
    if spec_pages_unsent(a.out):          # W1.45: spec documents read whole, before any key set (E58)
        _step("specs", ["extract.keyset_specs", o, j, "--job", a.job, "--digest-only"], log, a.out, a.job)
    symbol_sheet_problems(a.out, entries, log)
    sym = [r for r in symbol_refs(entries, a.out) if not (a.out / "symbols" / f"{r}.json").exists()]
    if sym:
        _step("symbols", ["extract.symbols", o, "--job-dir", j, "--refs", *sym], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "symbols", "done")
    plans = [e["ref"] for e in entries if e["ref"] in set(refs) and e.get("kind") == "plan"]
    rs = [r for r in plans if not (a.out / "roomsizes" / f"{r}.json").exists()]
    if rs:
        _step("roomsizes", ["extract.roomsize", o, "--refs", *rs], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "roomsizes", "done")
    fp = [r for r in plans if not (a.out / "footprints" / f"{r}.json").exists()]
    if fp:
        _step("footprints", ["extract.footprint", o, "--refs", *fp], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "footprints", "done")
    return entries, refs


def older_tail(a: argparse.Namespace, log: Path) -> int:
    """The older route's end (whole house, draft v5 and its review pass): kept for evals.live and the grill, which
    read OUT/house.json and OUT/draft.json (parking lot P173)."""
    o = str(a.out)
    if not (a.out / "house.json").exists():
        _step("house", ["extract.house", o], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "house", "done")
    _step("draft", ["extract.draft", o, "--run", str(a.run), "--job", a.job, "--review"], log, a.out, a.job)
    (a.run / a.job).mkdir(parents=True, exist_ok=True)
    (a.run / a.job / "draft.json").write_bytes((a.out / "draft.json").read_bytes())
    return 0


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def draft_is_current(draft: Path, house: Path) -> bool:
    """A draft v13 already made from this very house (its sha256) whose key check passed: no need to draft again."""
    if not draft.exists():
        return False
    try:
        d = json.loads(draft.read_text(encoding="utf-8"))
    except ValueError:
        return False
    return (d.get("inputs") or {}).get("house_sha256") == _sha(house) and bool((d.get("key_check") or {}).get("ok"))


def house_route(a: argparse.Namespace, log: Path) -> int:
    """Key set -> test 1 -> house v8 -> draft v13 -> review file (W1.50). Each stage skipped when its valid output
    is there; each refusal stops the run with its reasons as questions (extract.route_stops). Returns the exit code."""
    from extract import fillcheck, house8, keyset, route_stops
    o, job = str(a.out), a.job
    dic = json.loads(keyset.DICTIONARY.read_text(encoding="utf-8"))
    ks = keyset.run_folder(a.out, dic, a.keyset_prompt) / "keyset.json"
    if not ks.exists():
        code = _run("keyset", ["extract.keyset", o, "--job", job, "--prompt", str(a.keyset_prompt)], log, a.out, job)
        if code or not ks.exists():
            why = code if code == route_stops.MODEL_ANSWER else route_stops.KEYSET_FAILED
            return route_stops.stop(a.out, "keyset", why, route_stops.keyset_questions(ks.parent), job)
    else:
        progress.update(a.out, job, "keyset", "done")
    if a.fix_turn:                    # W1.75, opt-in: test 1 misses back to the model once, then refrozen
        code = _run("keyset", ["extract.keyset_fix", o, "--job", job, "--keyset", str(ks)], log, a.out, job)
        if code:                         # the turn failed (no answer, a broken one): test 1 below decides, as before
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"# fix turn failed (exit {code}): the inventory goes to test 1 as it was\n")
    folder = house8.run_folder(a.out, ks)
    progress.update(a.out, job, "test1", "running")
    t1 = house8.test1_gate(a.out, ks, dic, a.accept_test1, folder)          # plain code, before any model call
    progress.update(a.out, job, "test1", "done" if t1["passes"] else "failed")
    if not t1["passes"]:
        return route_stops.stop(a.out, "test1", fillcheck.REFUSED, route_stops.test1_questions(t1), job)
    house = folder / "house.json"
    if not house.exists():
        more = ["--accept-test1", str(a.accept_test1)] if a.accept_test1 else []
        code = _run("house", ["extract.house8", o, "--keyset", str(ks), *more], log, a.out, job)
        if code or not house.exists():
            failed = folder / "house.failed.json"
            return route_stops.stop(a.out, "house", code or 1, route_stops.house_questions(failed), job)
    else:
        progress.update(a.out, job, "house", "done")
    draft = a.out / "draft13" / "draft.json"
    if not draft_is_current(draft, house):
        code = _run("draft", ["extract.draft", o, "--run", str(a.run), "--job", job, "--prompt", str(DRAFT_PROMPT),
                              "--keyset", str(ks), "--house", str(house)], log, a.out, job)
        if code or not draft_is_current(draft, house):
            return route_stops.stop(a.out, "draft", route_stops.DRAFT_FAILED, route_stops.draft_questions(draft), job)
    else:
        progress.update(a.out, job, "draft", "done")
    review = a.out / "review" / "review.v1.json"
    if review.exists() and review.stat().st_mtime < draft.stat().st_mtime:
        return route_stops.stop(a.out, "review", route_stops.REVIEW_FAILED, [
            f"{review} is older than the draft: a review file is never overwritten. Move it away to make a new "
            "one from this draft."], job)
    if not review.exists():
        code = _run("review", ["extract.review_file", o, "--job", job], log, a.out, job)
        if code or not review.exists():
            return route_stops.stop(a.out, "review", route_stops.REVIEW_FAILED, [
                f"The review file failed its check; see {log}."], job)
    else:
        progress.update(a.out, job, "review", "done")
    route_stops.clear(a.out)
    return 0


def main(argv: list[str] | None = None) -> int:
    from extract import keyset
    ap = argparse.ArgumentParser(prog="python -m extract.route", description=__doc__.split("\n")[0])
    ap.add_argument("job_dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--keyset-prompt", type=Path, default=keyset.PROMPT,
                    help="the key set prompt version file (default: extract.keyset's default)")
    ap.add_argument("--accept-test1", type=Path, help="go on past these test 1 misses: a JSON file {reason, misses} "
                    "a person wrote, each miss word for word (W1.44); any other miss still stops the run")
    ap.add_argument("--fix-turn", action="store_true", help="W1.75: after the inventory freeze, test 1 misses go "
                    "back to the model once (extract.keyset_fix); code checks each answer's page evidence, refreezes "
                    "and test 1 runs again. Opt-in until a real run on F-007 and F-012 shows the stage score up")
    ap.add_argument("--older", action="store_true", help="the older tail: whole house, draft v5 and its review pass "
                    "(evals.live and the grill read its OUT/house.json and OUT/draft.json)")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    log = a.out / "route.log"
    progress.update(a.out, a.job)
    entries, refs = scan(a, log)
    code = older_tail(a, log) if a.older else house_route(a, log)
    print(f"{a.job}: {len(refs)} sheets transcribed, {len(symbol_refs(entries))} symbol sheets; "
          f"{'done' if code == 0 else f'stopped (exit {code}), see {a.out / 'route.stopped.json'}'}; log {log}")
    return code


if __name__ == "__main__":
    sys.exit(main())
