"""The job's trace for the live page (ADR 0045, 0046, 0047): one JSON line per event in TRACE/trace.jsonl.

    {"t": "...", "station": "read", "pct": 22, "say": "Read drawing 3 of 7", "eta_s": 240}
    {"t": "...", "station": "grill", "pct": 74, "state": "waiting", "say": "...", "q": {"n": 1, "text": "...", ...}}

Plain code, no model. The route turns on tracing with the environment variable BT_TRACE (a folder): progress.update
calls on_progress(), which says what changed in words. The clarifying questions write their own events and wait for
the customer's answer in TRACE/answers.jsonl (one line per answer: {"t", "q", "text"}), written by the live page.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

FILE, ANSWERS = "trace.jsonl", "answers.jsonl"
STATION = {"pages": "read", "scrapbook": "read", "transcribe": "read", "specs": "rooms", "symbols": "rooms",
           "roomsizes": "rooms", "footprints": "rooms", "keyset": "house", "test1": "house", "house": "house",
           "draft": "draft", "review": "draft"}
SPAN = {"pages": (0, 3), "scrapbook": (3, 5), "transcribe": (5, 30), "specs": (30, 34), "symbols": (34, 40),
        "roomsizes": (40, 47), "footprints": (47, 52), "keyset": (52, 56), "test1": (56, 57), "house": (57, 64),
        "draft": (64, 68), "review": (68, 70)}
QUESTIONS_AT = 70                      # the percent where the clarifying questions start


def folder() -> Path | None:
    d = os.environ.get("BT_TRACE")
    return Path(d) if d else None


def events(trace: Path) -> list[dict]:
    f = trace / FILE
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def event(trace: Path, station: str, pct: int, say: str, **kw) -> dict:
    """Append one event. Time left is worked out from the time so far, up to the clarifying questions."""
    trace.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone()
    old = events(trace)
    e = {"t": now.isoformat(timespec="seconds"), "station": station, "pct": int(pct), "say": say} | kw
    if old and "eta_s" not in kw and 5 <= pct < QUESTIONS_AT and not kw.get("state"):
        gone = (now - datetime.fromisoformat(old[0]["t"])).total_seconds()
        e["eta_s"] = round(gone * (QUESTIONS_AT - pct) / pct)
    with open(trace / FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(e) + "\n")
    return e


def _newest(out: Path, *patterns: str) -> Path:
    """The newest file matching any pattern under OUT (the older route writes OUT/house.json, the house route
    OUT/house8/<run>/house.json)."""
    files = [f for pat in patterns for f in Path(out).glob(pat)]
    if not files:
        raise OSError(f"none of {patterns} in {out}")
    return max(files, key=lambda f: f.stat().st_mtime)


def _said(out: Path, step: str) -> str:
    """Words for a finished step, from the files it wrote."""
    try:
        if step == "pages":
            n = len(json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"])
            return f"Opened the drawings: {n} pages"
        if step == "transcribe":
            return f"Read all {len(list((out / 'transcripts').glob('*.md')))} drawings"
        if step == "scrapbook":
            return "Sorted the pages: plans, sections, elevations"
        if step == "specs":
            return "Read the notes and specifications"
        if step == "symbols":
            return "Counted the symbols: doors, windows, sockets"
        if step == "roomsizes":
            rooms = []
            for f in sorted((out / "roomsizes").glob("*.json")):
                rooms += [r["name"].title() for r in json.loads(f.read_text(encoding="utf-8")).get("rooms") or []
                          if r.get("status") in ("used", "presumed")]
            return f"Found {len(rooms)} rooms: " + ", ".join(rooms[:6]) + ("…" if len(rooms) > 6 else "")
        if step == "footprints":
            return "Measured the building outlines"
        if step == "keyset":
            ks = json.loads(_newest(out, "keyset/*/keyset.json").read_text(encoding="utf-8"))
            n = sum(e.get("outcome") == "listed" for e in ks.get("entries") or [])
            return f"Listed the work the drawings show: {n} items"
        if step == "test1":
            return "Checked the list of work against every drawing"
        if step == "house":
            h = json.loads(_newest(out, "house.json", "house8/*/house.json").read_text(encoding="utf-8"))
            q = {x["id"]: x for x in h.get("quantities") or []}
            gia = [f"{s} {round(q[i]['value'])} m2" for s, i in (("Ground floor", "gf_gia"), ("First floor", "ff_gia"),
                                                                  ("Second floor", "sf_gia")) if i in q]
            return "Building model done: " + (", ".join(gia) or f"{len(q)} figures")
        if step == "draft":
            n = len(json.loads(_newest(out, "draft.json", "draft13/draft.json").read_text(encoding="utf-8"))["lines"])
            return f"Draft take-off: {n} lines"
        if step == "review":
            r = json.loads((out / "review" / "review.v1.json").read_text(encoding="utf-8"))
            n = sum(len(s.get("lines") or []) for s in r.get("sections") or [])
            return f"Review file ready: {n} lines to check"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return f"{step.title()} done"


def title(out: Path, ref: str) -> str:
    """A drawing's name from its file, without the drawing number: "2619-WD2100P1 Plot 2 Foundation Plan.pdf"
    gives "Plot 2 Foundation Plan"."""
    try:
        for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]:
            if p.get("ref") == ref:
                words = Path(p["file"]).stem.split()
                name = " ".join(words[1:] if len(words) > 1 and any(c.isdigit() for c in words[0]) else words)
                return name + (f", page {p['page']}" if (p.get("page") or 1) > 1 else "")
    except (OSError, ValueError, KeyError):
        pass
    return ref


def _newest_title(out: Path) -> str:
    files = sorted((out / "transcripts").glob("*.md"), key=lambda f: f.stat().st_mtime)
    return title(out, files[-1].stem) if files else ""


COST = re.compile(r"\$\d+(\.\d+)?,?\s*|\b\d+(\.\d+)? ?s\b,?\s*")
REF = re.compile(r"^(P\d{3}):\s*")


def plain(out: Path, line: str) -> str:
    """A step's log line in plain words: the sheet's name for its ref, no costs or seconds, no brackets."""
    line = COST.sub("", line.strip()).strip(" ,;")
    m = REF.match(line)
    if m:
        rest = line[m.end():].strip(" ,;")
        line = f"{title(out, m.group(1))}: {rest}" if rest else f"{title(out, m.group(1))}: done"
    line = re.sub(r"[{}\[\]']", "", line)
    line = re.sub(r"\s*,\s*;", ";", line).replace("totals ", "")
    return line[:160]


def _log_news(out: Path, seen: int) -> tuple[list[str], int]:
    """New result lines the running step printed to route.log since `seen` (its byte size then)."""
    f = out / "route.log"
    if not f.exists():
        return [], seen
    size = f.stat().st_size
    if size <= seen:
        return [], size
    with open(f, encoding="utf-8", errors="replace") as fh:
        fh.seek(seen)
        text = fh.read()
    keep = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith(("$", " ", "Traceback"))
            and "Error" not in ln and not ln.startswith(("0 items", "warning"))]
    return keep, size


_last: dict = {}
_seen: dict = {}


def on_progress(out: Path, cur: dict, step: str | None = None) -> None:
    """Called by progress.update: one event when a step starts, ends, or reads one more drawing."""
    trace = folder()
    if not trace:
        return
    step = step or cur.get("current")
    if not step or step not in STATION:
        return
    state = (cur.get("steps") or {}).get(step)
    lo, hi = SPAN[step]
    if step == "transcribe" and state == "running":
        t = cur.get("transcribe") or {}
        n, total = t.get("done") or 0, t.get("total") or 0
        key = ("transcribe", n)
        name = _newest_title(out) if n else ""
        say = (f"Read drawing {n} of {total}" + (f": {name}" if name else "")) if total and n else "Reading the drawings"
        pct = lo + round((hi - lo) * n / total) if total else lo
    elif state == "running" and _last.get(str(trace), (None,))[0] in (step, step + "+"):
        news, _seen[str(trace)] = _log_news(out, _seen.get(str(trace), 0))
        for k, ln in enumerate(news):
            event(trace, STATION[step], lo + 1, plain(out, ln))
        if news:
            _last[str(trace)] = (step + "+", len(news))
        return
    elif state == "running":
        _seen[str(trace)] = (out / "route.log").stat().st_size if (out / "route.log").exists() else 0
        key, say, pct = (step, "running"), {"pages": "Opening the drawings", "house": "Building the model: storeys, walls, roof",
                                            "draft": "Writing the draft take-off", "specs": "Reading the notes and specifications",
                                            "symbols": "Counting the symbols on the drawings",
                                            "roomsizes": "Measuring each room on the plans",
                                            "footprints": "Measuring the building outlines",
                                            "keyset": "Listing the work the drawings show",
                                            "test1": "Checking the list of work against every drawing",
                                            "review": "Writing the review file",
                                            "scrapbook": "Sorting the pages: plans, sections, elevations"}.get(step, ""), lo
    elif state == "done":
        key, say, pct = (step, "done"), _said(out, step), hi
    elif state == "failed":
        key, say, pct = (step, "failed"), f"Stopped: the {step} step failed", lo
    else:
        return
    if not say or _last.get(str(trace)) == key:
        return
    _last[str(trace)] = key
    event(trace, STATION[step], pct, say, **({"state": "failed"} if state == "failed" else {}))


def answer_problems(a) -> list[str]:
    """The rule for one answers.jsonl line, as the live page writes it (ADR 0071): {"t": time, "q": question number,
    a whole number from 1, "text": the customer's words, not empty}. Empty list: the line is good."""
    if not isinstance(a, dict):
        return ["not a JSON object"]
    out = []
    if not isinstance(a.get("q"), int) or isinstance(a.get("q"), bool) or a["q"] < 1:
        out.append(f"q is not a whole number from 1: {a.get('q')!r}")
    if not isinstance(a.get("text"), str) or not a["text"].strip():
        out.append("text is empty or not words")
    if not isinstance(a.get("t"), str) or not a["t"]:
        out.append("t (the time) is missing")
    return out


def wait_answer(trace: Path, n: int, poll: float = 2.0, timeout: float | None = None) -> str:
    """Wait until the live page writes an answer for question n; return its text. Fails closed: a finished line
    (ending in a newline) that breaks answer_problems stops the run with ValueError, never a silent skip; a last
    line still being written (no newline yet) is read again at the next poll."""
    start = time.time()
    while True:
        f = trace / ANSWERS
        if f.exists():
            raw = f.read_text(encoding="utf-8")
            lines = raw.split("\n")
            done = lines[:-1]                          # the part after the last newline is still being written
            for k, line in enumerate(done, 1):
                if not line.strip():
                    continue
                try:
                    a = json.loads(line)
                except json.JSONDecodeError:
                    raise ValueError(f"{f} line {k}: not JSON") from None
                bad = answer_problems(a)
                if bad:
                    raise ValueError(f"{f} line {k}: " + "; ".join(bad))
                if a["q"] == n:
                    return a["text"].strip()
        if timeout is not None and time.time() - start > timeout:
            raise TimeoutError(f"no answer to question {n}")
        time.sleep(poll)
