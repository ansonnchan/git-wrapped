# The one-off benchmark crawl. Separate from the live site, so it can be destroyed afterwards.
locals {
  name    = "git-wrapped-crawl"
  timeout = 300
}

# one batch of 20 people per message. they share a group, so a fifo queue runs them one at a time
resource "aws_sqs_queue" "batches" {
  name                       = "${local.name}.fifo"
  fifo_queue                 = true
  message_retention_seconds  = 1209600
  visibility_timeout_seconds = local.timeout + 60

  # two tries each, which keeps even the worst case inside lambda's free allowance
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.failed.arn
    maxReceiveCount     = 2
  })
}

resource "aws_sqs_queue" "failed" {
  name                      = "${local.name}-failed.fifo"
  fifo_queue                = true
  message_retention_seconds = 1209600
}

resource "aws_s3_bucket" "results" {
  bucket_prefix = "${local.name}-"
  force_destroy = true # download the results first
}

resource "aws_iam_role" "crawler" {
  name                  = local.name
  force_detach_policies = true # the budget may have attached one

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "crawler" {
  name = "crawler"
  role = aws_iam_role.crawler.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = aws_sqs_queue.batches.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${aws_s3_bucket.results.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.crawler.arn}:*"
      },
    ]
  })
}

resource "aws_cloudwatch_log_group" "crawler" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 14
}

# run build.sh first
data "archive_file" "crawler" {
  type        = "zip"
  source_dir  = "${path.module}/../build/api"
  output_path = "${path.module}/../build/crawler.zip"
}

resource "aws_lambda_function" "crawler" {
  function_name    = local.name
  role             = aws_iam_role.crawler.arn
  filename         = data.archive_file.crawler.output_path
  source_code_hash = data.archive_file.crawler.output_base64sha256

  runtime       = "python3.13"
  architectures = ["arm64"]
  handler       = "benchmark.collect.handler"
  memory_size   = 256
  timeout       = local.timeout

  environment {
    variables = {
      BUCKET       = aws_s3_bucket.results.bucket
      GITHUB_TOKEN = var.github_token
    }
  }

  depends_on = [aws_cloudwatch_log_group.crawler, aws_iam_role_policy.crawler]
}

resource "aws_lambda_event_source_mapping" "batches" {
  event_source_arn = aws_sqs_queue.batches.arn
  function_name    = aws_lambda_function.crawler.arn
  batch_size       = 1
}

# stops the crawler at $1. cost numbers can be hours late, so this is only a backup
resource "aws_budgets_budget" "crawl" {
  name         = local.name
  budget_type  = "COST"
  limit_amount = "1"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  # count spending that credits cover, otherwise it always looks like 0
  cost_types {
    include_credit = false
  }
}

resource "aws_iam_policy" "stop" {
  name = "${local.name}-stop"

  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Deny", Action = "*", Resource = "*" }]
  })
}

resource "aws_iam_role" "budget" {
  name = "${local.name}-budget"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "budgets.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "budget" {
  name = "stop-crawler"
  role = aws_iam_role.budget.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
      Resource  = aws_iam_role.crawler.arn
      Condition = { ArnEquals = { "iam:PolicyARN" = aws_iam_policy.stop.arn } }
    }]
  })
}

resource "aws_budgets_budget_action" "stop" {
  budget_name        = aws_budgets_budget.crawl.name
  action_type        = "APPLY_IAM_POLICY"
  approval_model     = "AUTOMATIC"
  notification_type  = "ACTUAL"
  execution_role_arn = aws_iam_role.budget.arn

  action_threshold {
    action_threshold_type  = "ABSOLUTE_VALUE"
    action_threshold_value = 1
  }

  definition {
    iam_action_definition {
      policy_arn = aws_iam_policy.stop.arn
      roles      = [aws_iam_role.crawler.name]
    }
  }

  subscriber {
    address           = var.alert_email
    subscription_type = "EMAIL"
  }

  depends_on = [aws_iam_role_policy.budget]
}

output "queue_url" {
  value = aws_sqs_queue.batches.url
}

output "bucket" {
  value = aws_s3_bucket.results.bucket
}
