"""W1.200 guard: the estimator team (evals/team.py and its team_*.vN.md prompts) is for calibrating answer keys
only. Product code (bim/, ai/) never imports it or reads its prompts. Imports are read with ast, every form."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT_NAMES = ("team_lead_", "team_estimator")


def uses_team(source: str) -> bool:
    """True when the code imports evals.team in any form, or names a team prompt."""
    if any(n in source for n in PROMPT_NAMES):
        return True
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import) and any(a.name == "evals.team" or a.name.startswith("evals.team.")
                                                 for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod == "evals.team" or mod.startswith("evals.team."):
                return True
            if mod == "evals" and any(a.name == "team" for a in node.names):
                return True
        if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "import_module" \
                and any(isinstance(x, ast.Constant) and str(x.value).startswith("evals.team") for x in node.args):
            return True
    return False


def test_the_guard_catches_every_import_form():
    for src in ("import evals.team", "from evals import team", "from evals import team as T",
                "from evals import (judge,\n    team)", "from evals.team import compare",
                "import importlib\nimportlib.import_module('evals.team')", "p = 'prompts/team_estimator.v1.md'"):
        assert uses_team(src), src
    assert not uses_team("from evals import judge\nteam = 3")


def test_product_code_never_uses_the_estimator_team():
    bad = []
    for top in ("bim", "ai"):
        for p in (ROOT / top).rglob("*"):
            if not p.is_file():
                continue
            if p.suffix == ".py" and uses_team(p.read_text(encoding="utf-8", errors="ignore")):
                bad.append(str(p.relative_to(ROOT)))
            elif p.suffix in (".md", ".json", ".toml") and any(
                    n in p.read_text(encoding="utf-8", errors="ignore") for n in PROMPT_NAMES):
                bad.append(str(p.relative_to(ROOT)))
    assert bad == [], f"product code uses the estimator team: {bad}"
