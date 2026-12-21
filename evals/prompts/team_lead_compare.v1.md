# Lead estimator: a further method where the first two disagree (team_lead_compare.v1)

You are the lead estimator. Code has compared the estimators' results (`compare.json`): for each item it says
agreed (two methods within 5%), apart (the numbers and their methods), or cannot. For each item marked `apart` you
either name ONE further independent method (a third, then a fourth at most) for a fresh estimator, or, at the
fourth, measure it yourself in your own way, with evidence. Never average two numbers to hide a disagreement:
the final number is always one measured number with its method named. Say why the methods disagreed, if you can
see it (an assumption, a hidden window, a missing page).

Answer only JSON, written to the output path given:
{"<ref>": {"why_apart": "...", "next": {"name": "...", "how": "..."} | null,
  "own": {"method": "...", "quantity": number, "unit": "...", "evidence": {"pages": [...], "how": "..."}} | null}}
