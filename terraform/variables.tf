variable "project" {
  description = "Nombre del proyecto, usado como prefijo de todos los recursos."
  type        = string
  default     = "weather-lakehouse"
}

variable "aws_region" {
  description = "Región de AWS donde se despliega todo."
  type        = string
  default     = "us-east-1"
}

variable "glue_database_name" {
  description = "Base de datos en el Glue Data Catalog."
  type        = string
  default     = "weather_lakehouse"
}

variable "iceberg_table_name" {
  description = "Nombre de la tabla Iceberg (la crea el job de Glue)."
  type        = string
  default     = "weather_hourly"
}

variable "glue_worker_type" {
  description = "Tipo de worker del job de Glue."
  type        = string
  default     = "G.1X"
}

variable "glue_number_of_workers" {
  description = "Cantidad de workers del job de Glue (mínimo 2)."
  type        = number
  default     = 2
}
