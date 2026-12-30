variable "container_apps_location" {
  description = "Azure region for the resource group and Container Apps environment."
  type        = string
}

variable "image" {
  description = "Immutable GHCR image reference including digest."
  type        = string
  validation {
    condition     = can(regex("^ghcr[.]io/[^/]+/[^/@]+@sha256:[0-9a-f]{64}$", var.image))
    error_message = "Use an immutable GHCR image reference including digest."
  }
}

variable "postgresql_location" {
  description = "Azure region for the PostgreSQL server."
  type        = string
}

variable "environment" {
  type = string
  validation {
    condition     = contains(["qa", "staging", "prod"], var.environment)
    error_message = "Use qa, staging or prod."
  }
}

variable "github_repository_subject" {
  type = string
  validation {
    condition     = can(regex("^repo:[a-zA-Z0-9-]+@[0-9]+/[a-zA-Z0-9_.-]+@[0-9]+$", var.github_repository_subject))
    error_message = "Use the immutable GitHub repository subject without the environment suffix."
  }
}
