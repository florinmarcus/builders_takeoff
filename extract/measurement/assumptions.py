"""Which house quantities rest on an assumption: the chain (ADR 0068 step 1; moved from extract/keyed.py). A house
fact: the draft reads it to flag a line assumed (AGENTS.md rule 4)."""
from __future__ import annotations

import re

ASSUMED_WORDS = re.compile(r"\b(assum\w*|typical\w*|taken as|presum\w*|guess\w*)\b", re.IGNORECASE)


INLINE_ASSUMPTION = re.compile(r"(?<![\w-])((?:[a-z]+_)?a\d{1,3})(?![\w-])")   # "(a1)", "a1 / tan", "env_a8"
TEXT_FIELDS = ("basis", "what", "note", "notes", "why", "text")


def house_assumed(house: dict | None) -> dict[str, list[dict]]:
    """Rule 4: per house quantity id, the assumptions it rests on. Anywhere in the chain (the quantity and the frame
    figures it cites, any depth): a cited assumption id; an assumption marker written in the text, cited or not
    ("(a1)", "a1 / tan 39", "env_a8"); or text saying assumed, typical or taken as. Read from the documents: not
    in the map. A marker that names no known assumption still counts (the text says it was assumed)."""
    h = house or {}
    amap = {a["id"]: a for a in h.get("assumptions") or [] if isinstance(a, dict) and a.get("id")}
    frame = {f["id"]: f for f in h.get("frame") or [] if isinstance(f, dict) and f.get("id")}

    def one(aid, where):
        a = amap.get(aid)
        if a is None:
            near = [k for k in amap if k.endswith("_" + aid)]
            pick = [k for k in near if k.startswith(where + "_")] or near
            a = amap.get(pick[0]) if len(pick) == 1 else None
        if a is not None:
            return {"id": a["id"], "what": a.get("what"), "value": a.get("value"), "why": a.get("why")}
        return {"id": aid, "what": f"assumption {aid} (not in the list)", "value": None, "why": None}

    def text_of(row):
        return " ".join(str(row.get(k)) for k in TEXT_FIELDS if isinstance(row.get(k), str))

    def from_text(row, rid, where):
        t = text_of(row)
        got = [one(m, where) for m in dict.fromkeys(INLINE_ASSUMPTION.findall(t))]
        if not got and ASSUMED_WORDS.search(t):
            got.append({"id": rid, "what": "basis", "value": None, "why": row.get("basis") or t})
        return got

    def walk(refs, seen):
        got = []
        for r in refs or []:
            if not isinstance(r, str):
                continue
            if r in amap:
                got.append(one(r, ""))
            elif r in frame and r not in seen:
                seen.add(r)
                f = frame[r]
                got += from_text(f, r, "frame")
                got += walk((f.get("refs") or []) + (f.get("pitch_refs") or []), seen)
        return got
    out = {}
    for q in h.get("quantities") or []:
        got = walk(q.get("refs"), set()) + from_text(q, q["id"], "")
        if got:
            out[q["id"]] = list({g["id"]: g for g in got}.values())
    return out
