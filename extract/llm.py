"""One headless Claude call with no tools, and the first JSON object in its answer. Shared by the steps of ADR 0028
that only read text (specs, house, draft)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from extract import slots

def answer_key(model: str, prompt: str) -> str:
    """The input hash an answer is kept under: the model and the prompt, word for word."""
    return hashlib.sha256(f"{model}\n{prompt}".encode("utf-8")).hexdigest()


def cached(call, model: str, folder: str | Path | None = None):
    """call, wrapped: an answer already given for the same model and prompt is read back instead of asked again.
    Off unless a folder is given (`--cache DIR` on extract.draft, `cache=` here): never by an
    environment variable, so steps that ask the same prompt on purpose (judge votes, dictionary runs) stay apart.
    Never for a rung's repeat runs (two drafts a side measure the model's own noise, ADR 0036): one cache folder
    would make the second run a copy of the first. Empty answers (a stall, a failed call) are not kept. A hit
    returns the stored text, cost and seconds, so outputs are the same bytes as the first run's."""
    if not folder:
        return call
    root = Path(folder)

    def wrapped(prompt: str) -> tuple[str, float, float]:
        k = answer_key(model, prompt)
        p = root / k[:2] / f"{k}.json"
        if p.exists():
            o = json.loads(p.read_text(encoding="utf-8"))
            print(f"answer cache: hit {k[:12]}", file=sys.stderr)
            return o["text"], o["cost_usd"], o["seconds"]
        text, cost, secs = call(prompt)
        if text:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps({"model": model, "text": text, "cost_usd": cost, "seconds": secs}),
                           encoding="utf-8")
            os.replace(tmp, p)
        return text, cost, secs
    return wrapped


def claude_call(model: str, budget: float, timeout: float, cache: str | Path | None = None):
    """call(prompt) -> (answer text, cost in dollars, seconds). With a cache folder, an answer
    given before for the same model and prompt is read back, not asked again (`cached`)."""
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def call(prompt: str) -> tuple[str, float, float]:
        t0 = time.monotonic()
        try:
            p = slots.run(cmd, prompt, timeout)
        except subprocess.TimeoutExpired:
            return "", 0.0, time.monotonic() - t0
        try:
            o = json.loads(p.stdout)
        except json.JSONDecodeError:
            return "", 0.0, time.monotonic() - t0
        return str(o.get("result") or ""), float(o.get("total_cost_usd") or 0.0), time.monotonic() - t0
    return cached(call, model, cache)


class ClaudeModel:
    """The model for typed tasks (ADR 0064, extract.tasks): `ask` starts a new headless session, `fix` resumes that
    same session with the errors. Kept on disk so a fix can resume it; never used for a second task. Every turn goes
    through slots.run (the call limit and rate-limit waits). `store`: the opt-in answer cache (`--cache DIR`)."""

    def __init__(self, model: str, budget: float, timeout: float, cache: str | Path | None = None):
        from extract.tasks import DirStore
        exe = shutil.which("claude")
        if not exe:
            raise SystemExit("claude CLI not found")
        self.model, self.timeout = model, timeout
        self.cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
                    "--max-budget-usd", f"{budget:.2f}"]
        self.store = DirStore(cache, model) if cache else None

    def _turn(self, cmd: list[str], text: str, prompt: str):
        from extract.tasks import Reply
        t0 = time.monotonic()
        try:
            p = slots.run(cmd, text, self.timeout)
        except subprocess.TimeoutExpired:
            return Reply("", 0.0, time.monotonic() - t0, None, prompt)
        try:
            o = json.loads(p.stdout)
        except json.JSONDecodeError:
            return Reply("", 0.0, time.monotonic() - t0, None, prompt)
        if o.get("is_error"):
            return Reply("", float(o.get("total_cost_usd") or 0.0), time.monotonic() - t0, o.get("session_id"),
                         prompt)
        return Reply(str(o.get("result") or ""), float(o.get("total_cost_usd") or 0.0), time.monotonic() - t0,
                     o.get("session_id"), prompt)

    def ask(self, prompt: str):
        return self._turn(self.cmd, prompt, prompt)

    def fix(self, reply, message: str):
        if not reply.session:
            from extract.tasks import Reply
            return Reply("", 0.0, 0.0, None, reply.prompt)       # no session to resume: run_task raises
        return self._turn(self.cmd + ["--resume", reply.session], message, reply.prompt)


def claude_model(model: str, budget: float, timeout: float, cache: str | Path | None = None) -> ClaudeModel:
    """The Model typed tasks use (extract.tasks.run_task); a seam the tech golden replay swaps."""
    return ClaudeModel(model, budget, timeout, cache)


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
