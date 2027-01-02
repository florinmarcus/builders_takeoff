# Flow map: code path to flow doc

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → [architecture](ARCHITECTURE.md) → **this page**.

Each code path has the flow doc that describes it (ADR 0005 s4). The push gate and CI read this table: a code path
changed with its flow doc unchanged blocks the push, unless a commit that changes the path says
`Docs: no change, because <reason>`. Code: `tools/gates.py` (`sync_problems`). Lookup: `python tools/where.py <topic>`.

```mermaid
flowchart LR
    code["code path changed<br/>(base..HEAD)"] --> map["this table:<br/>a file row beats a folder row"]
    map --> doc{"its flow doc<br/>changed too?"}
    doc -- yes --> ok["passes"]
    doc -- no --> w{"a commit touching it says<br/>Docs: no change, because ..."}
    w -- yes --> log["passes, logged"]
    w -- no --> x["blocked"]
```

- A row ending in `/` is a folder: every file under it. `*` matches any characters. A file row beats a folder row.
  If several rows of the same kind match, changing any one of their docs is enough.
- Paths not in the table are not checked. A new part gets a flow doc and a row here.
- Before editing any path here, run `python tools/where.py <topic>`: the edit hook blocks until you have (W1.34).
- The same row names the design page to open before an edit or a commit of that path; the longest row wins ([big picture first](design/gates.md#big-picture-first-w42)).

| Code path | Flow doc |
|---|---|
| `bim/reader/` | `architecture/design/bim-reader.md` |
| `bim/reader/job/` | `architecture/design/bim-reader-job.md` |
| `bim/reader/job/scale_check.py` | `architecture/design/reader-scale.md` |
| `bim/reader/job/boxed.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/corners.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/curved.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/ends.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/extent.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/faces.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/grid_step.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/hatched.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/layers.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/left_open.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/meets.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/ring.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/settle.py` | `architecture/design/reader-walls.md` |
| `proto/w1232/look_again.py` | `architecture/design/reader-walls.md` |
| `bim/reader/job/open_lines.py` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/room_names.py` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/room_words.json` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/screens.py` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/second_space.py` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/stair*.py` | `architecture/design/reader-rooms.md` |
| `proto/w1232/glass.py` | `architecture/design/reader-rooms.md` |
| `proto/w1232/stairs.py` | `architecture/design/reader-rooms.md` |
| `bim/reader/job/level*.py` | `architecture/design/reader-heights.md` |
| `bim/reader/job/level_finders/*` | `architecture/design/reader-heights.md` |
| `bim/reader/job/pitches.py` | `architecture/design/reader-heights.md` |
| `bim/reader/job/roof_*.py` | `architecture/design/reader-heights.md` |
| `proto/w1330/*` | `architecture/design/reader-heights.md` |
| `bim/reader/job/door_words.json` | `architecture/design/reader-doors.md` |
| `bim/reader/job/door*.py` | `architecture/design/reader-doors.md` |
| `bim/reader/job/lone_doors.py` | `architecture/design/reader-doors.md` |
| `bim/reader/job/sheet_fit.py` | `architecture/design/reader-doors.md` |
| `bim/reader/job/two_doors.py` | `architecture/design/reader-doors.md` |
| `proto/w1232/doors.py` | `architecture/design/reader-doors.md` |
| `proto/w1232/near_look.py` | `architecture/design/reader-doors.md` |
| `bim/reader/job/opening_schedule.py` | `architecture/design/reader-windows.md` |
| `bim/reader/job/opening_sheet.py` | `architecture/design/reader-windows.md` |
| `bim/reader/job/opening_tags.py` | `architecture/design/reader-windows.md` |
| `bim/reader/job/opening_words.json` | `architecture/design/reader-windows.md` |
| `bim/reader/job/openings.py` | `architecture/design/reader-windows.md` |
| `bim/reader/job/plan_words.py` | `architecture/design/reader-windows.md` |
| `bim/reader/job/schedule_sheets.py` | `architecture/design/reader-windows.md` |
| `proto/w1232/openings.py` | `architecture/design/reader-windows.md` |
| `proto/w1232/schedules.py` | `architecture/design/reader-windows.md` |
| `bim/reader/floor/` | `architecture/design/model-calls.md` |
| `bim/reader/floor/left_out.py` | `architecture/design/reader-left-out.md` |
| `bim/reader/floor/fewest.py` | `architecture/design/reader-left-out.md` |
| `proto/w1232/` | `architecture/design/bim-reader-job.md` |
| `bim/reader/job/heights/` | `architecture/design/heights.md` |
| `bim/reader/job/opening_heights.py` | `architecture/design/heights-off-elevations.md` |
| `bim/reader/job/opening_lines.py` | `architecture/design/heights-off-elevations.md` |
| `bim/reader/job/opening_side.py` | `architecture/design/heights-off-elevations.md` |
| `proto/w1332/` | `architecture/design/heights.md` |
| `tools/real_run.py` | `architecture/design/bim-reader.md` |
| `tools/expert_run.py` | `architecture/design/bim-reader.md` |
| `ai/prompts/drawing_expert*` | `architecture/design/bim-reader.md` |
| `evals/real_plans.json` | `architecture/design/bim-reader.md` |
| `evals/real_baseline.json` | `architecture/design/bim-reader.md` |
| `evals/duplex_ai_baseline.json` | `architecture/design/bim-reader.md` |
| `evals/duplex_ai.py` | `architecture/design/bim-reader.md` |
| `tools/duplex_ai_run.py` | `architecture/design/bim-reader.md` |
| `bim/bimmodel/` | `architecture/design/bim-model.md` |
| `bim/bimmodel/room_rules.py` | `architecture/design/bim-model-inside.md` |
| `bim/bimmodel/hole_rules.py` | `architecture/design/bim-model-inside.md` |
| `bim/bimmodel/floor_said.py` | `architecture/design/bim-model-inside.md` |
| `bim/bimmodel/type_said.py` | `architecture/design/bim-model-inside.md` |
| `bim/bimmodel/wall_parts.py` | `architecture/design/bim-model-old-walls.md` |
| `bim/reader/job/old_plan.py` | `architecture/design/bim-model-old-walls.md` |
| `bim/reader/job/plan_lines.py` | `architecture/design/bim-model-old-walls.md` |
| `bim/joblist/old_walls.py` | `architecture/design/bim-model-old-walls.md` |
| `bim/run/old_plans.py` | `architecture/design/bim-model-old-walls.md` |
| `bim/bimmodel/seen_through.py` | `architecture/design/quantities.md` |
| `bim/bimmodel/roof_*.py` | `architecture/design/bim-model-roof.md` |
| `bim/bimmodel/ceiling_*.py` | `architecture/design/bim-model-ceiling.md` |
| `bim/bimmodel/regions.py` | `architecture/design/bim-model-inside.md` |
| `bim/bimmodel/floor_check.py` | `architecture/design/bim-model-inside.md` |
| `bim/joblist/` | `architecture/design/quantities.md` |
| `bim/joblist/questions.py` | `architecture/design/questions.md` |
| `bim/joblist/answers/` | `architecture/design/questions.md` |
| `bim/joblist/no_wall.py` | `architecture/design/questions.md` |
| `bim/joblist/scope.py` | `architecture/design/part-of-a-job.md` |
| `bim/joblist/spans.py` | `architecture/design/part-of-a-job.md` |
| `bim/joblist/new_walls.py` | `architecture/design/wall-types.md` |
| `bim/joblist/wall_types.py` | `architecture/design/wall-types.md` |
| `bim/joblist/old_work.py` | `architecture/design/old-work.md` |
| `bim/draft/` | `architecture/design/draft.md` |
| `bim/viewer/` | `architecture/design/viewer.md` |
| `bim/run/` | `architecture/design/run.md` |
| `bim/run/apart.py` | `architecture/design/faults.md` |
| `bim/faults.py` | `architecture/design/faults.md` |
| `bim/step.py` | `architecture/design/faults.md` |
| `bim/run/refusals.py` | `architecture/design/run.md` |
| `bim/run/question.py` | `architecture/design/run-questions.md` |
| `bim/run/floor_questions.py` | `architecture/design/run-questions.md` |
| `bim/run/height_on_walls.py` | `architecture/design/run-questions.md` |
| `bim/run/how_high.py` | `architecture/design/run-questions.md` |
| `bim/run/shared.py` | `architecture/design/run-questions.md` |
| `bim/run/by_type.py` | `architecture/design/wall-types.md` |
| `bim/run/part.py` | `architecture/design/part-of-a-job.md` |
| `bim/run/theirs.py` | `architecture/design/part-of-a-job.md` |
| `bim/run/old_work.py` | `architecture/design/old-work.md` |
| `bim/run/on_picture.py` | `architecture/design/draft.md` |
| `proto/w1451/` | `architecture/design/run.md` |
| `bim/` | `architecture/design/bim.md` |
| `ai/` | `architecture/design/model-calls.md` |
| `evals/s3paths.py` | `architecture/design/data-map.md` |
| `evals/keep.py` | `architecture/design/data-map.md` |
| `evals/answer_key.py` | `architecture/design/golden-set.md` |
| `evals/team.py` | `architecture/design/golden-set.md` |
| `evals/expected_set.py` | `architecture/design/golden-set.md` |
| `evals/bench_expected.py` | `architecture/design/golden-set.md` |
| `evals/drawn_set.py` | `architecture/design/golden-set.md` |
| `evals/drawn.py` | `architecture/design/golden-set.md` |
| `evals/drawn_check.py` | `architecture/design/golden-set.md` |
| `evals/miss_buckets.py` | `architecture/design/golden-set.md` |
| `evals/dictionary.py` | `architecture/design/golden-set.md` |
| `evals/nrm2.py` | `architecture/design/golden-set.md` |
| `evals/refused.py` | `architecture/design/evals-by-house.md` |
| `evals/net_gross.py` | `architecture/design/evals-by-house.md` |
| `evals/net_gross_walls.py` | `architecture/design/evals-by-house.md` |
| `evals/net_gross_doors.py` | `architecture/design/evals-by-house.md` |
| `evals/our_walls.py` | `architecture/design/evals-by-house.md` |
| `evals/our_doors.py` | `architecture/design/evals-by-house.md` |
| `evals/` | `architecture/design/evals.md` |
| `method/` | `architecture/design/evals.md` |
| `tools/aws/` | `architecture/design/evals.md` |
| `takeoff/` | `architecture/design/review-file.md` |
| `tools/gates.py` | `architecture/design/gates.md` |
| `tools/gates_boot.py` | `architecture/design/gates.md` |
| `tools/review.py` | `architecture/design/gates.md` |
| `tools/review/` | `architecture/design/gates.md` |
| `tools/index.py` | `architecture/design/gates.md` |
| `tools/where.py` | `architecture/design/gates.md` |
| `tools/parking.py` | `architecture/design/loop.md` |
| `tools/board.py` | `architecture/design/gates.md` |
| `tools/next_id.py` | `architecture/design/loop.md` |
| `.claude/settings.json` | `architecture/design/gates.md` |
| `.github/workflows/` | `architecture/design/gates.md` |
