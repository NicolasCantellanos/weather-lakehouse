# Capa raw: acá deja los Parquet el script de ingesta.
resource "aws_s3_bucket" "raw" {
  bucket = "${var.project}-raw-${local.suffix}"
}

# Lakehouse: warehouse de las tablas Iceberg (datos + metadata).
resource "aws_s3_bucket" "lakehouse" {
  bucket = "${var.project}-lakehouse-${local.suffix}"
}

# Artefactos: scripts del job de Glue.
resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.project}-artifacts-${local.suffix}"
}

# Resultados de queries de Athena.
resource "aws_s3_bucket" "athena_results" {
  bucket = "${var.project}-athena-results-${local.suffix}"
}

resource "aws_s3_bucket_public_access_block" "all" {
  for_each = {
    raw            = aws_s3_bucket.raw.id
    lakehouse      = aws_s3_bucket.lakehouse.id
    artifacts      = aws_s3_bucket.artifacts.id
    athena_results = aws_s3_bucket.athena_results.id
  }

  bucket                  = each.value
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Los resultados de Athena se limpian solos a los 7 días.
resource "aws_s3_bucket_lifecycle_configuration" "athena_results" {
  bucket = aws_s3_bucket.athena_results.id

  rule {
    id     = "expire-results"
    status = "Enabled"

    filter {}

    expiration {
      days = 7
    }
  }
}

# El script del job de Glue se sube desde el repo; el etag fuerza
# la re-subida cuando cambia el archivo.
resource "aws_s3_object" "glue_script" {
  bucket = aws_s3_bucket.artifacts.id
  key    = "glue/raw_to_iceberg.py"
  source = "${path.module}/../glue/raw_to_iceberg.py"
  etag   = filemd5("${path.module}/../glue/raw_to_iceberg.py")
}
