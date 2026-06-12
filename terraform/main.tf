terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  default = "us-east-1"
}

# ── S3 model registry ─────────────────────────────────────────
resource "aws_s3_bucket" "models" {
  bucket = "anomaly-detection-models-${data.aws_caller_identity.current.account_id}"
}

data "aws_caller_identity" "current" {}

# ── SNS alert topic ───────────────────────────────────────────
resource "aws_sns_topic" "alerts" {
  name = "network-anomaly-alerts"
}

# ── Lambda scoring function ───────────────────────────────────
resource "aws_iam_role" "lambda" {
  name = "anomaly-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "lambda" {
  name = "anomaly-lambda-policy"
  role = aws_iam_role.lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = aws_sns_topic.alerts.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.models.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_lambda_function" "scorer" {
  function_name = "anomaly-scorer"
  role          = aws_iam_role.lambda.arn
  package_type  = "Image"
  image_uri     = var.lambda_image_uri
  timeout       = 30
  memory_size   = 1024

  environment {
    variables = {
      SNS_TOPIC_ARN = aws_sns_topic.alerts.arn
      MODEL_PATH    = "/opt/model/model.joblib"
    }
  }
}

variable "lambda_image_uri" {
  description = "ECR image URI for the scoring Lambda"
  type        = string
}

# ── Glue nightly retraining job ──────────────────────────────
resource "aws_iam_role" "glue" {
  name = "anomaly-glue-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "glue_service" {
  role       = aws_iam_role.glue.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

resource "aws_glue_job" "retrain" {
  name     = "anomaly-nightly-retrain"
  role_arn = aws_iam_role.glue.arn

  command {
    script_location = "s3://${aws_s3_bucket.models.bucket}/scripts/glue_retrain.py"
    python_version  = "3"
  }

  default_arguments = {
    "--events_path"  = "s3://network-events-lake/parquet/"
    "--model_bucket" = aws_s3_bucket.models.bucket
  }

  glue_version      = "4.0"
  worker_type       = "G.1X"
  number_of_workers = 4
}

resource "aws_glue_trigger" "nightly" {
  name     = "anomaly-retrain-nightly"
  type     = "SCHEDULED"
  schedule = "cron(0 6 * * ? *)"

  actions {
    job_name = aws_glue_job.retrain.name
  }
}

# ── Outputs ───────────────────────────────────────────────────
output "sns_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "model_bucket" {
  value = aws_s3_bucket.models.bucket
}
