output "raw_bucket" {
  description = "Bucket donde el script de ingesta sube los Parquet."
  value       = aws_s3_bucket.raw.id
}

output "lakehouse_bucket" {
  description = "Bucket del warehouse Iceberg."
  value       = aws_s3_bucket.lakehouse.id
}

output "glue_job_name" {
  description = "Nombre del job de Glue (para dispararlo con aws glue start-job-run)."
  value       = aws_glue_job.raw_to_iceberg.name
}

output "glue_database" {
  description = "Base de datos del Glue Data Catalog."
  value       = aws_glue_catalog_database.lakehouse.name
}

output "athena_workgroup" {
  description = "Workgroup de Athena para consultar la tabla."
  value       = aws_athena_workgroup.lakehouse.name
}
