"""The five rules of a measurement (W1.455, architecture/design/measurements.md): the table is honest, and no new experiment starts in proto/."""
import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

from bim.draft import sections
from bim.joblist import lines as li

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import where  # noqa: E402

PAGE = ROOT / "architecture" / "design" / "measurements.md"
RULES = ("1 product", "2 any house", "3 BIM model", "4 both ways", "5 merged")
# The prototypes there were on 30 Dec 2026, and the single run's command (W1.451). This list only gets shorter.
PROTOTYPES = {"w1228", "w1232", "w1236", "w1237", "w1254", "w1268", "w1270", "w1272", "w1294", "w1316", "w1317", "w1330", "w1332", "w1451", "w411"}


def rows(text: str) -> list[dict]:
    lines = text.splitlines()
    top = next(i for i, x in enumerate(lines) if x.startswith("| Measurement |"))
    cells = [[c.strip() for c in x.strip("|").split("|")] for x in lines[top:top + 2 + next((i for i, x in enumerate(lines[top + 2:]) if not x.startswith("|")), len(lines))]]
    return [dict(zip(cells[0], c, strict=True)) for c in cells[2:]]


def problems(text: str, listed: set[str], root: Path = ROOT) -> list[str]:
    out, named = [], []
    for r in rows(text):
        who, code = r["Measurement"], re.findall(r"`([^`]+)`", r["Code"])
        named += re.findall(r"`([A-Z_]+)`", r["List items"])
        if bad := [k for k in (*RULES, "Done") if r[k] not in ("yes", "no")]:
            out.append(f"{who}: {bad} must say yes or no")
        if (r["Done"] == "yes") != all(r[k] == "yes" for k in RULES):
            out.append(f"{who}: done means all five rules, no more and no less")
        out += [f"{who}: no such code: {c}" for c in code if not (root / c).exists()]
        if r["1 product"] == "yes" and (not code or any(not c.startswith("bim/") for c in code)):
            out.append(f"{who}: rule 1 wants all its code in bim/")
        if r["4 both ways"] == "yes" and not re.search(r"\]\(\.\./results/[\w-]+\.md", r["Missing"]):
            out.append(f"{who}: rule 4 wants a link to its results page")
    out += [f"on the list with no row: {x}" for x in sorted(listed - set(named))]
    out += [f"in two rows: {x}" for x in sorted({x for x in named if named.count(x) > 1})]
    return out + [f"no such item: {x}" for x in sorted(set(named) - listed)]


def listed() -> set[str]:
    names = {v: k for k, v in vars(li).items() if k.isupper() and isinstance(v, str)}
    return {names[i] for i in sections.ITEMS}


def test_the_table_is_honest_and_names_every_item_of_the_list():
    assert problems(PAGE.read_text(), listed()) == []


def test_no_new_experiment_starts_in_proto():
    files = subprocess.run(["git", "ls-files", "proto"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    new = {f.split("/")[1] for f in files} - PROTOTYPES
    assert not new, f"{new}: a measurement is built in bim/ (rule 1 of architecture/design/measurements.md)"


def leans(text: str) -> bool:
    """A string that is a path or a module in proto/, not a sentence that names one."""
    return " " not in text and "proto" in re.split(r"[/.\\]", text)


@pytest.mark.parametrize(("text", "is_one"), [("proto", True), ("proto/w1232", True), ("../proto/w1232", True), ("/proto/w1/a.py", True),
                                              ("proto.w1232.doors", True), ("prototype", False), ("bim/reader", False), ("see proto/w1232", False)])
def test_what_leans_on_a_prototype(text, is_one):
    assert leans(text) == is_one


def test_every_word_for_what_we_measure_leads_to_the_page():
    words = ("room", "door", "window", "opening", "wall", "inside wall", "outside wall", "wall height", "floor", "ceiling", "skirting", "roof", "stairs", "quantities")
    assert [w for w in words if "architecture/design/measurements.md" not in where.TOPICS.get(w, [])] == []


def test_the_product_never_leans_on_a_prototype():
    found = []
    for p in (ROOT / "bim").rglob("*.py"):
        for x in ast.walk(ast.parse(p.read_text())):
            names = [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module or ""] if isinstance(x, ast.ImportFrom) else []
            found += [f"{p.relative_to(ROOT)}: {n}" for n in names if n.split(".")[0] == "proto"]
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and leans(x.value):
                found.append(f"{p.relative_to(ROOT)}: the path {x.value!r}")
    assert not found


HEAD = "| Measurement | List items | Code | " + " | ".join(RULES) + " | Done | Missing |\n" + "|---" * 10 + "|\n"


def made(marks: str, done: str, code: str = "`bim/joblist/lines.py`", item: str = "`FLOOR`", missing: str = "[r](../results/inside.md)") -> str:
    return HEAD + f"| Floors | {item} | {code} | " + " | ".join({"y": "yes", "n": "no"}.get(m, m) for m in marks) + f" | {done} | {missing} |\n"


@pytest.mark.parametrize(("table", "says"), [
    (made("yyyyn", "yes"), "all five rules"),
    (made("yyyyy", "no"), "all five rules"),
    (made("yyyyy", "yes", code="`bim/joblist/lines.py`, `proto/w1232/`"), "all its code in bim/"),
    (made("yyyyy", "yes", code="none"), "all its code in bim/"),
    (made("nnnyn", "no", missing="soon"), "results page"),
    (made("nnnn?", "no"), "must say yes or no"),
    (made("nnnnn", "no", item="none"), "on the list with no row: FLOOR"),
    (made("nnnnn", "no", item="`FLOOR` `FLOOR`"), "in two rows"),
    (made("nnnnn", "no", item="`FLOOR` `MOAT`"), "no such item: MOAT"),
    (made("nnnnn", "no", code="`bim/moat.py`"), "no such code"),
])
def test_a_dishonest_table_is_refused(table, says):
    assert [p for p in problems(table, {"FLOOR"}) if says in p]


def test_a_measurement_that_keeps_all_five_is_done():
    assert problems(made("yyyyy", "yes"), {"FLOOR"}) == []
