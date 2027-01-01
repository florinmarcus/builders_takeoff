"""Two kept runs of a house on one page (W1.536, issue 464): which rooms were won, lost or moved, and whether that is our code's doing or may be the AI's luck.
Design: architecture/design/evals.md, "Two kept runs".

    uv run python -m evals.two_runs OLD NEW [--house P-009 ...]          # two versions, each a commit: every open house that has a finished run of both
    uv run python -m evals.two_runs P-009=OLDER_FOLDER,NEWER_FOLDER ...  # or the pair itself, each folder as `python -m evals.keep list` names it

It only reads, and plays nothing. The comparison is the replay's own (`evals/replay.py`). What is printed holds ids, floors, counts, m2, commits and dates only.
Says what changed, never what is right. Ends with 0 where every pair was compared, and no floor of it left out."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from evals import keep, s3paths
from evals import replay as rp

NOT_TOLD = keep.NOT_TOLD
LEFT, FLOORS = "rooms on floors left out", "floors left out"
OF = "replay-of-"
LIST = {"lines", "rooms", "not_measured"}          # every list since the run command was there holds these; another one is in a form we do not know
# of a floor's folder only these are read: a run holds some hundred files more
OF_FLOOR = re.compile(r".*/(steps|config)\.json|.*/run/found\.json|.*_raw\.json")
WANTED = re.compile(r"(?:run/(?:[^/]+/run/)?)?(?:list/.*\.json|gate1/answer\.json|floors/.*)|run/[^/]+/(?:rows|calls)\.json"
                    r"|begun\.json|files\.json|record-\w+\.json|README\.md|SHA256SUMS|pictures-and-drawings\.sha256")


class Unfit(Exception):
    """This house is not compared, and why."""


@dataclass
class Kept:
    """One kept run, as it was fetched. `home`: where its stops, floors and list stand; of a replay, those of the version it was made for."""
    folder: str
    home: Path
    record: dict
    hashes: dict[str, str]                # by file as the run named it
    clean: bool | None                    # its code was committed, and stayed so while it ran; None: not told
    rows: dict = field(default_factory=dict)                         # of a replay, its own rows; and of the version its answers were given to
    first: dict = field(default_factory=dict)
    calls: list | None = None             # what it asked the stand-in; None: not told

    @property
    def commit(self) -> str:
        return m[5] if (m := keep.FOLDER.fullmatch(self.folder)) else NOT_TOLD

    @property
    def is_replay(self) -> bool:
        return OF in self.folder

    @property
    def given(self) -> dict:
        return _json(self.home / "gate1" / "answer.json")

    def marks(self) -> dict[str, str]:
        """By floor, the mark of the reading that was listed, else of the last one."""
        named = {tuple(x) for f in (self.home / "list").rglob("house.json") for x in re.findall(r"floors/([^/\"\\]+)/([^/\"\\]+)/", f.read_text().replace("\\\\", "/"))}
        every = sorted(p.parent for p in (self.home / "floors").glob("*/*/steps.json"))
        return {p.parent.name: p.name for p in sorted(every, key=lambda p: (p.parent.name, p.name) in named)}


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def played(folder: str) -> str:
    """The reading whose answers a run stands on: a replay names it, and a reading is its own."""
    return folder.split(OF, 1)[1] if OF in folder else folder


def reading(folder: str) -> str:
    return m[1] if (m := re.search(r"reading-(\d+)(?!.*reading-\d)", folder)) else ""


# ---- out of the storage ------------------------------------------------------------------------------------------------------------------------------

def fetch(house: str, folder: str, files: Sequence[str], to: Path) -> Kept:
    """What is needed of it, each file laid beside the hash that the storage's own record has of it."""
    want = [f for f in files if WANTED.fullmatch(f) and ("floors/" not in f or OF_FLOOR.fullmatch(f))]
    at = to / folder
    for f in want:
        (at / f).parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(keep.AT_ONCE) as pool:
        list(pool.map(lambda f: s3paths.get(f"{s3paths.PREFIXES['runs']}{house}/{folder}/{f}", at / f), want))
    record = next((_json(p) for p in sorted(at.glob("record-*.json"))), {})
    if (at / "files.json").exists():
        hashes, where = {k: v["sha256"] for k, v in _json(at / "files.json").items()}, at / "run"
    else:                                                     # kept by hand on 31 December 2026: the run's files stand in the folder itself
        hashes, where = {}, at
        for name in ("SHA256SUMS", "pictures-and-drawings.sha256"):
            lines = (at / name).read_text(encoding="utf-8").splitlines() if (at / name).exists() else ()
            hashes |= {m[2].removeprefix("./"): m[1] for x in lines if (m := re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", x))}
    if other := [f for f in want if (said := hashes.get(f.removeprefix("run/"))) and hashlib.sha256((at / f).read_bytes()).hexdigest() != said]:
        raise Unfit(f"{len(other)} files of {folder} are not those that were kept, by their hash")
    clean, changed = (record.get("code") or {}).get("committed"), record.get("code_changed_while_it_ran")
    clean = False if changed is True else None if clean and changed == NOT_TOLD else clean
    if clean is None and (at / "README.md").exists() and (m := re.search(r"Code: [0-9a-f]{8}, (clean)?", (at / "README.md").read_text(encoding="utf-8"))):
        clean = bool(m[1])
    out = Kept(folder, where, record, hashes, clean)
    if new := sorted(where.glob("new */rows.json")):
        out.home, out.rows, out.calls = new[0].parent / "run", _json(new[0]), list(_json(new[0].with_name("calls.json")).values())
        out.first = _json(where / "first" / "rows.json") if (where / "first" / "rows.json").exists() else {}
    marks = out.marks()
    for p in out.home.glob("floors/*/*/"):                    # of a floor read twice only the reading that was listed speaks; this is our own copy
        if p.name != marks.get(p.parent.name, p.name):
            shutil.rmtree(p)
    return out


def read(x: Kept, house: str) -> rp.Replay:
    """Its list as the replay reads one of its own."""
    if fault := x.first.get("fault") or x.rows.get("fault"):
        raise Unfit(f"{x.folder}: {fault}")
    lists = [_json(p) for p in sorted((x.home / "list").rglob("list.json"))]
    if not lists:
        raise Unfit(f"{x.folder} has no list")
    if any(not got.keys() >= LIST for got in lists):
        raise Unfit(f"the list of {x.folder} is in a form this tool does not know")
    if none := sum(not r.get("loops") for got in lists for r in got["rooms"].values()):
        raise Unfit(f"{none} rooms of {x.folder} have no outline")
    calls, floors = x.calls or [], {}
    try:
        for f in x.given["floors"]:
            s = rp.slug(f["name"])
            floors[s] = rp._floor(f["name"], x.home, s, calls, True)
            floors[s].unsaid = x.rows.get("floors", {}).get(s, {}).get("unsaid", 0)
            floors[s].unfit = x.first.get("floors", {}).get(s, {}).get("asked", "")
    except (KeyError, TypeError) as e:
        raise Unfit(f"the list of {x.folder} is in a form this tool does not know ({type(e).__name__})") from None
    answers = x.rows.get("answers") or (rp.answers_hash(s) if (s := rp.saved_floors(x.home)) else "")
    return rp.Replay(house, x.commit, answers, x.rows.get("seconds", 0), floors, of_job=sum(not c["floor"] for c in calls), whole_house=rp.told_of_house(x.home))


# ---- fairly? -----------------------------------------------------------------------------------------------------------------------------------------

def page(a: Kept, b: Kept, floor: str) -> tuple[str, bool]:
    """Why a floor was not read off the same page, if so; and whether it is proved that it was. A picture that our code made is no witness against it."""
    marks = a.marks().get(floor), b.marks().get(floor)        # the mark is a hash of the drawing, the page, the box and the scale a person gave
    sheets = [{v for k, v in x.hashes.items() if re.search(rf"(?:^|/)floors/{re.escape(floor)}/{re.escape(m or '-')}/plan\.pdf$|/in/{re.escape(floor)} plan\.pdf$", k)}
              for x, m in zip((a, b), marks, strict=True)]
    if (marks[0] and marks[0] == marks[1]) or sheets[0] & sheets[1] or played(a.folder) == played(b.folder):
        return "", True
    if a.is_replay or b.is_replay:                            # its sheets are files of our own making, each of one page
        return "", False
    p, q = (next(f for f in x.given["floors"] if rp.slug(f["name"]) == floor) for x in (a, b))
    if p["page"] != q["page"]:
        return f"read off page {p['page']} before, and page {q['page']} now", False
    of = [next((d["sha256"] for d in got if d["file"] == f["file"]), None) if isinstance(got := x.record.get("drawings"), list) else None for x, f in ((a, p), (b, q))]
    if all(of):
        return "read off another drawing" if of[0] != of[1] else "", True
    return "read off a file of another name, and no hash tells whether it is the same drawing" if p["file"] != q["file"] else "", False          # no name: it can hold an address


def _through(a: Kept, b: Kept) -> list[str]:
    """Where the answers of two readings are known to have come through more than one version of the program that carries our questions. Where that is not
    told, the row of the program says so."""
    if len({x for k in (a, b) for x in carried(k)} - {NOT_TOLD}) < 2:
        return []
    return [f"the answers came through version {' and '.join(carried(a))} of the `claude` program before, and {' and '.join(carried(b))} now, "
            "which alone may move it"]


def kind(a: Kept, b: Kept, x: rp.Replay, y: rp.Replay, proved: bool) -> str:
    """The first line: whose doing it may be that something moved. What was said at the stops is not compared, so our code is never blamed alone."""
    each = ("older", a), ("newer", b)
    by_name = not (x.answers and y.answers)
    same = played(a.folder) == played(b.folder) if by_name else x.answers == y.answers
    made = [k.record.get("made_with") for k in (a, b)]
    library = ["the versions of Python and of the PDF library are not told of both"] if not all(made) else \
        ["another version of Python or of the PDF library, which may have moved it too"] if made[0] != made[1] else []
    return "; ".join([
        "The same AI answers: what moved is our code's doing or another answer at a stop, which is not compared" if same else
        "Two readings, each with its own answers of the AI: what moved may be the AI's luck",
        *(library if same else []),
        *([] if same else _through(a, b)),
        *(f"not a version of ours alone: code stood beside the commit of the {w} run, or changed while it ran" if k.clean is False else f"whether code stood beside the commit of the {w} run, or changed while it ran, is not told" for w, k in each if not k.clean),
        *([] if proved else ["not proved that both read the same page"]),
        *(["the AI's answers are told apart by the folders' names alone"] if by_name else []),
        *(f"what the AI was never asked about is not told of the {w} run, and a room may have moved for that" for w, k in each if k.is_replay and k.calls is None)]) + "."


def carried(x: Kept) -> list[str]:
    """The versions of the `claude` program that the answers of a run came through (W1.548); an older run does not say."""
    return (x.record.get("ai") or {}).get("programs") or [NOT_TOLD]


def facts(a: Kept, b: Kept) -> Iterator[str]:
    """What both were made with; "not told" where a run does not say."""
    def short(got: object) -> str:
        return ", ".join(f"{k} {v}" for k, v in got.items()) if isinstance(got, Mapping) else str(got or NOT_TOLD)
    yield from ("| | Older | Newer |", "|---|---|---|")
    yield f"| Folder | {a.folder} | {b.folder} |"
    ai = [", ".join(sorted(set(((x.record.get("ai") or {}).get("answers") or {}).values()) or {keep._version(p) for p in x.home.glob("floors/**/*_raw.json")})) or NOT_TOLD for x in (a, b)]
    for name, of in (("The AI's version", ai), ("The program that carried each answer", [" and ".join(carried(x)) for x in (a, b)]), *((n, [x.record.get(k) for x in (a, b)]) for n, k in (("Its effort", "effort"), ("The `claude` program at the start", "claude"), ("Made with", "made_with")))):
        yield f"| {name} | {short(of[0])} | {short(of[1])} |"
    pictures = [{re.sub(r"^.*floors/([^/]+)/[^/]+/", r"\1/", k): v for k, v in x.hashes.items() if k.endswith(".png") and "floors/" in k and not re.match(r"(first|was )", k)} for x in (a, b)]
    for name, (p, q) in (("Prompts", [x.record.get("prompts") or {} for x in (a, b)]), ("Pictures our code made", pictures)):
        other = sorted({k.rsplit("/", 1)[-1] if name == "Prompts" else k for k in p.keys() | q.keys() if p.get(k) != q.get(k)}) if p and q else []
        which = "" if not other else "; not the same in both: " + ", ".join(other) if name == "Prompts" else f"; {len(other)} not the same in both"
        yield f"| {name} | {len(p) or NOT_TOLD} | {len(q) or NOT_TOLD}{which} |"

    if NOT_TOLD in (*ai, *(short(x.record.get(k)) for x in (a, b) for k in ("effort", "claude", "made_with")), *(v for x in (a, b) for v in carried(x))):
        yield from ("", f'"{NOT_TOLD}": that run did not write it down. That alone is no doubt on the run; what may have moved a room for it stands in the first line.')


# ---- in plain words ----------------------------------------------------------------------------------------------------------------------------------

def doubt_alone(what: str) -> bool:
    """Of what moved, whether all of it is a doubt: the room itself is as it was."""
    return all(re.match(r"in doubt (now|no more)$|(.*: )?a (warning|doubt) (less|more): ", x) for x in what.split("; "))


def plain(row: str) -> str:
    """A row of the replay's page, its doubts in the words of the draft's one table. What a case adds is left out: it can come off a sheet."""
    from bim.draft.causes import SHORT
    if (m := re.search(r"\| moved: (.+) \|$", row)) and doubt_alone(m[1]):
        row = row.replace("| moved: ", "| moved, a doubt alone: ")
    said = {k: re.sub(r"\{\d\}", "...", re.sub(r"[.:,] ?\{\d\}$", "", v)) for k, v in SHORT.items()}
    return re.sub(r"(a (?:warning|doubt) (?:less|more): )([^;|]+?)(?=;| \|$)", lambda m: m[1] + said.get(m[2], m[2]), row)


def by_floor(x: rp.Replay, y: rp.Replay, found: Sequence[rp.Change]) -> Iterator[str]:
    """The m2 listed on each floor, and how the moved rooms are split. A floor with no room in either run has no line: why is said elsewhere."""
    yield from ("| Floor | m2 listed before | after | Net change |", "|---|---|---|---|")
    for n, (s, f) in enumerate(x.floors.items(), 1):
        if not (mine := [c for c in found if c.floor == f.name]):
            continue
        before, after = (round(sum(map(rp._in_total, k.rooms)), 2) for k in (f, y.floors[s]))
        unfair = [c for c in mine if c.result == rp.NOT]
        net = "not comparable" if len(unfair) == len(mine) else f"{after - before + 0.0:+.2f}"
        if unfair and len(unfair) < len(mine):
            net += f", of which {sum(c.m2_after - c.m2_before for c in unfair) + 0.0:+.2f} where rooms are not comparable"
        yield f"| {rp.shown(f.name, n)} | {before:.2f} | {after:.2f} | {net} |"
    if moved := [c for c in found if c.result == rp.MOVED]:
        alone = sum(doubt_alone(c.what) for c in moved)
        yield from ("", f"Of {len(moved)} moved: {len(moved) - alone} in the room itself (its m2, outline, ceiling or name), {alone} in a doubt alone.")


# ---- one pair ----------------------------------------------------------------------------------------------------------------------------------------

def lay(house: str, a: Kept, b: Kept) -> tuple[list[str], Counter | None]:
    """The page of one pair, and its count of rooms, with those of the floors left out; None: nothing of it could be read."""
    head = f"## {house}"
    try:
        x, y = read(a, house), read(b, house)
    except Unfit as why:
        return [head, "", f"Not compared: {why}.", "", *facts(a, b)], None
    out, proved, left = [], True, Counter()
    for n, s in enumerate(dict.fromkeys((*x.floors, *y.floors)), 1):
        p, q = x.floors.get(s), y.floors.get(s)
        why, sure = ("", True) if p and q else ("it is in the " + ("older" if p else "newer") + " run alone", True)
        if not why:
            why, sure = page(a, b, s)
            if not why and p.scale and q.scale and p.scale != q.scale:
                why = f"its scale was 1:{p.scale:g}, and is 1:{q.scale:g}"
        proved &= sure
        if p and q:
            p.unfit = p.unfit or q.unfit                      # the replay asks this of its older side alone, as there both have the same answers
        if why:                                               # neither side says anything of it, so that no room of it is taken for lost
            name = (p or q).name
            x.floors[s], y.floors[s], x.whole_house, y.whole_house = rp.Floor(name), rp.Floor(name), None, None
            before, now = (len(f.rooms) if f else 0 for f in (p, q))
            left += Counter({rp.NOT: max(before, now), LEFT: max(before, now), FLOORS: 1})
            out.append(f"- Not comparable: {rp.shown(name, n)}, and with it what is said of the whole house. {why[0].upper()}{why[1:]}. Its rooms, {before} before and {now} now, are in no row below.")
    found = rp.compare(house, x, y)
    said = rp.report(1, f"{b.commit} beside {a.commit}", [(house, x, y, found)])[2:]
    said[2:5] = [f"{line.rsplit('|', 2)[0]}|" for line in said[2:5]]                           # its seconds: a reading does not tell them
    return [head, "", kind(a, b, x, y, proved), "", *by_floor(x, y, found), "", *facts(a, b), "", *out, *([""] if out else []), *map(plain, said)], Counter(c.result for c in found) + left


# ---- which ones --------------------------------------------------------------------------------------------------------------------------------------

def stored() -> dict[str, dict[str, list[str]]]:
    """By house and folder, the files of every kept run."""
    out: dict[str, dict[str, list[str]]] = {}
    for k in s3paths.keys(s3paths.PREFIXES["runs"]):
        house, _, rest = k.removeprefix(s3paths.PREFIXES["runs"]).partition("/")
        folder, _, file = rest.partition("/")
        if keep.HOUSE.fullmatch(house) and file:
            out.setdefault(house, {}).setdefault(folder, []).append(file)
    return out


def pairs(folders: Mapping[str, Sequence[str]], old: str, new: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Of one house, which finished run of the one version goes beside which of the other, and those left out. The same answers first; else reading 1 beside reading 1, 2 beside 2."""
    done = sorted(f for f, files in folders.items() if "record-finished.json" in files or keep.BEGUN not in files and any(re.fullmatch(r"list/(.*/)?list\.json", x) for x in files))
    olds, news = ([f for f in done if (m := keep.FOLDER.fullmatch(f)) and m[5].startswith(v)] for v in (old, new))
    out: list[tuple[str, str]] = []
    for by in (played, reading):
        if not out:
            out = [(max(f for f in olds if by(f) == k), max(f for f in news if by(f) == k)) for k in sorted({by(f) for f in olds} & {by(f) for f in news} - {""})]
    return out, [f for f in dict.fromkeys((*olds, *news)) if f not in {f for x in out for f in x}]


def chosen(a: argparse.Namespace, every: Mapping[str, Mapping[str, Sequence[str]]]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """The pairs to lay side by side, and what is said of the houses and runs that are in none."""
    if all("=" in x for x in a.which):
        return [(keep.house(h), *f.split(",", 1)) for h, _, f in (x.partition("=") for x in a.which)], []
    old, new = (v[:8] if re.fullmatch(r"[0-9a-f]{7,40}", v) else rp._commit(v)[:8] for v in a.which)
    out, also = [], []
    for h in [keep.house(h) for h in a.house] or sorted(every.keys() - keep.SHUT):
        some, left = pairs(every.get(h, {}), old, new)
        out += [(h, *x) for x in some]
        also += [f"- {h}: left out: {', '.join(left)}. To see one, name the pair: {h}=OLDER,NEWER"] if left and some else []
        if some or not left and not a.house:
            continue
        none = [v for v in (old, new) if not any(m and m[5].startswith(v) for m in map(keep.FOLDER.fullmatch, left))]
        also.append(f"- {h}: no finished run of {' or '.join(none)} is kept. To make one of today's: python -m evals.keep replay {h}=SAVED_RUN --of {h}=KEPT_FOLDER --out OUT" if none else
                    f"- {h}: nothing says which run goes beside which: {', '.join(left)}. Name the pair: {h}=OLDER,NEWER")
    return out, also


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Two kept runs of a house on one page: what moved, and whose doing it may be.", allow_abbrev=False)
    ap.add_argument("which", nargs="+", metavar="OLD NEW, or ID=OLDER_FOLDER,NEWER_FOLDER")
    ap.add_argument("--house", action="append", default=[], metavar="ID")
    a = ap.parse_args(argv)
    if not (all(re.fullmatch(r"[^=]+=[\w-]+,[\w-]+", x) for x in a.which) or len(a.which) == 2 and not any("=" in x for x in a.which)):
        ap.error("give two versions, or for each house ID=OLDER_FOLDER,NEWER_FOLDER")
    try:
        todo, also = chosen(a, every := stored())
        pages, counts = [], []
        for house, old, new in todo:
            if none := [f for f in (old, new) if f not in every.get(house, {})]:
                raise SystemExit(f"Stopped: the storage holds no run {' or '.join(none)} of {house}.")
            with tempfile.TemporaryDirectory(prefix="bt-two-") as tmp:          # the layout of real drawings: outside every checkout, and gone after
                try:
                    said_, n = lay(house, *(fetch(house, f, every[house][f], Path(tmp) / str(i)) for i, f in enumerate((old, new))))
                except Unfit as why:
                    said_, n = [f"## {house}", "", f"Not compared: {why}."], None
            pages += ["", *said_]
            counts.append(n)
    except s3paths.NotDone as x:
        raise SystemExit(f"Stopped: the storage did not answer: {x}") from None
    total = sum((n for n in counts if n), Counter())
    done = [n for n in counts if n and sum(n[k] for k in (rp.SAME, rp.MOVED, rp.NOT)) > n[LEFT]]                # one whose every room was left out was not compared
    first = (f"{len(done)} of {len(todo)} pairs of kept runs compared: {total[rp.SAME]} rooms the same, {total[rp.MOVED]} moved, {total[rp.NOT]} not comparable{f', of which {total[LEFT]} on {total[FLOORS]} floors left out whole' if total[FLOORS] else ''}. "
             "The first line of each says whose doing it may be. It shows what changed, never what is right.")
    print("\n".join([first, *(["", *also] if also else []), *pages]))
    return int(not todo or len(done) < len(todo) or bool(total[FLOORS]))


if __name__ == "__main__":
    sys.exit(main())
