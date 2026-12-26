"""The drawings-only golden set (Florin, 15 Dec 2026, ADR 0073). Laptop or cloud: a new folder beside the ideal set.

We score only against what a drawing could show. The firm's take-offs were written at the end of delivery, not at
the time of selling, so they hold work no drawing shows. A firm line no drawing shows is not our miss: it is not in
the set we score against. Plain code, no model.

```
IDEAL/F-0xx/takeoff.*  + IDEAL/F-0xx/drawn-tags.json (python -m evals.drawn, ADR 0060)
   ─► keep class drawn or implied (ADR 0079; v1's unsure is implied); blank the rows of not_shown lines
      (row numbers, so refs, stay the same)
   ─► OUT/F-0xx/takeoff.*            same format, only the lines a drawing shows (or may show)
   ─► OUT/F-0xx/drawn-removed.json   removal log: ref, code, section, unit, qty, class, tag, pages searched (no firm text)
   ─► OUT/drawn-set.json             the marker: per job the hashes of the ideal file, the tags, the new file
   ─► approve: Florin reads the removal log; `approve` records it. Until then every scorer refuses the set.
```

    python -m evals.drawn_set --golden IDEAL --out IDEAL_DRAWN --jobs F-002 F-007 ...
    python -m evals.drawn_set approve --out IDEAL_DRAWN --by "Florin 15 Dec"

Every scorer reads firm lines through `evals.run.firm_takeoff`, which calls `require`: a golden folder that is not an
approved drawings-only set, a job it does not hold, or a take-off file changed since it was built is refused.
The ideal set is the input and is never changed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

MARKER, LOG_FILE = "drawn-set.json", "drawn-removed.json"
TAGS_FILE = "drawn-tags.json"                     # evals.drawn.TAGS_FILE (not imported: that module loads prompts)
CLASS = {"drawn": "drawn", "implied": "implied", "not_shown": "not_shown",  # evals.drawn.CLASS (ADR 0079)
         "unsure": "implied", "not_drawn": "not_shown"}                     # v1 tags read as their class
KEEP = ("drawn", "implied")                       # drawn + implied scored; v1's unsure is implied (in doubt, in)
ADR = "0073"


def klass(final: str | None) -> str | None:
    return CLASS.get(final or "")


class NotDrawnSet(Exception):
    """A scorer was given a golden folder that is not an approved drawings-only set (ADR 0073)."""


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _ref_row(ref: str) -> tuple[int, int]:
    """'P2.R15' -> (part 2, row 15); 'R15' -> (1, 15)."""
    m = re.fullmatch(r"(?:P(\d+)\.)?R(\d+)", ref)
    if not m:
        raise NotDrawnSet(f"firm ref {ref!r} is not a row ref")
    return int(m.group(1) or 1), int(m.group(2))


def _blank_csv(src: Path, dst: Path, rows: set[int]) -> None:
    from evals import importer
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    for n, row in enumerate(importer.read_rows(src), start=1):
        w.writerow([] if n in rows else row)
    dst.write_text(out.getvalue(), encoding="utf-8")


_ROW = re.compile(rb'<row\b[^>]*?\br="(\d+)"[^>]*?(?:/>|>.*?</row>)', re.S)


def _blank_xlsx(src: Path, dst: Path, rows_by_sheet: dict[str | None, set[int]]) -> None:
    """Drop the <row> elements of the removed rows from each sheet; every other zip member is copied as it is.
    Our reader (evals.importer) reads cached values, so a formula that pointed at a removed row keeps its value."""
    from evals import importer
    with zipfile.ZipFile(src) as z:
        parts = {importer.sheet_part(z, src.name, s): rows for s, rows in rows_by_sheet.items()}
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as o:
            for info in z.infolist():
                data = z.read(info.filename)
                if info.filename in parts:
                    drop = parts[info.filename]
                    data = _ROW.sub(lambda m: b"" if int(m.group(1)) in drop else m.group(0), data)
                o.writestr(info, data)


def _codes(job_dir: Path) -> dict[str, str]:
    p = job_dir / "nrm-tags.json"                   # judge_nrm's code cache, keyed by judge_nrm._key
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def check_tags(golden: Path, job: str) -> tuple[list[dict], dict] | str:
    """(firm lines, tags) when every firm line has a tag of today's text, else why not (the job is refused)."""
    from evals import judge as J
    from evals import judge_nrm as N
    tp = golden / job / TAGS_FILE
    if not tp.exists():
        return f"{job}: no {TAGS_FILE}; tag it first (python -m evals.drawn)"
    tags = json.loads(tp.read_text(encoding="utf-8"))
    firm = J.firm_lines(golden, job, ideal=True)
    miss = [f["ref"] for f in firm if f["ref"] not in tags]
    stale = [f["ref"] for f in firm if f["ref"] in tags and tags[f["ref"]].get("key") not in (None, N._key(f))]
    bad = [r for r, v in tags.items() if klass(v.get("final")) is None]
    if miss or stale or bad:
        return (f"{job}: tags do not fit the take-off (untagged {len(miss)}, text changed {len(stale)}, "
                f"no final tag {len(bad)}); tag it again (python -m evals.drawn)")
    return firm, tags


def build_job(golden: Path, out: Path, job: str, firm: list[dict], tags: dict) -> dict:
    from evals import run as R
    src_dir, dst_dir = golden / job, out / job
    src, cm = R.firm_takeoff(golden, src_dir, ideal=True)
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    shutil.copytree(src_dir, dst_dir)
    removed = [f for f in firm if klass(tags[f["ref"]]["final"]) not in KEEP]
    by_part: dict[int, set[int]] = {}
    for f in removed:
        p, n = _ref_row(f["ref"])
        by_part.setdefault(p, set()).add(n)
    dst = dst_dir / src.name
    if src.suffix.lower() == ".csv":
        _blank_csv(src, dst, by_part.get(1, set()))
    else:
        from evals import importer
        parts = importer._parts(cm)                 # the sheet of each part (a map with no parts: its own sheet)
        sheets: dict[str | None, set[int]] = {}
        for p, rows in by_part.items():
            sheets.setdefault(parts[p - 1].get("sheet"), set()).update(rows)
        kept_rows = {}
        for f in firm:
            if klass(tags[f["ref"]]["final"]) in KEEP:
                p, n = _ref_row(f["ref"])
                kept_rows.setdefault(parts[p - 1].get("sheet"), set()).add(n)
        clash = {s: sorted(r & kept_rows.get(s, set())) for s, r in sheets.items() if r & kept_rows.get(s, set())}
        if clash:
            raise NotDrawnSet(f"{job}: a row holds a kept line and a removed line (parts share a sheet): {clash}")
        _blank_xlsx(src, dst, sheets)
    codes = _codes(src_dir)
    from evals import judge_nrm as N
    log = [{"ref": f["ref"], "code": codes.get(N._key(f)), "section": f.get("section"), "unit": f.get("unit"),
            "qty": f.get("quantity"), "class": klass(tags[f["ref"]]["final"]), "tag": tags[f["ref"]].get("tag"),
            "final": tags[f["ref"]]["final"],
            "searched": tags[f["ref"]].get("searched")} for f in removed]
    (dst_dir / LOG_FILE).write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")
    from evals import importer
    left = importer.import_takeoff(dst, cm)["lines"]
    want = {f["ref"] for f in firm} - {f["ref"] for f in removed}
    if {f["ref"] for f in left} != want:
        raise NotDrawnSet(f"{job}: the new take-off does not hold exactly the kept lines; nothing trusted")
    return {"ideal_sha256": _sha(src), "tags_sha256": _sha(src_dir / TAGS_FILE), "takeoff": src.name,
            "takeoff_sha256": _sha(dst), "log_sha256": _sha(dst_dir / LOG_FILE),
            "lines": len(firm), "kept": len(want), "removed": len(removed)}


def build(golden: Path, out: Path, jobs: list[str]) -> dict:
    """Build the set for these jobs. Refuses (NotDrawnSet, nothing written) when any job is not tagged."""
    golden, out = Path(golden).resolve(), Path(out).resolve()
    if out == golden or golden in out.parents or out in golden.parents:
        raise NotDrawnSet("--out must be a new folder beside the ideal set, not inside it (the ideal set is kept)")
    if (golden / MARKER).exists():
        raise NotDrawnSet(f"{golden} is already a drawings-only set; give the ideal set")
    checked, why = {}, []
    for job in jobs:
        r = check_tags(golden, job)
        (why.append(r) if isinstance(r, str) else checked.__setitem__(job, r))
    if why:
        raise NotDrawnSet("refused, nothing written:\n" + "\n".join(why))
    out.mkdir(parents=True, exist_ok=True)
    for p in golden.iterdir():                      # columns.json, holdout.json, golden.vN.json ...
        if p.is_file():
            shutil.copy2(p, out / p.name)
    old = json.loads((out / MARKER).read_text(encoding="utf-8")) if (out / MARKER).exists() else {}
    res = {"adr": ADR, "keep": list(KEEP), "jobs": dict(old.get("jobs") or {}), "approved": None}
    for job, (firm, tags) in checked.items():
        res["jobs"][job] = build_job(golden, out, job, firm, tags)
    (out / MARKER).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def _logs_sha(out: Path, m: dict) -> str:
    return hashlib.sha256("".join(m["jobs"][j]["log_sha256"] for j in sorted(m["jobs"])).encode()).hexdigest()


def approve(out: Path, by: str) -> dict:
    """Florin has read the removal logs (AGENTS.md Measuring rule 5): the set may count."""
    out = Path(out)
    m = json.loads((out / MARKER).read_text(encoding="utf-8"))
    for j, v in m["jobs"].items():
        if _sha(out / j / LOG_FILE) != v["log_sha256"]:
            raise NotDrawnSet(f"{j}: the removal log changed since the build; build again")
    m["approved"] = {"by": by, "logs_sha256": _logs_sha(out, m)}
    (out / MARKER).write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    return m


def require(golden: Path, job: str) -> None:
    """Refuse unless golden is an approved drawings-only set holding this job, its take-off as built."""
    golden = Path(golden)
    mp = golden / MARKER
    if not mp.exists():
        raise NotDrawnSet(f"{golden.name}: not a drawings-only golden set (no {MARKER}). We score only against the "
                          f"drawings-only set (ADR 0073): python -m evals.drawn_set --golden IDEAL --out IDEAL_DRAWN")
    m = json.loads(mp.read_text(encoding="utf-8"))
    j = (m.get("jobs") or {}).get(job)
    if j is None:
        raise NotDrawnSet(f"{job}: not in the drawings-only set {golden.name}; tag it and build it first")
    if not m.get("approved") or m["approved"].get("logs_sha256") != _logs_sha(golden, m):
        raise NotDrawnSet(f"{golden.name}: removal logs not approved by Florin yet "
                          f"(python -m evals.drawn_set approve --out {golden.name} --by ...)")
    f = golden / job / j["takeoff"]
    if not f.exists() or _sha(f) != j["takeoff_sha256"]:
        raise NotDrawnSet(f"{job}: take-off changed since the drawings-only set was built; build it again")


def log_table(out: Path, job: str) -> str:
    log = json.loads((Path(out) / job / LOG_FILE).read_text(encoding="utf-8"))
    rows = [f"### {job}: {len(log)} lines removed (not shown: no sign on any page)", "",
            "| Ref | NRM code | Unit | Qty | Class | Tag | Pages searched |", "|---|---|---|---|---|---|---|"]
    for r in log:
        s = r.get("searched")
        s = ", ".join(map(str, s)) if isinstance(s, list) else (s or "-")
        rows.append(f"| {r['ref']} | {r.get('code') or '-'} | {r.get('unit') or '-'} | {r.get('qty')} | "
                    f"{r.get('class') or klass(r.get('final'))} | {r.get('tag')} | {s} |")
    return "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv[:1] == ["approve"]:
            ap = argparse.ArgumentParser(prog="python -m evals.drawn_set approve")
            ap.add_argument("--out", required=True, type=Path)
            ap.add_argument("--by", required=True, help="who read the removal logs, and when")
            a = ap.parse_args(argv[1:])
            approve(a.out, a.by)
            print(f"approved: {a.out.name}")
            return 0
        ap = argparse.ArgumentParser(prog="python -m evals.drawn_set", description=__doc__.split("\n")[0])
        ap.add_argument("--golden", required=True, type=Path, help="the ideal set (input, never changed)")
        ap.add_argument("--out", required=True, type=Path, help="the drawings-only set (new folder)")
        ap.add_argument("--jobs", required=True, nargs="+")
        a = ap.parse_args(argv)
        res = build(a.golden, a.out, a.jobs)
    except NotDrawnSet as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print("| Job | Firm lines | Kept (drawn or implied) | Removed (not shown) |\n|---|---|---|---|")
    for j in a.jobs:
        v = res["jobs"][j]
        print(f"| {j} | {v['lines']} | {v['kept']} | {v['removed']} |")
    print()
    for j in a.jobs:
        print(log_table(a.out, j))
    print("Not counted until Florin reads these logs: python -m evals.drawn_set approve --out ... --by ...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
