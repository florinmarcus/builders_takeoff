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
        # W1.45: spec documents read whole before the key set, as the route does (a no-op when the scan copy has
        # them already); the drawings folder is the one pages.json was made from
        from extract.keyset_specs import unsent_pages
        code = 0
        if unsent_pages(scan):
            job_dir = json.loads((scan / "pages.json").read_text(encoding="utf-8"))["job_dir"]
            code = run(["extract.keyset_specs", scan, job_dir, "--job", job, "--digest-only"])
        code = code or run(["extract.keyset", scan, "--job", job])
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
        # W1.44: test 1 gates the house. A miss refuses the key set (exit 4, test1.refused.json) unless a person
        # accepted each miss by name in scan/test1-accepted.json ({reason, misses}); never written by this script
        accept = scan / "test1-accepted.json"
        code = run(["extract.house8", scan, "--keyset", ks_path(scan), "--to", house]
                   + (["--accept-test1", accept] if accept.exists() else []))
        if code == 4:
            (ROOT / "refused.jsonl").open("a", encoding="utf-8").write(
                json.dumps({"job": job, "draft": n, "test1": str(house / "test1.refused.json")}) + "\n")
            print(f"KEYSET-REFUSED-BY-TEST1 {job} d{n}", flush=True)
        if code == 2 and (house / "house.failed.json").exists():
            # ADR 0068 (W1.36): a house with problems (a lost group among them) is refused at the house and kept as
            # house.failed.json; a finding, counted in the report, not a draft
            (ROOT / "refused.jsonl").open("a", encoding="utf-8").write(
                json.dumps({"job": job, "draft": n, "house": str(house / "house.failed.json")}) + "\n")
            print(f"HOUSE-REFUSED {job} d{n}", flush=True)
    elif step == "draft":
        args = ["extract.draft", scan, "--run", ROOT / "runs" / f"rung6-d{n}", "--job", job,
                "--prompt", "extract/prompts/draft.v13.md", "--keyset", ks_path(scan),
                "--house", house / "house.json"]
        print("$", " ".join(map(str, args)), flush=True)
        p = subprocess.run([PY, "-m", *map(str, args)], capture_output=True, text=True)
        print(p.stdout + p.stderr, flush=True)
        code = p.returncode
    else:
        raise SystemExit(f"unknown step {step}")
    print(f"# {step} {job} d{n}: exit {code}, {time.monotonic() - t0:.0f} s", flush=True)
    sys.exit(code)


if __name__ == "__main__":
    main()
