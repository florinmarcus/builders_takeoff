"""Scratch (W1.228): a fresh AI session labels the ids measure.py found, and traces what it missed.

    python proto/w1228/label.py RUN_DIR [--model opus]

It sees the pictures only: no count, no measured length. Writes labels.json and the raw answer beside it.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

PROMPT = """You label a building plan for an estimator. In ./pictures: plan_r*_c*.png are overlapping tiles of one plan
sheet; legend.png its wall types legend; context.png the same floor's general plan; sections.png sections through it.
The tick marks and numbers along each tile's top and left are pixel positions on the whole sheet (10 pixels = 1 mm of
paper). Added by us: purple ids C1, C2 ... beside coloured wall strips a program found (one id can show on several
pieces of one strip), orange ids G1 ... in the gaps between pieces of one strip. Never estimate a length. Look at every
tile.

Answer with ONE JSON object only:
{"C": {"C1": {"kind": "inside wall|lining|not a wall", "status": "new|existing|cannot tell",
              "section": "1|2|3|4|none", "reaches": "soffit|ceiling|not shown",
              "at_gap": "G id or empty", "height": "V id or empty", "why": ""}},
 "G": {"G1": "door|glazed screen|nothing built|cannot tell"},
 "Y": {"<mark in the legend>": {"frame": "metal stud|timber stud|twin frame|shaft wall|block or brick|glazed|board on wall|not said"}},
 "missed": [{"type": "<mark>", "face_a_px": [x1,y1,x2,y2], "face_b_px": [x1,y1,x2,y2], "why": ""}],
 "beside": [{"C": "C1", "face_a_px": [x1,y1,x2,y2], "face_b_px": [x1,y1,x2,y2], "why": ""}],
 "doubts": [""]}

- C, every id. "inside wall": space on both sides of it, or boxing that stands on its own. "lining": a new layer against
  or just in front of an existing wall that runs behind it along most of its length.
- section and reaches: does one of the drawn sections cut THIS strip's wall? Match by the rooms each side of the cut.
  Say the section, and whether the wall is drawn up to the underside of the structure above (soffit) or stops at the
  ceiling line. If no section cuts it, "none" and "not shown". Do not carry a height over from another wall. A section
  that shows the wall over a door in the same strip counts; one that shows only a wall over a glazed screen does not.
- at_gap: when the section cuts the strip at one of its gaps (a door), that gap's id; else empty.
- height: when a section cuts it, the printed dimension chain (V ids below) that measures the storey at that wall from
  the floor up; else empty. Pick the id only, never write a number.
- G, every id: what stands in the gap. A glazed screen carries its own mark (CW ...), even if it holds a door.
- missed: any new wall in the legend's colours with no C id. Usually none.
- beside: for each C strip, an existing wall drawn parallel to it and closer than about 60 pixels (face to face) along
  part or all of its length: its two faces, read off the drawn thin grey lines. Not walls it only meets at an end or
  that run on in its own line.
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    measured = json.loads((a.run / "measured.json").read_text())
    chains = "\nPrinted height chains on sections.png (parts top down; place in % of the sheet from its top left):\n" + \
        "\n".join(f"- {v['id']}: {v['parts_mm_top_down']} at {v['at_percent_of_sheet']}" for v in measured["heights"])
    cmd = ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", "Read",
           "--model", a.model, "--output-format", "json", PROMPT + chains]
    r = subprocess.run(cmd, cwd=a.run, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1500)
    (a.run / "labels_raw.json").write_text(r.stdout)
    text = json.loads(r.stdout)["result"]
    got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    want = {c["id"] for c in measured["candidates"]}
    if set(got["C"]) != want:
        raise SystemExit(f"labels for {sorted(set(got['C']) ^ want)} missing or unknown")
    (a.run / "labels.json").write_text(json.dumps(got, indent=1))
    print(f"{len(got['C'])} candidates, {len(got['G'])} gaps labelled; {len(got['missed'])} missed, "
          f"{len(got['beside'])} beside")


if __name__ == "__main__":
    main()
