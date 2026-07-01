"""Configuración de la ingesta: ciudades a consultar y parámetros de la API."""

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Variables horarias que pedimos a Open-Meteo.
HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "weather_code",
]

CITIES = [
    {"city": "Buenos Aires", "latitude": -34.61, "longitude": -58.38},
    {"city": "Cordoba", "latitude": -31.42, "longitude": -64.18},
    {"city": "Mendoza", "latitude": -32.89, "longitude": -68.84},
    {"city": "Bariloche", "latitude": -41.15, "longitude": -71.31},
    {"city": "Salta", "latitude": -24.78, "longitude": -65.41},
]

REQUEST_TIMEOUT_SECONDS = 30
