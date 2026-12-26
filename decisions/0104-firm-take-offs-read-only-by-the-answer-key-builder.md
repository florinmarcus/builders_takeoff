# 0104. Firm take-offs are read only by the answer-key builder

Date: 2026-12-21, brought to the 22 Dec S3 layout on 2026-12-26. Status: **proposed** (Florin accepts). Briefs W1.196, W1.223,
W1.224. Design:
[evals](../architecture/design/evals.md), "Who reads what". Builds on ADR 0042 (cloud sessions read firm files in S3),
0073 (drawings-only set), 0085 (the expected set is the answer key).

```mermaid
flowchart LR
    raw[("raw take-offs, ideal set, drawings-only set<br/>takeoff/answer-key/, jobs/,<br/>bt-cloud/ideal-tagged-v2/, bt-cloud/drawn-set-v2/")] -->|"only: evals.expected_set, answer_key,<br/>team, drawn_set, drawn<br/>role bt-answer-key"| cal[("our calibrated take-offs<br/>bt-cloud/calibrated/")]
    cal -->|"require(None, None, job)"| every["every other session<br/>and the runtime<br/>user bt-session"]
    dwg[("drawings, our outputs")] --> every
```

## Context

Florin (20 Dec): sessions kept reading the firm's raw take-offs instead of the approved expected set, four times.
ADR 0042 lets a cloud session read any firm file under `takeoff/`, and the scorers took the drawings-only set as
input, so nothing stopped it. The S3 layout is the [data map](../architecture/design/data-map.md): the drawings-only
and ideal sets sit inside `takeoff/bt-cloud/`, beside our own outputs.

## Decision

1. Two access levels. **Everyday** (every other session and the runtime): drawings, our outputs, our calibrated take-offs,
   logs. **Answer-key builder**: also the firm's raw take-offs, the ideal set and the drawings-only set, which all
   hold firm lines.
2. Guarded folders, where they are today: `takeoff/bt-cloud/drawn-set-v2/`, `takeoff/bt-cloud/ideal-tagged-v2/`,
   `jobs/` (the second firm's raw jobs), and `takeoff/answer-key/` for raw take-offs. Local copies under the same
   folder names count too.
3. Only the build commands read them: `python -m evals.expected_set`, `evals.answer_key`, `evals.team`,
   `evals.drawn_set` and `evals.drawn`, with the AWS profile `bt-answer-key`; or by hand from Florin's own terminal
   with that profile (cleaning the ideal set; a scope check, ADR 0111). Everything else reads our calibrated
   take-offs through `evals.expected_set.require`, which now works without the drawings-only set (approval, file
   hash and the key's own checks stay; a scope-basis job is refused without it).
4. AWS is the lock (`tools/aws/`); the repo is a guard rail: the hook blocks commands and paths naming those
   folders outside the build commands, and the push gate and CI fail on code naming them outside the build modules.
5. This narrows ADR 0042: a cloud session reads firm drawings and our outputs, not firm take-offs.
6. **Changing a calibrated take-off after a red-team pass** (ADR 0111): the manager still decides, writes
   `takeoff/bt-cloud/calibrated/` and tells Florin after. The build step reads the drawings-only set, so it runs only
   in a session Florin has logged in with the builder profile. This narrows how Florin's standing yes of 22 Dec is
   carried out: no longer without him, since he does that login.

## Florin's steps (not applied, and not tried, by any session)

After the merge. Everything is pasted into **AWS CloudShell** (AWS console, region London `eu-west-2`, the `>_` icon at
the top), which is already logged in as you. Paste one block at a time; stop at the first error you do not expect.

1. **Get the files, and check who you are.**

   ```
   git clone --depth 1 https://github.com/florinmarcus/builders_takeoff && cd builders_takeoff
   B=builders-estimate-jobs-090536882862; A=090536882862
   aws sts get-caller-identity --query Arn --output text
   ```

   It must show `...:user/<name>`. If it ends in `:root` or says `assumed-role`, stop and tell the manager: the
   builder role would not open for you.
2. **Look where the raw take-offs are.** `aws s3 ls s3://$B/takeoff/` and `aws s3 ls s3://$B/takeoff/bt-cloud/`.
   Any folder directly under `takeoff/` other than `drawings/`, `bt-cloud/` and `logs/` is closed to sessions by
   step 3. If a firm's own take-offs sit in some other folder inside `bt-cloud/`, stop and tell the manager. If
   `aws s3 ls s3://$B/takeoff/drawings/` does not show B-002 and B-004, tell the manager (sessions lose `jobs/`).
3. **Make the everyday login, `bt-session`.**

   ```
   aws iam create-policy --policy-name bt-everyday-s3 --policy-document file://tools/aws/everyday-policy.json
   aws iam create-user --user-name bt-session
   aws iam attach-user-policy --user-name bt-session --policy-arn arn:aws:iam::$A:policy/bt-everyday-s3
   aws iam attach-user-policy --user-name bt-session --policy-arn arn:aws:iam::aws:policy/SignInLocalDevelopmentAccess
   ```

   Then click: IAM, Users, `bt-session`, Security credentials, Enable console access; keep the password in your
   password manager. From now on approve every Claude session's `aws login` as `bt-session`, never as yourself.
4. **Make the builder role, for you only.**

   ```
   ME=$(aws sts get-caller-identity --query Arn --output text)
   sed "s|FLORIN_PRINCIPAL_ARN|$ME|" tools/aws/answer-key-trust.json > ~/trust.json
   aws iam create-policy --policy-name bt-answer-key-s3 --policy-document file://tools/aws/answer-key-policy.json
   aws iam create-role --role-name bt-answer-key --assume-role-policy-document file://$HOME/trust.json
   aws iam attach-role-policy --role-name bt-answer-key --policy-arn arn:aws:iam::$A:policy/bt-answer-key-s3
   ```

   On the laptop, once: `aws configure set role_arn arn:aws:iam::090536882862:role/bt-answer-key --profile bt-answer-key`
   and `aws configure set source_profile default --profile bt-answer-key` (or your login profile's name).
5. **Save the bucket's rules as they are now.**

   ```
   aws s3api get-bucket-policy --bucket $B --query Policy --output text > ~/bucket-before.json; cat ~/bucket-before.json
   ```

   Two good answers: some JSON, or the error `NoSuchBucketPolicy`. Only for that error, run
   `echo '{"Version":"2012-10-17","Statement":[]}' > ~/bucket-before.json`. Any other error: stop. Going on would
   wipe the rules the bucket has.
6. **Add our rule to the bucket.**

   ```
   jq --slurpfile s tools/aws/bucket-policy-statement.json '.Statement += $s' ~/bucket-before.json > ~/bucket-after.json
   aws s3api put-bucket-policy --bucket $B --policy file://$HOME/bucket-after.json
   ```

   It closes the guarded folders under `takeoff/` to everyone but the builder role, your own login included. It does
   not touch `jobs/` or `overnight/`, which the estimate product uses.

**Check it worked.**

```
aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::$A:user/bt-session --action-names s3:GetObject \
  --resource-arns arn:aws:s3:::$B/takeoff/bt-cloud/drawn-set-v2/x arn:aws:s3:::$B/jobs/x arn:aws:s3:::$B/takeoff/drawings/x \
  --query 'EvaluationResults[].[EvalResourceName,EvalDecision]' --output text
aws s3 cp s3://$B/takeoff/bt-cloud/drawn-set-v2/drawn-set.json - | head -c 100
```

The first says `explicitDeny`, `explicitDeny`, `allowed`. The second says `AccessDenied` (your normal login). On the
laptop, `aws s3 ls s3://builders-estimate-jobs-090536882862/takeoff/bt-cloud/drawn-set-v2/ --profile bt-answer-key`
lists files.

**Undo it.** Bucket rule: if step 5 showed JSON, `aws s3api put-bucket-policy --bucket $B --policy
file://$HOME/bucket-before.json`; if it said `NoSuchBucketPolicy`, `aws s3api delete-bucket-policy --bucket $B`.
Logins: IAM, Users, delete `bt-session`; IAM, Roles, delete `bt-answer-key`; IAM, Policies, delete `bt-everyday-s3`
and `bt-answer-key-s3`. Sessions then log in as you again. No file is moved or deleted by any step.

## Consequences

- The older firm-line scorers (the pair judge headline `judge_flow`, the ledger and the rest) read the drawings-only
  set: a Claude session cannot run them; they run only from Florin's own terminal, with the builder profile, until
  they move to our calibrated take-offs (P238). The plain judge
  (`evals.expected_judge`, no `--golden`) is the everyday scorer, except for B-004 (P252).
- Our calibrated take-offs stay readable, with the firm's refs and figures in them and the firm's wording in `team/`.
- The repo guard works by name (P239); the AWS policies close what it misses once applied, and only for sessions
  logged in as `bt-session`.
- A new answer key, a change to one after a red-team pass, a scope check against the firm's rows (ADR 0111) or a drawings-only build needs Florin's login
  with the builder profile.
