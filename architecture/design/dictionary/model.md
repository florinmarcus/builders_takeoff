# Data model

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [levels.md](levels.md) (key levels, ladder, enums), [life.md](life.md) (node life).

```mermaid
classDiagram
    direction LR
    class Dictionary {
        schema: dictionary.v2, enums, groups, usual
    }
    class Usual {
        use, nodes: usual for dwelling, flats, commercial
    }
    class NrmGroup {
        nrm: 2.8, name
    }
    class Element {
        nrm: 2.8.1, name, types[]
    }
    class Node {
        id: int_door.flat_entrance
        group, element, type
        layer: finishes and build-ups only
        unit, faces
        measured_at, line_at
        what: our own words
    }
    class OtherNode {
        id: GROUP.other
        entries: item lines only
        never forced onto
    }
    class JobKeySet {
        schema: keyset.v2
        job, version
        scan_sha, dictionary_sha, changelog_sha
        buildings: id, aliases, uses[], site
        entries, schedules, questions
    }
    class KeyEntry {
        node: Node.id or GROUP.other
        type: status, codes[], axes, rung, page, label
        locator: page, what, label
        buildings, storeys, rooms
        expect_count: from schedule, nr only
        outcome: listed, question, not_on_job
        flags: option, provisional
        reason
    }
    class ScheduleRow {
        built by code: page, tag, storey, axes, count
        set by Claude: kind, used_by or reason
    }
    class Question {
        node or other, page, what is missing
    }
    class HouseResult {
        entry: KeyEntry
        outcome: measured, question
    }
    class HouseQty {
        entry: KeyEntry
        building, storey, room, layer
        value, unit
        sources: page, how measured
    }
    class DraftLine {
        node: Node.id, joined by +
        key: all seven levels
        quantity: code adds HouseQty
        words: writer
    }
    class FirmLine {
        nodes: set of Node.id or GROUP.other, 3 votes, memo, laptop
    }
    Dictionary "1" --> "*" NrmGroup
    Dictionary "1" --> "*" Usual
    NrmGroup "1" --> "*" Element
    Element "1" --> "*" Node
    NrmGroup "1" --> "1" OtherNode
    JobKeySet "1" --> "*" KeyEntry
    JobKeySet "1" --> "*" ScheduleRow
    JobKeySet "1" --> "*" Question
    KeyEntry --> Node : points to
    ScheduleRow --> KeyEntry : used by one
    HouseResult --> KeyEntry : outcome of
    HouseQty --> KeyEntry : measures
    DraftLine --> Node : points to
    FirmLine --> Node : placed on, one or more
    FirmLine ..> OtherNode : or
```

## Rules for pointing at a node

- An inventory entry, a house quantity and a draft line each carry **one** node id (a joined draft line carries its
  nodes joined by `+`, as draft v12 does). A firm line carries a **set** of nodes when it spans types, layers or
  elements; code joins those nodes into one group, as for our joined lines (`node_groups`).
- `type.codes` holds every code of the entry's type; `ScheduleRow.used_by` links each row to its entry. The exact
  file is in [stages/2-keyset-schema.md](stages/2-keyset-schema.md).
- Work that fits no node sits on `<group>.other`. A firm line there is never forced onto a node.
- **`other` entries** (prelims, provisional sums, options, work no node holds) may be inventory entries: outcome
  `question` or `listed` with unit `item` and our own words; flags `option` or `provisional` where they apply. The
  house does not measure them; the draft writes each as an item line.
- A question record names the node (or `<group>.other`), the page and what is missing. A question is never a number.
- The frozen inventory holds no measured outcome; the house writes its own results; `query` joins them
  ([query.md](query.md)).
