"""Where is <topic>? (W1.12, ADR 0005 s4). Run it before reading code.

  python tools/where.py review         # flow docs, doc sections, code lines, tests, ADRs, skills
  python tools/where.py "sync gate"    # every word must match
  python tools/where.py keyset         # a contract topic (TOPICS) lists its files first, under "Start here"

Reads index.json and rebuilds it first when any indexed file changed (tools/index.py). Plain code, no model.
"""
from __future__ import annotations

import json
import sys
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


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    idx, rebuilt = load()
    if rebuilt:
        print("(index.json rebuilt)")
    print(render(find(idx, " ".join(argv))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
