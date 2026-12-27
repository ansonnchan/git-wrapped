variable "github_token" {
  description = "Classic GitHub token with no scopes"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.github_token) > 0
    error_message = "The GitHub token cannot be empty."
  }
}

variable "api_secret" {
  description = "Shared with the website, so only it can call the API. Make one with: openssl rand -hex 32"
  type        = string
  sensitive   = true

  # an empty secret would turn the check off
  validation {
    condition     = length(var.api_secret) >= 32
    error_message = "The API secret needs at least 32 characters."
  }
}

variable "alert_email" {
  description = "Where to send budget alerts"
  type        = string
}
