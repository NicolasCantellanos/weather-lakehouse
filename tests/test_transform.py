"""Tests de la transformación a DataFrame y de la escritura Parquet."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from src.ingestion.transform import RAW_SCHEMA, build_s3_key, records_to_dataframe


def make_record(city="Buenos Aires", event_time="2026-07-01T00:00", temp=10.5):
    return {
        "city": city,
        "latitude": -34.61,
        "longitude": -58.38,
        "event_time": event_time,
        "temperature_2m": temp,
        "relative_humidity_2m": 80,
        "precipitation": 0.0,
        "wind_speed_10m": 15.3,
        "weather_code": 3,
    }


def test_records_to_dataframe_matches_schema():
    df = records_to_dataframe([make_record()])

    assert list(df.columns) == list(RAW_SCHEMA)
    assert str(df["event_time"].dtype) == "datetime64[us, UTC]"
    assert str(df["weather_code"].dtype) == "Int32"
    assert df.loc[0, "city"] == "Buenos Aires"


def test_records_to_dataframe_deduplicates_keeping_last():
    records = [
        make_record(temp=10.0),
        make_record(temp=99.9),  # mismo (city, event_time): debe ganar el último
        make_record(event_time="2026-07-01T01:00", temp=11.0),
    ]
    df = records_to_dataframe(records)

    assert len(df) == 2
    assert df.loc[0, "temperature_2m"] == 99.9


def test_records_to_dataframe_sets_ingested_at():
    fixed = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)
    df = records_to_dataframe([make_record()], ingested_at=fixed)

    assert df.loc[0, "ingested_at"] == pd.Timestamp(fixed).as_unit("us")


def test_records_to_dataframe_rejects_empty_input():
    with pytest.raises(ValueError):
        records_to_dataframe([])


def test_build_s3_key_partitions_by_date():
    run_time = datetime(2026, 7, 1, 12, 30, 45, tzinfo=timezone.utc)
    key = build_s3_key("raw/weather", run_time)

    assert key == "raw/weather/ingest_date=2026-07-01/weather_20260701T123045.parquet"


def test_parquet_roundtrip(tmp_path):
    df = records_to_dataframe([make_record(), make_record(city="Cordoba")])
    path = tmp_path / "weather.parquet"
    df.to_parquet(path, index=False)

    loaded = pd.read_parquet(path)
    assert len(loaded) == 2
    assert set(loaded["city"]) == {"Buenos Aires", "Cordoba"}
