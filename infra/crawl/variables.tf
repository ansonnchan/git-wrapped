variable "github_token" {
  description = "Classic GitHub token with no scopes"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.github_token) > 0
    error_message = "The GitHub token cannot be empty."
  }
}

variable "alert_email" {
  description = "Where to send budget alerts"
  type        = string
}
