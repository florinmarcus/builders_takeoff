"""One headless Claude call with no tools, and the first JSON object in its answer. Shared by the steps of ADR 0028
that only read text (specs, house, draft)."""
from __future__ import annotations

import json
import shutil
import subprocess
import time


def claude_call(model: str, budget: float, timeout: float):
    """call(prompt) -> (answer text, cost in dollars, seconds)."""
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def call(prompt: str) -> tuple[str, float, float]:
        t0 = time.monotonic()
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        except subprocess.TimeoutExpired:
            return "", 0.0, time.monotonic() - t0
        try:
            o = json.loads(p.stdout)
        except json.JSONDecodeError:
            return "", 0.0, time.monotonic() - t0
        return str(o.get("result") or ""), float(o.get("total_cost_usd") or 0.0), time.monotonic() - t0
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
