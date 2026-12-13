"""Report pages read by their text layer (W1.34, E72): drainage and asbestos surveys, and a ground report's summary
and recommendations pages. Plain code, no model.

```
pages.json (file skips) ──► pick: drainage survey, asbestos survey, ground report summary pages
        │                          │
        └── job PDFs ─► text layer ─► reports.json {ref, file, page, kind, title, text}
                                           │
                    keyset_inputs adds them as pages ─► sheet roles: source or check (sheetmap.ROLE)
```

They are not drawings: no quantity is measured from them. A drainage survey sources or checks 8.6 (existing runs,
lengths, depths, diameters), an asbestos survey 0.2 (removal before demolition), a ground report's summary checks the
foundations (1.: depth, water, contamination). Every other file skip stays one, judged by its title.

    python -m extract.reports OUT JOB_DIR
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FILE = "reports.json"
# (file words, page words that must show in the page's text, or None for every page, kind, title)
PICK = [
    (r"asbestos", None, "asbestos_survey", "asbestos survey report"),
    (r"cctv|drainage survey|drain survey|wincan", None, "drainage_survey", "drainage survey report"),
    (r"survey", r"\b(manhole|cctv|drain|sewer|chamber)\b", "drainage_survey", "drainage survey report"),
    (r"geotechnical|ground investigation|site investigation|borehole",
     "summary pages", "ground_report", "ground report summary"),
]
HEAD = 600              # a ground report page: a summary or comments heading in its first HEAD characters, or
                        # foundations with depth, groundwater or contamination anywhere on it
GROUND_HEAD = r"\b(summary|recommendations?|conclusions?|comments on)\b"
GROUND_BODY = r"\bfoundations?\b.*\b(depth|groundwater|contamina)"


def pick(file: str, text: str) -> tuple[str, str] | None:
    """(kind, title) for a report page to read, or None."""
    f = (file or "").lower()
    for rx, words, kind, title in PICK:
        if re.search(rx, f):
            if words is None:
                return kind, title
            t = text.lower()
            ok = bool(re.search(GROUND_HEAD, t[:HEAD]) or re.search(GROUND_BODY, t)) if kind == "ground_report" \
                else bool(re.search(words, t))
            if ok:
                return kind, title
    return None


def read(out: Path, job: Path) -> dict:
    import pymupdf
    from extract import sheetmap as M
    out, job = Path(out), Path(job)
    pg = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    pg = pg["pages"] if isinstance(pg, dict) else pg
    docs, got = {}, []
    for p in pg:
        if not M.skip_reason(p.get("file")) or not (job / str(p.get("file"))).exists():
            continue
        d = docs.setdefault(p["file"], pymupdf.open(str(job / p["file"])))
        text = " ".join(d[p["page"] - 1].get_text().split())
        k = pick(p["file"], text) if text else None
        if k:
            got.append({"ref": p["ref"], "file": p["file"], "page": p["page"], "kind": k[0], "title": k[1],
                        "text": text})
    res = {"why": "E72: survey and ground report pages read by their text layer", "pages": got}
    (out / FILE).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.reports", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("job_dir", type=Path)
    a = ap.parse_args(argv)
    res = read(a.out, a.job_dir)
    by = {}
    for p in res["pages"]:
        by[p["kind"]] = by.get(p["kind"], 0) + 1
    print(f"{a.out.name}: {len(res['pages'])} report pages {by}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
