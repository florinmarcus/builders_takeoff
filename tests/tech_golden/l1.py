"""Technical golden set, level 1: load an invented case into the real scorer (design: architecture/design/tech-golden.md).

A case (l1/T-L1-xx.json) holds firm lines, our lines and the answers a pair judge would give. This module writes
them where the scorer reads them, in a temp folder (never in the repo):

    golden/F-9xx/   takeoff.csv, columns.json, nrm-tags.json, kind-tags.json, area-tags.json,
                    flow-memo.json (the judge's answers, keyed exactly as judge_flow.match keys them)
    weights/F-9xx.json   money shares (invented)
    RUN/F-9xx/plain/     takeoff.csv (ours), draft.json + house.json when a line carries a second unit

Then evals.judge_flow.judge_job runs with a model call that fails the test if it is ever made: every answer comes
from the saved memo. The case id stays T-L1-xx; the folder is F-9xx because evals.run.JOB_RE takes F-ddd only.
No firm data: every word and number here is invented.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from tests.drawn_mark import mark

HERE = Path(__file__).parent / "l1"
TAGS_RULES = "tech-golden-v1"          # area-tags.json rules hash: invented, fixed


def case(name: str) -> dict:
    return json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))


def no_model(prompt: str):
    raise AssertionError("the technical golden set made a model call: an answer is missing from the saved memo")


def _ref(i: int) -> str:
    return f"R{i + 2}"                  # the importer's ref: row number, header on row 1


def _write_csv(path: Path, head: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def our_rows(ours: list[dict]) -> tuple[list[str], list[list]]:
    head = ["section", "description", "quantity", "unit", "line_id", "measures", "layer", "node", "flags"]
    rows = [[f"{o['code']} {o.get('section_name', 'work')}", o["description"], o["quantity"], o["unit"],
             o.get("line_id", ""), o.get("measures", ""), o.get("layer", ""), o.get("node", ""), o.get("flags", "")]
            for o in ours]
    return head, rows


def write_golden(golden: Path, job: str, c: dict, ours: list[dict]) -> dict:
    """The ideal set side of one case, and the judge's answers as its memo. Returns {case id: ref} for both sides."""
    g = golden / job
    firm = c["firm"]
    _write_csv(g / "takeoff.csv", ["description", "quantity", "unit"],
               [[f["description"], f["quantity"], f["unit"]] for f in firm])
    (g / "columns.json").write_text(json.dumps({"columns": {"description": "description", "quantity": "quantity",
                                                            "unit": "unit"}}), encoding="utf-8")
    key = {f["id"]: N._key(f) for f in firm}
    (g / "nrm-tags.json").write_text(json.dumps({key[f["id"]]: f["code"] for f in firm}), encoding="utf-8")
    (g / K.FILE).write_text(json.dumps({key[f["id"]]: f.get("kind", "measured") for f in firm}), encoding="utf-8")
    (g / F.PIECES_FILE).write_text("{}", encoding="utf-8")
    tags = {key[f["id"]]: f["tag"] for f in firm if f.get("tag")}
    (g / "area-tags.json").write_text(json.dumps({"rules_sha256": TAGS_RULES, "tags": tags}), encoding="utf-8")
    (g / F.MEMO_FILE).write_text(json.dumps(memo(c, ours)), encoding="utf-8")
    refs = {f["id"]: _ref(i) for i, f in enumerate(firm)} | {o["id"]: _ref(i) for i, o in enumerate(ours)}
    mark(golden, [job])                                      # a scorer reads only a drawings-only set (ADR 0073)
    return refs


def memo(c: dict, ours: list[dict]) -> dict:
    """The judge's planted answers, keyed as judge_flow.match keys a piece: the piece (the firm line's words), the
    shortlist (our lines in its NRM 1 group, by key) and the match prompt. A match outside the line's group is found
    in step 6b (the whole take-off, group None), so it is saved under that key; a miss is saved under both."""
    prompt = F.MATCH_PROMPT.read_text(encoding="utf-8")
    by_id = {o["id"]: o for o in ours}
    ok = {o["id"]: N._key(o) for o in ours}

    def sig(group):
        short = F.shortlist(ours, group)
        return F._sha("\n".join(sorted(N._key(o) for o in short)) + prompt), bool(short)
    out = {}
    for f in c["firm"]:
        got = c["judge"].get(f["id"], [])
        piece = F._words(f)[:200]
        g = N.group(f["code"])
        s1, any1 = sig(g)
        s2, _ = sig(None)
        first = got[0] if got else None
        in_group = first is not None and N.group(by_id[first]["code"]) == g
        entry = {"ours": ok[first] if first else None} | ({"more": [ok[x] for x in got[1:]]} if got[1:] else {})
        if in_group:
            out[F._sha(f"{piece}|{s1}")] = entry
        else:
            if any1:
                out[F._sha(f"{piece}|{s1}")] = {"ours": None}
            out[F._sha(f"{piece}|{s2}")] = entry
    return out


def write_ours(run: Path, job: str, ours: list[dict], also: bool = True) -> Path:
    jd = run / job
    head, rows = our_rows(ours)
    _write_csv(jd / "plain" / "takeoff.csv", head, rows)
    if also and any("draft" in o for o in ours):     # the draft and house beside the take-off (evals.alt_units)
        lines = [{"description": o["description"], "unit": o["unit"], "quantity": o["quantity"]} | o["draft"]
                 for o in ours if "draft" in o]
        (jd / "plain" / "draft.json").write_text(json.dumps({"lines": lines}), encoding="utf-8")
        (jd / "plain" / "house.json").write_text(json.dumps({"quantities": []}), encoding="utf-8")
    return jd


def write_weights(wdir: Path, job: str, c: dict, refs: dict) -> None:
    wdir.mkdir(parents=True, exist_ok=True)
    w = {refs[f["id"]]: f["weight"] for f in c["firm"] if "weight" in f}
    (wdir / f"{job}.json").write_text(json.dumps({"weights": w}), encoding="utf-8")


def with_codes(ours: list[dict]) -> list[dict]:
    """Our lines as the scorer sees them for keys and shortlists: code from the section column."""
    return [dict(o) for o in ours]


def pair_job(tmp: Path, job: str, c: dict, ours: list[dict] | None = None, run: str = "RUN", also: bool = True) -> dict:
    """Write one case and judge it with the real pair judge (no model): the plain score and the paths."""
    ours = ours if ours is not None else c["ours"]
    golden, wdir = tmp / "golden", tmp / "weights"
    refs = write_golden(golden, job, c, with_codes(ours))
    write_weights(wdir, job, c, refs)
    jd = write_ours(tmp / run, job, ours, also)
    s = F.judge_job(golden, jd, no_model, votes=3, with_totals=False)
    return {"golden": golden, "weights": wdir, "jd": jd, "run": tmp / run, "refs": refs, "plain": s}


def node_job(tmp: Path, job: str, c: dict) -> dict:
    """Write one case judged by the node judge: both sides placed on dictionary nodes, as judge_node saves them."""
    golden, wdir = tmp / "golden", tmp / "weights"
    refs = write_golden(golden, job, c, c["ours"])
    write_weights(wdir, job, c, refs)
    jd = write_ours(tmp / "RUN", job, c["ours"])
    places = {"firm": {refs[k]: v for k, v in c["places"]["firm"].items()},
              "ours": {refs[k]: v for k, v in c["places"]["ours"].items()}}
    (jd / "plain" / F.OUT_FILE).write_text(json.dumps(
        {"score": F.mode_stamp(None, None, False) | {"judge_mode": "node"}, "nodes": places}), encoding="utf-8")
    return {"golden": golden, "weights": wdir, "jd": jd, "run": tmp / "RUN", "refs": refs}
