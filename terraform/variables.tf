variable "subscription_id" {
  description = "Azure Subscription ID"
  type        = string
}

variable "container_apps_location" {
  description = "Azure region for the QA resource group and Container Apps environment."
  type        = string
}

variable "postgresql_location" {
  description = "Azure region for the QA PostgreSQL server."
  type        = string
}

variable "image_tag" {
  type        = string
  description = "Tag of the published GHCR image to deploy."
}

variable "postgresql_admin_login" {
  description = "Administrator login(username) for the QA PostgreSQL server."
  type        = string
}

variable "postgresql_admin_password" {
  description = "Administrator password for the QA PostgreSQL server."
  type        = string
  sensitive   = true
}
