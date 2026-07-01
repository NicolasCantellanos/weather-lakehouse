"""Punto de entrada de la ingesta: API pública -> Parquet -> S3.

Uso:
    python -m src.ingestion.main --bucket mi-bucket-raw
    python -m src.ingestion.main --local-dir ./data   # sin AWS, para probar
"""

import argparse
import io
import logging
from datetime import datetime, timezone
from pathlib import Path

import boto3
import truststore

from src.ingestion.api_client import fetch_all_cities
from src.ingestion.config import CITIES
from src.ingestion.transform import build_s3_key, records_to_dataframe

logger = logging.getLogger(__name__)

RAW_PREFIX = "raw/weather"


def run(bucket: str | None, local_dir: str | None, forecast_days: int) -> str:
    """Ejecuta la ingesta completa y devuelve la ruta donde quedó el Parquet."""
    run_time = datetime.now(timezone.utc)
    records = fetch_all_cities(CITIES, forecast_days=forecast_days)
    df = records_to_dataframe(records, ingested_at=run_time)
    logger.info("DataFrame listo: %d filas, %d ciudades", len(df), df["city"].nunique())

    key = build_s3_key(RAW_PREFIX, run_time)

    if local_dir:
        out_path = Path(local_dir) / key
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out_path, index=False)
        logger.info("Parquet escrito localmente en %s", out_path)
        return str(out_path)

    if not bucket:
        raise ValueError("Hay que indicar --bucket o --local-dir")

    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False)
    buffer.seek(0)
    s3 = boto3.client("s3")
    s3.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())
    uri = f"s3://{bucket}/{key}"
    logger.info("Parquet subido a %s", uri)
    return uri


def main() -> None:
    # Usa el almacén de certificados del sistema operativo en lugar del bundle
    # de certifi: evita errores de SSL en redes con inspección de tráfico.
    truststore.inject_into_ssl()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Ingesta de clima: Open-Meteo -> Parquet -> S3")
    parser.add_argument("--bucket", help="Bucket S3 de la capa raw")
    parser.add_argument("--local-dir", help="Directorio local (alternativa a S3, para pruebas)")
    parser.add_argument("--forecast-days", type=int, default=2, help="Días de pronóstico (1-16)")
    args = parser.parse_args()
    run(bucket=args.bucket, local_dir=args.local_dir, forecast_days=args.forecast_days)


if __name__ == "__main__":
    main()
