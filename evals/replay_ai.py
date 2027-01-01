"""The stand-in for the AI in a replay (W1.486; design: architecture/design/evals.md, "Replay"). The steps of the version under test call `claude` as ever; this stands
in its place on the PATH. It asks nobody. It gives the answer saved for the same call, each word carried to the thing that stands where the first one stood, never to the
number it had. A call with no saved answer fails, and says so. Every call is written down: what was asked, and what the AI was never shown.

Its settings: a JSON file named by BT_REPLAY, {"saved": {floor folder: saved floor folder}, "home": the run, "first": the log of the replay that the answers fit, or null,
"log": this one's}."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

NEAR_M = 0.05                             # the same place, in the building
SAME_M = 0.001                            # and the very same points
SHARE = 0.8                               # and the same space: so much of each lies in the other
WHO = "the stand-in of a replay"          # what it says of itself, and no AI does: `evals/replay.py` asks before it starts
ASIDE = "never shown to the AI"           # said of a gap: no such word is known to any step, so it closes nothing


@dataclass(frozen=True)
class Kind:
    """One kind of call. `starts`: how its question begins, in every version so far. `ids`: the ids it asks about. `none`: what is said of a thing the AI was never shown."""
    name: str
    starts: str
    part: str
    ids: str
    none: object


KINDS = (
    Kind("trace", "You trace the walls of a building plan", "H", r"^$", None),
    Kind("name_words", "You read the words printed on one floor plan", "T", r"^- (T\d+) (.*)$", "cannot tell"),
    Kind("gap_words", "You label a building plan for an estimator. In ./pictures2", "G", r"^- (G\d+): (.*)$", {"what": ASIDE, "why": ""}),
    Kind("room_words", "You label a building plan for an estimator. In ./pictures2", "RG", r"^$", {"is": "cannot tell", "ceiling": "cannot tell", "height": "", "why": ""}),
    Kind("look", "You look once more at a building plan", "open", r"^- ([AE]\d+) (at .*)$", {"what": "cannot tell"}),
    Kind("glass_words", "You look at one floor plan of a building for an estimator", "S", r"^- (S\d+): (.*)$", {"what": "not sure", "why": ""}),
    Kind("words", "You look at one floor plan of a building, in the pictures pictures5", "K", r"^- (K\d+): (.*)$", {"what": "not a door", "why": ""}),
    Kind("near", "You look at small cuttings of one floor plan", "S", r"^- (S\d+)()$", {"what": "not a door", "why": ""}),
    Kind("columns", "You read the headings of a door schedule", "C", r"^- (C\d+): (.*)$", None),
    Kind("said", "You look at one small part of a floor plan", "L", r"^$", "cannot tell"))


class Unasked(Exception):
    """A question that no saved answer fits."""


def kind_of(prompt: str) -> Kind:
    some = [k for k in KINDS if prompt.startswith(k.starts)]
    if len(some) == 2:                                        # the gaps and the spaces are asked about in the same first words
        some = [k for k in some if (k.name == "room_words") == ('{"RG"' in prompt)]
    if len(some) != 1:
        raise Unasked("a question of a kind the AI was never asked")
    return some[0]


# ---- what a call asks about, by id, and where each thing stands ------------------------------------------------------------------------------------

def _read(path: Path):
    return json.loads(path.read_text())


def items(kind: Kind, prompt: str, at: Path) -> dict[str, dict]:
    """Every id of the call, with its place: points in metres, y up; or a shape; or words, where the thing is a text."""
    if kind.name == "said":                                   # a stair's lines: their places stand beside the pictures, not in the question
        return {i: {"points": p} for i, p in _read(at.parent / "place.json")["lines"].items()}
    if kind.name == "near":                                   # a door with no wall: no file says where, so it is known by its picture, our number on it left out
        return {i: {"points": [], "words": _cutting(at / "near" / f"{i}.png")} for i in re.findall(r"^- (S\d+)$", prompt, re.MULTILINE)}
    k = _read(at / "found.json")["scale"] / 1000 if (at / "found.json").exists() else _read(_up(at, "found.json"))["scale"] / 1000
    if kind.name == "trace":
        return strips(at, k)
    if kind.name == "room_words":
        return {r["id"]: {"shape": r["points"], "points": [r["at"]]} for r in _read(at / "gaps.json")["regions"] if re.search(rf"\b{r['id']} at \(", prompt)}
    out = {}
    for line in prompt.splitlines():
        if m := re.match(kind.ids, line):
            text = m[2]
            places = [[int(x) / 10 * k, -int(y) / 10 * k] for x, y in re.findall(r"\((-?\d+), (-?\d+)\)", text)]
            if kind.name == "look":                           # where it is, and why it is asked about: not the names, nor another thing's number
                out[m[1]] = {"points": places[:1], "words": re.sub(r"\b[A-Z]+\d+\b", "", text.split(": ", 1)[1].split(" (names read")[0])}
            elif kind.name == "columns":
                out[m[1]] = {"points": [], "words": text}
            elif kind.name == "name_words":                   # its words, not the number of its lettering style
                out[m[1]] = {"points": places[-1:], "words": text[:text.rindex('"') + 1]}
            else:
                out[m[1]] = {"points": places, "words": "nothing ahead" if "nothing ahead" in text else ""}
    return out


def _cutting(png: Path) -> str:
    """What a close picture shows, but for the yellow box with our number in its corner."""
    import pymupdf
    pix = pymupdf.Pixmap(str(png))
    rows, wide = bytearray(pix.samples), 100 * pix.n
    for y in range(min(60, pix.height)):
        rows[y * pix.stride:y * pix.stride + wide] = bytes(wide)
    return hashlib.sha256(bytes(rows)).hexdigest()[:20]


def _up(at: Path, name: str) -> Path:
    for p in at.parents:
        if (p / name).exists():
            return p / name
    for p in (at.parent, at.parent / "again" / "glass", at.parent / "again"):
        if (p / name).exists():
            return p / name
    raise Unasked(f"a call where no {name} stands")


def strips(at: Path, k: float) -> dict[str, dict]:
    return {s["id"]: {"points": [[x * k, -y * k] for f in ("face_a", "face_b") for x, y in s[f]]} for s in _read(at / "found.json")["strips"]}


def heights(prompt: str) -> dict[str, dict]:
    """The printed heights a space's answer may point at, by their number and place on the sheet."""
    return {i: {"points": [], "words": rest} for i, rest in re.findall(r"\b(V\d+) (\+\d+ at \[\d+, \d+\])", prompt)}


# ---- the same thing, by place -----------------------------------------------------------------------------------------------------------------------

def alike(a: dict, b: dict) -> bool:
    if a.get("words", "") != b.get("words", ""):
        return False
    if "shape" in a and "shape" in b:
        return overlap(a["shape"], b["shape"]) >= SHARE
    p, q = a["points"], b["points"]
    if len(p) != len(q):
        return False
    # a line may be handed over from either end; the four points of a strip are its two faces
    turned = [q, q[::-1]] + ([[q[2], q[3], q[0], q[1]], [q[1], q[0], q[3], q[2]]] if len(q) == 4 else [])
    return any(all(math.dist(x, y) <= NEAR_M + 1e-6 for x, y in zip(p, t, strict=True)) for t in turned)


def overlap(a: list, b: list) -> float:
    """The part of the larger that the two share."""
    from bim.bimmodel import geometry as g
    a, b = ([[tuple(p) for p in loop] for loop in x] for x in (a, b))
    return g.shared_area(a, b) / max(g.shared_area(a, a), g.shared_area(b, b))


def in_place(a: dict, b: dict) -> bool:
    """At the very same points, in the same order: of two strips of one thin wall, or two finders' strips of one hatched wall, this is the one."""
    p, q = ([z for loop in x.get("shape", ()) for z in loop] or x["points"] for x in (a, b))
    return alike(a, b) and len(p) == len(q) and all(math.dist(x, y) <= SAME_M + 1e-6 for x, y in zip(p, q, strict=True))


def carried(now: dict[str, dict], then: dict[str, dict]) -> dict[str, str]:
    """For each thing asked about now, the one that stood there when the AI answered: first the one at the very same points, then, for what is left, one
    that is alike. Each only where no other fits, on either side: else it is left out."""
    out: dict[str, str] = {}
    for fit in (in_place, alike):
        fits = {i: [j for j, y in then.items() if fit(x, y)] for i, x in now.items()}
        taken = [j for js in fits.values() for j in js]
        out |= {i: js[0] for i, js in fits.items() if i not in out and len(js) == 1 and taken.count(js[0]) == 1 and js[0] not in out.values()}
    return {i: out[i] for i in now if i in out}


def answer(kind: Kind, saved: dict, same: dict[str, str], now: dict, more: dict[str, dict[str, str]]) -> dict:
    """The saved answer in today's ids. `more`: the other ids it may speak of (strips, printed heights), theirs to ours."""
    out = json.loads(json.dumps(saved))
    said = saved.get(kind.part) or {}
    if kind.name == "trace":                                  # a strip nobody named is no wall until said: it is left out, as the step allows
        out["H"] = {i: said[j] for i, j in same.items() if j in said}
        return out
    out[kind.part] = {i: json.loads(json.dumps(said[same[i]])) if i in same and same[i] in said else kind.none for i in now}
    if kind.name == "room_words":
        for x in out["RG"].values():
            x["height"] = more["V"].get(x.get("height", ""), "")
    if kind.name == "look":
        def ours(i):                                          # a trace keeps the name the AI gave it; a strip goes by place
            return more["H"].get(i) if re.fullmatch(r"H\d+", i) else i
        out["H"] = {ours(i): w for i, w in (saved.get("H") or {}).items() if ours(i)}
        out["drop"] = [ours(i) for i in saved.get("drop") or [] if ours(i)]
        for x in out.get("walls") or []:
            if x.get("replaces") and not ours(x["replaces"]):
                x.pop("replaces")
            elif x.get("replaces"):
                x["replaces"] = ours(x["replaces"])
    return out


# ---- one call -------------------------------------------------------------------------------------------------------------------------------------

def place_of(settings: dict, at: Path) -> tuple[str, str, Path]:
    """The floor of this call, where in its folder it is asked, and the saved folder of that floor."""
    floor, _, *rest = at.resolve().relative_to(Path(settings["home"]).resolve() / "floors").parts
    if floor not in settings["saved"]:
        raise Unasked("a floor that was never read")
    return floor, "/".join(rest), Path(settings["saved"][floor])


def stair_place(at: Path, saved: Path) -> Path:
    """The saved folder of the same place on the plan: P2 may be P3 now."""
    here = _read(at.parent / "place.json")["box"]
    near = [p.parent for p in sorted((saved / "stairs").glob("P*/place.json")) if all(abs(a - b) <= NEAR_M for a, b in zip(_read(p)["box"], here, strict=True))]
    if len(near) != 1:
        raise Unasked("a place where no stair was asked about")
    return near[0] / at.name


def reply(settings: dict, prompt: str, at: Path, log: dict) -> str:
    kind = kind_of(prompt)
    floor, where, saved = place_of(settings, at)
    from_ = stair_place(at, saved) if kind.name == "said" else saved / where
    where = f"stairs/{from_.parent.name}/{from_.name}" if kind.name == "said" else where
    now = items(kind, prompt, at)
    log |= {"floor": floor, "call": f"{where}/{kind.name}", "items": now, "frame": hashlib.sha256(frame(kind, prompt).encode()).hexdigest()[:16], "pictures": pictures(at)}
    log["others"] = {"V": heights(prompt)} if kind.name == "room_words" else {"H": strips(at, _read(at / "found.json")["scale"] / 1000)} if kind.name == "look" else {}
    raw = from_ / f"{kind.name}_raw.json"
    if not raw.exists() or not raw.read_text().strip():
        raise Unasked("a question the AI was never asked")
    whole = json.loads(raw.read_text())
    text = whole["result"]
    said = json.JSONDecoder().raw_decode(text, text.index("{"))[0]
    if settings["first"] is None:                             # the code that the answers were given to: they must fit as they are
        ids = set(said.get(kind.part) or {})
        if kind.name != "trace" and ids != set(now) or kind.name == "trace" and not ids <= set(now):
            raise Unasked("the saved answer names other things than this version asks about: it was given to other code")
        return raw.read_text()
    first = json.loads(Path(settings["first"]).read_text()).get(f"{floor}|{log['call']}")
    if first is None:
        raise Unasked("a question the AI was never asked")
    log["changed"] = first["frame"] != log["frame"]
    log["other_pictures"] = first["pictures"] != log["pictures"]
    same = carried(now, first["items"])
    log["never_shown"] = [i for i in now if i not in same]
    if kind.name == "columns" and log["never_shown"]:          # no word is safe for a heading nobody read: it says what every size below it is of
        raise Unasked("a heading of a schedule that the AI was never shown")
    then = {what: first["others"].get(what, {}) for what in log["others"]}
    more = {what: {j: i for i, j in carried(mine, then[what]).items()} for what, mine in log["others"].items() if what != "V"}
    if kind.name == "room_words":                             # a height printed twice at one place is the same one, whichever number it has
        ours = {x["words"]: i for i, x in reversed(log["others"]["V"].items())}
        more["V"] = {j: ours[x["words"]] for j, x in then["V"].items() if x["words"] in ours}
        lost = [i for i, j in same.items() if (h := said["RG"][j].get("height")) and h not in more["V"]]
        log["never_shown"] += lost                            # its height stands there no more: what the AI would say of it now is not known
        log["new_heights"] = len(set(ours) - {x["words"] for x in then["V"].values()})
    return json.dumps({**whole, "result": json.dumps(answer(kind, said, same, now, more))})


def frame(kind: Kind, prompt: str) -> str:
    """The question without the things it is asked about: a new prompt shows here."""
    if kind.name == "room_words":
        return prompt.split("Spaces: ")[0]
    if kind.name == "said":                                   # it ends with the ids alone
        return re.sub(r"(?:\b[A-Z]\d+\b,? ?)+$", "", prompt)
    return "\n".join(x for x in prompt.splitlines() if not re.match(kind.ids, x) and not re.match(r"- \S+: .*|- none$", x)) if kind.name == "look" else \
        "\n".join(x for x in prompt.splitlines() if not re.match(kind.ids, x))


def pictures(at: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(at.rglob("*.png")):
        if "again" not in p.relative_to(at).parts and "glass" not in p.relative_to(at).parts:
            h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()[:16]


def main() -> None:
    if sys.argv[1:] == ["--who"]:
        # what `overlap` stands on: a step puts the tree under test on the path
        from bim.bimmodel import geometry
        print(WHO if Path(geometry.__file__).resolve().is_relative_to(Path(__file__).resolve().parents[1]) else "on another tree's code")
        return
    if sys.argv[1:] == ["--version"]:                         # of the program, and no question: no program of today carried a saved answer
        return
    settings, at, log = _read(Path(os.environ["BT_REPLAY"])), Path.cwd(), {}
    try:
        print(reply(settings, sys.argv[-1], at, log))
        why = ""
    except Unasked as e:
        why = str(e)
    except (KeyError, ValueError, OSError, TypeError, IndexError, StopIteration) as e:
        why = f"the stand-in cannot read this call ({type(e).__name__})"
    log["failed"] = why
    floors = Path(settings["home"]).resolve() / "floors"      # asked elsewhere, it is of the whole job, as what the job is
    log.setdefault("floor", at.resolve().relative_to(floors).parts[0] if floors in at.resolve().parents else "")
    log.setdefault("call", "a call of no known kind")
    out = Path(settings["log"])
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{hashlib.sha256(str(at).encode() + sys.argv[-1].encode()).hexdigest()[:20]}.json").write_text(json.dumps(log))
    if why:
        sys.exit(f"no AI is asked in a replay: {why}")


if __name__ == "__main__":
    main()
