"""W1.200 guard: the estimator team (evals/team.py and its team_*.vN.md prompts) is for calibrating answer keys
only. Product code (bim/, ai/) never imports it or reads its prompts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_product_code_never_uses_the_estimator_team():
    bad = []
    for top in ("bim", "ai"):
        for p in (ROOT / top).rglob("*"):
            if p.is_file() and p.suffix in (".py", ".md", ".json", ".toml"):
                t = p.read_text(encoding="utf-8", errors="ignore")
                if "evals.team" in t or "evals/team" in t or "team_lead_" in t or "team_estimator" in t:
                    bad.append(str(p.relative_to(ROOT)))
    assert bad == [], f"product code uses the estimator team: {bad}"
