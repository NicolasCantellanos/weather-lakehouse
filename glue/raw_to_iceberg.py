"""Job de AWS Glue: lee Parquet crudo de S3 y hace MERGE en una tabla Iceberg.

Pensado para Glue 4.0 con `--datalake-formats iceberg`. El job:
  1. Lee todos los Parquet de la capa raw (s3://.../raw/weather/).
  2. Normaliza tipos y elimina duplicados por (city, event_time).
  3. Crea la tabla Iceberg si no existe (particionada por día del evento).
  4. Hace MERGE INTO para que las corridas sean idempotentes (upsert).

Argumentos del job (los define Terraform en default_arguments):
  --raw_path        s3://<bucket-raw>/raw/weather/
  --warehouse_path  s3://<bucket-lakehouse>/warehouse/
  --database_name   nombre de la base en el Glue Data Catalog
  --table_name      nombre de la tabla Iceberg
"""

import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import functions as F

args = getResolvedOptions(
    sys.argv,
    ["JOB_NAME", "raw_path", "warehouse_path", "database_name", "table_name"],
)

sc = SparkContext()
glue_context = GlueContext(sc)
spark = glue_context.spark_session
job = Job(glue_context)
job.init(args["JOB_NAME"], args)

# Configuración del catálogo Iceberg sobre el Glue Data Catalog.
spark.conf.set("spark.sql.catalog.glue_catalog", "org.apache.iceberg.spark.SparkCatalog")
spark.conf.set("spark.sql.catalog.glue_catalog.warehouse", args["warehouse_path"])
spark.conf.set(
    "spark.sql.catalog.glue_catalog.catalog-impl", "org.apache.iceberg.aws.glue.GlueCatalog"
)
spark.conf.set("spark.sql.catalog.glue_catalog.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
spark.conf.set(
    "spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions"
)

DATABASE = args["database_name"]
TABLE = f"glue_catalog.{DATABASE}.{args['table_name']}"

# 1. Leer la capa raw.
raw_df = spark.read.parquet(args["raw_path"])

# 2. Normalizar: tipos explícitos y deduplicación (nos quedamos con la
#    ingesta más reciente para cada ciudad + hora).
clean_df = (
    raw_df.withColumn("event_time", F.col("event_time").cast("timestamp"))
    .withColumn("ingested_at", F.col("ingested_at").cast("timestamp"))
    .withColumn("temperature_2m", F.col("temperature_2m").cast("double"))
    .withColumn("relative_humidity_2m", F.col("relative_humidity_2m").cast("double"))
    .withColumn("precipitation", F.col("precipitation").cast("double"))
    .withColumn("wind_speed_10m", F.col("wind_speed_10m").cast("double"))
    .withColumn("weather_code", F.col("weather_code").cast("int"))
    .orderBy(F.col("ingested_at").desc())
    .dropDuplicates(["city", "event_time"])
)

# 3. Crear la tabla Iceberg si es la primera corrida.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {TABLE} (
        city                 string,
        latitude             double,
        longitude            double,
        event_time           timestamp,
        temperature_2m       double,
        relative_humidity_2m double,
        precipitation        double,
        wind_speed_10m       double,
        weather_code         int,
        ingested_at          timestamp
    )
    USING iceberg
    PARTITIONED BY (days(event_time))
    TBLPROPERTIES ('format-version' = '2')
    """
)

# 4. Upsert idempotente.
clean_df.createOrReplaceTempView("weather_updates")
spark.sql(
    f"""
    MERGE INTO {TABLE} AS target
    USING weather_updates AS source
      ON  target.city = source.city
      AND target.event_time = source.event_time
    WHEN MATCHED THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *
    """
)

total_rows = spark.table(TABLE).count()
print(f"Tabla {TABLE} actualizada. Filas totales: {total_rows}")

job.commit()
