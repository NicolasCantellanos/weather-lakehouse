"""Cliente de la API pública Open-Meteo.

Descarga el pronóstico horario para una lista de ciudades y lo aplana en
registros (una fila por ciudad y hora), listos para convertir a Parquet.
"""

import logging

import requests

from src.ingestion.config import (
    HOURLY_VARIABLES,
    OPEN_METEO_URL,
    REQUEST_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


class OpenMeteoError(RuntimeError):
    """Error al consultar la API de Open-Meteo."""


def fetch_city_weather(
    city: dict, forecast_days: int = 2, session: requests.Session | None = None
) -> list[dict]:
    """Consulta Open-Meteo para una ciudad y devuelve registros aplanados.

    Cada registro tiene: city, latitude, longitude, event_time (ISO 8601) y
    las variables horarias definidas en HOURLY_VARIABLES.
    """
    http = session or requests
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "hourly": ",".join(HOURLY_VARIABLES),
        "forecast_days": forecast_days,
        "timezone": "UTC",
    }
    response = http.get(OPEN_METEO_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    if response.status_code != 200:
        raise OpenMeteoError(
            f"Open-Meteo devolvió HTTP {response.status_code} para {city['city']}: "
            f"{response.text[:200]}"
        )
    payload = response.json()
    return flatten_hourly_payload(city, payload)


def flatten_hourly_payload(city: dict, payload: dict) -> list[dict]:
    """Convierte la respuesta 'hourly' (columnar) de Open-Meteo en filas."""
    hourly = payload.get("hourly")
    if not hourly or "time" not in hourly:
        raise OpenMeteoError(f"Respuesta sin bloque 'hourly' válido para {city['city']}")

    times = hourly["time"]
    records = []
    for i, event_time in enumerate(times):
        record = {
            "city": city["city"],
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "event_time": event_time,
        }
        for variable in HOURLY_VARIABLES:
            values = hourly.get(variable)
            record[variable] = values[i] if values and i < len(values) else None
        records.append(record)
    return records


def fetch_all_cities(cities: list[dict], forecast_days: int = 2) -> list[dict]:
    """Descarga el clima de todas las ciudades; falla si ninguna responde."""
    session = requests.Session()
    all_records: list[dict] = []
    failures: list[str] = []
    for city in cities:
        try:
            records = fetch_city_weather(city, forecast_days=forecast_days, session=session)
            logger.info("Descargados %d registros para %s", len(records), city["city"])
            all_records.extend(records)
        except (OpenMeteoError, requests.RequestException) as exc:
            logger.warning("Fallo la descarga para %s: %s", city["city"], exc)
            failures.append(city["city"])

    if not all_records:
        raise OpenMeteoError(f"No se pudo descargar ninguna ciudad: {failures}")
    return all_records
