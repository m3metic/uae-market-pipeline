"""Copy the pipeline's outputs to a private AWS S3 bucket.

Layout under the prefix (default "uae-market"):
    snapshots/date=2026-12-15/<file>   outputs as they stood on that price date
    latest/<file>                      the newest outputs

Only data that passed the quality checks is uploaded, and never the synthetic demo
data. Snapshots are written before latest/, so latest/ never points at data that has
no snapshot. Rerunning for the same price date overwrites the same keys.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

FILES = ["prices.parquet", "metrics.parquet", "index.parquet", "quality_report.json"]


class UploadRefused(Exception):
    """The local outputs are missing, failed their checks, or are not real data."""


def read_report(data_dir: Path) -> dict:
    """The quality report, after confirming the outputs are complete and safe to upload."""
    missing = [f for f in FILES if not (data_dir / f).exists()]
    if missing:
        raise UploadRefused(f"missing outputs: {', '.join(missing)}. Run `python -m uaemkt run` first.")
    report = json.loads((data_dir / "quality_report.json").read_text(encoding="utf-8"))
    if not report.get("passed"):
        raise UploadRefused("the quality checks did not pass")
    if "SYNTHETIC" in str(report.get("source", "")):
        raise UploadRefused("data/ holds synthetic demo prices")
    return report


def upload_outputs(data_dir: Path, bucket: str, prefix: str = "uae-market", client=None) -> list[str]:
    """Upload every output file to its snapshot and to latest/. Returns the keys written."""
    report = read_report(data_dir)
    day = date.fromisoformat(report["stats"]["latest_date"])
    if client is None:
        import boto3  # imported here so the pipeline and dashboard don't need it

        client = boto3.client("s3")

    root = f"{prefix.strip('/')}/" if prefix.strip("/") else ""
    keys = []
    for folder in (f"snapshots/date={day}", "latest"):
        for name in FILES:
            key = f"{root}{folder}/{name}"
            client.put_object(
                Bucket=bucket,
                Key=key,
                Body=(data_dir / name).read_bytes(),
                ChecksumAlgorithm="SHA256",  # S3 rejects the upload if the bytes arrive damaged
            )
            keys.append(key)
    return keys
