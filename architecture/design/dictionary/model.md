# Data model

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
        buildings: id + aliases, site
        entries, schedules, questions
    }
    class KeyEntry {
        node: Node.id or GROUP.other
        type_codes[]
        type_source: rung, page, label
        buildings, storeys, rooms
        expect_count: from schedule, nr only
        outcome: listed, question, not_on_job
        flags: option, provisional
        reason
    }
    class ScheduleRow {
        page, kind, revision, tag: normalised
        location, fire, material, count
        used_by: KeyEntry or reason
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

- A key set entry, a house quantity and a draft line each carry **one** node id (a joined draft line carries its
  nodes joined by `+`, as draft v12 does). A firm line carries a **set** of nodes when it spans types, layers or
  elements; code joins those nodes into one group, as for our joined lines (`node_groups`).
- `type_codes[]` holds every code of the entry's type; `ScheduleRow.used_by` links each schedule row to its entry.
- Work that fits no node sits on `<group>.other`. A firm line there is never forced onto a node.
- **`other` entries** (prelims, provisional sums, options, work no node holds) may be key set entries: outcome
  `question` or `listed` with unit `item` and our own words; flags `option` or `provisional` where they apply. The
  house does not measure them; the draft writes each as an item line.
- A question record names the node (or `<group>.other`), the page and what is missing. A question is never a number.
- The frozen key set holds no measured outcome; the house writes its own results; `query` joins them
  ([query.md](query.md)).
