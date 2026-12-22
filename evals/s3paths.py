"""Where the firms' files live in S3: one constant for the bucket, region and prefixes (design:
architecture/design/data-map.md). Code that reads or writes S3 takes its paths from here, never its own string.

No firm names and no job names: a job's folder is the job id (F-0xx, B-0xx) added at run time.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

BUCKET = "builders-estimate-jobs-090536882862"
REGION = "eu-west-2"
ROOT = "takeoff/"                      # the only prefix cloud sessions may read (ADR 0042)
BT = ROOT + "bt-cloud/"                # what our sessions build

# Each prefix under takeoff/, by name. A trailing "/" is a folder; job folders sit under it.
PREFIXES = {
    "calibrated": BT + "calibrated/",          # our calibrated take-offs, one folder per job; marker + pointer
    "drawn_set": BT + "drawn-set-v2/",         # drawings-only lists (firm lines the drawings show)
    "job_cards": BT + "job-cards/",            # one job card per job: kind, scope, buildings
    "outlines": BT + "outlines/",              # hand outlines, outlines/<job>.json
    "proto": BT + "proto-w1.206/",             # the outside-wall prototype's runs and scores (scratch)
    "real_run": BT + "real-run-",              # drawing reader runs on real plans (a prefix, not a folder)
    "old": BT + "old/",                        # older versions, history only: never scored
    "drawings": ROOT + "drawings/",            # the firms' drawings, drawings/<job>/
}
MARKER = "expected-set.json"                    # in calibrated/: the approvals (evals.expected_set.MARKER)
POINTER = BT + "expected-CURRENT.md"            # names the folder scorers use: calibrated/


def uri(name: str, *parts: str) -> str:
    """The s3:// address of a prefix by name, with parts (a job id, a file) added."""
    return f"s3://{BUCKET}/" + PREFIXES[name] + "/".join(parts)


CALIBRATED = uri("calibrated")                  # the default for the plain judge and expected_set.require
AWS = os.environ.get("AWS_CLI", "aws")


def in_bucket(address: str) -> bool:
    return address.startswith(f"s3://{BUCKET}/{ROOT}")


def _sync(address: str, into: Path) -> None:
    subprocess.run([AWS, "s3", "sync", address, str(into), "--region", REGION, "--only-show-errors"], check=True)


def local_dir(where: Path | str | None) -> Path:
    """A local folder for `where`: a local path as it is; an s3:// folder copied into a new, empty temp folder
    outside the repo on every call (so a file withdrawn in S3 is never read from an old copy); None means the
    calibrated take-offs (CALIBRATED). Refuses an address outside takeoff/ in the bucket."""
    where = CALIBRATED if where is None else where
    if not str(where).startswith("s3://"):
        return Path(where)
    address = str(where).rstrip("/") + "/"
    if not in_bucket(address):
        raise ValueError(f"refused: {address} is not under s3://{BUCKET}/{ROOT}")
    into = Path(tempfile.mkdtemp(prefix="bt-s3-")) / address.rstrip("/").rsplit("/", 1)[-1]
    into.mkdir()
    _sync(address, into)
    return into


__all__ = ["BUCKET", "CALIBRATED", "MARKER", "POINTER", "PREFIXES", "REGION", "ROOT", "in_bucket", "local_dir", "uri"]
