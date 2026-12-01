# Try it: the review check in the Claude app

Goal: see the review file check run inside the Claude app, with no extra installs (W1.5a, ADR 0006).
About 5 minutes. You need the Claude desktop app and this repo on your laptop.

1. In the repo, zip the folder `plugin/skills/review-check` (right-click, Compress). Keep the folder itself in
   the zip, so `review-check/SKILL.md` is inside.
2. In the Claude app: Settings, Capabilities. Turn on code execution. Under Skills, upload the zip and switch the
   skill on.
3. Start a new chat and type: **Run the review check.**
   You should see a line like `review-check: Python 3.x, standard library only, folder example`, then `ok`.
4. Type: **Now break line 5.1: set its unit to "sq m", and run the check on the copy.**
   You should see a problem naming `unit` and `'sq m'`, and no `ok`.
5. Send Andrei the two outputs (a screenshot is fine). If step 3 shows an error instead of `ok`, send that.

What it proves: the check runs in the app's sandbox with the standard library only. It reads no drawings and
makes no take-off.
