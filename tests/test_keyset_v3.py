"""W1.47: key set prompt v3 (v2 + every storey's finishes, internal walls by hatch per storey). Opt-in by `--prompt`;
v2 stays the default until the paid test says v3 is better (method point 7). Made-up job, fake model: no firm data."""
import json

from extract import fillcheck as F
from extract import keyset as K
from extract import keyset_calls as KC
from tests.test_fillcheck import _entry, _job
from tests.test_fillcheck import DIC as FDIC
from tests.test_keyset import DIC, _good, _scan
from tests.test_split_calls import _by_mode

V2 = K.PROMPT.read_text(encoding="utf-8")
V3 = K.PROMPT_V3.read_text(encoding="utf-8")


def test_v3_loads_and_is_v2_plus_two_rules():
    assert K.PROMPT.name == "keyset.v2.md" and K.PROMPT_V3.name == "keyset.v3.md"     # the default is unchanged
    assert K.is_split(K.PROMPT_V3)                                                    # same split calls as v2
    added = [x for x in V3.splitlines() if x not in V2.splitlines()]
    assert [x for x in V2.splitlines() if x not in V3.splitlines()] == []             # nothing of v2 dropped
    assert added[0].startswith("9. **Every storey with rooms gets its finishes** (NRM 1 sections 3.1, 3.2, 3.3)")
    assert any(x.startswith("10. **Internal walls by construction, per storey** (NRM 1 section 2.7)") for x in added)
    assert "`to_confirm`" in "\n".join(added) and "question of kind `type`" in "\n".join(added)


def test_the_switch_picks_v3_and_its_own_folder(tmp_path):
    out = _scan(tmp_path)
    assert K.run_folder(out, DIC).name == "keyset.v2-" + DIC["schema"]               # default: v2
    assert K.run_folder(out, DIC, K.PROMPT_V3).name == "keyset.v3-" + DIC["schema"]   # never mixes with a v2 freeze
    good = _good()
    e = {x["id"]: x for x in good["entries"]}
    answers = {"buildings": {"buildings": good["buildings"]},
               ("sheets", ("P001", "P002")): {"entries": [dict(e["e1"], rows=[]), dict(e["e3"])]},
               "rows": {"schedules": good["schedules"], "entries": [e["e1"], e["e2"]]},
               "specs": {"entries": [e["e4"]]}}
    seen = []
    ks, problems, calls = K.build(out, "F-900", _by_mode(answers, seen), DIC, "opus", prompt=K.PROMPT_V3)
    assert problems == []
    assert all("Every storey with rooms gets its finishes" in p for m, p in seen if m != "buildings")
    assert ks["hashes"]["prompt"] == K.sha(V3)
    assert {c["prompt_sha256"] for c in calls} == {K.sha(V3)}
    v2, _, _ = K.build(out, "F-900", _by_mode(answers, []), DIC, "opus")              # same answers on v2
    assert {k: x for k, x in v2.items() if k != "hashes"} == {k: x for k, x in ks.items() if k != "hashes"}


def test_the_typed_task_is_the_same_for_v3(tmp_path):
    inp = K.keyset_inputs(_scan(tmp_path))
    j2, j3 = KC.KeySetJob(inp, DIC, "F-900"), KC.KeySetJob(inp, DIC, "F-900", K.PROMPT_V3)
    assert j2.prompt == K.PROMPT and j3.parts() == j2.parts()
    assert set(KC.KeySetAnswer.__annotations__) == {"buildings", "schedules", "entries", "questions", "remove"}


# ---------- replay: test 1 flags a key set that leaves storeys without finishes (the cloud baseline, 14 Dec) ----------

def _storeys(entries, s):
    return [x for x in entries if x.startswith(f"B1 {s}:")]


def test_test1_flags_finishes_on_the_ground_floor_only():
    """F-002's shape: finishes on gf only, while doors and walls name ff and sf."""
    entries = [_entry("e1", "wall_finish.unspecified_finish"), _entry("e2", "floor_finish.unspecified_finish"),
               _entry("e3", "ceiling.unspecified_finish"),
               _entry("e4", "int_wall.block", storeys=("gf", "ff", "sf"))]
    m = F.fill_check(*_job(entries), FDIC)["misses"]
    assert _storeys(m, "gf") == []
    for s in ("ff", "sf"):
        assert _storeys(m, s) == [f"B1 {s}: no floor finish entry (3.2)", f"B1 {s}: no wall finish entry (3.1)",
                                  f"B1 {s}: no ceiling finish entry (3.3)"]


def test_test1_flags_no_floor_finish_at_all():
    """F-007's shape: wall and ceiling finishes, no 3.2 entry anywhere."""
    entries = [_entry("e1", "wall_finish.unspecified_finish", storeys=("gf", "ff")),
               _entry("e2", "ceiling.unspecified_finish", storeys=("gf", "ff"))]
    m = F.fill_check(*_job(entries), FDIC)["misses"]
    assert [x for x in m if "finish entry" in x] == ["B1 ff: no floor finish entry (3.2)",
                                                     "B1 gf: no floor finish entry (3.2)"]


def test_a_v3_answer_with_to_confirm_finishes_on_every_storey_passes_the_storey_check():
    t = {"status": "to_confirm", "page": "P1", "label": "Bedroom 1", "rung": None}
    entries = [_entry("e1", n, storeys=("gf", "ff", "sf"), type=dict(t))
               for n in ("wall_finish.unspecified_finish", "floor_finish.unspecified_finish",
                         "ceiling.unspecified_finish")]
    entries.append(_entry("e4", "int_wall.block", storeys=("gf", "ff", "sf")))
    rep = F.fill_check(*_job(entries), FDIC)
    assert not [x for x in rep["misses"] if "finish entry" in x]
    assert rep["storeys"] == {f"B1 {s}": ["3.1", "3.2", "3.3"] for s in ("ff", "gf", "sf")}


def test_test1_does_not_see_a_storey_no_entry_names():
    """The gap (parking lot P172): test 1 takes the storeys from the key set, not the plans, and has no check on
    internal walls by hatch. A key set that names gf only passes the storey check however many floors are drawn."""
    entries = [_entry("e1", n) for n in ("wall_finish.unspecified_finish", "floor_finish.unspecified_finish",
                                         "ceiling.unspecified_finish", "int_wall.block")]
    m = F.fill_check(*_job(entries), FDIC)["misses"]
    assert not [x for x in m if "finish entry" in x]
    assert json.dumps(m).count("int_wall") == 0
