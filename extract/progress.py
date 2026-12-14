"""Live progress of one job's route, for a dashboard (plugin or local page). Writes OUT/progress.json.

Everything is read from the files the steps already write, so the step code is unchanged: the route calls
update() when a step starts and ends, and while a step runs (about every 5 s). progress.json is replaced
atomically, so a reader never sees half a file.

    {"schema": "progress.v1", "job": "F-010", "updated": "...", "current": "transcribe",
     "steps": {"pages": "done", "transcribe": "running", ...},            # waiting | running | done | failed
     "transcribe": {"total": 120, "done": 37, "errors": 1, "cost_usd": 8.42, "seconds_sum": 2310.5}}
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from extract import trace

FILE = "progress.json"
STEPS = ("pages", "scrapbook", "transcribe", "specs", "symbols", "keyset", "test1", "house", "draft", "review")
FIELD = re.compile(r"^(cost_usd|seconds|error): (.+)$", re.M)


def _meta(path: Path) -> dict:
    """The front matter of one transcript: cost_usd, seconds, error (read from the first lines only)."""
    with open(path, encoding="utf-8") as f:
        head = f.read(2000)
    end = head.find("\n---\n", 4)
    found = dict(FIELD.findall(head[:end] if end > 0 else head))
    try:
        return {"cost_usd": float(json.loads(found.get("cost_usd", "0"))),
                "seconds": float(json.loads(found.get("seconds", "0"))),
                "error": bool(json.loads(found.get("error", "false")))}
    except (ValueError, json.JSONDecodeError):
        return {"cost_usd": 0.0, "seconds": 0.0, "error": True}


def is_done(path: Path) -> bool:
    """A transcript that can be used: the file exists, is not flagged ERROR, and has text after its front matter.
    An empty answer with no error flag is not done (P185 in F-005 was one): the route transcribes it again."""
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    if _meta(path)["error"]:
        return False
    return bool(text.split("\n---\n", 1)[-1].strip()) if "\n---\n" in text else False


def transcripts(out: Path) -> dict:
    files = sorted((out / "transcripts").glob("*.md")) if (out / "transcripts").exists() else []
    metas = [_meta(p) for p in files]
    return {"done": len(metas), "errors": sum(m["error"] for m in metas),
            "cost_usd": round(sum(m["cost_usd"] for m in metas), 2),
            "seconds_sum": round(sum(m["seconds"] for m in metas), 1)}


def update(out: Path, job: str, step: str | None = None, state: str | None = None,
           total: int | None = None) -> None:
    """Record a step's state (and its total, for transcribe), refresh the counts, and write progress.json."""
    f = out / FILE
    cur = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    cur.setdefault("schema", "progress.v1")
    cur["job"] = job
    cur.setdefault("steps", {s: "waiting" for s in STEPS})
    if step:
        cur["steps"][step] = state
        cur["current"] = step if state == "running" else cur.get("current")
    if total is not None and step:
        cur.setdefault("totals", {})[step] = total
    cur["transcribe"] = transcripts(out) | {"total": cur.get("totals", {}).get("transcribe")}
    cur["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, f)
    trace.on_progress(out, cur, step)          # the live page's words, when BT_TRACE is set (ADR 0046)
