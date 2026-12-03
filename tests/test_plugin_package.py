"""P100: the plugin is the product (ADR 0026): marketplace, reviewer subagent, find-documents and review loop."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
SKILL_DIR = PLUGIN / "skills" / "draft-takeoff"
AGENT = PLUGIN / "agents" / "takeoff-reviewer.md"


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_plugin_and_marketplace_agree():
    plugin = _json(PLUGIN / ".claude-plugin" / "plugin.json")
    market = _json(ROOT / ".claude-plugin" / "marketplace.json")
    assert plugin["name"] == "builders-takeoff"
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(-[0-9A-Za-z.]+)?", plugin["version"])
    assert m and tuple(map(int, m.groups()[:3])) >= (1, 0, 0)
    assert len(plugin["description"]) > 60
    assert market["name"] and market["owner"]["name"]
    entries = [p for p in market["plugins"] if p["name"] == plugin["name"]]
    assert len(entries) == 1
    assert entries[0]["source"] == "./plugin"
    assert entries[0].get("version", plugin["version"]) == plugin["version"]


def _front(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "no frontmatter"
    return dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)


def test_reviewer_agent_is_read_only():
    text = AGENT.read_text(encoding="utf-8")
    front = {k.strip(): v.strip() for k, v in _front(text).items()}
    assert front["name"] == "takeoff-reviewer"
    assert len(front["description"]) > 60
    tools = [t.strip() for t in front["tools"].split(",")]
    assert {"Read", "Glob", "Grep"} <= set(tools)
    for t in tools:
        assert t in ("Read", "Glob", "Grep") or re.fullmatch(r"Bash\((python3?|pdftotext):\*\)", t), t
    for banned in ("Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch"):
        assert banned not in tools
        assert banned in front["disallowedTools"]
    body = " ".join(text.lower().split())
    for words in ("evidence is required", "you are not a source", "reply with one json object and nothing else",
                  "`method`", "`spec`", "nrm1-rules.v1.json", "file paths"):
        assert words in body, words


def test_skill_points_at_side_files_and_stays_small():
    text = (SKILL_DIR / "SKILL.md").read_text()
    assert len(text) <= 7000
    for side in ("find-documents.md", "review-loop.md", "progress.md", "specs.md"):
        assert f"`{side}`" in text, side
        assert (SKILL_DIR / side).is_file(), side
    steps = [text.find(f"**{s}") for s in ("Find the documents", "Measure, section by section", "Run the check",
                                            "Independent review", "Make the views")]
    assert -1 not in steps and steps == sorted(steps), steps


def test_find_documents_rules():
    text = " ".join((SKILL_DIR / "find-documents.md").read_text(encoding="utf-8").lower().split())
    for words in ("never search the whole disk", "title block", "old revisions", "duplicates", "missing kinds",
                  "wait for", "the folder claude was opened in", "is that everything"):
        assert words in text, words


def test_review_loop_rules():
    text = " ".join((SKILL_DIR / "review-loop.md").read_text(encoding="utf-8").lower().split())
    for words in ("builders-takeoff:takeoff-reviewer", "file paths only", "a finding is not a source",
                  "up to 3 rounds", "loop.log.json", "\"schema\": \"loop.log.v1\"", "round_log",
                  "become questions", "progress.md", "do not review it yourself"):
        assert words in text, words


def test_plugin_needs_nothing_outside_itself():
    bad = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/][A-Za-z]|/Users/|/home/|\\Users\\|resources/nrm|takeoff/loop\.py|\.\./")
    for path in PLUGIN.rglob("*"):
        if path.is_file() and path.suffix in (".md", ".json", ".py") and "__pycache__" not in path.parts:
            text = path.read_text(encoding="utf-8")
            hits = [m.group(0) for m in bad.finditer(text)]
            assert not hits, (path.relative_to(ROOT), hits)
