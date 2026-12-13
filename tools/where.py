"""Where is <topic>? (W1.12, ADR 0005 s4). Run it before reading code.

  python tools/where.py review         # flow docs, doc sections, code lines, tests, ADRs, skills
  python tools/where.py "sync gate"    # every word must match
  python tools/where.py keyset         # a contract topic (TOPICS) lists its files first, under "Start here"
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
TOPICS["key set"] = TOPICS["keyset"]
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
for _t in ("model calls", "model call", "parallel", "llm", "split calls", "stateless", "concurrency"):  # ADR 0063
    TOPICS[_t] = ["architecture/design/model-calls.md", "decisions/0063-model-calls-small-stateless-parallel.md"]
for _t in ("tech golden", "golden", "synthetic"):
    TOPICS[_t] = [TECH, "architecture/design/evals.md"]


def load(root: Path = index.ROOT) -> tuple[dict, bool]:
    """The map, rebuilt when it is missing, unreadable or out of date. Second value: rebuilt or not."""
    try:
        idx = json.loads((root / index.INDEX).read_text())
        if idx.get("version") == 1 and idx.get("fingerprint") == index.fingerprint(root, index.selected(root)):
            return idx, False
    except (OSError, ValueError):
        pass
    return index.write(root), True


def hit(words: list[str], *texts: str) -> bool:
    t = " ".join(texts).lower()
    return all(w in t for w in words)


def find(idx: dict, topic: str) -> dict[str, list[str]]:
    import gates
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
    docs = {d for c, d in rows if hit(words, c, d)} | {d for p in code_hits for d in gates.docs_for(p, rows)}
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
    d = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True,
                       timeout=30).stdout.strip()
    return (root / (d or ".git")).resolve() / "bt-where.log"


def log_query(topic: str, found: dict[str, list[str]], root: Path = index.ROOT) -> None:
    """One line per query. A failed write warns and never stops the answer."""
    try:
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
    log_query(topic, found)
    print(render(found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
