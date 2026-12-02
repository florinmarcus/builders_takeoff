# Discovery rehearsal on a mock firm Dropbox (W2.6)

A dry run of discovery on a made-up small firm, seeded on our own test Dropbox under `/Discovery-Mock/`
([ADR 0016](../decisions/0016-mock-firm-dropbox-rehearsal.md)). Run on 2026-12-02. The mock scores are a rehearsal, not
a result: tomorrow's real Dropbox recalibrates the rules.

```mermaid
flowchart LR
    s1["1 seed<br/>41 made-up files"] --> s2["2 scan<br/>read-only map"] --> s3["3 classify (defaults)<br/>score"]
    s3 --> s4["4 tune rules.json<br/>score"] --> s5["5 mark golden<br/>candidates"] --> s6["6 read<br/>picked files"]
```

## Scores

**Only stage 3 is an honest accuracy number**: the default rules met this mock for the first time. Stage 4's rules
were tuned on this same mock, so they show fit, not accuracy. Stage 6 shows what the read step adds.

| Stage | Files found | Type right | Job right | Golden recall | Golden precision |
|---|---|---|---|---|---|
| 3. Default rules (accuracy) | 41/41 | 38/41 (93%) | 40/41 (98%) | 4/5 (80%) | 4/4 |
| 4. Tuned on this mock: fit, not accuracy | 41/41 | 41/41 (100%) | 41/41 (100%) | 4/5 (80%) | 4/4 |
| 6. After reading (tuned rules + read output) | | | | 5/5 (100%) | 5/5 |

All rows are computed by `dropbox_score.py`; stage 6 with `--read read.txt` (a job with a drawing whose read files
show take-off lines counts as golden).

- **Default mistakes (stage 3):** "Planning decision notice.pdf" and "scan0001.pdf" taken for drawings; "Price list
  2022.xlsx" taken for a quote; a drawing in "Drawings 101-110" given that subfolder as its job.
- **Tuning (stage 4):** [examples/discovery-mock/rules.json](../examples/discovery-mock/rules.json): an `other` rule for
  decision notices, insurance and scans; a `spreadsheet` rule for price lists; job patterns that need the job number
  at the start of the folder name.
- **The one golden job the map cannot see:** J2209's take-off exists only as an email attachment. The map sees an
  email. Stage 5 marks that email too; stage 6 reads it and finds the take-off. Names alone will never find these:
  the read step must look inside picked emails.
- **Reading (stage 6):** 17 files read, none failed. Title block (drawing number, revision, scale, title) found in 9 of
  9 PDF drawings; take-off lines in 6 of 6 take-off sources (2 csv, 3 xlsx, 1 email attachment). CAD files (.dwg,
  .dxf) are not read. The old revision and the duplicates show up as separate files (parking lot P50).

## Commands

```
python tools/mock_dropbox.py seed                                    # 1: 41 files under /Discovery-Mock/
python tools/dropbox_map.py scan --path /Discovery-Mock --out registry.sqlite    # 2 (key prompt: the proxy adds it)
python tools/dropbox_score.py --db registry.sqlite --wrong           # 3: scan already classified with the defaults
python tools/dropbox_map.py classify --db registry.sqlite --rules examples/discovery-mock/rules.json
python tools/dropbox_score.py --db registry.sqlite                   # 4
python tools/dropbox_map.py ask jobs --db registry.sqlite            # 5: the golden candidates
python tools/dropbox_map.py mark --job "2101 - 12 Example Road - rear extension" --golden --db registry.sqlite
python tools/dropbox_map.py ask files --type email_export --db registry.sqlite
python tools/dropbox_map.py mark "/Discovery-Mock/Jobs/2022/J2209 - Mockford Avenue kitchen/emails/RE quantities J2209.eml" --golden --db registry.sqlite
python tools/dropbox_read.py --db registry.sqlite --golden > read.txt    # 6
python tools/dropbox_score.py --db registry.sqlite --read read.txt
python tools/mock_dropbox.py teardown                                # when done: deletes only /Discovery-Mock/
```

The registry and the read output stay in a scratch folder: never in git.
