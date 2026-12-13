"""Technical golden set, level 2: the invented job T-L2 as the scan leaves it (design: tech-golden.md).

l2/T-L2/transcripts/*.md   the scan's page transcripts (invented words and figures, no firm data)
l2/T-L2/pages.json         every page of the job's files, read or not (fillcheck's sheet list)
l2/T-L2/keyset-answer.json the key set call's answer, canned (no model)
l2/T-L2/house-answers.json the house calls' answers, canned (no model)

scan(tmp) copies the job into a temp folder (the key set and house write beside the scan, never in the repo).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from extract import keyset as KS

JOB = Path(__file__).parent / "l2" / "T-L2"
DIC = json.loads(KS.DICTIONARY.read_text(encoding="utf-8"))
NODES = KS.dict_nodes(DIC)


def scan(tmp: Path) -> Path:
    out = tmp / "T-L2"
    shutil.copytree(JOB / "transcripts", out / "transcripts")
    shutil.copy(JOB / "pages.json", out / "pages.json")
    return out


def read(name: str) -> dict:
    return json.loads((JOB / name).read_text(encoding="utf-8"))


def entry(row: list) -> dict:
    """One compact entry of the canned answer, whole: the fields the model copies from the dictionary added."""
    i, node, storeys, rung, page, label, rows = row[:7]
    loc = row[7] if len(row) > 7 else {"page": page, "label": label}
    n = NODES[node]
    e = {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
         "type": {"status": "confirmed", "rung": rung, "page": page, "label": label, "codes": [],
                  "axes": dict(n.get("type") or {})},
         "locator": loc, "buildings": ["B1"], "storeys": storeys, "rooms": [], "rows": rows, "flags": [],
         "unit": n["unit"] or "item"}
    return e


def keyset_answer(edit=None) -> dict:
    a = read("keyset-answer.json")
    a.pop("_about")
    a["entries"] = [entry(r) for r in a["entries"]]
    if edit:
        edit(a)
    return a


def canned(answer: dict):
    """The model call, canned: every prompt gets the same answer (no model, no cost)."""
    text = json.dumps(answer)

    def call(prompt: str):
        return text, 0.0, 0.0
    return call


ROUTE = (("frame", "STOREYS OF THE KEY SET"), ("env", '"entry": "e14"'), ("int", '"entry": "e8"'),
         ("svc", '"entry": "e3"'))


def house_call(answers: dict):
    """The house calls, canned: the frame call and each entries call (env, int, svc) by what its prompt holds."""
    def call(prompt: str):
        for name, mark in ROUTE:
            if mark in prompt:
                return json.dumps(answers[name]), 0.0, 0.0
        raise AssertionError("a house call the canned answers do not cover")
    return call


def house_answers(guess: str | None = None) -> dict:
    """The canned house answers; guess "small" or "mm": the resin floor measured off the sketch instead."""
    a = read("house-answers.json")
    if guess:
        a["int"]["results"] = [r for r in a["int"]["results"] if r["entry"] != "e13"] + [a["guess_e13"][guess]]
    return a


def frozen_keyset(tmp: Path, rules=("rung5", "sheetroles", "citeviews")) -> tuple[Path, Path]:
    """The scan, the canned key set built, checked and frozen, then the rebuild rules: (scan folder, keyset.json)."""
    out = scan(tmp)
    ks, probs, _ = KS.build(out, "T-L2", canned(keyset_answer()), DIC, "canned", retries=0)
    f = KS.freeze(KS.run_folder(out, DIC), ks, probs)
    for rule in rules:
        assert KS.rebuild(out, f.parent, DIC, rule) == 0
    return out, f
