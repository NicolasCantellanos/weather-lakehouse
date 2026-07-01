# Weather Lakehouse 🌤️

Pipeline de datos end-to-end sobre AWS: baja el pronóstico del clima de una API pública,
lo deja en S3 como Parquet, lo transforma con un job de Glue a una tabla **Apache Iceberg**
y lo deja listo para consultar con **Athena**. Toda la infraestructura se despliega con
**Terraform** y hay **CI en GitHub Actions** que corre lint, tests y `terraform plan` en cada PR.

```
┌──────────────┐    Python     ┌──────────────┐   Glue (Spark)   ┌───────────────────┐
│  Open-Meteo   │ ───────────▶ │  S3 (raw)     │ ───────────────▶ │  Tabla Iceberg     │
│  API pública  │   Parquet    │  Parquet      │   MERGE INTO     │  S3 + Glue Catalog │
└──────────────┘               └──────────────┘                  └─────────┬─────────┘
                                                                           │ SQL
                                                                     ┌─────▼─────┐
                                                                     │  Athena    │
                                                                     └───────────┘
```

## Componentes

| Pieza | Dónde | Qué hace |
|---|---|---|
| Ingesta | [`src/ingestion/`](src/ingestion/) | Baja el clima horario de [Open-Meteo](https://open-meteo.com/) (gratis, sin API key) para varias ciudades argentinas y sube un Parquet a `s3://<raw>/raw/weather/ingest_date=YYYY-MM-DD/` |
| Transformación | [`glue/raw_to_iceberg.py`](glue/raw_to_iceberg.py) | Job de Glue 4.0 (Spark) que lee la capa raw, deduplica y hace `MERGE INTO` en la tabla Iceberg `weather_lakehouse.weather_hourly` — idempotente, se puede correr las veces que quieras |
| Infraestructura | [`terraform/`](terraform/) | 4 buckets S3, base de datos del Glue Catalog, job de Glue, rol IAM acotado y workgroup de Athena |
| CI | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | `ruff` + `pytest` + `terraform fmt/validate` en cada PR y push a `main`; `terraform plan` en PRs si hay credenciales de AWS configuradas |

## Requisitos

- Python 3.12+
- Terraform >= 1.5
- Una cuenta de AWS con credenciales configuradas (`aws configure`)

## Cómo levantar todo

### 1. Desplegar la infraestructura

```bash
cd terraform
terraform init
terraform apply
```

Al final vas a ver los outputs con los nombres reales de los recursos:

```
raw_bucket       = "weather-lakehouse-raw-123456789012"
glue_job_name    = "weather-lakehouse-raw-to-iceberg"
glue_database    = "weather_lakehouse"
athena_workgroup = "weather-lakehouse-wg"
```

### 2. Correr la ingesta (API → Parquet → S3)

```bash
pip install -r requirements.txt

# A S3 (usa el output raw_bucket del paso anterior):
python -m src.ingestion.main --bucket weather-lakehouse-raw-123456789012

# O local, sin tocar AWS, para probar:
python -m src.ingestion.main --local-dir ./data
```

### 3. Correr el job de Glue (Parquet → Iceberg)

```bash
aws glue start-job-run --job-name weather-lakehouse-raw-to-iceberg
```

Podés seguir el estado en la consola de Glue o con
`aws glue get-job-runs --job-name weather-lakehouse-raw-to-iceberg`.

### 4. Consultar con Athena

En la consola de Athena, elegí el workgroup `weather-lakehouse-wg` y probá:

```sql
-- Última temperatura registrada por ciudad
SELECT city, max_by(temperature_2m, event_time) AS ultima_temp
FROM weather_lakehouse.weather_hourly
GROUP BY city;

-- Viaje en el tiempo (time travel de Iceberg): la tabla como estaba hace una hora
SELECT count(*)
FROM weather_lakehouse.weather_hourly
FOR TIMESTAMP AS OF current_timestamp - interval '1' hour;
```

## Desarrollo y tests

```bash
pip install -r requirements-dev.txt
ruff check .    # lint
pytest          # tests unitarios (no necesitan AWS ni internet)
```

Los tests mockean la API y validan el aplanado de la respuesta, el esquema del
DataFrame, la deduplicación y el armado de las keys de S3.

## CI en GitHub Actions

En cada PR corren dos jobs:

1. **python-tests** — `ruff check` + `pytest`.
2. **terraform** — `fmt -check`, `init -backend=false`, `validate`, y **`terraform plan`**
   si el repo tiene los secrets `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY`
   (Settings → Secrets and variables → Actions). Sin secrets, el plan se
   saltea y el resto de las validaciones corre igual.

## Decisiones de diseño

- **Open-Meteo** como fuente: API pública real, gratuita y sin registro, ideal para
  un pipeline reproducible.
- **`MERGE INTO` en vez de append**: la clave de negocio es `(city, event_time)`;
  como el pronóstico se actualiza, cada corrida pisa las horas ya existentes con
  el dato más fresco. El pipeline es idempotente de punta a punta.
- **Partición Iceberg por `days(event_time)`**: partición oculta de Iceberg — Athena
  poda particiones sin que las queries tengan que mencionar una columna de partición.
- **Nombres de bucket con el account ID** como sufijo para que sean únicos a nivel
  global sin sorteos de nombres.
- **Estado de Terraform local** por defecto para simplificar; el backend S3 queda
  comentado en [`versions.tf`](terraform/versions.tf) listo para descomentar.

## Costos

Todo el pipeline entra cómodo en centavos por corrida: el job de Glue usa 2 workers
G.1X (~USD 0,29/hora entre los dos, facturado por segundo con mínimo de 1 minuto),
S3 y Athena cobran por uso. Acordate de `terraform destroy` si dejás de usarlo
(los buckets deben estar vacíos para poder borrarlos).

## Estructura del repo

```
├── src/ingestion/          # Ingesta: API → Parquet → S3
│   ├── api_client.py       #   cliente Open-Meteo + aplanado de la respuesta
│   ├── transform.py        #   tipado, deduplicación, key S3 particionada
│   ├── config.py           #   ciudades y variables horarias
│   └── main.py             #   CLI
├── glue/raw_to_iceberg.py  # Job de Glue (Spark + Iceberg)
├── terraform/              # Toda la infra como código
├── tests/                  # Tests unitarios (pytest)
└── .github/workflows/ci.yml
```
