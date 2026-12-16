"""Tests for the S3 upload, against an in-memory fake of S3 (no AWS account needed)."""

import io
import json

import pandas as pd
import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from uaemkt.storage import FILES, UploadRefused, upload_outputs  # noqa: E402

BUCKET = "test-bucket"


@pytest.fixture
def s3(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with moto.mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield client


def write_outputs(folder, latest="2026-12-15", close=1.0, **report):
    for name in FILES[:3]:
        pd.DataFrame({"close": [close]}).to_parquet(folder / name, index=False)
    body = {"passed": True, "source": "Yahoo Finance via yfinance", "stats": {"latest_date": latest}}
    (folder / "quality_report.json").write_text(json.dumps(body | report))


def keys_in(client):
    return {o["Key"] for o in client.list_objects_v2(Bucket=BUCKET).get("Contents", [])}


def read_close(client, key):
    body = client.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    return pd.read_parquet(io.BytesIO(body))["close"].iloc[0]


def test_uploads_snapshot_and_latest_unchanged(s3, tmp_path):
    write_outputs(tmp_path)
    written = upload_outputs(tmp_path, BUCKET, client=s3)
    expected = {f"uae-market/{d}/{f}" for d in ("snapshots/date=2026-12-15", "latest") for f in FILES}
    assert set(written) == keys_in(s3) == expected
    stored = s3.get_object(Bucket=BUCKET, Key="uae-market/latest/prices.parquet")["Body"].read()
    assert stored == (tmp_path / "prices.parquet").read_bytes()


def test_new_day_keeps_old_snapshot_and_moves_latest(s3, tmp_path):
    write_outputs(tmp_path, "2026-12-14", close=1.0)
    upload_outputs(tmp_path, BUCKET, client=s3)
    write_outputs(tmp_path, "2026-12-15", close=2.0)
    upload_outputs(tmp_path, BUCKET, client=s3)
    assert read_close(s3, "uae-market/snapshots/date=2026-12-14/prices.parquet") == 1.0
    assert read_close(s3, "uae-market/latest/prices.parquet") == 2.0


def test_rerun_for_the_same_day_adds_nothing(s3, tmp_path):
    write_outputs(tmp_path)
    upload_outputs(tmp_path, BUCKET, client=s3)
    before = keys_in(s3)
    upload_outputs(tmp_path, BUCKET, client=s3)
    assert keys_in(s3) == before


@pytest.mark.parametrize("bad", [{"passed": False}, {"source": "SYNTHETIC DEMO DATA (not real prices)"}])
def test_failed_or_synthetic_data_is_never_uploaded(s3, tmp_path, bad):
    write_outputs(tmp_path, **bad)
    with pytest.raises(UploadRefused):
        upload_outputs(tmp_path, BUCKET, client=s3)
    assert keys_in(s3) == set()


def test_incomplete_outputs_are_never_uploaded(s3, tmp_path):
    write_outputs(tmp_path)
    (tmp_path / "index.parquet").unlink()
    with pytest.raises(UploadRefused, match="index.parquet"):
        upload_outputs(tmp_path, BUCKET, client=s3)
    assert keys_in(s3) == set()
