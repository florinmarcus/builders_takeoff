"""Rung 6 steps for one job and draft (laptop script, not in git).

    python step.py keyset|rules|house|draft J N     (run from the repo worktree, PYTHONPATH=.)

Each draft has its own scan copy (scan/J-dN), so key set, house and draft are independent per draft (ADR 0036).
Rule chain per job: the one E90's split key sets used (~/bt-extract/split-p144/results.json).
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
CHAINS = {r["job"]: [x[0] for x in r["rules"]]
          for r in json.loads((Path.home() / "bt-extract/split-p144/results.json").read_text(encoding="utf-8"))}


def ks_path(scan: Path) -> Path:
    return scan / "keyset" / "keyset.v2-dictionary.v2" / "keyset.json"


def run(args):
    print("$", " ".join(map(str, args)), flush=True)
    return subprocess.run([PY, "-m", *map(str, args)]).returncode


def specs_pass(scan: Path, job: str) -> None:
    """The specs pass (E58) on this draft's own key set folder: fresh model calls, no cache."""
    from extract import keyset as K
    from extract import keyset_specs as S
    from extract.llm import claude_call
    folder = ks_path(scan).parent
    sp = json.loads((scan / "specs.json").read_text(encoding="utf-8"))
    added = sp.get("added") or []
    ids = [it["id"] for it in sp["items"]][-added[-1]["items"]:] if added and added[-1]["items"] else []
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    model = json.loads(ks_path(scan).read_text(encoding="utf-8"))["hashes"].get("model") or "opus"
    if ids:
        res = S.spec_pass(scan, folder, job, claude_call(model, 12.0, 2400), dic, ids, model)
        print(f"specs pass: {len(res['answers'])} calls", flush=True)
    else:
        (folder / S.PASS_FILE).write_text(json.dumps({"answers": []}), encoding="utf-8")


def main():
    step, job, n = sys.argv[1], sys.argv[2], sys.argv[3]
    scan = ROOT / "scan" / f"{job}-d{n}"
    house = ROOT / "house" / f"{job}-d{n}"
    t0 = time.monotonic()
    if step == "keyset":
        code = run(["extract.keyset", scan, "--job", job])
    elif step == "rules":
        res = []
        for rule in CHAINS[job]:
            if rule == "specs":
                try:
                    specs_pass(scan, job)
                except Exception as e:                       # noqa: BLE001
                    print(f"specs pass failed: {e}", flush=True)
                    res.append([rule, "pass failed"])
                    continue
            c = run(["extract.keyset", scan, "--job", job, "--rebuild", rule])
            res.append([rule, c])
        (scan / "rules-result.json").write_text(json.dumps(res), encoding="utf-8")
        print("rules:", res, flush=True)
        code = 0                                             # a failed rule leaves the last frozen version
    elif step == "house":
        code = run(["extract.house8", scan, "--keyset", ks_path(scan), "--to", house])
    elif step == "draft":
        args = ["extract.draft", scan, "--run", ROOT / "runs" / f"rung6-d{n}", "--job", job,
                "--prompt", "extract/prompts/draft.v13.md", "--keyset", ks_path(scan),
                "--house", house / "house.json"]
        print("$", " ".join(map(str, args)), flush=True)
        p = subprocess.run([PY, "-m", *map(str, args)], capture_output=True, text=True)
        print(p.stdout + p.stderr, flush=True)
        code = p.returncode
        import re
        m = re.search(r"house misses whole groups: (.*?)\. Re-run", p.stderr or "")
        if code == 3 and m:
            # house v14/v15 asks (never guesses) where nothing is printed; a whole group of questions is a
            # finding, not a failure: draft anyway, the lost groups recorded (--allow-lost), counted in the report
            groups = re.findall(r"(\d+\.\d+) \(", m.group(1))
            (ROOT / "allow-lost.jsonl").open("a", encoding="utf-8").write(
                json.dumps({"job": job, "draft": n, "groups": m.group(1)}) + "\n")
            print(f"ALLOW-LOST {job} d{n}: {m.group(1)}", flush=True)
            code = run(args + [x for g in groups for x in ("--allow-lost", g)])
    else:
        raise SystemExit(f"unknown step {step}")
    print(f"# {step} {job} d{n}: exit {code}, {time.monotonic() - t0:.0f} s", flush=True)
    sys.exit(code)


if __name__ == "__main__":
    main()
