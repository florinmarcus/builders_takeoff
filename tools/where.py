"""Where is <topic>? (W1.12, ADR 0005 s4). Run it before reading code.

  python tools/where.py review         # flow docs, doc sections, code lines, tests, ADRs
  python tools/where.py "sync gate"    # every word must match
  python tools/where.py bim            # a contract topic (TOPICS) lists its files first, under "Start here"
  python tools/where.py bands          # a scoring topic: architecture/design/evals.md first
  python tools/where.py metrics        # what we measure for any result: architecture/design/evals-standard.md first

Reads index.json and rebuilds it first when any indexed file changed (tools/index.py). Plain code, no model.

Every query is logged, one JSON line (time, session, branch, topic, hits per section), to bt-where.log in the git
common dir (outside git, shared by all worktrees; BT_WHERE_LOG overrides). The session is CLAUDE_CODE_SESSION_ID.
The edit gate (tools/gates.py, where_problem) reads this log: a session edits nothing in the repo until it has
asked where.py once (W1.34).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index  # noqa: E402

CAP = 12
# Topics with a contract file to read first: any word of the topic that is a key here lists its files under
# "Start here", before the search results (ADR 0057, kept by ADR 0095 for the BIM-model route).
MAP, EVALS, TECH = "architecture/ARCHITECTURE.md", "architecture/design/evals.md", "architecture/design/tech-golden.md"
GOLDEN = "architecture/design/golden-set.md"
STANDARD, BLIND = "architecture/design/evals-standard.md", "architecture/results/blind-test.md"
BIM, READER = "architecture/design/bim.md", "architecture/design/bim-reader.md"
MODEL, INSIDE = "architecture/design/bim-model.md", "architecture/design/bim-model-inside.md"
JOB = "architecture/design/bim-reader-job.md"
# a part of the drawing reader, each on its own page (W1.545)
SCALE, WALLS, ROOMS, HEIGHTS, DOORS, WINDOWS = (f"architecture/design/reader-{x}.md" for x in ("scale", "walls", "rooms", "heights", "doors", "windows"))
CALLS, LOOP = "architecture/design/model-calls.md", "architecture/design/loop.md"
GATES = "architecture/design/gates.md"
TOPICS: dict[str, list[str]] = {}
for _t in ("bim", "ifc", "bim model", "ifc file", "storey", "plans", "sheets"):
    TOPICS[_t] = [BIM, READER, "decisions/0094-route-builds-a-bim-model.md"]
for _t in ("reader", "walls", "scale", "drawing", "pdf"):
    TOPICS[_t] = [READER, BIM, "architecture/design/reader-extend.md"]
TOPICS["walls"], TOPICS["scale"] = [WALLS, *TOPICS["walls"]], [SCALE, *TOPICS["scale"]]
TOPICS["heights"] = [HEIGHTS, "architecture/design/heights.md"]
for _t in ("habit", "habits", "finder", "finders", "extend"):
    TOPICS[_t] = ["architecture/design/reader-extend.md", READER, "architecture/design/testing.md"]
for _t in ("score", "scores", "bands", "judge", "pair judge", "node judge", "ledger", "compare", "rung", "mcnemar",
           "drawings only", "headline"):
    TOPICS[_t] = [EVALS, STANDARD, "decisions/0073-score-on-the-drawings-only-golden-set.md",
                  "decisions/0074-scores-are-bands.md"]
# what we measure for any result, and how a change is proved: one home, whatever word a session thinks of
for _t in ("metric", "metrics", "accuracy", "accurate", "eval", "evals", "evaluate", "evaluation", "eval standard", "evals standard", "net and gross", "over and under",
           "how we score", "how do we score", "how we measure accuracy", "what we measure", "overfitting", "overfitted", "blind test"):
    TOPICS[_t] = [STANDARD, EVALS, "decisions/0153-score-amounts-net-and-gross.md", BLIND]
for _t in ("methodology",):                     # two: how a result is scored, how a thing is measured on a drawing
    TOPICS[_t] = [STANDARD, "architecture/design/measuring.md"]
for _t in ("s3", "calibrated", "calibrated take-off", "data map", "bucket", "s3 paths"):
    TOPICS[_t] = ["architecture/design/data-map.md", "evals/s3paths.py", "requirements/handover.md"]
for _t in ("expected set", "answer key", "ideal set", "estimator team", "red team", "line check", "dictionary"):
    TOPICS[_t] = [GOLDEN, EVALS, "decisions/0085-expected-set-in-our-terms.md", "decisions/0105-answer-key-holds-firm-and-our-lines.md"]
for _t in ("plain judge",):
    TOPICS[_t] = [EVALS, "decisions/0085-expected-set-in-our-terms.md", "decisions/0073-score-on-the-drawings-only-golden-set.md",
                  "decisions/0074-scores-are-bands.md"]
for _t in ("map", "architecture", "docs", "navigation", "where"):
    TOPICS[_t] = [MAP]
for _t in ("model calls", "model call", "ai", "llm", "slots", "typed calls", "retry", "fix turns", "cache"):
    TOPICS[_t] = [CALLS, "decisions/0063-model-calls-small-stateless-parallel.md",
                  "decisions/0064-model-calls-are-typed-functions.md"]
for _t in ("tech golden", "synthetic"):
    TOPICS[_t] = [TECH, EVALS]
for _t in ("review file", "takeoff", "take-off"):
    TOPICS[_t] = ["architecture/design/review-file.md", "takeoff/review.py"]
for _t in ("validator", "always valid", "bim model validator", "add contract", "wall height", "wall heights", "storey height",
           "opening", "openings", "window", "windows"):
    TOPICS[_t] = [MODEL, INSIDE]
for _t in ("quantities", "quantity"):
    TOPICS[_t] = [MODEL, INSIDE, "bim/bimmodel/quantities.py"]
# inside the building: what the BIM model holds first, then how it is read; a door is a reading question first
for _t in ("room", "rooms", "inside wall", "inside walls", "inside wall height", "inside wall heights", "inside", "partition",
           "partitions", "lining", "linings"):
    TOPICS[_t] = [INSIDE, JOB, MODEL]
TOPICS["room"] = TOPICS["rooms"] = [ROOMS, INSIDE, MODEL]
for _t in ("door", "doors", "inside door", "inside doors", "door schedule"):
    TOPICS[_t] = [DOORS, INSIDE, "proto/w1232/README.md"]
for _t in ("scorer", "golden set", "golden", "work set", "holdout"):
    TOPICS[_t] = [EVALS, GOLDEN, "decisions/0073-score-on-the-drawings-only-golden-set.md",
                  "decisions/0074-scores-are-bands.md"]
TOPICS["loop"] = [LOOP, GATES]
for _t in ("gates", "gate", "hooks", "hook", "sync gate", "ci"):
    TOPICS[_t] = [GATES, LOOP, "architecture/flows.md", "tools/gates.py", "decisions/0072-reviews-run-in-the-push-gate-only.md"]
for _t in ("push review", "headless review"):
    TOPICS[_t] = [GATES, "tools/review.py", "decisions/0065-push-review-always-sonnet.md",
                  "decisions/0072-reviews-run-in-the-push-gate-only.md"]
# "review" alone is three things: the push review (gates), the review file (take-off format), the evals' judges.
TOPICS["review"] = [GATES, "architecture/design/review-file.md", EVALS]
for _t in ("nrm", "rics", "rule cards"):
    TOPICS[_t] = ["context/README.md", "method/nrm1-rules.v1.json", "decisions/0049-nrm-quotes-live-in-a-private-repo.md"]
# measuring work: the definition of done for a measurement, on every topic that names a thing we measure (W1.455)
DONE = "architecture/design/measurements.md"
for _t in ("measurement", "measurements", "second measurement", "definition of done", "done"):
    TOPICS[_t] = [DONE, "architecture/design/measuring.md"]
for _t in ("room", "rooms", "inside wall", "inside walls", "walls", "wall height", "wall heights", "door", "doors", "inside door", "inside doors",
           "opening", "openings", "window", "windows", "quantities", "quantity", "partition", "partitions", "inside wall height", "inside wall heights"):
    TOPICS[_t] = [*TOPICS[_t], DONE]
for _t in ("floor", "floors", "ceiling", "ceilings", "skirting", "wall", "outside wall", "outside walls", "roof", "roofs", "stair", "stairs"):
    TOPICS[_t] = [DONE, "architecture/design/measuring.md", JOB]
for _t, _p in (("wall", WALLS), ("outside wall", WALLS), ("outside walls", WALLS), ("roof", HEIGHTS), ("roofs", HEIGHTS), ("stair", ROOMS), ("stairs", ROOMS)):
    TOPICS[_t] = [*TOPICS[_t][:2], _p]
for _t in ("opening", "openings", "window", "windows"):
    TOPICS[_t] = [*TOPICS[_t], WINDOWS]
for _t in ("parking", "parking lot", "ship"):
    TOPICS[_t] = ["requirements/parking-lot.md", "tools/parking.py", "decisions/0069-parking-lot-priority-and-cap.md"]
for _t in ("context", "problem", "users"):
    TOPICS[_t] = ["context/README.md", "production/README.md"]
for _t in ("production", "ship to a firm"):
    TOPICS[_t] = ["production/README.md", "context/README.md"]


_BRANCH: str | None = None                      # set by load(): the branch git status named


def load(root: Path = index.ROOT) -> tuple[dict, bool]:
    """The map, rebuilt when it is missing, unreadable or out of date. Second value: rebuilt or not.

    Fast path: the tree's quick key (one git status call) is the one stored in the index: nothing changed, no file
    is read. Otherwise the content fingerprint decides, as before; a match only stores the new key."""
    global _BRANCH
    key, _BRANCH = index.quick_key(root)
    idx = None
    try:
        idx = json.loads((root / index.INDEX).read_text())
        if idx.get("version") == index.VERSION:
            if key is not None and idx.get("quick") == key:
                return idx, False
            if idx.get("fingerprint") == index.fingerprint(root, index.selected(root)):
                _store(root, idx, key)
                return idx, False
    except (OSError, ValueError):
        idx = None
    idx = index.write(root, idx if isinstance(idx, dict) and idx.get("version") == index.VERSION else None)
    _store(root, idx, key)
    return idx, True


def _store(root: Path, idx: dict, key: str | None) -> None:
    """Write the quick key into index.json (a failed write only costs the fast path next time)."""
    if key is None or idx.get("quick") == key:
        return
    idx["quick"] = key
    try:
        (root / index.INDEX).write_text(json.dumps(idx, indent=1, sort_keys=True) + "\n")
    except OSError:
        pass


def hit(words: list[str], *texts: str) -> bool:
    t = " ".join(texts).lower()
    return all(w in t for w in words)


def find(idx: dict, topic: str) -> dict[str, list[str]]:
    words = topic.lower().split()
    out: dict[str, list[str]] = {k: [] for k in ("Start here", "Flow docs", "Doc sections", "Code", "Tests", "ADRs",
                                                    "Other files")}
    start = list(TOPICS.get(topic.lower().strip(), []))
    for w in words if not start else []:            # a known phrase ('push review') means only that phrase
        start += [f for f in TOPICS.get(w, []) if f not in start]
    out["Start here"] = list(dict.fromkeys(start))
    code_hits = []
    for p, m in sorted(idx["modules"].items()):
        if hit(words, p):
            code_hits.append(p)
            out["Code"].append(f"{p}  ({len(m.get('defs', []))} defs) {m.get('doc', '')}".rstrip())
        for d in m.get("defs", []):
            if hit(words, d["name"]) or (not hit(words, p) and hit(words, d["doc"])):
                code_hits.append(p)
                out["Code"].append(f"{p}:{d['line']}-{d['end']}  {d['kind']} {d['name']}  {d['doc']}".rstrip())
    rows = [(f["code"], f["doc"]) for f in idx.get("flows", [])]
    docs = {d for c, d in rows if hit(words, c, d)} | {d for p in code_hits for d in _flow_docs(idx, p, rows)}
    out["Flow docs"] = [f"{d}  {idx['docs'].get(d, {}).get('title', '(missing)')}  covers: "
                        + ", ".join(c for c, dd in rows if dd == d) for d in sorted(docs)]
    for p, d in sorted(idx["docs"].items()):
        if p.startswith("decisions/"):
            continue
        hs = [h for h in d["headings"] if hit(words, h["text"])]
        if hit(words, p) and not hs:
            out["Doc sections"].append(f"{p}:1  {d['title']}")
        out["Doc sections"] += [f"{p}:{h['line']}  {'#' * h['level']} {h['text']}" for h in hs]
    mods = {module_of(p) for p in code_hits}
    for p, t in sorted(idx["tests"].items()):
        names = [x["name"] for x in t["tests"] if hit(words, x["name"])]
        uses = sorted(mods.intersection(t["imports"]))                  # full module path: evals.compare, not compare
        if hit(words, p) or names or uses:
            why = f"uses {', '.join(uses)}; " if uses else ""
            out["Tests"].append(f"{p}  ({len(t['tests'])} tests) {why}".rstrip("; "))
            out["Tests"] += [f"  {p}::{n}" for n in names]
    for p, a in sorted(idx["adrs"].items()):
        if hit(words, p, a["title"]) or any(hit(words, h["text"]) for h in idx["docs"].get(p, {}).get("headings", [])):
            out["ADRs"].append(f"{p}  ({a['status'] or 'no status'}) {a['title']}")
    out["Other files"] = [p for p in idx.get("other", []) if hit(words, p)]
    return out


def module_of(path: str) -> str:
    """'evals/compare.py' -> 'evals.compare'; 'bim/reader/__init__.py' -> 'bim.reader'."""
    m = path[:-3] if path.endswith(".py") else path
    return m[:-len("/__init__")].replace("/", ".") if m.endswith("/__init__") else m.replace("/", ".")


def _flow_docs(idx: dict, path: str, rows: list[tuple[str, str]]) -> list[str]:
    """The flow docs of a module: stored in the index at build time; gates.docs_for for an index without them."""
    if path in idx.get("flow_docs", {}):
        return idx["flow_docs"][path]
    import gates
    return gates.docs_for(path, rows)


def render(found: dict[str, list[str]], cap: int = CAP) -> str:
    lines = []
    for sec, items in found.items():
        if not items:
            continue
        lines.append(f"## {sec}")
        lines += items[:cap]
        if len(items) > cap:
            lines.append(f"  ... and {len(items) - cap} more (narrow the topic)")
    return "\n".join(lines) if lines else "nothing found: try a shorter or different word"


def log_path(root: Path = index.ROOT) -> Path:
    """bt-where.log in the git common dir, so every worktree writes the one log; BT_WHERE_LOG overrides."""
    if os.environ.get("BT_WHERE_LOG"):
        return Path(os.environ["BT_WHERE_LOG"])
    return index.common_dir(root) / "bt-where.log"


def log_query(topic: str, found: dict[str, list[str]], root: Path = index.ROOT, branch: str | None = None) -> None:
    """One line per query. A failed write warns and never stops the answer. `branch`: known already (quick key)."""
    try:
        if branch is None:
            branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, capture_output=True,
                                    text=True, timeout=30).stdout.strip()
        row = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "session": os.environ.get("CLAUDE_CODE_SESSION_ID") or "unknown", "branch": branch,
               "topic": topic, "hits": {k: len(v) for k, v in found.items() if v}}
        with open(log_path(root), "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except Exception as e:                      # noqa: BLE001: the log must never cost the answer
        print(f"(where.py: query not logged: {type(e).__name__}: {e})", file=sys.stderr)


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    idx, rebuilt = load()
    if rebuilt:
        print("(index.json rebuilt)")
    topic = " ".join(argv)
    found = find(idx, topic)
    log_query(topic, found, branch=_BRANCH)
    print(render(found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
