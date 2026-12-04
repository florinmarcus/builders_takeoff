"""W1.5a: the review file check uses the standard library only (ADR 0006), and runs from the plugin.

The schema file stays the contract. `takeoff.schema` reads it with plain code. The table below says, for every bad
case, whether the schema rejects it; the plain code must agree, and so must `jsonschema` when it happens to be
installed (it is no longer a dependency).
"""
import copy
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from takeoff.review import SCHEMA, load, validate
from takeoff.schema import KEYWORDS, schema_problems

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "rear-extension"
KIT = ROOT / "plugin" / "skills" / "review-check"


def _line(doc, ref):
    return next(ln for s in doc["sections"] for ln in s["lines"] if ln["ref"] == ref)


def _section(doc, sid):
    return next(s for s in doc["sections"] if s["id"] == sid)


def _set(path_fn, value):
    def mut(doc):
        obj, key = path_fn(doc)
        obj[key] = value
    return mut


def _del(path_fn):
    def mut(doc):
        obj, key = path_fn(doc)
        del obj[key]
    return mut


def _na_with_line(doc):
    _section(doc, "fittings")["lines"].append(copy.deepcopy(_line(doc, "8.1")) | {"ref": "13.1"})


def _swap_sections(doc):
    doc["sections"][0], doc["sections"][1] = doc["sections"][1], doc["sections"][0]


def _drop_questions(pred):
    def mut(doc):
        doc["questions"] = [q for q in doc["questions"] if not pred(q)]
    return mut


def _scaled_from(status):
    """Line 5.1 (from D1) scaled, D1 marked no scale; a question on the line does not make it right."""
    def mut(doc):
        doc["header"]["drawings"][0]["scale_check"]["status"] = status
        _line(doc, "5.1")["source"]["basis"] = "scaled"
        doc["questions"].append({"id": "Q99", "section": "external_walls", "line_ref": "5.1",
                                 "text": "Scale?", "asked_in_version": 1, "answers": []})
    return mut


SPEC = {"id": "S1", "file": "spec.pdf", "title": "Specification", "revision": "-", "pages": 4, "sha256": "a" * 64}


def _with_spec(spec=None, ref=None):
    """ADR 0024: the header lists a specification; line 5.1 cites one."""
    def mut(doc):
        if spec is not None:
            doc["header"]["specifications"] = [spec]
        if ref is not None:
            _line(doc, "5.1")["spec_ref"] = ref
    return mut


# (name, version file, mutation, schema rejects it, text the problems must contain)
CASES = [
    # the schema rejects these
    ("unit not in list", 1, _set(lambda d: (_line(d, "5.1"), "unit"), "sq m"), True, "sq m"),
    ("how measured missing", 1, _del(lambda d: (_line(d, "4.1")["source"], "how_measured")), True, "how_measured"),
    ("not applicable, no reason", 1, _del(lambda d: (_section(d, "fittings"), "reason")), True, "reason"),
    ("not applicable, has a line", 1, _na_with_line, True, "lines"),
    ("confidence dimension missing", 1,
     _del(lambda d: (_section(d, "roof")["confidence"], "consistency")), True, "consistency"),
    ("confidence level not a word", 1,
     _set(lambda d: (_section(d, "roof")["confidence"]["drawings"], "level"), "73%"), True, "73%"),
    ("applies, no confidence", 1, _del(lambda d: (_section(d, "roof"), "confidence")), True, "confidence"),
    ("extra top field", 1, _set(lambda d: (d, "price"), 1000), True, "price"),
    ("extra line field", 1, _set(lambda d: (_line(d, "5.1"), "rate"), 45), True, "rate"),
    ("wrong schema name", 1, _set(lambda d: (d, "schema"), "review.v9"), True, "schema"),
    ("version 0", 1, _set(lambda d: (d, "version"), 0), True, "version"),
    ("version as text", 1, _set(lambda d: (d, "version"), "1"), True, "version"),
    ("version 1.5", 1, _set(lambda d: (d, "version"), 1.5), True, "version"),
    ("made by step3", 1, _set(lambda d: (d, "made_by"), "step3"), True, "made_by"),
    ("date not a date", 1, _set(lambda d: (d, "saved_at"), "1 December"), True, "saved_at"),
    ("quantity true", 1, _set(lambda d: (_line(d, "5.1"), "quantity"), True), True, "quantity"),
    ("quantity negative", 1, _set(lambda d: (_line(d, "5.1"), "quantity"), -1), True, "quantity"),
    ("quantity as text", 1, _set(lambda d: (_line(d, "5.1"), "quantity"), "12"), True, "quantity"),
    ("ref bad pattern", 1, _set(lambda d: (_line(d, "5.1"), "ref"), "A.1"), True, "ref"),
    ("drawing id bad pattern", 1, _set(lambda d: (d["header"]["drawings"][0], "id"), "X1"), True, "id"),
    ("no drawings", 1, _set(lambda d: (d["header"], "drawings"), []), True, "drawings"),
    ("14 sections", 1, lambda d: d["sections"].pop(), True, "sections"),
    ("unknown section id", 1, _set(lambda d: (d["sections"][5], "id"), "loft"), True, "loft"),
    ("empty description", 1, _set(lambda d: (_line(d, "5.1"), "description"), ""), True, "description"),
    ("page 0", 1, _set(lambda d: (_line(d, "5.1")["source"], "page"), 0), True, "page"),
    ("page 1.5", 1, _set(lambda d: (_line(d, "5.1")["source"], "page"), 1.5), True, "page"),
    ("bad NRM code", 1, _set(lambda d: (_line(d, "5.1"), "nrm1_code"), "two.one"), True, "nrm1_code"),
    ("job id empty", 1, _set(lambda d: (d["header"]["job"], "id"), ""), True, "id"),
    ("sections not a list", 1, _set(lambda d: (d, "sections"), {}), True, "sections"),
    ("question id bad pattern", 1, _set(lambda d: (d["questions"][0], "id"), "question 1"), True, "id"),
    ("change in version 1", 2,
     _set(lambda d: (_line(d, "3.1")["changes"][0], "version"), 1), True, "version"),
    ("change field unknown", 2,
     _set(lambda d: (_line(d, "3.1")["changes"][0], "field"), "rate"), True, "rate"),
    ("answer in version 1", 2,
     _set(lambda d: (d["questions"][0]["answers"][0], "version"), 1), True, "version"),
    ("drawing file missing", 1, _del(lambda d: (d["header"]["drawings"][0], "file")), True, "file"),
    ("drawing sha256 not hex", 1, _set(lambda d: (d["header"]["drawings"][0], "sha256"), "abc"), True, "sha256"),
    ("drawing sha256 missing", 1, _del(lambda d: (d["header"]["drawings"][0], "sha256")), True, "sha256"),
    ("drawing pages 0", 1, _set(lambda d: (d["header"]["drawings"][0], "pages"), 0), True, "pages"),
    ("drawing pages missing", 1, _del(lambda d: (d["header"]["drawings"][0], "pages")), True, "pages"),
    ("also source without a page", 1, _set(lambda d: (_line(d, "5.1")["source"], "also"), [{"drawing": "D2"}]),
     True, "page"),
    ("also source, bad drawing id", 1,
     _set(lambda d: (_line(d, "5.1")["source"], "also"), [{"drawing": "X2", "page": 1}]), True, "drawing"),
    ("also empty", 1, _set(lambda d: (_line(d, "5.1")["source"], "also"), []), True, "also"),
    ("spec id bad pattern", 1, _with_spec(SPEC | {"id": "X1"}), True, "id"),
    ("spec sha256 missing", 1, _with_spec({k: v for k, v in SPEC.items() if k != "sha256"}), True, "sha256"),
    ("spec extra field", 1, _with_spec(SPEC | {"price": 1}), True, "price"),
    ("spec_ref without a spec id", 1, _with_spec(SPEC, {"page": 1}), True, "spec"),
    ("spec_ref names a drawing", 1, _with_spec(SPEC, {"spec": "D1"}), True, "spec"),
    ("spec_ref page 0", 1, _with_spec(SPEC, {"spec": "S1", "page": 0}), True, "page"),
    ("spec_ref empty clause", 1, _with_spec(SPEC, {"spec": "S1", "clause": ""}), True, "clause"),
    ("spec_ref extra field", 1, _with_spec(SPEC, {"spec": "S1", "rate": 1}), True, "rate"),
    # the schema accepts these; the rules in plain code catch them
    ("spec_ref with no specifications listed", 1, _with_spec(None, {"spec": "S1"}), False,
     "line 5.1: spec_ref names S1, which is not in the header's specifications"),
    ("spec_ref to an unlisted spec", 1, _with_spec(SPEC, {"spec": "S2", "clause": "F10/120"}), False,
     "spec_ref names S2"),
    ("spec_ref page beyond pages", 1, _with_spec(SPEC, {"spec": "S1", "page": 5}), False,
     "spec_ref page 5 is not in S1, which has 4 page(s)"),
    ("spec ids twice", 1, lambda d: d["header"].__setitem__("specifications", [SPEC, SPEC]), False,
     "specification ids must be unique"),
    ("also source not in header", 1,
     _set(lambda d: (_line(d, "5.1")["source"], "also"), [{"drawing": "D9", "page": 1}]), False,
     "also source 1: drawing D9 is not in the header"),
    ("also source page beyond pages", 1,
     _set(lambda d: (_line(d, "5.1")["source"], "also"), [{"drawing": "D2", "page": 3}]), False,
     "also source 1: page 3 is not in D2"),
    ("page beyond the drawing's pages", 1, _set(lambda d: (_line(d, "5.1")["source"], "page"), 2), False,
     "page 2 is not in D1"),
    ("scaled from a no-scale drawing", 1, _scaled_from("no_scale"), False, "marked no scale"),
    ("scaled from a do-not-scale drawing", 1, _scaled_from("do_not_scale"), False, "marked do not scale"),
    ("sections out of order", 1, _swap_sections, False, "build order"),
    ("applies, no lines, no question", 1,
     _drop_questions(lambda q: q["section"] == "external_works"), False, "no lines"),
    ("drawing not in header", 1, _set(lambda d: (_line(d, "5.1")["source"], "drawing"), "D9"), False,
     "drawing from the header"),
    ("page missing", 1, _del(lambda d: (_line(d, "5.1")["source"], "page")), False, "page"),
    ("guess without question", 1, _drop_questions(lambda q: q.get("line_ref") == "10.2"), False, "a guess"),
    ("scaled from unchecked drawing", 1,
     _set(lambda d: (_line(d, "7.3")["source"], "basis"), "scaled"), False, "scale is not checked"),
    ("ref used twice", 1, _set(lambda d: (_line(d, "8.2"), "ref"), "8.1"), False, "used twice"),
    ("ref in wrong section", 1, _set(lambda d: (_line(d, "8.2"), "ref"), "9.1"), False, "section number 8"),
    ("question to no line", 1, _set(lambda d: (d["questions"][0], "line_ref"), "2.9"), False, "does not exist"),
    ("version 1 by step2", 1, _set(lambda d: (d, "made_by"), "step2"), False, "made by step1"),
    ("change was wrong", 2,
     lambda d: next(c for c in _line(d, "3.1")["changes"] if c["field"] == "quantity").__setitem__("was", 7.0),
     False, "was 7.0, but it was 6.96"),
    ("change now wrong type", 2,
     lambda d: next(c for c in _line(d, "3.1")["changes"] if c["field"] == "quantity").__setitem__("now", "lots"),
     False, "quantity must be a number"),
]


def _bad(version, mutate):
    doc = load(EX / f"review.v{version}.json")
    mutate(doc)
    return doc


def test_spec_refs_are_optional_and_accepted():
    """ADR 0024: files without specifications stay valid; a listed spec and a spec_ref to it pass."""
    doc = _bad(1, _with_spec(SPEC, {"spec": "S1", "page": 3, "clause": "F10/120"}))
    assert schema_problems(doc, SCHEMA) == [] and validate(doc) == []
    assert "specifications" not in load(EX / "review.v1.json")["header"]


@pytest.mark.parametrize("version", [1, 2])
def test_examples_pass_the_schema(version):
    assert schema_problems(load(EX / f"review.v{version}.json"), SCHEMA) == []


@pytest.mark.parametrize("name,version,mutate,schema_rejects,text", CASES, ids=[c[0] for c in CASES])
def test_bad_case(name, version, mutate, schema_rejects, text):
    doc = _bad(version, mutate)
    assert bool(schema_problems(doc, SCHEMA)) == schema_rejects, schema_problems(doc, SCHEMA)
    problems = validate(doc)
    assert any(text in p for p in problems), problems


@pytest.mark.parametrize("name,version,mutate,schema_rejects,text", CASES, ids=[c[0] for c in CASES])
def test_jsonschema_agrees_when_installed(name, version, mutate, schema_rejects, text):
    jsonschema = pytest.importorskip("jsonschema")
    doc = _bad(version, mutate)
    assert bool(list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(doc))) == schema_rejects


def test_problem_names_the_place_in_plain_english():
    doc = _bad(1, _set(lambda d: (_line(d, "5.1"), "unit"), "sq m"))
    [p] = schema_problems(doc, SCHEMA)
    assert p.startswith("sections/4/lines/0/unit: ")
    assert "'sq m'" in p and "m2" in p
    doc = _bad(1, _del(lambda d: (_line(d, "4.1")["source"], "how_measured")))
    assert schema_problems(doc, SCHEMA) == ["sections/3/lines/0/source: how_measured is missing"]
    assert schema_problems([], SCHEMA)[0].startswith("(top): ")


def test_every_schema_keyword_is_known():
    """The plain code must not quietly skip a keyword someone adds to the schema."""
    seen = set()

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                seen.add(k)
                if k in ("properties", "$defs"):
                    for sub in v.values():
                        walk(sub)
                elif k not in ("enum", "const", "required", "description", "title"):
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(SCHEMA)
    assert seen <= set(KEYWORDS), seen - set(KEYWORDS)


def test_unknown_keyword_is_refused():
    with pytest.raises(ValueError, match="oneOf"):
        schema_problems(1, {"oneOf": [{"type": "integer"}]})


# ---------------------------------------------------------------- no third-party packages

def test_jsonschema_is_not_a_dependency():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    deps = project.get("dependencies", []) + sum(project.get("optional-dependencies", {}).values(), [])
    assert not [d for d in deps if d.lower().startswith("jsonschema")]


def test_core_runs_with_no_site_packages():
    """-I -S: no site-packages, no user site, no current folder. Only the standard library is there."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from takeoff.review import check_folder; from takeoff.views import to_csv; "
            "print(check_folder(sys.argv[2]) or 'ok')")
    out = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(ROOT), str(EX)],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"


# ---------------------------------------------------------------- the runtime kit in the plugin

KIT_COPIES = {
    "takeoff/__init__.py": ROOT / "takeoff" / "__init__.py",
    "takeoff/review.py": ROOT / "takeoff" / "review.py",
    "takeoff/schema.py": ROOT / "takeoff" / "schema.py",
    "takeoff/views.py": ROOT / "takeoff" / "views.py",
    "takeoff/step2.py": ROOT / "takeoff" / "step2.py",
    "takeoff/files.py": ROOT / "takeoff" / "files.py",
    "takeoff/api.py": ROOT / "takeoff" / "api.py",
    "takeoff/review.schema.v0.json": ROOT / "takeoff" / "review.schema.v0.json",
    "example/rear-extension.v1.json": EX / "review.v1.json",
    "example/rear-extension.v2.json": EX / "review.v2.json",
}


@pytest.mark.parametrize("kit_path", sorted(KIT_COPIES))
def test_kit_copy_matches_the_core(kit_path):
    assert (KIT / kit_path).read_bytes() == KIT_COPIES[kit_path].read_bytes(), \
        f"run: python {KIT.relative_to(ROOT)}/run_check.py --sync"


# W1.19: every skill that runs the core carries its own copy, so it runs when uploaded alone.
SKILLS = ROOT / "plugin" / "skills"
CORE = [k for k in KIT_COPIES if k.startswith("takeoff/")]
BUNDLED = ([("draft-takeoff", k) for k in KIT_COPIES] + [("draft-takeoff", "run_check.py")]
           + [("review-takeoff", k) for k in CORE]
           + [("planning-takeoff", k) for k in CORE] + [("planning-takeoff", "run_check.py")])


@pytest.mark.parametrize("skill,path", BUNDLED, ids=[f"{s}/{p}" for s, p in BUNDLED])
def test_bundled_copy_matches(skill, path):
    source = KIT / "run_check.py" if path == "run_check.py" else KIT_COPIES[path]
    assert (SKILLS / skill / path).read_bytes() == source.read_bytes(), \
        f"run: python {KIT.relative_to(ROOT)}/run_check.py --sync"


def test_every_skill_with_a_script_is_bundled():
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("run_check", KIT / "run_check.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    with_scripts = {p.parent.name for p in SKILLS.glob("*/*.py")}
    assert with_scripts <= set(mod.BUNDLES), with_scripts - set(mod.BUNDLES)


def _alone(skill, tmp_path):
    """A copy of one skill folder, with nothing else of the plugin or the repo beside it."""
    dest = tmp_path / "upload" / skill
    shutil.copytree(SKILLS / skill, dest, ignore=shutil.ignore_patterns("__pycache__"))
    return dest


@pytest.mark.parametrize("skill", ["review-check", "draft-takeoff"])
def test_skill_runs_alone_on_its_example(skill, tmp_path):
    dest = _alone(skill, tmp_path)
    out = subprocess.run([sys.executable, "-I", "-S", str(dest / "run_check.py")],
                         capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip().splitlines()[-1] == "ok"


def test_review_takeoff_runs_alone_on_the_example(tmp_path):
    dest = _alone("review-takeoff", tmp_path)
    job = tmp_path / "job"
    job.mkdir()
    shutil.copy(EX / "review.v1.json", job)
    out = subprocess.run([sys.executable, "-I", "-S", str(dest / "save_answers.py"), str(job)],
                         capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.startswith("ok. ")


def test_kit_skill_front_matter():
    text = (KIT / "SKILL.md").read_text()
    front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert front, "SKILL.md needs front matter"
    assert re.search(r"^name: review-check$", front.group(1), re.M)
    assert re.search(r"^description: \S.{20,}$", front.group(1), re.M)
    assert "run_check.py" in text


def _run_kit(*args, cwd):
    return subprocess.run([sys.executable, "-I", "-S", str(KIT / "run_check.py"), *args],
                          capture_output=True, text=True, cwd=cwd)


def test_kit_prints_ok_on_the_bundled_example(tmp_path):
    out = _run_kit(cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == "ok"


def test_kit_prints_problems_on_a_broken_folder(tmp_path):
    for p in (KIT / "example").glob("rear-extension.v*.json"):
        shutil.copy(p, tmp_path / p.name)          # a copy of the bundled example keeps its kit names
    doc = json.loads((tmp_path / "rear-extension.v1.json").read_text())
    _line(doc, "5.1")["unit"] = "sq m"
    (tmp_path / "rear-extension.v1.json").write_text(json.dumps(doc))
    out = _run_kit(str(tmp_path), cwd=tmp_path)
    assert out.returncode == 1
    assert "sq m" in out.stdout
    assert "ok" not in out.stdout.splitlines()


def test_kit_reads_a_folder_of_review_files(tmp_path):
    for p in EX.glob("review.v*.json"):
        shutil.copy(p, tmp_path / p.name)
    out = _run_kit(str(tmp_path), cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip().splitlines()[-1] == "ok"


def test_kit_writes_the_views(tmp_path):
    """W1.5: the draft-takeoff skill uses --views to make review.md and review.csv from the checked file."""
    for p in EX.glob("review.v*.json"):
        shutil.copy(p, tmp_path / p.name)
    out = _run_kit(str(tmp_path), "--views", cwd=tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert (tmp_path / "review.md").read_text() == (EX / "review.md").read_text()
    assert (tmp_path / "review.csv").read_text() == (EX / "review.csv").read_text()


def test_kit_writes_no_views_when_the_check_fails(tmp_path):
    shutil.copy(EX / "review.v1.json", tmp_path / "review.v1.json")
    doc = json.loads((tmp_path / "review.v1.json").read_text())
    _line(doc, "5.1")["source"]["page"] = 9
    (tmp_path / "review.v1.json").write_text(json.dumps(doc))
    out = _run_kit(str(tmp_path), "--views", cwd=tmp_path)
    assert out.returncode == 1
    assert "page 9 is not in D1" in out.stdout
    assert not (tmp_path / "review.md").exists()


def test_kit_example_has_no_review_file_names():
    """The commit gate keeps review.v*.json to examples/ and tests/ (rule 1)."""
    assert not list((KIT / "example").glob("review.*"))


def test_try_it_has_at_most_five_steps():
    text = (KIT / "TRY-IT.md").read_text()
    steps = re.findall(r"^\d+\. ", text, re.M)
    assert 1 <= len(steps) <= 5
    assert "ok" in text
