"""Rung 6 plan (W1.34): per job and draft, its own scan copy -> spec documents read whole (W1.45) -> key set v2
-> E90 rule chain -> house v15 -> draft v13 -> pair judge (one memo lock per job). Run: python -m extract.rung ~/bt-eval-runs/rung6/PLAN.json --out ~/bt-eval-runs/rung6
Scan copies: ~/bt-extract/ks-F-0xx without keyset/, to ~/bt-eval-runs/rung6/scan/F-0xx-dN."""
import json
import sys
from pathlib import Path

W = Path(__file__).resolve().parents[2]
PY = str(W / ".venv/Scripts/python.exe")
R = Path.home() / "bt-eval-runs/rung6"
G = Path.home() / "bt-ideal/hg-golden-v3"
tasks = []
for j in ["F-011", "F-012", "F-008", "F-007", "F-009", "F-002"]:      # slowest first
    for n in (1, 2):
        prev = None
        for s in ("keyset", "rules", "house", "draft"):
            tid = f"{s}-{j}-d{n}"
            tasks.append({"id": tid, "cmd": [PY, str(R / "step.py"), s, j, str(n)], "needs": [prev] if prev else [],
                          "lock": None, "log": str(R / f"logs/{tid}.log")})
            prev = tid
    for n in (1, 2):
        tasks.append({"id": f"judge-{j}-d{n}", "cmd": [PY, "-m", "evals.judge_flow", "--golden", str(G), "--runs",
                      str(R / f"runs/rung6-d{n}"), "--jobs", j], "needs": [f"draft-{j}-d{n}"], "lock": f"memo:{j}",
                      "log": str(R / f"logs/judge-{j}-d{n}.log")})
(R / "PLAN.json").write_text(json.dumps({"tasks": tasks}, indent=1), encoding="utf-8")
print(len(tasks), "tasks", file=sys.stderr)
