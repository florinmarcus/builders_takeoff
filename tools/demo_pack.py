"""Demo pack: one HTML page that shows what our take-off adds over a plain prompt (P79).

    python -m tools.demo_pack JOB_RUN_DIR [--plain-csv FILE] [--report report.json] [--job ID] --out FILE.html

JOB_RUN_DIR holds review.v1.json and, if the loop ran, loop.log.json. --plain-csv: the plain prompt's take-off
(columns section, description, quantity, unit). --report: an evals report.json (evals/run.py). --job: the job id in
the report, when it differs from the review's job id.

One self-contained page: inline CSS, no scripts, no links out. Every piece of text is escaped (drawings text can
hold anything). Standard library only (ADR 0006). Reads files; writes only --out. Design:
architecture/design/demo-pack.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from html import escape
from pathlib import Path

LABELS = {"loop": "Our agent, with reviewer", "single": "Our agent, one pass"}
KIND_WORDS = {
    "missed": "missed an item", "misread": "misread a figure", "sum": "sum wrong", "unit_or_basis": "wrong unit or basis",
    "inconsistent": "drawings disagree", "unmarked_guess": "guess not marked", "scale": "scale problem",
    "method": "not measured to NRM 1", "other": "other", "check": "failed our plain-code check",
    "source_check": "figure not found on the cited page",
}
STOPPED_WORDS = {"ship": "the reviewer found nothing more", "max_rounds": "3 rounds done; open points became questions",
                 "budget": "money cap reached", "time": "time cap reached", "single_pass": "one pass, no reviewer",
                 "drafter_failed": "the drafter wrote nothing usable"}
SCORES = [("coverage", "Coverage", "share of the firm's own lines we also found"),
          ("quantity_within_tolerance", "Quantity close", "of the lines found, share whose quantity is within "
           "tolerance of the firm's (5% for lengths and areas, 10% for volumes, exact for counts)"),
          ("missed", "Missed", "firm's lines we did not find (lower is better)"),
          ("added", "Added", "our lines the firm did not have (extra work, or noise: check them)")]
STOP = {"and", "the", "of", "to", "in", "a", "works", "work"}

CSS = """
:root{--ink:#1d2329;--mute:#5b6670;--line:#d9dee3;--bg:#ffffff;--soft:#f4f6f8;--accent:#1f5f8b;--warn:#a35200;
--warnbg:#fff4e5;--good:#226b3a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,"Segoe UI",Roboto,Arial,sans-serif}
main{max-width:1180px;margin:0 auto;padding:16px}
h1{font-size:24px;margin:8px 0 4px}h2{font-size:19px;margin:28px 0 6px;border-bottom:2px solid var(--line);padding-bottom:4px}
h3{font-size:16px;margin:18px 0 6px}
p.lead,p.note,.note{color:var(--mute)}p.note{margin:4px 0 10px;font-size:14px}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin:10px 0}
.card{border:1px solid var(--line);border-radius:8px;padding:10px 12px;background:var(--soft)}
.card h3{margin:0 0 6px}.card dl{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;margin:0}
.card dt{color:var(--mute)}.card dd{margin:0;font-weight:600}
table{border-collapse:collapse;width:100%;margin:6px 0 12px;font-size:14px}
th,td{border:1px solid var(--line);padding:5px 7px;vertical-align:top;text-align:left}
th{background:var(--soft)}td.num{text-align:right;white-space:nowrap}
.wrap{overflow-x:auto}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:760px){.pair{grid-template-columns:1fr}}
.pair h4{margin:4px 0;font-size:14px;color:var(--mute)}
tr.method td{background:var(--warnbg)}span.tag{display:inline-block;border-radius:4px;padding:0 6px;font-size:12px;
background:var(--soft);border:1px solid var(--line)}span.tag.method{background:var(--warnbg);border-color:var(--warn);
color:var(--warn);font-weight:600}
.empty{color:var(--mute);font-style:italic}
ul.q{margin:4px 0 0 18px;padding:0}
footer{color:var(--mute);font-size:13px;margin:30px 0 10px}
"""


class DemoError(Exception):
    """A file cannot be used. The message says why, in plain English."""


def h(v) -> str:
    """Escape any value for HTML text or an attribute."""
    return escape("" if v is None else str(v), quote=True)


def read_json(p: Path, what: str):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DemoError(f"{what} not found: {p}")
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        raise DemoError(f"{what} is not readable JSON: {p} ({e})")


def read_plain_csv(p: Path) -> list[dict]:
    """The plain prompt's take-off: section, description, quantity, unit (header names in any case)."""
    try:
        text = p.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise DemoError(f"plain prompt CSV not readable: {p} ({e})")
    rows = list(csv.DictReader(text.splitlines()))
    out = []
    for r in rows:
        r = {str(k).strip().lower(): (v or "").strip() for k, v in r.items() if k is not None}
        if any(r.get(k) for k in ("description", "quantity")):
            out.append({k: r.get(k, "") for k in ("section", "description", "quantity", "unit")})
    return out


# ---------------------------------------------------------------- small formatters

def num(v) -> str:
    if isinstance(v, bool) or v is None:
        return h(v)
    if isinstance(v, (int, float)):
        return h(f"{v:g}") if isinstance(v, float) else h(v)
    return h(v)


def kn(s) -> str:
    """'12 of 20 (60%)' from a share {'value', 'k', 'n'}; tolerant of anything else."""
    if not isinstance(s, dict):
        return '<span class="empty">not in report</span>'
    k, n, v = s.get("k"), s.get("n"), s.get("value")
    if not n:
        return f"{h(k if k is not None else 0)} of {h(n if n is not None else 0)}"
    pct = f" ({round(v * 100)}%)" if isinstance(v, (int, float)) else ""
    return f"{h(k)} of {h(n)}{h(pct)}"


def money(v) -> str:
    return h(f"${v:.2f}") if isinstance(v, (int, float)) and not isinstance(v, bool) else '<span class="empty">not known</span>'


def secs(v) -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return '<span class="empty">not known</span>'
    m, s = divmod(int(round(v)), 60)
    return h(f"{m} min {s} s" if m else f"{s} s")


def label(who: str) -> str:
    return LABELS.get(who, f"Plain prompt ({who})" if who else "Plain prompt")


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", str(s).lower()) if w not in STOP}


# ---------------------------------------------------------------- the review file

def drawing_names(review: dict) -> dict:
    out = {}
    for d in review.get("header", {}).get("drawings", []) or []:
        if isinstance(d, dict) and d.get("id"):
            name = d.get("number") or d.get("file") or d["id"]
            out[d["id"]] = f"{name}" + (f" ({d['title']})" if d.get("title") else "")
    return out


def our_sections(review: dict) -> list[dict]:
    return [s for s in review.get("sections", []) or [] if isinstance(s, dict)]


def questions_by_line(review: dict) -> tuple[dict, dict]:
    by_line, by_section = {}, {}
    for q in review.get("questions", []) or []:
        if not isinstance(q, dict):
            continue
        if q.get("line_ref"):
            by_line.setdefault(str(q["line_ref"]), []).append(q)
        else:
            by_section.setdefault(str(q.get("section", "")), []).append(q)
    return by_line, by_section


# ---------------------------------------------------------------- page parts

def part_scores(report: dict | None, job_id: str, job_arg: str | None) -> str:
    out = ['<h2 id="scores">1. Score against the firm\'s own take-off</h2>']
    if not report:
        return "\n".join(out + ['<p class="empty">No eval report given (--report). Scores appear here once the '
                                'eval run on the firm\'s past jobs has finished.</p>'])
    jobs = report.get("jobs") if isinstance(report.get("jobs"), dict) else {}
    jid = job_arg or job_id
    if jid in jobs and isinstance(jobs[jid], dict):
        per, scope = jobs[jid], f"job {jid}"
    else:
        per = report.get("total") if isinstance(report.get("total"), dict) else {}
        scope = f"all {h(len(jobs))} job(s) in the run, added up"
    run = report.get("run") if isinstance(report.get("run"), dict) else {}
    order = [w for w in run.get("contestants", []) if isinstance(w, str)] or list(per)
    order = sorted(dict.fromkeys(order + list(per)), key=lambda w: (w in LABELS, w != "single"))
    out.append(f'<p class="note">Scope: {h(scope)}. Each score shows k of n, then the share.</p>')
    out.append('<ul class="note">' + "".join(f"<li><b>{h(t)}</b>: {h(d)}.</li>" for _, t, d in SCORES) + "</ul>")
    out.append('<div class="strip">')
    for who in order:
        r = per.get(who)
        if not isinstance(r, dict):
            out.append(f'<div class="card"><h3>{h(label(who))}</h3><p class="empty">Not in this report.</p></div>')
            continue
        status = r.get("status")
        bad = f'<p class="empty">Failed: {h(r.get("why", status))}</p>' if status == "failed" else ""
        rows = "".join(f"<dt>{h(t)}</dt><dd>{kn(r.get(key))}</dd>" for key, t, _ in SCORES)
        out.append(f'<div class="card"><h3>{h(label(who))}</h3>{bad}<dl>{rows}</dl></div>')
    out.append("</div>")
    return "\n".join(out)


def match_plain(sections: list[dict], plain: list[dict]) -> tuple[dict, list[str]]:
    """Plain rows grouped under our section ids by shared words in the section name; the rest by their own name."""
    groups: dict[str, list[dict]] = {}
    for r in plain:
        groups.setdefault(r["section"] or "(no section)", []).append(r)
    placed, left = {}, []
    for name, rows in groups.items():
        w = words(name)
        best, score = None, 0
        for s in sections:
            sw = words(s.get("title", "")) | words(str(s.get("id", "")).replace("_", " "))
            o = len(w & sw)
            if o > score:
                best, score = s.get("id"), o
        if best is None:
            left.append(name)
        else:
            placed.setdefault(best, []).extend(rows)
    return placed, {n: groups[n] for n in left}


def _table(head: list[str], rows: list[list[str]], cls: list[str] | None = None) -> str:
    """Cells in rows are already escaped HTML; cls is a CSS class per row (fixed words, not data)."""
    if not rows:
        return '<p class="empty">No lines.</p>'
    th = "".join(f"<th>{h(c)}</th>" for c in head)
    body = "".join((f'<tr class="{cls[i]}">' if cls and cls[i] else "<tr>") + "".join(r) + "</tr>"
                   for i, r in enumerate(rows))
    return f'<div class="wrap"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def part_side_by_side(review: dict, plain: list[dict] | None) -> str:
    out = ['<h2 id="side">2. Side by side: plain prompt against our take-off</h2>']
    if plain is None:
        return "\n".join(out + ['<p class="empty">No plain prompt take-off given (--plain-csv).</p>'])
    secs_ = our_sections(review)
    placed, left = match_plain(secs_, plain)
    ours_n = sum(len(s.get("lines", []) or []) for s in secs_)
    out.append(f'<p class="note">Plain prompt: {h(len(plain))} lines, no drawing, page or working. Ours: '
               f'{h(ours_n)} lines, each with drawing, page and how it was measured (see part 3). Sections are '
               'paired by name; a plain prompt section with no match is listed at the end.</p>')
    names = drawing_names(review)
    for s in secs_:
        mine = [ln for ln in s.get("lines", []) or [] if isinstance(ln, dict)]
        theirs = placed.get(s.get("id"), [])
        if not mine and not theirs:
            continue
        p_rows = [[f"<td>{h(r['description'])}</td>", f'<td class="num">{h(r["quantity"])}</td>', f"<td>{h(r['unit'])}</td>"]
                  for r in theirs]
        o_rows = [[f"<td>{h(ln.get('description'))}</td>", f'<td class="num">{num(ln.get("quantity"))}</td>',
                   f"<td>{h(ln.get('unit'))}</td>",
                   f"<td>{h(names.get((ln.get('source') or {}).get('drawing'), (ln.get('source') or {}).get('drawing')))}</td>"]
                  for ln in mine]
        out.append(f"<h3>{h(s.get('title', s.get('id')))}</h3><div class=\"pair\">"
                   f"<div><h4>Plain prompt</h4>{_table(['Description', 'Qty', 'Unit'], p_rows)}</div>"
                   f"<div><h4>Ours</h4>{_table(['Description', 'Qty', 'Unit', 'Drawing'], o_rows)}</div></div>")
    for name, rows in left.items():
        p_rows = [[f"<td>{h(r['description'])}</td>", f'<td class="num">{h(r["quantity"])}</td>', f"<td>{h(r['unit'])}</td>"]
                  for r in rows]
        out.append(f"<h3>{h(name)} (plain prompt only)</h3><div class=\"pair\">"
                   f"<div><h4>Plain prompt</h4>{_table(['Description', 'Qty', 'Unit'], p_rows)}</div>"
                   f"<div><h4>Ours</h4><p class=\"empty\">No section of ours with this name.</p></div></div>")
    return "\n".join(out)


def part_our_lines(review: dict) -> str:
    out = ['<h2 id="ours">3. Our lines: where each number comes from</h2>',
           '<p class="note"><b>How measured</b>: the working, so the estimator can check it in a minute. '
           '<b>NRM 1</b>: the section of the RICS measurement rules the line follows (ADR 0021). '
           '<b>Basis</b>: dimensioned (written on the drawing), scaled (measured off it), counted, or assumed '
           '(a guess, always with a question). <b>Questions</b>: what the estimator must answer before pricing.</p>']
    names = drawing_names(review)
    by_line, by_section = questions_by_line(review)
    for s in our_sections(review):
        lines = [ln for ln in s.get("lines", []) or [] if isinstance(ln, dict)]
        sq = by_section.get(str(s.get("id")), [])
        if not lines and not sq:
            if s.get("status") and s.get("status") != "applies":
                out.append(f"<h3>{h(s.get('title', s.get('id')))}</h3><p class=\"empty\">Not in this job"
                           f"{': ' + h(s.get('reason')) if s.get('reason') else ''}.</p>")
            continue
        rows = []
        for ln in lines:
            src = ln.get("source") if isinstance(ln.get("source"), dict) else {}
            where = h(names.get(src.get("drawing"), src.get("drawing") or "none"))
            if src.get("page") is not None:
                where += f", page {h(src.get('page'))}"
            qs = by_line.get(str(ln.get("ref")), [])
            qcell = ("<ul class=\"q\">" + "".join(f"<li>{h(q.get('id'))}: {h(q.get('text'))}</li>" for q in qs)
                     + "</ul>") if qs else ""
            code = ln.get("nrm1_code")
            rows.append([f"<td>{h(ln.get('ref'))}</td>", f"<td>{h(ln.get('description'))}</td>",
                         f'<td class="num">{num(ln.get("quantity"))}</td>', f"<td>{h(ln.get('unit'))}</td>",
                         f"<td>{where}</td>", f"<td>{h(src.get('how_measured'))}</td>",
                         f"<td>{h(src.get('basis'))}</td>",
                         f"<td>{h(code) if code else '<span class=empty>none</span>'}</td>", f"<td>{qcell}</td>"])
        out.append(f"<h3>{h(s.get('title', s.get('id')))}</h3>")
        out.append(_table(["Ref", "Description", "Qty", "Unit", "Drawing and page", "How measured", "Basis",
                           "NRM 1", "Questions"], rows))
        if sq:
            out.append("<p><b>Questions for this section:</b></p><ul class=\"q\">"
                       + "".join(f"<li>{h(q.get('id'))}: {h(q.get('text'))}</li>" for q in sq) + "</ul>")
    return "\n".join(out)


def part_reviewer(log: dict | None) -> str:
    out = ['<h2 id="reviewer">4. What the independent reviewer caught</h2>',
           '<p class="note">The reviewer is a separate Claude run. It sees only the drawings, our draft and the '
           'measurement rules, never the drafter\'s reasoning. Up to 3 rounds: it lists problems, the drafter fixes '
           'them from the drawings (a finding is never a source), and it checks again. Findings marked '
           '<span class="tag method">not measured to NRM 1</span> are where a line broke the measurement rules.</p>']
    if not log:
        return "\n".join(out + ['<p class="empty">No loop.log.json in the run folder: the reviewer did not run '
                                '(one pass only, or the log is missing).</p>'])
    rl = [r for r in log.get("round_log", []) or [] if isinstance(r, dict)]
    stopped = log.get("stopped", "")
    out.append(f"<p><b>{h(log.get('rounds', len(rl)))} round(s).</b> Final verdict: <b>{h(log.get('verdict'))}</b>"
               f" ({h(STOPPED_WORDS.get(stopped, stopped))}).")
    qa = log.get("questions_added") or []
    if qa:
        out.append(f" Open points turned into questions: {h(', '.join(map(str, qa)))}.")
    out.append("</p>")
    n_method = 0
    for r in rl:
        rv = r.get("reviewer") if isinstance(r.get("reviewer"), dict) else {}
        found = [f for f in rv.get("findings", []) or [] if isinstance(f, dict)]
        probs = [p for p in r.get("problems", []) or []]
        out.append(f"<h3>Round {h(r.get('round'))}</h3>")
        if rv:
            out.append(f"<p>Reviewer verdict: <b>{h(rv.get('verdict'))}</b>"
                       f"{' (' + h(rv.get('note')) + ')' if rv.get('note') else ''}.</p>")
        elif probs:
            out.append("<p>Our plain-code check stopped this draft before the reviewer: "
                       + h("; ".join(map(str, probs))) + ".</p>")
        else:
            out.append('<p class="empty">No reviewer this round.</p>')
        rows, cls = [], []
        for f in found:
            kind = str(f.get("kind", "other"))
            ev = f.get("evidence") if isinstance(f.get("evidence"), dict) else {}
            cite = " ".join(x for x in (str(ev.get("drawing") or ""),
                                         f"page {ev['page']}" if ev.get("page") is not None else "") if x)
            is_m = kind == "method"
            n_method += is_m
            rows.append([f"<td><span class=\"tag{' method' if is_m else ''}\">{h(KIND_WORDS.get(kind, kind))}</span></td>",
                         f"<td>{h(f.get('where'))}</td>", f"<td>{h(f.get('what'))}</td>",
                         f"<td>{h(cite)}{'<br>' + h(ev.get('note')) if ev.get('note') else ''}</td>"])
            cls.append("method" if is_m else "")
        if found:
            out.append(_table(["Kind", "Where", "What", "Seen on"], rows, cls))
        ch = [c for c in r.get("changes", []) or [] if isinstance(c, dict)]
        if ch:
            out.append("<p><b>What the drafter changed this round</b> (against the round before):</p>")
            out.append(_table(["Line", "Field", "Was", "Now", "Why"],
                              [[f"<td>{h(c.get('ref'))}</td>", f"<td>{h(c.get('field'))}</td>",
                                f"<td>{h(c.get('was'))}</td>", f"<td>{h(c.get('now'))}</td>",
                                f"<td>{h(c.get('why'))}</td>"] for c in ch]))
    out.append(f'<p class="note">Findings on the measurement rules (NRM 1): {h(n_method)}.</p>')
    return "\n".join(out)


def part_cost(log: dict | None, report: dict | None, job_id: str, job_arg: str | None) -> str:
    out = ['<h2 id="cost">5. Cost and time</h2>',
           '<p class="note">Cost is what the Claude calls cost on the plan, in US dollars. Time is wall-clock time '
           'for the whole job.</p>']
    rows = []
    if log:
        who = "single" if log.get("single_pass") else "loop"
        rl = [r for r in log.get("round_log", []) or [] if isinstance(r, dict)]
        rows.append([f"<td>{h(label(who))} (this run)</td>", f"<td>{money(log.get('cost_usd'))}</td>",
                     f"<td>{secs(log.get('seconds'))}</td>", f"<td>{h(log.get('rounds', len(rl)))} round(s)</td>"])
        for r in rl:
            for part in ("drafter", "reviewer"):
                c = r.get(part) if isinstance(r.get(part), dict) else None
                if c:
                    rows.append([f"<td>&nbsp;&nbsp;round {h(r.get('round'))}, {h(part)}</td>",
                                 f"<td>{money(c.get('cost_usd'))}</td>", f"<td>{secs(c.get('seconds'))}</td>",
                                 "<td></td>"])
    if report:
        jobs = report.get("jobs") if isinstance(report.get("jobs"), dict) else {}
        per = jobs.get(job_arg or job_id)
        if isinstance(per, dict):
            for who, r in per.items():
                if not isinstance(r, dict):
                    continue
                lp = r.get("loop") if isinstance(r.get("loop"), dict) else {}
                cost = lp.get("cost_usd", r.get("cost_usd"))
                rows.append([f"<td>{h(label(who))} (eval run)</td>", f"<td>{money(cost)}</td>",
                             f"<td>{secs(lp.get('seconds', r.get('seconds')))}</td>",
                             f"<td>{h(str(lp['rounds']) + ' round(s)') if lp.get('rounds') is not None else ''}</td>"])
    if not rows:
        return "\n".join(out + ['<p class="empty">No cost or time known: no loop.log.json and no report.</p>'])
    out.append(_table(["Who", "Cost", "Time", "Rounds"], rows))
    out.append('<p class="note">The plain prompt\'s cost and time are not recorded by our tools; a cost shown as '
               '"not known" means that.</p>')
    return "\n".join(out)


def render(review: dict, log: dict | None = None, plain: list[dict] | None = None, report: dict | None = None,
           job_arg: str | None = None) -> str:
    job = review.get("header", {}).get("job", {}) if isinstance(review.get("header"), dict) else {}
    job_id = str(job.get("id", "unknown"))
    title = job.get("title", "")
    parts = [part_scores(report, job_id, job_arg), part_side_by_side(review, plain), part_our_lines(review),
             part_reviewer(log), part_cost(log, report, job_id, job_arg)]
    nav = " · ".join(f"{i}. {t}" for i, t in enumerate(
        ["Scores", "Side by side", "Our lines", "Reviewer", "Cost and time"], 1))
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>Take-off demo {h(job_id)}</title><style>{CSS}</style></head><body><main>"
            f"<h1>Draft take-off: job {h(job_id)}</h1>"
            f"<p class=\"lead\">{h(title)}</p>"
            "<p class=\"lead\">A draft for an estimator to check, not a price. What this adds over a plain prompt: every "
            "quantity has its drawing, page and working; lines follow NRM 1 section by section; an independent "
            "reviewer checked the draft against the drawings; and the scores come from the firm's own past "
            f"take-offs.</p><p class=\"note\">{h(nav)}</p>"
            + "\n".join(parts)
            + f"<footer>Made by tools/demo_pack.py from review file version {h(review.get('version'))} "
              f"(saved {h(review.get('saved_at'))}).</footer></main></body></html>\n")


def build(run_dir: Path, plain_csv: Path | None, report_path: Path | None, job_arg: str | None) -> str:
    if not run_dir.is_dir():
        raise DemoError(f"run folder not found: {run_dir}")
    review = read_json(run_dir / "review.v1.json", "review.v1.json")
    if not isinstance(review, dict):
        raise DemoError("review.v1.json is not a review file (not a JSON object)")
    log = read_json(run_dir / "loop.log.json", "loop.log.json") if (run_dir / "loop.log.json").exists() else None
    plain = read_plain_csv(plain_csv) if plain_csv else None
    report = read_json(report_path, "report.json") if report_path else None
    return render(review, log if isinstance(log, dict) else None, plain,
                  report if isinstance(report, dict) else None, job_arg)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="One HTML page for the demo: plain prompt against our take-off.")
    ap.add_argument("run_dir", help="folder with review.v1.json and, if the loop ran, loop.log.json")
    ap.add_argument("--plain-csv", help="the plain prompt's take-off: section, description, quantity, unit")
    ap.add_argument("--report", help="an evals report.json (evals/run.py)")
    ap.add_argument("--job", help="the job id in the report, if not the review's job id")
    ap.add_argument("--out", required=True, help="the HTML file to write")
    a = ap.parse_args(argv)
    try:
        page = build(Path(a.run_dir), a.plain_csv and Path(a.plain_csv), a.report and Path(a.report), a.job)
    except DemoError as e:
        print(f"demo pack: {e}", file=sys.stderr)
        return 1
    Path(a.out).write_text(page, encoding="utf-8", newline="\n")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
