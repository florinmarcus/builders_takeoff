"""Step 3 of ADR 0028: one transcription per drawing page.

A headless claude -p runs in the page's folder (overview + tiles), with the Read tool only: no writing, no web, no
connectors. Its answer (markdown with fixed headings and one json block) is saved by code as
`transcripts/<ref>.md`, behind a front matter that code writes: ref, file, page, sha256, prompt sha256, model, cost,
seconds. The text layer is NOT given (v1): it is the answer key for the recall check.

    python -m extract.transcribe OUT_DIR [--refs P334 P330] [--model opus] [--budget 3] [--jobs 3] [--prompt transcribe.v4.md]

The default prompt stays v3 (the route); --prompt tries another released version, e.g. v4 (walls by key fill).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROMPT = Path(__file__).with_name("prompts") / "transcribe.v3.md"
FOLDER = "transcripts"


def prompt_text() -> str:
    return PROMPT.read_text(encoding="utf-8")


def prompt_sha() -> str:
    return hashlib.sha256(PROMPT.read_bytes()).hexdigest()


def command(claude: str, model: str | None, budget: float) -> list[str]:
    cmd = [claude, "-p", "--tools", "Read", "--allowedTools", "Read", "--strict-mcp-config",
           "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]
    return cmd + (["--model", model] if model else [])


def front_matter(meta: dict) -> str:
    return "---\n" + "".join(f"{k}: {json.dumps(v)}\n" for k, v in meta.items()) + "---\n\n"


def transcribe_page(out: Path, page: dict, run, model: str | None) -> dict:
    """run(cmd_cwd, prompt) -> (stdout, seconds). Writes transcripts/<ref>.md; returns its meta."""
    folder = out / "pages" / page["ref"]
    cost, seconds = 0.0, 0.0
    for _ in range(2):      # an empty answer with no error flag is a silent failure (P185, F-005): ask once more
        text, secs = run(folder, prompt_text())
        seconds += secs
        try:
            res = json.loads(text)
        except json.JSONDecodeError:
            res = {"result": "", "is_error": True}
        cost += float(res.get("total_cost_usd") or 0.0)
        if res.get("is_error") or str(res.get("result") or "").strip():
            break
    empty = not str(res.get("result") or "").strip()
    meta = {"schema": "transcript.v1", "ref": page["ref"], "file": page["file"], "page": page["page"],
            "sha256": page["sha256"], "prompt": PROMPT.name, "prompt_sha256": prompt_sha(), "model": model or "default",
            "cost_usd": round(cost, 4), "seconds": round(seconds, 1),
            "tiles": len(page.get("render", {}).get("tiles", [])),
            "error": bool(res.get("is_error")) or empty}
    (out / FOLDER).mkdir(exist_ok=True)
    (out / FOLDER / f"{page['ref']}.md").write_text(front_matter(meta) + str(res.get("result") or ""),
                                                    encoding="utf-8")
    return meta


def kept(out: Path, page: dict, model: str | None) -> dict | None:
    """The transcript already written for this page from the same input (page hash, tiles, prompt hash, model),
    with no error: its meta; else None. `--keep-same` skips such a page: a rerun asks no model for it (W1.34).
    Off by default: a fresh read of an unchanged page is how its noise is measured."""
    p = out / FOLDER / f"{page['ref']}.md"
    if not p.exists():
        return None
    from extract.validate import split
    meta, _ = split(p.read_text(encoding="utf-8"))
    same = (meta.get("sha256") == page["sha256"] and meta.get("prompt_sha256") == prompt_sha()
            and meta.get("model") == (model or "default") and meta.get("tiles") == len(page.get("render", {}).get("tiles", []))
            and meta.get("error") is False)
    return meta if same else None


def claude_runner(model: str | None, budget: float, timeout: float):
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = command(exe, model, budget)

    def run(cwd: Path, prompt: str) -> tuple[str, float]:
        t0 = time.monotonic()
        try:
            p = subprocess.run(cmd, cwd=cwd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               timeout=timeout)
        except subprocess.TimeoutExpired:      # one slow sheet must not stop a 500-sheet job: logged as ERROR
            return "", time.monotonic() - t0
        return p.stdout, time.monotonic() - t0
    return run


def drawing_pages(out: Path, refs: list[str] | None = None) -> list[dict]:
    pages = json.loads((out / "pages.json").read_text())["pages"]
    ps = [p for p in pages if p.get("drawing") and p.get("render")]
    return [p for p in ps if p["ref"] in refs] if refs else ps


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.transcribe", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path, help="the folder extract.pages wrote")
    ap.add_argument("--refs", nargs="*")
    ap.add_argument("--model")
    ap.add_argument("--budget", type=float, default=3.0, help="dollar cap per page")
    ap.add_argument("--timeout", type=float, default=1200)
    ap.add_argument("--jobs", type=int, default=3, help="pages read at once")
    ap.add_argument("--keep-same", action="store_true",
                    help="skip a page whose transcript was read from the same page, prompt and model, with no error")
    ap.add_argument("--prompt", type=Path, help="another transcribe prompt version (transcribe.v4.md: walls by key fill)")
    a = ap.parse_args(argv)
    if a.prompt:
        global PROMPT
        PROMPT = a.prompt if a.prompt.is_absolute() or a.prompt.exists() else PROMPT.with_name(a.prompt.name)
    run = claude_runner(a.model, a.budget, a.timeout)
    ps = drawing_pages(a.out, a.refs)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        def one(p):
            m = kept(a.out, p, a.model) if a.keep_same else None
            return (m, True) if m else (transcribe_page(a.out, p, run, a.model), False)
        for m, old in ex.map(one, ps):
            if old:
                print(f"{m['ref']}: kept (same page, prompt and model)")
                continue
            print(f"{m['ref']}: ${m['cost_usd']:.2f}, {m['seconds']:.0f} s{', ERROR' if m['error'] else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
