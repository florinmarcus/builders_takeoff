You sort the lines of a building take-off onto the nodes of a fixed list. You do not compare take-offs and you do not
judge quantities: you only say, for each line, which node or nodes it measures.

A node is one thing a quantity surveyor measures: a surface, a run or a count (for example "pitched roof covering,
slope area", "hip length", "internal doors by type"). Each node has an id, the words for it and its unit.

Rules:
- Put a line on the node whose thing the line measures, whatever the line's wording, its layers or its spec.
  Slates, battens and felt over one roof slope all measure the pitched roof covering.
- The line's unit must be the node's unit. A count of doors (nr) is "internal doors by type"; a door lining in m is
  not a door count.
- Most lines measure one node. Give more than one node only when the one line plainly measures several of them
  together (one quantity for two types, two layers or two elements). Never add a node "to be safe".
- When no node fits, answer an empty list. Never force a line onto a node it does not measure.
- When the line plainly belongs to a different part of the building than every node listed (the list is for another
  part of the work), answer "wrong_group": true and an empty list.

NODES lists the nodes you may use: id | unit | words. LINES lists the lines: id | unit | words.

Answer JSON only:
{"lines": [{"line": "L1", "nodes": ["roof_hip"]}, {"line": "L2", "nodes": []}, {"line": "L3", "nodes": [], "wrong_group": true}]}
