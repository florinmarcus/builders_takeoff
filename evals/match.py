"""Pair our lines with the firm's lines (W1.16, ADR 0017). Plain code, no model.

Two lines can pair when their units agree and their sections agree (a line with no section can pair with any
section). Their descriptions are turned into keys with the kept word list (words.json: one key per group of words
that mean the same, in our own words), and scored by overlap (Jaccard). Pairs are made best first, each line used
once, from MIN_SCORE up. What is left is listed for the judge later.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from takeoff.review import effective_line

WORDS_PATH = Path(__file__).with_name("words.json")
MIN_SCORE = 0.25


class Words:
    def __init__(self, data: dict):
        self.version = data.get("version")
        self.ignore = set(data.get("ignore", []))
        self.phrases: list[tuple[str, str]] = []             # (phrase, key), longest first
        self.single: dict[str, str] = {}
        for key, words in data["groups"].items():
            for w in [key, *words]:
                (self.phrases.append((w, key)) if " " in w else self.single.setdefault(w, key))
        self.phrases.sort(key=lambda p: -len(p[0]))

    @classmethod
    def load(cls, path: Path | str = WORDS_PATH) -> "Words":
        return cls(json.loads(Path(path).read_text()))

    def keys(self, text: str) -> set[str]:
        t = " " + re.sub(r"[^a-z0-9\- ]+", " ", text.lower()) + " "
        out = set()
        for phrase, key in self.phrases:
            if f" {phrase} " in t:
                out.add(key)
                t = t.replace(f" {phrase} ", " ")
        for w in t.split():
            if w in self.ignore or re.fullmatch(r"[\d.\-]+", w) or len(w) < 2:
                continue
            out.add(self.single.get(w, self.single.get(w.rstrip("s"), w)))
        return out


def our_lines(review: dict) -> list[dict]:
    """Our lines as they stand (after builder changes), removed lines left out, with their section."""
    out = []
    for sec in review["sections"]:
        for ln in sec["lines"]:
            eff = effective_line(ln)
            if not eff["removed"]:
                out.append({"ref": eff["ref"], "section": sec["id"], "description": eff["description"],
                            "quantity": eff["quantity"], "unit": eff["unit"], "basis": eff["source"]["basis"]})
    return out


def similarity(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def match(ours: list[dict], theirs: list[dict], words: Words | None = None, min_score: float = MIN_SCORE) -> dict:
    """{'pairs': [(our_ref, their_ref, score)], 'missed': [their refs], 'added': [our refs]}"""
    words = words or Words.load()
    ok = {ln["ref"]: words.keys(ln["description"]) for ln in ours}
    tk = {ln["ref"]: words.keys(ln["description"]) for ln in theirs}
    cands = []
    for o in ours:
        for t in theirs:
            if o["unit"] != t["unit"] or (t.get("section") and o.get("section") and t["section"] != o["section"]):
                continue
            s = similarity(ok[o["ref"]], tk[t["ref"]])
            if s >= min_score:
                cands.append((s, o["ref"], t["ref"]))
    cands.sort(key=lambda c: (-c[0], c[1], c[2]))
    used_o, used_t, pairs = set(), set(), []
    for s, o, t in cands:
        if o not in used_o and t not in used_t:
            used_o.add(o); used_t.add(t)
            pairs.append((o, t, round(s, 3)))
    return {"pairs": pairs,
            "missed": [t["ref"] for t in theirs if t["ref"] not in used_t],
            "added": [o["ref"] for o in ours if o["ref"] not in used_o]}
