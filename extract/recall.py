"""Reading recall against the text layer (ADR 0028, step 4). Plain code, no model.

Where a drawing has a text layer, it is an answer key that no model wrote. From it we take the dimension figures
(whole numbers of 2 to 5 digits) and the tags (W-09, D-01, RFL03, wall types). From the transcription's json we take
the same. Counted as multisets per page:

- recall: share of text-layer figures (tags) that the transcription also has;
- not in the text layer: transcription figures (tags) the text layer does not have (misreads or invented).

Grid labels, years and drawing numbers can sit in the figures too; both sides are counted the same way, so the
comparison stays fair even if neither is perfectly clean.

    python -m extract.recall OUT_DIR
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from extract.validate import facts, split

FIG = re.compile(r"^\d{2,5}$")
TAG = re.compile(r"^[A-Z]{1,4}-?\d{1,3}[A-Z]?$")


def norm_tag(t: str) -> str:
    return t.replace("-", "").upper()


def tags_in(text: str) -> list[str]:
    """Tags in a piece of text, as the text layer would split them: "1 W-01" and "1W_01" give W01."""
    out = []
    for tok in str(text).replace("_", "-").split():
        tok = tok.strip("()[],;:").upper()
        if not TAG.match(tok) and re.match(r"^\d[A-Z]", tok) and TAG.match(tok[1:]):
            tok = tok[1:]                                 # a floor prefix printed against the tag
        if TAG.match(tok):
            out.append(norm_tag(tok))
    return out


def place(w: dict) -> tuple:
    return (w["text"], round(w["x0"] / 5), round(w["y0"] / 5))


def boilerplate(out: Path) -> set[tuple]:
    """Words printed at the same place on at least half the sheets (min 3): the title block. Not part of the key."""
    seen, n = Counter(), 0
    for wp in (out / "pages").glob("*/words.json"):
        n += 1
        seen.update({place(w) for w in json.loads(wp.read_text())})
    return {k for k, c in seen.items() if c >= max(3, n / 2)}


def key_from_words(words: list[dict], skip: set = frozenset()) -> tuple[Counter, Counter]:
    words = [w for w in words if place(w) not in skip] if skip else words
    figs = Counter(w["text"] for w in words if FIG.match(w["text"]))
    tags = Counter(norm_tag(w["text"]) for w in words if TAG.match(w["text"]))
    return figs, tags


def from_text(body: str) -> tuple[Counter, Counter]:
    """Everything the transcript wrote, markdown and json: did the reader see it at all?"""
    figs = Counter(re.findall(r"(?<![\d.])\d{2,5}(?![\d.])", body.replace(",", "")))
    return figs, Counter(tags_in(re.sub(r"[\"{}]", " ", body)))


def from_transcript(f: dict) -> tuple[Counter, Counter]:
    figs = Counter()
    for d in f.get("dimensions") or []:
        t = figure_of(d)
        if t:
            figs[t] += 1
    tags = Counter(x for t in f.get("tags") or [] if isinstance(t, dict) for x in tags_in(t.get("tag") or ""))
    for tok in table_tokens(f):                          # table cells, split into words as the text layer is
        if FIG.match(tok):
            figs[tok] += 1
        elif TAG.match(tok):
            tags[norm_tag(tok)] += 1
    return figs, tags


def table_tokens(f: dict) -> list[str]:
    out = []
    for t in f.get("tables") or []:
        for row in t.get("rows") or [] if isinstance(t, dict) else []:
            for cell in row if isinstance(row, list) else []:
                out += [w.strip("()[],;:") for w in str(cell).split()]
    for sp in f.get("specs") or []:                     # spec notes as printed
        if isinstance(sp, dict):
            out += [w.strip("()[],;:") for w in str(sp.get("text") or "").split()]
    return out


def figure_of(d: dict) -> str | None:
    """The printed figure of one dimension. Its text can carry words ("floor to floor 2688"): take the number that
    equals its mm, else the only number in the text."""
    if "\u00b0" in str(d.get("text") or ""):          # an angle, not a length
        return None
    nums = re.findall(r"(?<![\d.])\d{2,5}(?![\d.])", str(d.get("text") or "").replace(",", ""))
    mm = d.get("mm")
    if isinstance(mm, (int, float)) and str(int(mm)) in nums:
        return str(int(mm))
    return nums[0] if len(nums) == 1 else None


def compare(key: Counter, got: Counter) -> dict:
    hit = sum((key & got).values())
    return {"key": sum(key.values()), "got": sum(got.values()), "hit": hit,
            "recall": round(hit / sum(key.values()), 3) if key else None,
            "not_in_key": sum((got - key).values()),
            "precision": round(hit / sum(got.values()), 3) if got else None}


def page_recall(out: Path, ref: str, skip: set = frozenset()) -> dict | None:
    words_p = out / "pages" / ref / "words.json"
    tr = out / "transcripts" / f"{ref}.md"
    if not words_p.exists() or not tr.exists():
        return None
    body = split(tr.read_text(encoding="utf-8"))[1]
    f = facts(body)
    if f is None:
        return {"ref": ref, "error": "no json"}
    kf, kt = key_from_words(json.loads(words_p.read_text()), skip)
    gf, gt = from_transcript(f)
    af, at = from_text(body)
    return {"ref": ref, "figures": compare(kf, gf), "tags": compare(kt, gt),
            "seen_figures": compare(kf, af)["recall"], "seen_tags": compare(kt, at)["recall"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.recall", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    tot = {"figures": Counter(), "tags": Counter()}
    skip = boilerplate(a.out)
    print(f"title block: {len(skip)} words at the same place on half the sheets or more, left out of the key")
    for tr in sorted((a.out / "transcripts").glob("*.md")):
        r = page_recall(a.out, tr.stem, skip)
        if not r or "error" in r:
            print(f"{tr.stem}: {r and r['error']}")
            continue
        for k in ("figures", "tags"):
            tot[k].update({x: r[k][x] for x in ("key", "got", "hit", "not_in_key")})
        f, t = r["figures"], r["tags"]
        print(f"{r['ref']}: figures {f['hit']}/{f['key']} ({f['recall']}), not in key {f['not_in_key']} | "
              f"tags {t['hit']}/{t['key']} ({t['recall']}), not in key {t['not_in_key']} | "
              f"seen anywhere: figures {r['seen_figures']}, tags {r['seen_tags']}")
    for k, c in tot.items():
        if c["key"]:
            print(f"ALL {k}: recall {c['hit']}/{c['key']} = {c['hit'] / c['key']:.0%}, "
                  f"not in key {c['not_in_key']} of {c['got']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
