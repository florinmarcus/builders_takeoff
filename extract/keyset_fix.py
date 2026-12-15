"""The inventory fix turn (W1.75): test 1 misses go back to the model once, then code merges, refreezes, rechecks.

Test 1 (extract/fillcheck.py) names what the drawings show or imply and the frozen inventory lacks. Catching is not
repair: on real F-007, 3 of 4 rebuilt inventories still had no foundation run and the house refused them (exit 4).
This stage asks ONE model call about the misses test 1 can give page evidence for (its `fixable` list: a foundation
plan's run 1.1.1 m, an abutment flashing 2.3.2 m, a printed item by unit such as a window sill 2.6.1 m, a joint to an
existing wall 7.1.1 m), and plain code does the rest.

```
frozen keyset.json ─► test 1 ─► fixable misses (rule, element, unit, allowed nodes, pages, word)
                                     │
   cited pages (transcripts) + those nodes ─► prompt keyset_fix.v1.md ─► ONE call (no fix turns: max_fixes 0)
                                     │
               per miss, one answer: entry (node, unit, pages, evidence words) | question | not on the drawings
                                     │
   code: entry evidence words must be on the page it cites; node in the miss's list; no quantity ── else refused
                                     │
   merge ─► general_to_confirm, conflicts, counts ─► check_keyset ─► refreeze as the next version (change log)
                                     │
                              test 1 again ─► what remains goes to the house gate as today (exit 4, or accept)
```

Never invent (rule 4): an entry with no page evidence, or evidence words not printed on the page it cites, is
refused by code and the miss stays. "Not on the drawings" adds nothing: the miss stays, its reason kept for the
person who writes an accept file. At most one turn per inventory: the change log says so, and a second run is a
no-op.

    python -m extract.keyset_fix OUT --job F-0xx --keyset OUT/keyset/<run>/keyset.json [--model opus] [--cache DIR]

Exit codes: 0 the turn ran, or had nothing to do (test 1 after it is the house gate's to judge, as before); 3 the
answer was no JSON object of the form (ModelAnswerError); 1 the inventory changed since its freeze.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from extract import fillcheck as FC
from extract import keyset as K
from extract import keyset_rules as R
from extract.tasks import Reply, run_task

PROMPT = Path(__file__).with_name("prompts") / "keyset_fix.v1.md"
RECORD = "fix_turn.json"
WHAT = "fix turn (W1.75): test 1 misses answered once by the model, each entry's page evidence checked by code"
QUANTITY_KEYS = {"quantity", "qty", "length", "area", "count", "value", "volume"}
MIN_WORDS = 3                                       # evidence shorter than this many characters is no evidence
# the words an entry's evidence must hold to name the item (our own words; NRM 1 by section number): a page that
# prints only "glazed roof" shows the roof, not the flashing where it meets a wall (bench T-FX02, run 2)
NAMES = {
    "1.1.1": r"foundation|footing|trench|\bstrip\b",
    "2.3.2": r"flashing|\bapron|soaker|abut|lean[- ]?to|against (the )?(house |existing |main )?wall",
    "2.5.1": r"\bd\.?p\.?c\b|damp[- ]?proof|tray|closer|coping|reinforcement|barrier|tie[- ]?in|tooth|starter",
    "2.6.1": r"\bsills?\b|\bcills?\b|\bboards?\b",
    "3.2.1": r"screed|build[- ]?up",
    "7.1.1": r"tooth|starter|\bti(e|ed)\b|bond|key(ed)?\b|junction|abut|chase",
}


# ---------- what goes to the model ----------

def misses_for_fix(report: dict) -> list[dict]:
    """Test 1's fixable misses, numbered m1, m2 ... in the order test 1 found them."""
    return [dict(m, id=f"m{i}") for i, m in enumerate(report.get("fixable") or [], 1)]


def shown_pages(misses: list[dict]) -> list[str]:
    return sorted({p for m in misses for p in m["pages"]})


def render(misses: list[dict], inp: dict, ks: dict, dic: dict, job: str, prompt: Path = PROMPT) -> str:
    """The prompt: the misses, the allowed nodes of each, the buildings, and the cited pages whole. Nothing else."""
    nodes = K.dict_nodes(dic)
    view = [{"miss": m["id"], "test1": m["miss"], "element": m["element"], "unit": m["unit"], "pages": m["pages"],
             "word": m["word"], "nodes": [[n, nodes[n]["unit"], nodes[n]["what"]] for n in m["nodes"] if n in nodes]}
            for m in misses]
    refs = set(shown_pages(misses))
    pages = [{k: p.get(k) for k in ("ref", "title", "kind", "what", "tags", "notes")}
             for p in inp["pages"] if p["ref"] in refs]
    blds = [{"id": b.get("id"), "aliases": b.get("aliases") or []} for b in ks.get("buildings") or []
            if b.get("id") != "site"]
    return (f"{prompt.read_text(encoding='utf-8')}\n\n# Job {job}\n\n## Storeys\n```json\n"
            f"{json.dumps(dic['enums']['storeys'])}\n```\n\n## Buildings\n```json\n{json.dumps(blds, ensure_ascii=False)}\n```\n\n"
            f"## The misses\n```json\n{K._j(view)}\n```\n\n## The pages they cite\n```json\n{K._j(pages)}\n```\n")


def _shape(obj: dict) -> tuple[list[dict], list[str]]:
    a = obj.get("answers")
    if not isinstance(a, list) or not all(isinstance(x, dict) for x in a):
        return [], ["`answers` must be a list of objects, one per miss"]
    return a, []


def ask(model, misses: list[dict], inp: dict, ks: dict, dic: dict, job: str, prompt: Path = PROMPT,
        log: list | None = None) -> list[dict]:
    """ONE call (max_fixes 0): the answer's shape only is checked here; each answer is judged by `apply_answers`."""
    p = render(misses, inp, ks, dic, job, prompt)

    def turn(attempt: int, r: Reply) -> None:
        if log is not None:
            log.append({"call": "keyset_fix", "attempt": attempt, "chars": len(p), "cost_usd": r.cost,
                        "seconds": round(r.seconds, 1), "prompt_sha256": K.sha(prompt.read_text(encoding="utf-8"))})
    return run_task(model, f"{job} key set: fix turn", p, _shape, log=turn, max_fixes=0)


# ---------- code judges each answer ----------

def _has_quantity(a: dict) -> bool:
    return bool(QUANTITY_KEYS & set(a))


def _evidence(a: dict, shown: set[str], texts: dict, element: str = "") -> tuple[list[dict], str | None]:
    """([{page, words, where}], why refused). Every evidence item's words must be printed on its page: `where` is
    `text` (a label: a rung) or `notes` (a note: no rung, N4); and one item's words must name the item (`NAMES`)."""
    ev = a.get("evidence")
    if not isinstance(ev, list) or not ev:
        return [], "an entry with no page evidence"
    out = []
    for x in ev:
        if not isinstance(x, dict):
            return [], "evidence must be {page, words}"
        page, words = str(x.get("page") or ""), str(x.get("words") or "").strip()
        if page not in shown:
            return [], f"evidence page {page!r} is not one of the cited pages {sorted(shown)}"
        flat = K._flat(words)
        if len(flat) < MIN_WORDS:
            return [], f"evidence words {words!r} on {page} are too short to show anything"
        t = texts.get(page) or {}
        if flat in (t.get("text") or ""):
            out.append({"page": page, "words": words, "where": "text"})
        elif flat in (t.get("notes") or ""):
            out.append({"page": page, "words": words, "where": "notes"})
        else:
            return [], f"evidence words {words!r} are not printed on {page}"
    rx = NAMES.get(element)
    if rx and not any(re.search(rx, K._flat(x["words"])) for x in out):
        return [], f"no evidence words name a {element} item ({rx}): the page shows something else"
    return out, None


def job_storeys(ks: dict) -> set[str]:
    """The storeys the inventory's entries name (not `all`, `roof`, `site`)."""
    return {x for e in ks.get("entries") or [] for x in e.get("storeys") or []} - {"all", "roof", "site"}


def places(a: dict, miss: dict, ks: dict, enum: list[str]) -> tuple[list[str], list[str], str | None]:
    """(buildings, storeys, why refused) for an entry or question answer. Nothing is guessed (code guidelines,
    rule 7): a value the answer names must exist; a value it leaves out is filled only when the job leaves one
    choice: the one non-site building; storey `roof` for an abutment flashing (2.3.2), `gf` for a foundation run
    (1.1.1) on a job with no lower ground floor, `all` on a job of one storey. Else the answer is refused."""
    ids = [b["id"] for b in ks.get("buildings") or [] if b.get("id") != "site"]
    got = {}
    for key, ok in (("storeys", enum), ("buildings", ids)):
        v = a.get(key)
        if v is None:
            continue
        if not isinstance(v, list) or not v or any(x not in ok for x in v):
            return [], [], f"{key} {v!r}: a non-empty list, each one of {ok}"
        got[key] = list(v)
    blds = got.get("buildings")
    if blds is None:
        if len(ids) != 1:
            return [], [], (f"no buildings given and the job has {len(ids)} buildings {ids}: name them"
                            if ids else "the inventory has no building but site")
        blds = ids
    st = got.get("storeys")
    if st is None:
        have = job_storeys(ks)
        if miss["element"] == "2.3.2":
            st = ["roof"]
        elif miss["element"] == "1.1.1" and "lg" not in have:
            st = ["gf"]
        elif len(have) <= 1 and miss["element"] != "1.1.1":
            st = ["all"]
        else:
            return [], [], f"no storeys given and the job has storeys {sorted(have)}: name them"
    return blds, st, None


def _add_entry(ks: dict, nodes: dict, a: dict, miss: dict, ev: list[dict], blds: list[str], storeys: list[str]) -> dict:
    """A listed entry built by code from the answer: a label on the page's text confirms the type (plan_label) and
    is the locator; a note only is no rung (N4): type to confirm and a locator question, each quoting the note."""
    node, first = a["node"], ev[0]
    if first["where"] == "text":
        e = R._entry(ks, nodes, node, blds, storeys, "plan_label", first["page"], first["words"],
                     locator={"page": first["page"], "label": first["words"]})
    else:
        e = R._entry(ks, nodes, node, blds, storeys, None, None, None, status="to_confirm")
        e["type"]["seen"] = {"page": first["page"], "note": first["words"]}
        R._ask(ks, e["id"], node, "type", f"which type of {nodes[node]['what']}? Only a note says: "
                                          f"\"{first['words']}\" ({first['page']})", first["page"])
        R._ask(ks, e["id"], node, "locator", f"where is it? A note on {first['page']} names it", first["page"])
    e["page"] = first["page"]
    e["fix_turn"] = {"miss": miss["id"], "rule": miss["rule"], "evidence": [{k: x[k] for k in ("page", "words")}
                                                                          for x in ev]}
    return e


def _add_question(ks: dict, nodes: dict, a: dict, miss: dict, blds: list[str], storeys: list[str]) -> dict:
    """An implied item no page prints: a usual-item question entry (outcome question), never measured by itself."""
    e = R._entry(ks, nodes, a["node"], blds, storeys, "usual", None, None)
    e["outcome"] = "question"
    e["fix_turn"] = {"miss": miss["id"], "rule": miss["rule"]}
    R._ask(ks, e["id"], a["node"], "usual", f"{str(a['text']).strip()} (test 1: {miss['miss']}; pages "
                                            f"{', '.join(miss['pages'])})", miss["pages"][0])
    return e


def apply_answers(ks: dict, misses: list[dict], answers: list[dict], inp: dict, dic: dict) -> tuple[dict, list[dict]]:
    """(new key set, one log row per miss). Plain code: each answer is judged, the good ones merged, the key set's
    own rules run as `build` runs them, and an added entry the key set check still fails is taken out again."""
    nodes, enum = K.dict_nodes(dic), dic["enums"]["storeys"]
    new = json.loads(json.dumps(ks))
    new.setdefault("questions", [])
    by = {m["id"]: m for m in misses}
    shown = set(shown_pages(misses))
    log: dict[str, dict] = {}
    extra: list[dict] = []
    for a in answers:
        mid = str(a.get("miss") or "")
        miss = by.get(mid)
        row = {"miss": mid, "outcome": a.get("outcome")}
        if miss is None:
            extra.append(row | {"status": "refused", "why": f"no miss {mid!r}"})
            continue
        row["rule"] = miss["rule"]
        if mid in log:
            extra.append(row | {"status": "refused", "why": "a second answer for one miss"})
            continue
        log[mid] = row
        out = a.get("outcome")
        node = a.get("node")
        blds, storeys, where = places(a, miss, new, enum) if out in ("entry", "question") else ([], [], None)
        mine = None if where else next((e for b in blds if (e := R._taken(new, node, b)) and e.get("fix_turn")),
                                       None)
        if where:
            row |= {"status": "refused", "why": where}
        elif out in ("entry", "question") and node in miss["nodes"] and mine is not None and not _has_quantity(a):
            # two misses one item holds (a lean-to and a printed flashing): the entry this turn added holds both
            row |= {"status": "added" if mine["outcome"] == "listed" else "asked", "entry": mine["id"],
                    "held_by": mine["fix_turn"]["miss"]}
        elif out in ("entry", "question") and _has_quantity(a):
            row |= {"status": "refused", "why": "an inventory answer carries no quantity"}
        elif out in ("entry", "question") and node not in miss["nodes"]:
            row |= {"status": "refused", "why": f"node {node!r} is not one of {miss['nodes']}"}
        elif out == "entry":
            ev, why = _evidence(a, shown, inp["texts"], miss["element"])
            unit = a.get("unit") or nodes[node]["unit"]      # a node has one unit: left out is no ambiguity
            if why is None and unit != nodes[node]["unit"]:
                why = f"unit {unit!r} is not node {node}'s {nodes[node]['unit']!r}"
            if why is None and any(R._taken(new, node, b) for b in blds):
                why = f"node {node} is already held in that building"
            if why:
                row |= {"status": "refused", "why": why}
            else:
                row |= {"status": "added", "entry": _add_entry(new, nodes, a, miss, ev, blds, storeys)["id"]}
        elif out == "question":
            named = K.named_on(nodes[node], inp["texts"], inp["rows"])
            if not str(a.get("text") or "").strip():
                row |= {"status": "refused", "why": "a question with no text"}
            elif named:
                row |= {"status": "refused", "why": f"a line on {named} names {node}: an entry citing it, not a "
                                                    "question"}
            elif any(R._taken(new, node, b) for b in blds):
                row |= {"status": "refused", "why": f"node {node} is already held in that building"}
            else:
                row |= {"status": "asked", "entry": _add_question(new, nodes, a, miss, blds, storeys)["id"]}
        elif out == "not_on_drawings":
            reason = str(a.get("reason") or "").strip()
            row |= ({"status": "not_on_drawings", "reason": reason} if reason
                    else {"status": "refused", "why": "not on the drawings with no reason"})
        else:
            row |= {"status": "refused", "why": f"outcome {out!r}: entry, question or not_on_drawings"}
    for m in misses:
        log.setdefault(m["id"], {"miss": m["id"], "rule": m["rule"], "outcome": None, "status": "no answer"})
    added: dict[str, list[dict]] = {}
    for r in log.values():
        if r.get("entry"):
            added.setdefault(r["entry"], []).append(r)
    if added:
        K.general_to_confirm(new, dic)
        K.resolve_conflicts(new, dic)
        K.fill_counts(new, inp["rows"])
        probs = K.check_keyset(new, dic, inp["rows"], inp["texts"])
        bad = {i for p in probs for i in re.findall(r"\b(e\d+)\b", p) if i in added}
        if bad:
            for i in bad:
                for r in added[i]:
                    r |= {"status": "refused", "why": "fails the key set check: " + "; ".join(
                        p for p in probs if re.search(rf"\b{i}\b", p))[:300]}
                    r.pop("entry")
                    r.pop("held_by", None)
            new["entries"] = [e for e in new["entries"] if e["id"] not in bad]
            new["questions"] = [q for q in new["questions"] if q.get("entry") not in bad]
    rows = [log[m["id"]] for m in misses] + extra
    return new, rows


# ---------- the stage on a frozen inventory ----------

def already_ran(folder: Path) -> bool:
    """One turn per inventory: a change log row (an entry was added) or a record of a turn that ran and added
    nothing (all refused, not on the drawings, no answer)."""
    f, r = Path(folder) / "changelog.json", Path(folder) / RECORD
    if f.exists() and any(x.get("fix_turn") for x in json.loads(f.read_text(encoding="utf-8"))):
        return True
    return r.exists() and bool(json.loads(r.read_text(encoding="utf-8")).get("ran"))


def refreeze(folder: Path, old: dict, new: dict, dic: dict, inp: dict, rows: list[dict]) -> Path:
    """The next version, as `keyset.rebuild` writes one: the old version kept, a change log row, the check run."""
    folder = Path(folder)
    v = old.get("version", 1)
    (folder / f"keyset.v{v}.json").write_text((folder / "keyset.json").read_text(encoding="utf-8"), encoding="utf-8")
    added = [r["entry"] for r in rows if r.get("entry")]
    log = json.loads((folder / "changelog.json").read_text(encoding="utf-8")) + [
        {"stage": "keyset", "version": v + 1, "what": WHAT, "entries": added,
         "fix_turn": {"prompt": PROMPT.name, "answers": rows}}]
    (folder / "changelog.json").write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    new["version"] = v + 1
    new["hashes"]["changelog"] = K.sha(json.dumps(log, sort_keys=True))
    return K.freeze(folder, new, K.check_keyset(new, dic, inp["rows"], inp["texts"]))


def fix_turn(out: Path, ks_path: Path, dic: dict, model, job: str, prompt: Path = PROMPT) -> dict:
    """Test 1, the one fix turn, refreeze, test 1 again. Returns the record (also written to fix_turn.json)."""
    ks_path = Path(ks_path)
    folder = ks_path.parent
    if not K.verify(ks_path):
        raise ValueError(f"{ks_path}: changed since freeze")
    if already_ran(folder):
        rep = FC.run_test1(out, ks_path, dic)
        return {"ran": False, "why": "the fix turn already ran on this inventory (one turn only)",
                "misses_after": rep["misses"], "passes": rep["passes"]}
    before = FC.run_test1(out, ks_path, dic)
    misses = misses_for_fix(before)
    rec = {"ran": False, "prompt": prompt.name, "misses_before": before["misses"], "fixable": misses,
           "answers": [], "calls": []}
    if not misses:
        rec |= {"why": "no test 1 miss the fix turn answers", "misses_after": before["misses"],
                "passes": before["passes"]}
        (folder / RECORD).write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        return rec
    inp = K.keyset_inputs(out)
    ks = json.loads(ks_path.read_text(encoding="utf-8"))
    answers = ask(model, misses, inp, ks, dic, job, prompt, rec["calls"])
    new, rows = apply_answers(ks, misses, answers, inp, dic)
    rec |= {"ran": True, "answers": rows, "raw": answers}
    if any(r.get("entry") for r in rows):
        refreeze(folder, ks, new, dic, inp, rows)
        rec["version"] = new["version"]
        rec["entries"] = [e for e in new["entries"] if e.get("fix_turn")]
    after = FC.run_test1(out, ks_path, dic)
    rec |= {"misses_after": after["misses"], "passes": after["passes"]}
    (folder / RECORD).write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.keyset_fix", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="scan folder: pages.json, transcripts/, specs.json")
    ap.add_argument("--job", required=True)
    ap.add_argument("--keyset", type=Path, required=True, help="the frozen keyset.json")
    ap.add_argument("--dictionary", type=Path, default=K.DICTIONARY)
    ap.add_argument("--prompt", type=Path, default=PROMPT)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=5.0)
    ap.add_argument("--cache", type=Path, help="answer cache folder (opt-in)")
    a = ap.parse_args(argv)
    from extract import llm
    dic = json.loads(a.dictionary.read_text(encoding="utf-8"))
    try:
        rec = fix_turn(a.out, a.keyset, dic, llm.claude_model(a.model, a.budget, 1800, a.cache), a.job, a.prompt)
    except ValueError as x:
        print(f"{a.job}: fix turn not run: {x}", file=sys.stderr)
        return 1
    by = {}
    for r in rec.get("answers") or []:
        by[r["status"]] = by.get(r["status"], 0) + 1
    print(f"{a.job}: fix turn {'ran' if rec['ran'] else 'not run (' + rec.get('why', '') + ')'}; answers {by}; "
          f"test 1 {'PASS' if rec['passes'] else 'FAIL'}, {len(rec['misses_after'])} misses left")
    for r in rec.get("answers") or []:
        print(f"  {r['miss']} {r.get('rule')}: {r['status']} {r.get('entry') or r.get('why') or r.get('reason') or ''}")
    return 0


if __name__ == "__main__":
    from extract.tasks import ModelAnswerError
    try:
        sys.exit(main())
    except ModelAnswerError as e:            # ADR 0064: this job's stage fails, the error shown
        print(f"MODEL ANSWER ERROR: {e}", file=sys.stderr)
        sys.exit(3)
