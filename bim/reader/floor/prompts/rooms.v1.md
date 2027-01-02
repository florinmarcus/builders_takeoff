You label a building plan for an estimator. In ./pictures2: plan_r*_c*.png are overlapping tiles of one floor
plan; purple boxed ids RG1, RG2 ... mark its spaces (ignore the other ids). In ./pictures: ceilings.png is the same
floor's ceiling plan, walls black, heights printed like +2400. Match each space to the ceiling plan by its shape and place.

For each RG id say:
- "is": what the space is: room, corridor, cupboard, shaft, lift, stair, void, cannot tell.
- "ceiling": "flat" (one level over the whole space), "sloping or stepped" (two or more levels printed or drawn),
  "none" (a stair, lift, shaft or void), "cannot tell" (nothing printed for it on the ceiling plan).
- "height": the V id of the printed height that applies to a flat ceiling, else "". Never write a number.
Answer with ONE JSON object only: {"RG": {"RG1": {"is": "", "ceiling": "", "height": "", "why": ""}}, "doubts": [""]}

