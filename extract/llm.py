"""One headless Claude call with no tools, and the first JSON object in its answer. Shared by the steps of ADR 0028
that only read text (specs, house, draft).

Every call is its own stateless `claude -p` process (`--no-session-persistence`). Calls run in parallel threads go
through ONE shared limit per process (`BT_LLM_JOBS`, default 8), and a rate-limit or overload answer is tried again
after a growing wait (5, 10, 20, 40 s). A usage limit is not tried again: the stage fails and says so.

    BT_LLM_JOBS=8           calls at once, per process
    BT_LLM_CACHE=DIR        optional: answers remembered by the sha256 of model and prompt (a rerun reuses them)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

JOBS = int(os.environ.get("BT_LLM_JOBS") or 8)
LIMIT = threading.BoundedSemaphore(JOBS)
BACKOFF = (5, 10, 20, 40)              # seconds before each new try after a rate-limit answer
RATE_LIMITED = re.compile(r"\b(429|529|rate.?limit|overloaded|too many requests)\b", re.I)


def rate_limited(stdout: str, stderr: str = "") -> bool:
    """A rate-limit or overload answer (try again), never a usage limit (wait for the user)."""
    text = f"{stdout}\n{stderr}"
    if re.search(r"usage limit", text, re.I):
        return False
    try:
        o = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        o = None
    if isinstance(o, dict) and not o.get("is_error") and str(o.get("result") or "").strip():
        return False
    return bool(RATE_LIMITED.search(text))


def cache_key(model: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\0{prompt}".encode("utf-8")).hexdigest()


def claude_call(model: str, budget: float, timeout: float, run=None, sleep=time.sleep):
    """call(prompt) -> (answer text, cost in dollars, seconds). `run` and `sleep` are for tests."""
    exe = shutil.which("claude") if run is None else "claude"
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]
    run = run or (lambda prompt: subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                                timeout=timeout))
    cache = Path(os.environ["BT_LLM_CACHE"]) if os.environ.get("BT_LLM_CACHE") else None

    def once(prompt: str) -> tuple[str, float, bool]:
        with LIMIT:
            try:
                p = run(prompt)
            except subprocess.TimeoutExpired:
                return "", 0.0, False
        if rate_limited(p.stdout or "", p.stderr or ""):
            return "", 0.0, True
        try:
            o = json.loads(p.stdout)
        except (json.JSONDecodeError, TypeError):
            return "", 0.0, False
        if not isinstance(o, dict) or o.get("is_error"):     # an error text is never an answer (a usage limit)
            return "", 0.0, False
        return str(o.get("result") or ""), float(o.get("total_cost_usd") or 0.0), False

    def call(prompt: str) -> tuple[str, float, float]:
        t0 = time.monotonic()
        f = cache / f"{cache_key(model, prompt)}.txt" if cache else None
        if f is not None and f.exists():
            return f.read_text(encoding="utf-8"), 0.0, time.monotonic() - t0
        text, cost, again = once(prompt)
        for wait in BACKOFF:
            if not again:
                break
            sleep(wait)
            text, cost, again = once(prompt)
        if f is not None and text.strip():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        return text, cost, time.monotonic() - t0
    return call


def first_json(text: str):
    """The first JSON object in a text (a fenced block or bare), or None."""
    i = text.find("{")
    while i >= 0:
        try:
            obj, _ = json.JSONDecoder().raw_decode(text[i:])
            return obj
        except json.JSONDecodeError:
            i = text.find("{", i + 1)
    return None
