resource "aws_iam_role" "glue_job" {
  name = "${var.project}-glue-job"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "glue.amazonaws.com" }
    }]
  })
}

# Rol de servicio estándar de Glue (catálogo, CloudWatch Logs, métricas).
resource "aws_iam_role_policy_attachment" "glue_service" {
  role       = aws_iam_role.glue_job.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

# Acceso S3 acotado a los buckets del proyecto.
resource "aws_iam_role_policy" "glue_s3" {
  name = "s3-project-buckets"
  role = aws_iam_role.glue_job.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ListBuckets"
        Effect = "Allow"
        Action = ["s3:ListBucket", "s3:GetBucketLocation"]
        Resource = [
          aws_s3_bucket.raw.arn,
          aws_s3_bucket.lakehouse.arn,
          aws_s3_bucket.artifacts.arn,
        ]
      },
      {
        Sid    = "ReadRawAndArtifacts"
        Effect = "Allow"
        Action = ["s3:GetObject"]
        Resource = [
          "${aws_s3_bucket.raw.arn}/*",
          "${aws_s3_bucket.artifacts.arn}/*",
        ]
      },
      {
        Sid    = "ReadWriteLakehouse"
        Effect = "Allow"
        Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = [
          "${aws_s3_bucket.lakehouse.arn}/*",
        ]
      },
    ]
  })
}
