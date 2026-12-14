"""Technical golden set, level 2: spec documents read whole in the route's scan, before any key set (W1.45, E58).

Golden bug (F-012 cloud baseline, 14 Dec): `extract.route` never ran the E58 digest, so the scrapbook's "no take-off"
pages of a spec document reached no key set and test 1 named every one "sheet not read" (47 on F-012; the laptop,
which ran the step by hand, had 0). The case: T-L2 with a two-page spec document (its text layer given here: no PDF
in git, no pymupdf in the default test run), the scrapbook marking both pages "no", the digest's answer canned.
No model.

```
scan (pages, scrapbook, transcribe, specs) ──► spec pages unsent? ──yes──► extract.keyset_specs --digest-only
                                                       │ no: no step, no call, specs.json as it was
key set (canned) ──► test 1: no "sheet ... not read" on the spec pages
```
"""
import json
from pathlib import Path

import pytest

from extract import fillcheck, route
from extract import keyset as KS
from extract import keyset_specs as SPECS
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]

SPEC_FILE = "Specification of works.pdf"
SPEC_TEXT = ("Section 1 Masonry. 1.1 Internal block walls: 100 mm dense concrete block, 7 N/mm2, in 1:1:6 mortar.",
             "Section 2 Decoration. 2.1 Emulsion to new plaster: mist coat and two full coats vinyl matt emulsion.")
SPEC_REFS = ("P011", "P012")


def _job(tmp: Path, spec: bool) -> tuple[Path, Path]:
    """T-L2's scan as the route leaves it after `extract.specs`, with (or without) a spec document the scrapbook
    marked "no" on every page."""
    out, job = T.scan(tmp), tmp / "job"
    job.mkdir()
    pages = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    pages["job_dir"] = str(job)
    scrap = [{"ref": p["ref"], "file": p["file"], "page": 1, "drawing": True, "takeoff": "yes", "kind": "plan"}
             for p in pages["pages"]]
    if spec:
        for i, ref in enumerate(SPEC_REFS, 1):
            pages["pages"].append({"ref": ref, "file": SPEC_FILE})
            scrap.append({"ref": ref, "file": SPEC_FILE, "page": i, "drawing": False, "takeoff": "no",
                          "kind": "spec"})
    (out / "pages.json").write_text(json.dumps(pages, indent=1), encoding="utf-8")
    (out / "scrapbook.json").write_text(json.dumps({"entries": scrap}, indent=1), encoding="utf-8")
    (out / "specs.json").write_text(json.dumps({"schema": "specs.v1", "items": []}, indent=1) + "\n",
                                    encoding="utf-8")
    return out, job


def _route(monkeypatch, out: Path, job: Path, with_step: bool = True) -> tuple[list, list]:
    """route.main with every step's output already there; the specs digest runs in this process on a canned answer.
    Returns (the step commands the route ran, the prompts the model got)."""
    from extract import llm
    answer = json.dumps(T.read("specs-digest-answer.json"))
    prompts, ran = [], []

    def model(name, budget, timeout):
        def call(prompt):
            prompts.append(prompt)
            return answer, 0.0, 0.0
        return call

    def step(name, args, log, o, j, total=None):
        ran.append(args)
        if args[0] == "extract.keyset_specs":
            assert SPECS.main(args[1:]) == 0
        if args[0] == "extract.draft":
            (out / "draft.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(llm, "claude_call", model)
    monkeypatch.setattr(SPECS, "page_text", lambda j, file, page, docs: SPEC_TEXT[page - 1] if file == SPEC_FILE
                        else pytest.fail(f"read a page that is not the spec document's: {file}"))
    monkeypatch.setattr(route, "_step", step)
    if not with_step:                                   # the old route: no spec digest in the scan
        monkeypatch.setattr(route, "spec_pages_unsent", lambda o: False)
    (out / "house.json").write_text("{}", encoding="utf-8")
    for d in ("symbols", "roomsizes", "footprints"):
        (out / d).mkdir(exist_ok=True)
    monkeypatch.setattr(route, "symbol_refs", lambda e, limit=6: [])
    monkeypatch.setattr(route, "transcribe_refs", lambda e: [])
    assert route.main([str(job), "--out", str(out), "--run", str(out.parent / "run"), "--job", "T-L2"]) == 0
    return ran, prompts


def _test1_sheet_misses(out: Path) -> list[str]:
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer()), T.DIC, "canned", retries=0,
                            prompt=KS.PROMPT_V1)
    f = KS.freeze(KS.run_folder(out, T.DIC, KS.PROMPT_V1), ks, probs)
    return [m for m in fillcheck.run_test1(out, f, T.DIC)["misses"] if m.startswith("sheet ")]


def test_l2_old_route_leaves_the_spec_pages_unread(tmp_path, monkeypatch):
    """The bug: without the digest in the route, test 1 names both spec pages "not read"."""
    out, job = _job(tmp_path, spec=True)
    ran, prompts = _route(monkeypatch, out, job, with_step=False)
    assert prompts == [] and not any(a[0] == "extract.keyset_specs" for a in ran)
    assert _test1_sheet_misses(out) == [f"sheet {r} ({SPEC_FILE}) not read" for r in SPEC_REFS]


def test_l2_route_reads_spec_documents_whole_before_the_key_set(tmp_path, monkeypatch):
    """The fix: the route digests the unsent spec pages right after extract.specs (before symbols, before any key
    set); the key set reads the new items and test 1 has no "sheet not read"."""
    out, job = _job(tmp_path, spec=True)
    ran, prompts = _route(monkeypatch, out, job)
    order = [a[0] for a in ran]
    assert order.index("extract.keyset_specs") < order.index("extract.draft")
    assert ran[order.index("extract.keyset_specs")][-1] == "--digest-only"
    assert len(prompts) == 1 and all(t in prompts[0] for t in ("Internal block walls", "vinyl matt emulsion"))
    sp = json.loads((out / "specs.json").read_text(encoding="utf-8"))
    assert [(i["id"], i["page"]) for i in sp["items"]] == [("S001", "P011"), ("S002", "P012")]
    assert sp["added"][-1]["pages"] == list(SPEC_REFS)
    assert {s["id"] for s in KS.keyset_inputs(out)["specs"]} == {"S001", "S002"}      # the key set's input
    assert _test1_sheet_misses(out) == []
    ran2, prompts2 = _route(monkeypatch, out, job)                                     # a rerun: done, no call
    assert prompts2 == [] and not any(a[0] == "extract.keyset_specs" for a in ran2)


def test_l2_route_without_spec_documents_is_unchanged(tmp_path, monkeypatch):
    """A job with no spec document: no digest step, no model call, specs.json and the key set's scan hash as they
    were."""
    out, job = _job(tmp_path, spec=False)
    before, scan0 = (out / "specs.json").read_bytes(), KS.scan_hash(out)
    ran, prompts = _route(monkeypatch, out, job)
    assert prompts == [] and not any(a[0] == "extract.keyset_specs" for a in ran)
    assert (out / "specs.json").read_bytes() == before and KS.scan_hash(out) == scan0
    assert SPECS.digest(out, job, lambda p: pytest.fail("a model call")) == []
    assert (out / "specs.json").read_bytes() == before
