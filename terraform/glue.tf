resource "aws_glue_catalog_database" "lakehouse" {
  name = var.glue_database_name
}

resource "aws_glue_job" "raw_to_iceberg" {
  name              = "${var.project}-raw-to-iceberg"
  role_arn          = aws_iam_role.glue_job.arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_number_of_workers
  timeout           = 30 # minutos

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_bucket.artifacts.id}/${aws_s3_object.glue_script.key}"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--datalake-formats"                 = "iceberg"
    "--enable-glue-datacatalog"          = "true"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--raw_path"                         = "s3://${aws_s3_bucket.raw.id}/raw/weather/"
    "--warehouse_path"                   = "s3://${aws_s3_bucket.lakehouse.id}/warehouse/"
    "--database_name"                    = aws_glue_catalog_database.lakehouse.name
    "--table_name"                       = var.iceberg_table_name
  }

  execution_property {
    max_concurrent_runs = 1
  }
}
