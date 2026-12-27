"""Every pointer in our pages lands (W4.9): a link, a section named in quotes, a topic of tools/where.py. Two sections moved in
W4.8 and a pointer stayed behind each time. The rows of architecture/flows.md: tests/test_sync.py, test_real_flow_map_is_honest."""
import re
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import where  # noqa: E402

# A topic whose word is not on its page, and the word the page uses for it.
SAME_AS = {
    "inside wall height": "own height", "inside wall heights": "own height", "model call": "calls", "navigation": "zoom in",
    "push review": "headless review",
    "retry": "fix turns", "s3 paths": "s3paths", "synthetic": "invented", "ship to a firm": "ships to a firm",
}
# Links that broke before W4.9 inside accepted decisions, which are never edited. No new ones.
OLD_BROKEN = {
    "decisions/0004-review-file-and-two-steps.md -> ../requirements/estimator-review.md",
    "decisions/0004-review-file-and-two-steps.md -> ../research/takeoff-samples.md",
    "decisions/0037-open-source-under-mit.md -> 0003-licence.md",
    "decisions/0066-every-golden-bug-gets-a-tech-golden-case.md -> ../architecture/design/method.md",
    "decisions/0072-reviews-run-in-the-push-gate-only.md -> 0010-ci-review-with-the-cli.md",
    "decisions/0083-target-100-within-10.md -> 0075-target-85-within-10.md",
    "decisions/0084-error-analysis-loop.md -> ../architecture/design/improvement-loop.md",
    "decisions/0084-error-analysis-loop.md -> ../evals/findings/causes.md",
    "decisions/0084-error-analysis-loop.md -> ../evals/findings/gaps.md",
    "decisions/0084-error-analysis-loop.md -> ../evals/findings/old-vs-new.md",
    "decisions/0085-expected-set-in-our-terms.md -> ../architecture/design/evals.md#the-expected-set-w186-adr-0085",
    "decisions/0086-expected-set-parts-alternatives-checks.md -> ../architecture/design/evals.md#the-expected-set-w186-adr-0085",
    "decisions/0088-expected-set-split-per-kind-and-one-node-per-item.md -> ../architecture/design/evals.md#the-expected-set-w186-adr-0085",
}
LINK = re.compile(r"\]\(([^)\s]+)\)")
NAMED = re.compile(r'(?:\]\()?([\w./-]+\.md)\)?,?(?: step \d+)?,? "([^"]{4,90})"')      # evals.md, "Who reads what"


def _fences_out(text: str) -> str:
    return re.sub(r"^\s*```.*?^\s*```", "", text, flags=re.S | re.M)


def _slug(heading: str) -> str:
    plain = re.sub(r"[`*]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading.lower()))
    return re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")


def anchors_of(text: str) -> set[str]:
    out, seen = set(re.findall(r'<a (?:id|name)="([^"]+)"', text)), {}
    for h in re.findall(r"^#+ +(.+?)\s*$", _fences_out(text), flags=re.M):
        k = _slug(h)
        seen[k] = seen.get(k, 0) + 1
        out.add(k if seen[k] == 1 else f"{k}-{seen[k] - 1}")
    return out


def _flat(text: str) -> str:
    """Lower case, one space, no hyphens or marks: 'drawings-only' is 'drawings only'."""
    return " ".join(re.sub(r"[-*`#]", " ", text.lower()).split())


def names(text: str, topic: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(_flat(topic))}(?!\w)", _flat(text)) is not None


def broken_links(page: Path, root: Path) -> list[str]:
    out = []
    for url in LINK.findall(_fences_out(page.read_text(encoding="utf-8"))):
        if re.match(r"[a-z]+:", url):
            continue
        file, _, anchor = url.partition("#")
        to = (page.parent / file).resolve() if file else page.resolve()
        if not to.exists() or (anchor and to.suffix == ".md" and anchor not in _anchors(to)):
            out.append(f"{page.relative_to(root).as_posix()} -> {url}")
    return out


def lost_names(page: Path, root: Path) -> list[str]:
    """A page named with a section in quotes after it: the page must be there, and hold those words. A bare file name is the
    design page, or if there is none, any page of ours."""
    out = []
    for file, name in NAMED.findall(" ".join(re.sub(r"^\s*(#|>)", "", page.read_text(encoding="utf-8"), flags=re.M).split())):
        near = [p for p in (page.parent / file, root / file, root / "architecture" / "design" / file) if p.is_file()]
        pages = near[:1] or [p for p in _pages(root) if p.as_posix().endswith("/" + file)]
        if not any(_flat(name) in _flat(p.read_text(encoding="utf-8")) for p in pages):
            out.append(f'{page.relative_to(root).as_posix()} -> {file}, "{name}"')
    return out


@cache
def _pages(root: Path) -> list[Path]:
    return [p for p in root.rglob("*.md") if not {".git", ".venv", "node_modules"} & set(p.parts)]


@cache
def _anchors(page: Path) -> set[str]:
    return anchors_of(page.read_text(encoding="utf-8"))


def _files(*patterns: str) -> list[Path]:
    got = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", *patterns], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / f for f in got.splitlines() if (ROOT / f).is_file()]


def test_every_link_lands():
    assert {x for p in _files("*.md") for x in broken_links(p, ROOT)} - OLD_BROKEN == set()


def test_every_section_named_in_quotes_is_on_its_page():
    live = [p for p in _files("*.md", "*.py") if p.relative_to(ROOT).parts[0] not in ("decisions", "reviews") and "briefs" not in p.parts]
    assert [x for p in live if p != Path(__file__).resolve() for x in lost_names(p, ROOT)] == []


@pytest.mark.parametrize("topic", sorted(where.TOPICS))
def test_a_topic_is_named_on_the_page_it_starts_at(topic):
    page = where.TOPICS[topic][0]
    assert names((ROOT / page).read_text(encoding="utf-8"), SAME_AS.get(topic, topic)), f"{topic}: not on {page}"


def test_a_pointer_left_behind_is_caught(tmp_path):
    """The two misses of W4.8, small."""
    (tmp_path / "new.md").write_text('# New\n\n## Changing a line\n\nThe dictionary.\n')
    (tmp_path / "old.md").write_text("# Old\n\nNothing of it is left.\n")
    p = tmp_path / "page.md"
    p.write_text('[a](old.md#changing-a-line) and [b](gone.md); ([old](old.md) step 4, "Changing a line").\n')
    assert broken_links(p, tmp_path) == ["page.md -> old.md#changing-a-line", "page.md -> gone.md"]
    assert lost_names(p, tmp_path) == ['page.md -> old.md, "Changing a line"']
    p.write_text('Rule: gone.md step 4, "Changing a line".\n')
    assert lost_names(p, tmp_path) == ['page.md -> gone.md, "Changing a line"']
    p.write_text('[a](new.md#changing-a-line); ([new](new.md) step 4, "Changing a line").\n')
    assert broken_links(p, tmp_path) == lost_names(p, tmp_path) == []
    assert names((tmp_path / "new.md").read_text(), "dictionary") and not names((tmp_path / "old.md").read_text(), "dictionary")
