"""Where is <topic>? (W1.12, ADR 0005 s4). Run it before reading code.

  python tools/where.py review         # flow docs, doc sections, code lines, tests, ADRs, skills
  python tools/where.py "sync gate"    # every word must match
  python tools/where.py inventory      # a contract topic (TOPICS) lists its files first, under "Start here"
  python tools/where.py rung           # a method topic: architecture/design/method.md first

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
DIC = "architecture/design/dictionary/"
# Topics with a contract file to read first (ADR 0057): any word of the topic that is a key here lists its files
# under "Start here", before the search results.
TOPICS = {
    "dictionary": [DIC + "README.md", DIC + "model.md", DIC + "levels.md", DIC + "build.md"],
    "keyset": [DIC + "stages/2-keyset.md", DIC + "stages/2-keyset-schema.md", DIC + "stages/2-schedules.md",
                DIC + "freeze.md", DIC + "life.md"],
    "scan": [DIC + "stages/1-scan.md"],
    "transcribe": [DIC + "stages/1-scan.md"],
    "house": [DIC + "stages/3-house.md"],
    "draft": [DIC + "stages/4-draft.md"],
    "judge": [DIC + "stages/5-judge.md", DIC + "stages/5-judge-compare.md"],
    "score": [DIC + "stages/6-score.md"],
    "freeze": [DIC + "freeze.md"],
    "query": [DIC + "query.md"],
    "node": [DIC + "model.md", DIC + "life.md"],
    "stages": [DIC + "stages/README.md"],
    "ladder": [DIC + "levels.md"],
    "schedule": [DIC + "stages/2-schedules.md"],
}
TOPICS["key set"] = TOPICS["inventory"] = TOPICS["keyset"]   # Inventory: the stage name (ADR 0078); keyset: its code name
# The method (13 Dec, W1.34): today's decisions, one hub page; the tech golden set; the map.
METHOD, MAP, TECH = "architecture/design/method.md", "architecture/README.md", "architecture/design/tech-golden.md"
for _t in ("method", "route", "rung", "rungs", "mcnemar", "cheap tests", "test 1", "test 2", "fillcheck",
           "short circuit", "same unit", "sheet roles", "drawings only", "usual items", "headline", "deep dive",
           "unit gap", "nrm unit", "also", "pair judge", "node judge", "wrong-job control", "generic node",
           "storey join"):
    TOPICS[_t] = [METHOD] + [f for f in TOPICS.get(_t, []) if f != METHOD]
for _t, _f in (("short circuit", "stages/6-score.md"), ("test 2", "stages/6-score.md"), ("test 1", "stages/2-keyset.md"),
               ("fillcheck", "stages/2-keyset.md"), ("sheet roles", "stages/2-keyset.md"),
               ("node judge", "stages/5-judge.md"), ("node judge", "stages/5-judge-compare.md"),
               ("pair judge", "stages/5-judge-compare.md"), ("pair judge", "stages/5-judge.md"),
               ("node judge", "model.md"), ("node judge", "life.md"),
               ("generic node", "model.md"), ("generic node", "life.md")):
    TOPICS[_t].append(DIC + _f)
for _t in ("map", "architecture", "docs"):
    TOPICS[_t] = [MAP, "architecture/ARCHITECTURE.md"]
# The public APIs other repos import (ADR 0013, ADR 0062): their contract, then the modules and their pin test.
for _t in ("public api", "api", "quantities"):          # "house api": the words "house" and "api" join
    TOPICS[_t] = ["architecture/design/review-file.md", "takeoff/api.py", "takeoff/quantities.py",
                  "tests/test_public_api.py", "decisions/0062-public-house-quantities-api.md"]
# Running model calls (W1.34): the rung runner, the call limit, the answer cache.
for _t in ("runner", "cache", "answer cache", "call limit", "rate limit", "slots"):
    TOPICS[_t] = ["architecture/design/extract.md", "extract/rung.py", "extract/slots.py", "extract/llm.py"]
for _t in ("model calls", "model call", "parallel", "llm", "split calls", "stateless", "concurrency"):  # ADR 0063
    TOPICS[_t] = ["architecture/design/model-calls.md", "decisions/0063-model-calls-small-stateless-parallel.md"]
for _t in ("typed calls", "model function", "model functions", "retry", "fix turns", "model answer error"):  # ADR 0064 (topics are lower case)
    TOPICS[_t] = ["decisions/0064-model-calls-are-typed-functions.md", "architecture/design/model-calls.md",
                  "extract/tasks.py", "extract/keyset_calls.py", "extract/house_calls.py"]
for _t in ("tech golden", "golden", "synthetic"):
    TOPICS[_t] = [TECH, "architecture/design/evals.md"]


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
        if idx.get("version") == 1:
            if key is not None and idx.get("quick") == key:
                return idx, False
            if idx.get("fingerprint") == index.fingerprint(root, index.selected(root)):
                _store(root, idx, key)
                return idx, False
    except (OSError, ValueError):
        idx = None
    idx = index.write(root, idx if isinstance(idx, dict) and idx.get("version") == 1 else None)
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
    out: dict[str, list[str]] = {k: [] for k in ("Start here", "Flow docs", "Doc sections", "Code", "Tests", "ADRs", "Skills",
                                                    "Other files")}
    start = list(TOPICS.get(topic.lower().strip(), []))
    for w in words:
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
    stems = {Path(p).stem for p in code_hits}
    for p, t in sorted(idx["tests"].items()):
        names = [x["name"] for x in t["tests"] if hit(words, x["name"])]
        uses = sorted(stems.intersection(t["imports"]) | stems.intersection(t["names"]))
        if hit(words, p) or names or uses:
            why = f"uses {', '.join(uses)}; " if uses else ""
            out["Tests"].append(f"{p}  ({len(t['tests'])} tests) {why}".rstrip("; "))
            out["Tests"] += [f"  {p}::{n}" for n in names]
    for p, a in sorted(idx["adrs"].items()):
        if hit(words, p, a["title"]) or any(hit(words, h["text"]) for h in idx["docs"].get(p, {}).get("headings", [])):
            out["ADRs"].append(f"{p}  ({a['status'] or 'no status'}) {a['title']}")
    for name, s in sorted(idx["skills"].items()):
        if hit(words, name, s["description"]):
            out["Skills"].append(f"{s['path']}  {s['description'][:100]}")
    out["Other files"] = [p for p in idx.get("other", []) if hit(words, p)]
    return out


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
