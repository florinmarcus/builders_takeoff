# 0104. Firm take-offs are read only by the answer-key builder

Date: 2026-12-21. Status: **proposed** (Florin accepts). Brief W1.196. Design:
[evals](../architecture/design/evals.md), "Who reads what". Builds on ADR 0042 (cloud sessions read firm files in S3),
0073 (drawings-only set), 0085 (the expected set is the answer key).

```mermaid
flowchart LR
    raw[("raw take-offs, ideal set,<br/>drawings-only set<br/>takeoff/answer-key/, jobs/")] -->|"only: evals.expected_set,<br/>evals.drawn_set, evals.drawn<br/>role bt-answer-key"| exp[("approved expected set<br/>takeoff/expected/")]
    exp -->|"require(EXP, None, job)"| every["every other session<br/>and the runtime<br/>role bt-everyday"]
    dwg[("drawings, our outputs")] --> every
```

## Context

Florin (20 Dec): sessions kept reading the firm's raw take-offs instead of the approved expected set, four times.
ADR 0042 lets a cloud session read any firm file under `takeoff/`, and the scorers took the drawings-only set as
input, so nothing stopped it.

## Decision

1. Two access levels. **Everyday** (every session and the runtime): drawings, our outputs (`takeoff/bt-cloud/`),
   approved expected sets (`takeoff/expected/`), logs. **Answer-key builder**: also the firm's raw take-offs, the
   ideal set and the drawings-only set, which all hold firm lines.
2. They live under `takeoff/answer-key/` in S3 (and a local folder named `answer-key`); the second firm's raw jobs
   stay under `jobs/`. Both are answer-key level.
3. Only the build commands read them: `python -m evals.expected_set`, `evals.drawn_set` and `evals.drawn`, run with
   the AWS profile `bt-answer-key`. Everything else reads the answer key through `evals.expected_set.require`,
   which now works without the drawings-only set (approval and file hash still checked).
4. AWS is the lock (`tools/aws/`); the repo is a guard rail: the hook blocks commands and paths naming those
   prefixes or folder outside the build commands, and the push gate and CI fail on code naming them outside the
   build modules.
5. This narrows ADR 0042: a cloud session reads firm drawings and our outputs, not firm take-offs.

## Florin's steps (not applied by any session)

Bucket `builders-estimate-jobs-090536882862`, account `090536882862`. Files in `tools/aws/`.

1. **See the layout** (read only): `aws s3 ls s3://builders-estimate-jobs-090536882862/takeoff/` and
   `.../jobs/`. Note where raw take-offs, ideal sets, drawings-only sets and expected sets sit today.
2. **Move the answer-key files**: raw take-offs, ideal sets and drawings-only sets to `takeoff/answer-key/` (S3 and
   laptop). Approved expected sets to `takeoff/expected/`. Second firm drawing packs: copy the drawings (not the
   quotes) to `takeoff/drawings/B-00x/`, since everyday sessions cannot read `jobs/`.
3. **Policies**:
   `aws iam create-policy --policy-name bt-everyday-s3 --policy-document file://tools/aws/everyday-policy.json`
   `aws iam create-policy --policy-name bt-answer-key-s3 --policy-document file://tools/aws/answer-key-policy.json`
4. **Everyday identity**: an IAM user `bt-session` with console sign-in (so `aws login` works) and only
   `bt-everyday-s3` attached. Cloud sessions log in as `bt-session` from now on, never as Florin.
5. **Builder role**: in `tools/aws/answer-key-trust.json` put your own ARN (`aws sts get-caller-identity`) for
   `FLORIN_PRINCIPAL_ARN`, then
   `aws iam create-role --role-name bt-answer-key --assume-role-policy-document file://tools/aws/answer-key-trust.json`
   `aws iam attach-role-policy --role-name bt-answer-key --policy-arn arn:aws:iam::090536882862:policy/bt-answer-key-s3`
   Laptop `~/.aws/config`: `[profile bt-answer-key]`, `role_arn = arn:aws:iam::090536882862:role/bt-answer-key`,
   `source_profile = <your login profile>`.
6. **Bucket statement**: `aws s3api get-bucket-policy --bucket builders-estimate-jobs-090536882862`, add the
   statement in `tools/aws/bucket-policy-statement.json`, `put-bucket-policy`. It denies `takeoff/answer-key/` to
   everyone but the builder role and the account root (your admin login too: use the profile). It does not touch
   `jobs/` or `overnight/`, which the estimate product uses.
7. **Check**: as `bt-session`, `aws s3 ls .../takeoff/answer-key/` gives AccessDenied and
   `aws s3 ls .../takeoff/drawings/` works; with `--profile bt-answer-key` both work.

## Consequences

- The older firm-line scorers (`judge_flow` and the rest) read the drawings-only set: answer-key level until they
  move to the expected set (P238). The plain judge (`evals.expected_judge`) is the everyday scorer.
- The repo guard works by name (P239); the AWS policies close what it misses once applied.
- A new answer key needs Florin (or a session he logs in with the builder profile) for the build and approval.
