"""The estimator's review file from a house-route draft (W1.42, P164): a translator between Take-off and Review file.

Anti-corruption layer (domain-model.md, context map): draft v13 (`draft.json`) in, `review.v1.json` out. One job:
put each draft line, source, assumption and question where the review file schema has a home for it. One validator:
the review file's own check (`takeoff.review.validate`); a file that fails it is never written. Plain code, no model.

    python -m extract.review_file OUT --job F-0xx [--to DIR] [--date YYYY-MM-DD]

OUT is the scan folder the draft was made in: `OUT/draft13/draft.json`, `OUT/pages.json`, `OUT/transcripts/`. The
file goes to `OUT/review/review.v1.json` (or `--to`). Rules (architecture/design/review-file.md, "From a house-route
draft"):
- a line with a quantity is a review line; its basis: `assumed` when the draft flags it, `scaled` when a source is
  measured by code off the drawing (RS-, OL-, WR-, RP-), `counted` for nr, else `dimensioned`. Main drawing = the
  first page a source cites; the other pages go in `also`. Every source id, ref and working goes in how measured.
- a line with no quantity (an item, or a thing the house could not measure) is a question in its section, never a
  line with a number made up. So is a quantity whose sources cite no drawing page (its working kept in the text).
- a total row is left out: its parts are the lines and carry its quantity.
- each question goes to its line, else its entry's line, else its node's section, else Provisional sums, exclusions
  and assumptions (a question about the whole job).
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

from takeoff.review import SECTION_IDS, SECTIONS, UNITS, validate

SCHEMA = "review.v0"
JOB_WIDE = "provisional_exclusions"
# NRM 1 group -> review section (ADR 0004's 15 sections). Agrees with the plugin's nrm1-map.v1.json wherever that
# map names a code (a test checks); it covers every group in the dictionary. An element listed apart wins.
GROUP_SECTION = {
    "0.1": "demolition_openings", "0.2": "demolition_openings", "0.3": "demolition_openings",
    "1.1": "groundworks_drainage",
    "2.1": "frame_upper_floors", "2.2": "frame_upper_floors", "2.3": "roof", "2.4": "internal_walls_stairs",
    "2.5": "external_walls", "2.6": "windows_doors", "2.7": "internal_walls_stairs", "2.8": "windows_doors",
    "3.1": "finishes", "3.2": "finishes", "3.3": "finishes", "4.1": "fittings",
    "5": "services", "7": "demolition_openings",
    "8.1": "groundworks_drainage", "8.2": "external_works", "8.3": "external_works", "8.4": "external_works",
    "8.5": "external_works", "8.6": "groundworks_drainage", "8.7": "external_works", "8.8": "external_works",
    "9": "preliminaries", "13": "provisional_exclusions"}
ELEMENT_SECTION = {"1.1.3": "ground_floor"}
# Elements whose insulation layer the review file keeps in its own section (nrm1-map.v1.json: insulation).
INSULATION_ELEMENTS = ("1.1.3", "2.2.1", "2.3.2", "2.5.1", "2.7.1")
SCALED_REF = re.compile(r"^(RS|OL|WR|RP)-(P\d+)")      # measured by code off a sheet's geometry: scaled
PAGE_REF = re.compile(r"^(P\d+)(?=[:/]|$)")            # a figure printed on a page: P004:p1, P005:s1/r3, P007
CHECKED_REF = re.compile(r"^RS-(P\d+)")                # room sizes are made only where the scale bar agrees
KG_PER_T = 1000


class TranslationError(Exception):
    """The draft cannot become a review file; each problem names its line or rule."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


# ---------------------------------------------------------------- sections

def code_of(line: dict) -> str:
    """The NRM 1 code a draft line is measured to: the first word of its section ("2.5.1 external walls")."""
    return str(line.get("section") or "").split(" ")[0]


def section_of(code: str, layer: str | None = None, node: str | None = None) -> str:
    """Review section for an NRM 1 code; an insulation layer of a floor, wall or roof goes to Insulation. An unknown
    code raises: no silent default."""
    if code.startswith(INSULATION_ELEMENTS) and (layer == "insulation" or "insulation" in str(node or "")):
        return "insulation"
    parts = code.split(".")
    for i in range(len(parts), 0, -1):
        head = ".".join(parts[:i])
        if head in ELEMENT_SECTION:
            return ELEMENT_SECTION[head]
        if head in GROUP_SECTION:
            return GROUP_SECTION[head]
    raise TranslationError([f"NRM 1 code {code!r} has no review section (extract/review_file.py GROUP_SECTION)"])


# ---------------------------------------------------------------- drawings

def drawings_of(pages: list[dict], cards: dict[str, dict], cited: set[str], checked: set[str]) -> list[dict]:
    """One header drawing per sheet: every drawing page and every page a line cites, in page order. Number, title,
    revision and scale as the transcript's title block card prints them; "not read" when it does not."""
    per_file: dict[str, int] = {}
    for p in pages:
        per_file[p["file"]] = max(per_file.get(p["file"], 0), int(p["page"]))
    out = []
    for p in pages:
        if not (p.get("drawing") or p["ref"] in cited):
            continue
        c = cards.get(p["ref"]) or {}
        out.append({"id": f"D{len(out) + 1}", "file": p["file"], "sha256": p["sha256"], "pages": per_file[p["file"]],
                    "number": _text(c.get("drawing_number")) or f"not read (page {p['ref']})",
                    "title": _text(c.get("title")) or "not read",
                    "revision": _text(c.get("revision")) or "-",
                    "scale": _text(c.get("scale")) or "none",
                    "scale_check": scale_check(c, p["ref"] in checked), "_ref": p["ref"], "_page": int(p["page"])})
    return out


def scale_check(card: dict, checked: bool) -> dict:
    """The sheet's scale check: do not scale or no scale as printed; checked where the room sizes step found the
    scale bar agrees; else not checked (the house route reads printed figures; ruler.py is not in the route)."""
    if card.get("do_not_scale"):
        return {"status": "do_not_scale", "how": "The title block or notes say not to scale (transcript)."}
    if not _text(card.get("scale")):
        return {"status": "no_scale", "how": "No scale printed in the title block (transcript)."}
    if checked:
        return {"status": "checked", "how": "Scale bar agrees with the printed scale (room sizes step, ADR 0044)."}
    return {"status": "not_checked", "how": "Printed scale read from the title block; not checked against the bar."}


def _text(v) -> str:
    return str(v).strip() if v not in (None, "", [], {}) else ""


# ---------------------------------------------------------------- lines

def source_refs(line: dict, frame: dict[str, dict]) -> list[str]:
    """Every ref the line's sources cite, in order; then the refs the frame figures (FRn) rest on, level by level, so
    a page the line cites itself comes before a page only a frame figure cites."""
    level = [str(r) for s in line.get("sources") or [] for r in s.get("refs") or []] + \
        [str(r) for r in line.get("refs") or []]
    refs: list[str] = []
    for _ in range(6):
        nxt = []
        for r in level:
            if r not in refs:
                refs.append(r)
                nxt += [str(x) for x in (frame.get(r) or {}).get("refs") or []]
        level = nxt
    return refs


def page_of(ref: str) -> str | None:
    m = SCALED_REF.match(ref) or PAGE_REF.match(ref)
    return m.group(m.lastindex) if m else None


def basis_of(line: dict, refs: list[str]) -> str:
    if "assumed" in (line.get("flags") or []):
        return "assumed"
    if any(SCALED_REF.match(r) for r in refs):
        return "scaled"
    return "counted" if line.get("unit") == "nr" else "dimensioned"


def how_measured(line: dict, unit_note: str) -> str:
    """The house's working for each source, its refs, the assumptions, the type, and the draft line it came from."""
    parts = []
    for s in line.get("sources") or []:
        parts.append(f"{s.get('id')}: {s.get('basis') or 'no working given'} [{', '.join(map(str, s.get('refs') or []))}]")
    if not parts:
        parts.append(str(line.get("basis") or "no working given"))
    for a in line.get("assumptions") or []:
        parts.append(f"Assumed {a.get('id')}: {a.get('what')} = {a.get('value')}" +
                     (f" ({a['why']})" if a.get("why") else ""))
    if line.get("refs"):
        parts.append("Writer refs: " + ", ".join(map(str, line["refs"])))
    t = f"Type {line.get('type_status') or 'not given'}"
    if line.get("type_codes"):
        t += " " + ", ".join(map(str, line["type_codes"]))
    if line.get("type_label"):
        t += f" ({line['type_label']})"
    parts.append(t)
    parts.append(f"Draft line {line.get('line_id')}, node {line.get('node')}" + (f"; {unit_note}" if unit_note else ""))
    return ". ".join(p.rstrip(". ") for p in parts) + "."


def quantity_and_unit(line: dict) -> tuple[float, str, str]:
    """The quantity in a review unit. kg becomes t (divided by 1000, said in how measured); any other unit off the
    review file's list is refused, never guessed."""
    q, unit = line["quantity"], line.get("unit")
    if isinstance(q, bool) or not isinstance(q, (int, float)) or q < 0:
        raise TranslationError([f"line {line.get('line_id')}: quantity {q!r} is not a number of 0 or more"])
    if unit == "kg":
        return round(q / KG_PER_T, 6), "t", f"measured {q:g} kg, shown in t"
    if unit not in UNITS:
        raise TranslationError([f"line {line.get('line_id')}: unit {unit!r} has no home in the review file "
                                f"({', '.join(UNITS)})"])
    return q, unit, ""


# ---------------------------------------------------------------- the file

def translate(draft: dict, pages: list[dict], cards: dict[str, dict], house: dict | None, dictionary: dict,
              job: str, saved_at: str) -> tuple[dict, dict]:
    """(review.v1 dict, report). Refuses a draft whose key check failed: the estimator never gets a broken draft."""
    kc = draft.get("key_check") or {}
    if not draft.get("v13") or not kc.get("ok"):
        raise TranslationError(["the draft is not a v13 draft whose key check passed (draft.json key_check.ok)"])
    frame = {f["id"]: f for f in (house or {}).get("frame") or [] if isinstance(f, dict) and f.get("id")}
    by_ref = {p["ref"]: p for p in pages}
    real = [ln for ln in draft["lines"] if not ln.get("total")]
    measured = [ln for ln in real if ln.get("quantity") is not None]
    refs_of = {ln["line_id"]: source_refs(ln, frame) for ln in measured}
    cited = {pg for rs in refs_of.values() for r in rs if (pg := page_of(r)) in by_ref}
    checked = {m.group(1) for rs in refs_of.values() for r in rs if (m := CHECKED_REF.match(r))}
    drawings = drawings_of(pages, cards, cited, checked)
    sheet = {d["_ref"]: d for d in drawings}

    lines_in: dict[str, list[dict]] = {s: [] for s in SECTION_IDS}
    ref_of: dict[str, str] = {}               # draft line_id -> review ref
    section_line: dict[str, str] = {}         # draft line_id -> section (lines with no quantity too)
    questions: list[dict] = []
    report = {"lines": 0, "totals_left_out": len(draft["lines"]) - len(real), "no_quantity_as_question": 0,
              "assumed": 0, "scaled": 0, "no_page_as_question": 0, "questions": 0, "job_wide_questions": 0,
              "writer_problems": list(draft.get("problems") or [])}

    def ask(section, text, line_ref=None):
        q = {"id": "", "section": section, "text": text.strip(), "asked_in_version": 1, "answers": []}
        if line_ref:
            q["line_ref"] = line_ref
        if q["text"] and not any(x["section"] == section and x.get("line_ref") == line_ref and x["text"] == q["text"]
                                 for x in questions):
            questions.append(q)

    for ln in real:
        sec = section_of(code_of(ln), (ln.get("key") or {}).get("layer") or ln.get("layer"), ln.get("node"))
        section_line[ln["line_id"]] = sec
        desc = _text(ln.get("description")) or _text(ln.get("what")) or str(ln.get("node"))
        if ln.get("quantity") is None:              # rule 4: a question, never a number made up
            report["no_quantity_as_question"] += 1
            ask(sec, f"No quantity for: {desc}. {ln.get('basis') or ''}")
            for t in ln.get("questions") or []:
                ask(sec, t)
            continue
        q, unit, unit_note = quantity_and_unit(ln)
        refs = refs_of[ln["line_id"]]
        on = list(dict.fromkeys(pg for r in refs if (pg := page_of(r)) in sheet))
        if not on:                  # rule 4: a quantity with no drawing page is not a line; ask, keeping its working
            report["no_page_as_question"] += 1
            ask(sec, f"Measured {q:g} {unit} for: {desc}. No drawing page is cited ({how_measured(ln, unit_note)}) "
                     f"Which drawing does it come from?")
            for t in ln.get("questions") or []:
                ask(sec, t)
            continue
        n = SECTION_IDS.index(sec) + 1
        ref = f"{n}.{len(lines_in[sec]) + 1}"
        if len(lines_in[sec]) >= 999:
            raise TranslationError([f"section {sec}: more than 999 lines"])
        basis = basis_of(ln, refs)
        main = sheet[on[0]]
        source = {"how_measured": how_measured(ln, unit_note), "basis": basis, "drawing": main["id"],
                  "page": main["_page"]}
        also = [{"drawing": sheet[pg]["id"], "page": sheet[pg]["_page"]} for pg in on[1:]]
        if also:
            source["also"] = also
        line = {"ref": ref, "description": desc, "quantity": q, "unit": unit, "source": source}
        if re.fullmatch(r"\d+(\.\d+){0,3}", code_of(ln)):
            line["nrm1_code"] = code_of(ln)
        line |= {"origin": "step1", "added_in_version": 1, "changes": []}
        lines_in[sec].append(line)
        ref_of[ln["line_id"]] = ref
        report["lines"] += 1
        for t in ln.get("questions") or []:
            ask(sec, t, ref)
        if basis == "assumed":
            report["assumed"] += 1
            for a in ln.get("assumptions") or []:
                ask(sec, f"Assumed: {a.get('what')} = {a.get('value')}. Please confirm.", ref)
            if not any(x.get("line_ref") == ref for x in questions):
                ask(sec, "This quantity rests on an assumption (see how measured). Please confirm.", ref)
        if basis == "scaled":
            report["scaled"] += 1
            d = main
            if d["scale_check"]["status"] in ("no_scale", "do_not_scale"):
                source["basis"] = "assumed"
                report["assumed"] += 1
                ask(sec, f"Measured by scale from {d['number']}, which is marked "
                         f"{d['scale_check']['status'].replace('_', ' ')}. Please give the figure.", ref)
            elif d["scale_check"]["status"] == "not_checked":
                ask(sec, f"Scaled from {d['number']} ({d['scale']}); the scale is not checked. Please confirm.", ref)

    entry_lines: dict[str, list[str]] = {}
    for ln in real:
        entry_lines.setdefault(str(ln.get("entry")), []).append(ln["line_id"])
    node_section = _node_sections(dictionary)
    for dq in draft.get("questions") or []:
        text = _text(dq.get("q"))
        lid = dq.get("line_id")
        if not lid and dq.get("entry") and str(dq["entry"]) in entry_lines:
            lid = entry_lines[str(dq["entry"])][0]
        if lid and lid in section_line:
            ask(section_line[lid], text, ref_of.get(lid))
        elif dq.get("node") and (sec := node_section(str(dq["node"]))):
            ask(sec, text)
        else:
            report["job_wide_questions"] += 1
            ask(JOB_WIDE, text)

    for k, q in enumerate(questions, start=1):
        q["id"] = f"Q{k}"
    report["questions"] = len(questions)
    asked = {q["section"] for q in questions}
    sections = []
    for sid, title in SECTIONS:
        ls = lines_in[sid]
        if not ls and sid not in asked:
            sections.append({"id": sid, "title": title, "status": "not_applicable",
                             "reason": "The key set lists no work for this section on these drawings.",
                             "lines": [], "notes": []})
            continue
        sections.append({"id": sid, "title": title, "status": "applies",
                         "confidence": confidence([ln for ln in real if section_line[ln["line_id"]] == sid], ls),
                         "lines": ls, "notes": []})
    review = {"schema": SCHEMA, "version": 1, "saved_at": saved_at, "made_by": "step1",
              "header": {"job": {"id": job, "title": job},
                         "drawings": [{k: v for k, v in d.items() if not k.startswith("_")} for d in drawings]},
              "sections": sections, "questions": questions}
    problems = validate(review)
    if problems:
        raise TranslationError(["the review file fails its own check: " + p for p in problems])
    return review, report


def confidence(draft_lines: list[dict], lines: list[dict]) -> dict:
    """The four dimensions, by fixed rules over the section's draft lines (the draft has no confidence of its own)."""
    n, m = len(draft_lines), len(lines)
    guess = sum(1 for ln in lines if ln["source"]["basis"] == "assumed")
    on_page = sum(1 for ln in lines if "drawing" in ln["source"])
    typed = sum(1 for ln in draft_lines if ln.get("type_status") == "confirmed")

    def lvl(good, part, why):
        return {"level": "good" if good else ("partial" if part else "missing"), "reason": why}
    return {
        "drawings": lvl(m and on_page == n, on_page, f"{on_page} of {n} draft lines measured from a cited sheet"),
        "dimensions": lvl(m and m == n and not guess, m,
                          f"{m} of {n} draft lines have a quantity; {guess} rest on an assumption"),
        "specification": lvl(n and typed == n, typed, f"{typed} of {n} draft lines have a confirmed type"),
        "consistency": lvl(True, True, "The draft's key check passed: every house quantity in one line, totals "
                                       "equal to the house"),
    }


def _node_sections(dictionary: dict):
    """A writer's node or node prefix ("floor_finish") -> the section of the first dictionary node it names."""
    codes = {}
    for g in dictionary.get("groups") or []:
        codes[g["other"]] = g["nrm"]
        for e in g["elements"]:
            for n in e["nodes"]:
                codes[n["id"]] = e["nrm"]

    def find(node: str) -> str | None:
        hit = codes.get(node) or next((c for i, c in codes.items() if i.startswith(node + ".")), None)
        return section_of(hit, node=node) if hit else None
    return find


# ---------------------------------------------------------------- edges: files

def read_cards(transcripts: Path) -> dict[str, dict]:
    """{page ref: title block card} from the transcripts' json block (transcribe.vN.md)."""
    from extract.validate import facts, split
    out = {}
    for p in sorted(transcripts.glob("*.md")):
        c = facts(split(p.read_text(encoding="utf-8"))[1])
        if c is not None:
            out[p.stem] = c
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.review_file", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="the scan folder: draft13/draft.json, pages.json, transcripts/")
    ap.add_argument("--job", required=True, help="the job id for the header (F-0xx, T-L3)")
    ap.add_argument("--draft", type=Path, help="default OUT/draft13/draft.json")
    ap.add_argument("--to", type=Path, help="folder for review.v1.json (default OUT/review)")
    ap.add_argument("--date", default=datetime.date.today().isoformat(), help="saved_at, YYYY-MM-DD")
    a = ap.parse_args(argv)
    from extract.keyset import DICTIONARY
    draft_path = a.draft or a.out / "draft13" / "draft.json"
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    pages = json.loads((a.out / "pages.json").read_text(encoding="utf-8"))["pages"]
    hp = Path(str((draft.get("inputs") or {}).get("house") or ""))
    house = json.loads(hp.read_text(encoding="utf-8")) if hp.is_file() else None
    dic = json.loads(DICTIONARY.read_text(encoding="utf-8"))
    to = a.to or a.out / "review"
    target = to / "review.v1.json"
    if target.exists():
        print(f"refused: {target} exists; a review file is never overwritten (step 2 writes v2)", file=sys.stderr)
        return 2
    try:
        review, rep = translate(draft, pages, read_cards(a.out / "transcripts"), house, dic, a.job, a.date)
    except TranslationError as e:
        print("refused:\n- " + "\n- ".join(e.problems), file=sys.stderr)
        return 2
    to.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(review, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{target}: {rep['lines']} lines, {rep['questions']} questions ({rep['job_wide_questions']} job wide), "
          f"{rep['no_quantity_as_question']} no-quantity lines as questions, {rep['totals_left_out']} total rows left "
          f"out, {rep['assumed']} assumed, {rep['scaled']} scaled, {rep['no_page_as_question']} with no page (as questions)")
    for p in rep["writer_problems"]:
        print(f"  writer problem (from the draft): {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
