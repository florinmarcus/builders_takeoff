# Data model

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [levels.md](levels.md) (key levels, enums), [life.md](life.md) (node life).

```mermaid
classDiagram
    direction LR
    class Dictionary {
        schema: dictionary.v2
        enums: Enums
        groups: NrmGroup[]
    }
    class NrmGroup {
        nrm: 2.8
        name
    }
    class Element {
        nrm: 2.8.1
        name
    }
    class Node {
        id: int_door.flat_entrance
        group, element
        type: from Element type list
        layer: Layer, finishes and build-ups only
        unit: Unit
        faces: Faces
        what: our own words
        nrm_ref: section number only
    }
    class OtherNode {
        id: GROUP.other
        never measured
        never forced onto
    }
    class JobKeySet {
        schema: keyset.v2
        job
        scan_sha, dictionary_sha
        frozen: true
        buildings: Building[]
        entries: KeyEntry[]
        schedules: ScheduleRow[]
        questions: Question[]
        change_log: Change[]
    }
    class KeyEntry {
        node: Node.id
        type_code: FC-01, D03
        type_source: page + schedule row
        buildings, storeys, rooms
        expect_count: from schedule, nr only
        outcome: Outcome
        reason
    }
    class ScheduleRow {
        page
        code: D03
        use: from the use column
        count
        used_by: KeyEntry
    }
    class Question {
        node or other
        page
        text: what is missing
    }
    class HouseQty {
        node: Node.id
        type_code
        building, storey, room
        layer
        value, unit
        sources: page, how measured
    }
    class DraftLine {
        node: Node.id
        key: group, element, type, building, storey, room, layer
        quantity: code adds HouseQty
        words: writer
    }
    class FirmLine {
        node: Node.id or GROUP.other
        votes: 3, memo
        laptop only
    }
    Dictionary "1" --> "*" NrmGroup
    NrmGroup "1" --> "*" Element
    Element "1" --> "*" Node
    NrmGroup "1" --> "1" OtherNode
    JobKeySet "1" --> "*" KeyEntry
    JobKeySet "1" --> "*" ScheduleRow
    JobKeySet "1" --> "*" Question
    KeyEntry --> Node : points to
    ScheduleRow --> KeyEntry : used by one
    HouseQty --> KeyEntry : measures
    DraftLine --> Node : points to
    FirmLine --> Node : placed on
    FirmLine ..> OtherNode : or
```

## Rules for pointing at a node

- A key set entry, a house quantity, a draft line and a firm line each carry **one** node id (a joined draft
  line carries its nodes joined by `+`, as draft v12 does).
- Work that fits no node sits on `<group>.other`. A line there has no measured quantity from the key set. A firm
  line there is never forced onto a node.
- A question record names the node (or `<group>.other`), the page and what is missing. A question is never a number.
