terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # Para trabajar en equipo, descomentar y crear el bucket de estado:
  # backend "s3" {
  #   bucket = "mi-bucket-tfstate"
  #   key    = "weather-lakehouse/terraform.tfstate"
  #   region = "us-east-1"
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}

locals {
  # Sufijo con el account ID para que los nombres de bucket sean únicos a nivel global.
  suffix = data.aws_caller_identity.current.account_id
}
