"""Transformación de registros crudos a un DataFrame tipado y escritura Parquet."""

from datetime import datetime, timezone

import pandas as pd

# Esquema esperado de la capa raw (columna -> dtype de pandas).
RAW_SCHEMA = {
    "city": "string",
    "latitude": "float64",
    "longitude": "float64",
    "event_time": "datetime64[us, UTC]",
    "temperature_2m": "float64",
    "relative_humidity_2m": "float64",
    "precipitation": "float64",
    "wind_speed_10m": "float64",
    "weather_code": "Int32",
    "ingested_at": "datetime64[us, UTC]",
}


def records_to_dataframe(records: list[dict], ingested_at: datetime | None = None) -> pd.DataFrame:
    """Convierte registros aplanados en un DataFrame tipado y sin duplicados.

    - Castea cada columna al esquema RAW_SCHEMA.
    - Elimina duplicados por (city, event_time), quedándose con el último.
    - Agrega la columna de auditoría `ingested_at`.
    """
    if not records:
        raise ValueError("No hay registros para transformar")

    df = pd.DataFrame.from_records(records)
    df["event_time"] = pd.to_datetime(df["event_time"], utc=True)
    df["ingested_at"] = ingested_at or datetime.now(timezone.utc)

    df = df.drop_duplicates(subset=["city", "event_time"], keep="last")
    df = df.astype(RAW_SCHEMA)
    return df[list(RAW_SCHEMA)].sort_values(["city", "event_time"]).reset_index(drop=True)


def build_s3_key(prefix: str, run_time: datetime) -> str:
    """Arma la key S3 particionada por fecha de ingesta.

    Ejemplo: raw/weather/ingest_date=2026-07-01/weather_20260701T120000.parquet
    """
    date_partition = run_time.strftime("%Y-%m-%d")
    file_suffix = run_time.strftime("%Y%m%dT%H%M%S")
    return f"{prefix.strip('/')}/ingest_date={date_partition}/weather_{file_suffix}.parquet"
