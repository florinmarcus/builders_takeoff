"""W1.49: key set prompt v4 (v3 + finishes by type and layer, services by type). Opt-in by `--prompt`; v2 stays the
default until the paid test says v4 is better (method point 7). Made-up job, real dictionary, no model call."""
import json

from extract import fillcheck as F
from extract import keyset as K
from extract import keyset_calls as KC
from tests.test_keyset import DIC as TDIC
from tests.test_keyset import _good, _scan
from tests.test_split_calls import _by_mode

V3 = K.PROMPT_V3.read_text(encoding="utf-8")
V4 = K.PROMPT_V4.read_text(encoding="utf-8")
DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)


def test_v4_loads_and_is_v3_plus_two_rules():
    assert K.PROMPT.name == "keyset.v2.md" and K.PROMPT_V4.name == "keyset.v4.md"     # the default is unchanged
    assert K.is_split(K.PROMPT_V4)                                                    # same split calls as v3
    gone = [x for x in V3.splitlines() if x not in V4.splitlines()]
    added = [x for x in V4.splitlines() if x not in V3.splitlines()]
    assert all("unspecified" in x or "When no page states" in x or "with rooms out of" in x or "`status`" in x
               for x in gone) and len(gone) == 3                                       # only rule 9's last sentence
    text = "\n".join(added)
    assert "11. **Finishes by type and by layer** (NRM 1 sections 3.1, 3.2, 3.3)" in text
    assert "12. **Services by type** (NRM 1 sections 5.1, 5.5, 5.6, 5.8)" in text
    assert "never an assumed finish" in text and "question of kind `type`" in text
    assert "## Answer" in V4 and V4.split("## Answer")[1] == V3.split("## Answer")[1]   # the output schema is v3's


def test_the_switch_picks_v4_and_its_own_folder(tmp_path):
    out = _scan(tmp_path)
    assert K.run_folder(out, TDIC, K.PROMPT_V4).name == "keyset.v4-" + TDIC["schema"]  # beside v2 and v3
    good = _good()
    e = {x["id"]: x for x in good["entries"]}
    answers = {"buildings": {"buildings": good["buildings"]},
               ("sheets", ("P001", "P002")): {"entries": [dict(e["e1"], rows=[]), dict(e["e3"])]},
               "rows": {"schedules": good["schedules"], "entries": [e["e1"], e["e2"]]},
               "specs": {"entries": [e["e4"]]}}
    seen = []
    ks, problems, calls = K.build(out, "F-900", _by_mode(answers, seen), TDIC, "opus", prompt=K.PROMPT_V4)
    assert problems == []
    assert all("Services by type" in p for m, p in seen if m != "buildings")
    assert ks["hashes"]["prompt"] == K.sha(V4) and {c["prompt_sha256"] for c in calls} == {K.sha(V4)}
    j2, j4 = KC.KeySetJob(K.keyset_inputs(out), TDIC, "F-900"), KC.KeySetJob(K.keyset_inputs(out), TDIC, "F-900",
                                                                             K.PROMPT_V4)
    assert j4.parts() == j2.parts()                                                   # same typed task


# ---------- a hand-made v4-shaped key set passes the plain-code validators (real dictionary) ----------

TAGS = {"P010": ("Ground Floor Plan", ["KITCHEN", "BATHROOM", "sand cement screed", "porcelain floor tiles",
                                        "carpet", "timber skirting", "wall tiles", "plasterboard and skim",
                                        "emulsion", "WC", "basin", "bath", "radiator", "combi boiler",
                                        "double socket", "light switch", "downlight", "smoke detector"]),
        "P011": ("First Floor Plan", ["BEDROOM 1", "carpet", "timber skirting", "plasterboard and skim",
                                      "emulsion", "radiator", "double socket", "pendant"])}

V4_ENTRIES = [  # (node, storeys, page, label): one entry per finish type and layer, one per services type
    ("floor_finish.sand_cement_screed", ["gf"], "P010", "sand cement screed"),
    ("floor_finish.tiles_tile", ["gf"], "P010", "porcelain floor tiles"),
    ("floor_finish.carpet_finish", ["gf", "ff"], "P011", "carpet"),
    ("floor_finish.timber_skirting_m", ["gf", "ff"], "P010", "timber skirting"),
    ("wall_finish.tiles_tile", ["gf"], "P010", "wall tiles"),
    ("wall_finish.plasterboard_board", ["gf", "ff"], "P010", "plasterboard and skim"),
    ("wall_finish.plaster_skim", ["gf", "ff"], "P010", "plasterboard and skim"),
    ("wall_finish.paint_paint", ["gf", "ff"], "P010", "emulsion"),
    ("ceiling.plasterboard_board", ["gf", "ff"], "P011", "plasterboard and skim"),
    ("ceiling.plaster_skim", ["gf", "ff"], "P011", "plasterboard and skim"),
    ("ceiling.paint_paint", ["gf", "ff"], "P011", "emulsion"),
    ("sanitary.wc_nr", ["gf"], "P010", "WC"),
    ("sanitary.basin_nr", ["gf"], "P010", "basin"),
    ("sanitary.bath_nr", ["gf"], "P010", "bath"),
    ("heat_source.boiler_nr", ["gf"], "P010", "combi boiler"),
    ("heating.radiator_nr", ["gf", "ff"], "P010", "radiator"),
    ("power.twin_socket_nr", ["gf", "ff"], "P010", "double socket"),
    ("lighting.switch_nr", ["gf"], "P010", "light switch"),
    ("lighting.downlight_nr", ["gf"], "P010", "downlight"),
    ("lighting.pendant_point_nr", ["ff"], "P011", "pendant"),
    ("comms.smoke_detector_nr", ["gf"], "P010", "smoke detector"),
]


def _plan(out, ref, title, tags):
    body = (f"## Title block\n- Drawing title: **{title}**\n\n## What is drawn where\n- {title.lower()}\n\n"
            "## Notes\nnone\n\n## Dimensions\nnone\n\n## Tags and labels\n" + "".join(f"- {t}\n" for t in tags)
            + "\n## Schedules\nnone\n\n## Unreadable\nnone\n\n```json\n"
            + json.dumps({"kind": "plan", "tables": [], "tags": [], "rooms": [t for t in tags if t.isupper()]})
            + "\n```\n")
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    (out / "transcripts" / f"{ref}.md").write_text(
        f'---\nref: "{ref}"\nfile: "plans.pdf"\npage: 1\n---\n\n' + body, encoding="utf-8")


def _v4_keyset(extra=()):
    entries = []
    for i, (node, storeys, page, label) in enumerate(list(V4_ENTRIES) + list(extra), 1):
        n = NODES[node]
        entries.append({"id": f"e{i}", "node": node, "group": n["group"], "element": n["element"],
                        "type": {"status": "confirmed", "codes": [], "axes": dict(n["type"]), "rung": "plan_label",
                                 "page": page, "label": label},
                        "locator": {"page": page, "what": "label", "label": label}, "buildings": ["B1"],
                        "storeys": storeys, "rooms": [], "rows": [], "outcome": "listed", "flags": [],
                        "unit": n["unit"], "reason": None, "page": None})
    return {"schema": K.SCHEMA, "job": "F-900", "version": 1, "hashes": {},
            "buildings": [{"id": "B1", "aliases": [], "uses": []}, {"id": "site", "aliases": [], "uses": []}],
            "schedules": [], "entries": entries, "questions": []}


def _inputs(tmp_path):
    out = tmp_path / "scan"
    for ref, (title, tags) in TAGS.items():
        _plan(out, ref, title, tags)
    return K.keyset_inputs(out)


def test_the_dictionary_has_a_node_for_every_v4_type():
    for node, *_ in V4_ENTRIES:
        assert node in NODES and not K.is_general(NODES[node]), node
    units = {n: NODES[n]["unit"] for n, *_ in V4_ENTRIES}
    assert units["floor_finish.timber_skirting_m"] == "m"                            # skirting in m
    assert {u for n, u in units.items() if n.split(".")[0] in ("floor_finish", "wall_finish", "ceiling")
            and not n.endswith("_m")} == {"m2"}
    assert {u for n, u in units.items() if NODES[n]["group"].startswith("5.")} == {"nr"}


def test_a_v4_shaped_key_set_passes_the_code_checks(tmp_path):
    inp = _inputs(tmp_path)
    ks = _v4_keyset()
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []
    assert K.conflicts(ks, DIC) == []                         # layers of one finish are no double count
    assert K.drop_general_twins(ks, DIC) == [] and len(ks["entries"]) == len(V4_ENTRIES)
    rep = F.fill_check(inp["pages"], inp, ks, DIC)
    assert [m for m in rep["misses"] if m.startswith("storey")] == []
    assert rep["storeys"]["gf"]["have"] == rep["storeys"]["ff"]["have"] == ["3.1", "3.2", "3.3"]


def test_an_unspecified_finish_beside_a_named_one_goes_and_alone_is_a_question(tmp_path):
    inp = _inputs(tmp_path)
    ks = _v4_keyset([("floor_finish.unspecified_finish", ["ff"], "P011", "BEDROOM 1")])
    gone = K.drop_general_twins(ks, DIC)                       # carpet is named: the unspecified twin goes
    assert len(gone) == 1 and "floor_finish.unspecified_finish" not in {e["node"] for e in ks["entries"]}
    assert "ff" in next(e for e in ks["entries"] if e["node"] == "floor_finish.carpet_finish")["storeys"]
    alone = _v4_keyset()
    alone["entries"] = [e for e in alone["entries"] if not e["node"].startswith("floor_finish.")]
    n = NODES["floor_finish.unspecified_finish"]
    alone["entries"].append({"id": "e99", "node": n["id"], "group": n["group"], "element": n["element"],
                             "type": {"status": "to_confirm", "codes": [], "axes": {}, "rung": None,
                                      "page": "P011", "label": "BEDROOM 1"},
                             "locator": {"page": "P011", "what": "room", "label": "BEDROOM 1"}, "buildings": ["B1"],
                             "storeys": ["gf", "ff"], "rooms": [], "rows": [], "outcome": "listed", "flags": [],
                             "unit": "m2", "reason": None, "page": None})
    assert K.check_keyset(alone, DIC, inp["rows"], inp["texts"]) == ["e99: to_confirm with no type question"]
    alone["questions"] = [{"id": "q1", "entry": "e99", "node": n["id"], "page": "P011", "kind": "type",
                           "text": "What floor finish do the rooms on this storey have?"}]
    assert K.check_keyset(alone, DIC, inp["rows"], inp["texts"]) == []
