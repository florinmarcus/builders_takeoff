"""W1.5: the draft-takeoff skill (step 1). The skill is text; these tests keep it in step with the core."""
import re
from pathlib import Path

from takeoff.review import BASES, SECTIONS, UNITS

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "plugin" / "skills" / "draft-takeoff"
TEXT = (SKILL_DIR / "SKILL.md").read_text()


def test_front_matter():
    front = re.match(r"^---\n(.*?)\n---\n", TEXT, re.S)
    assert front
    assert re.search(r"^name: draft-takeoff$", front.group(1), re.M)
    assert re.search(r"^description: \S.{40,}$", front.group(1), re.M)
    assert "stub" not in TEXT.lower()


def test_under_two_pages():
    assert len(TEXT.splitlines()) <= 110 and len(TEXT) <= 7000


def test_names_the_15_sections_in_build_order():
    step = re.search(r"\*\*Measure, section by section\*\*(.*?)\n\d+\. ", TEXT, re.S).group(1)
    words = " ".join(step.lower().split())
    titles = [t.lower().replace("provisional sums, exclusions and assumptions", "provisional sums")
              for _, t in SECTIONS]
    positions = [words.find(t) for t in titles]
    assert -1 not in positions, dict(zip(titles, positions))
    assert positions == sorted(positions)


def test_names_every_step1_basis_and_unit():
    for basis in BASES:
        if basis != "builder":                               # step 2 only
            assert f"`{basis}`" in TEXT, basis
    for unit in UNITS:
        assert f"`{unit}`" in TEXT, unit


def test_points_at_the_kit_that_exists():
    for rel in re.findall(r"python (\S+\.py)", TEXT):
        assert (SKILL_DIR / rel).is_file(), rel
    assert "../" not in TEXT, "the skill must run when uploaded alone (W1.19)"
    assert "--views" in TEXT
    assert (SKILL_DIR / "example").is_dir()


def test_w119_rules_are_in_the_skill():
    assert '"also"' in TEXT and "cite every drawing" in TEXT.lower()
    assert "two drawings show the same thing differently" in TEXT.lower()


def test_w120_measure_without_a_specification():
    text = " ".join(TEXT.lower().split())
    assert "measure what the figures give, even with no specification" in text
    assert "build-up not shown" in text
    assert "a section that applies gets every line the figures support" in text
    assert "only for a quantity that needs a missing dimension" in text


def test_core_rules_are_in_the_skill():
    for words in ("do_not_scale", "no_scale", "question", "never a price", "nrm"):
        assert words in TEXT.lower(), words


def test_w121_compare_every_opening_before_lines():
    text = " ".join(TEXT.lower().split())
    assert "compare every opening" in text
    assert text.find("compare every opening") < text.find("measure, section by section")
    for words in ("door, window and rooflight", "each plan and each elevation", "any row where the drawings differ",
                  "naming both drawings", "by-eye width is never a quantity"):
        assert words in text, words


def test_p94_the_specification_is_an_input_at_every_step():
    """ADR 0024: specs are registered apart from drawings, read before measuring, cited per line; detail in specs.md."""
    text = " ".join(TEXT.lower().split())
    assert "skip documents that are not drawings" not in text
    assert "`s1`, `s2`" in text and "`specifications`" in text and "`spec_ref`" in text
    assert text.find("read the specifications") < text.find("measure, section by section")
    assert "quantity (from drawings only)" in text and "a spec that disagrees with the drawings" in text
    specs = " ".join((SKILL_DIR / "specs.md").read_text(encoding="utf-8").lower().split())
    assert "`specs.md`" in TEXT
    for words in ("the quantity comes from the drawings only", "spec and drawings disagree", "spec silent",
                  '"spec_ref": {"spec": "s1", "page": 3, "clause": "f10/120"}', "construction notes",
                  "schedule of finishes"):
        assert words in specs, words
