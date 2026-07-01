"""Tests del cliente de Open-Meteo (sin llamadas reales a la API)."""

import pytest

from src.ingestion.api_client import (
    OpenMeteoError,
    fetch_city_weather,
    flatten_hourly_payload,
)

CITY = {"city": "Buenos Aires", "latitude": -34.61, "longitude": -58.38}

FAKE_PAYLOAD = {
    "hourly": {
        "time": ["2026-07-01T00:00", "2026-07-01T01:00"],
        "temperature_2m": [10.5, 9.8],
        "relative_humidity_2m": [80, 82],
        "precipitation": [0.0, 0.2],
        "wind_speed_10m": [15.3, 12.1],
        "weather_code": [3, 61],
    }
}


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, response):
        self._response = response
        self.last_params = None

    def get(self, url, params=None, timeout=None):
        self.last_params = params
        return self._response


def test_flatten_hourly_payload_builds_one_record_per_hour():
    records = flatten_hourly_payload(CITY, FAKE_PAYLOAD)

    assert len(records) == 2
    first = records[0]
    assert first["city"] == "Buenos Aires"
    assert first["event_time"] == "2026-07-01T00:00"
    assert first["temperature_2m"] == 10.5
    assert first["weather_code"] == 3


def test_flatten_hourly_payload_handles_missing_variable():
    payload = {"hourly": {"time": ["2026-07-01T00:00"], "temperature_2m": [10.5]}}
    records = flatten_hourly_payload(CITY, payload)

    assert records[0]["temperature_2m"] == 10.5
    assert records[0]["precipitation"] is None


def test_flatten_hourly_payload_raises_without_hourly_block():
    with pytest.raises(OpenMeteoError):
        flatten_hourly_payload(CITY, {"error": True})


def test_fetch_city_weather_ok():
    session = FakeSession(FakeResponse(status_code=200, payload=FAKE_PAYLOAD))
    records = fetch_city_weather(CITY, forecast_days=1, session=session)

    assert len(records) == 2
    assert session.last_params["latitude"] == CITY["latitude"]
    assert session.last_params["forecast_days"] == 1


def test_fetch_city_weather_raises_on_http_error():
    session = FakeSession(FakeResponse(status_code=500, text="boom"))
    with pytest.raises(OpenMeteoError, match="HTTP 500"):
        fetch_city_weather(CITY, session=session)
