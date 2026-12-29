locals {
  name    = "git-wrapped"
  project = "git-wrapped-api" # the api's project name on Vercel
  issuer  = "oidc.vercel.com/${var.vercel_team}"
}

# a fixed size inside the always free 25, so a flood of visitors gets errors instead of a bill
resource "aws_dynamodb_table" "main" {
  name           = local.name
  billing_mode   = "PROVISIONED"
  read_capacity  = 25
  write_capacity = 25
  hash_key       = "key"

  attribute {
    name = "key"
    type = "S"
  }

  ttl {
    attribute_name = "delete_at"
    enabled        = true
  }
}

# lets the api on Vercel use the table without a permanent key
resource "aws_iam_openid_connect_provider" "vercel" {
  url            = "https://${local.issuer}"
  client_id_list = ["https://vercel.com/${var.vercel_team}"]
}

resource "aws_iam_role" "api" {
  name = "${local.name}-api"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.vercel.arn }
      # only the live api, not previews or other projects
      Condition = {
        StringEquals = {
          "${local.issuer}:aud" = "https://vercel.com/${var.vercel_team}"
          "${local.issuer}:sub" = "owner:${var.vercel_team}:project:${local.project}:environment:production"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "api" {
  name = "api"
  role = aws_iam_role.api.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem"]
      Resource = aws_dynamodb_table.main.arn
    }]
  })
}

# this should cost nothing, so any real spending is worth an email
resource "aws_budgets_budget" "monthly" {
  name         = local.name
  budget_type  = "COST"
  limit_amount = "1"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  # count spending that credits cover, otherwise it always looks like 0
  cost_types {
    include_credit = false
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }
}

output "role_arn" {
  description = "Set as AWS_ROLE_ARN on the api's Vercel project"
  value       = aws_iam_role.api.arn
}
