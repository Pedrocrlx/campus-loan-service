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

variable "postgresql_entra_admin_name" {
  description = "Name of the existing PostgreSQL Entra administrator."
  type        = string
}

variable "environment" {
  description = "Deployment environment: qa, staging, or production."
  type        = string
  default     = "qa"
  validation {
    condition     = contains(["qa", "staging", "production"], var.environment)
    error_message = "Expected qa, staging or production."
  }
}

/*
variable "postgresql_entra_admin_object_id" {
  description = "Object ID of the existing PostgreSQL Entra administrator."
  type        = string
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", var.postgresql_entra_admin_object_id))
    error_message = "Expected an Entra object ID."
  }
}

variable "postgresql_entra_admin_type" {
  description = "Principal type of the existing PostgreSQL Entra administrator."
  type        = string
  default     = "User"
  validation {
    condition     = contains(["User", "Group", "ServicePrincipal"], var.postgresql_entra_admin_type)
    error_message = "Expected User, Group or ServicePrincipal."
  }
}

variable "postgresql_allowed_ips" {
  description = "Named fixed IPv4 addresses for approved runner and application egress."
  type        = map(string)
  validation {
    condition = contains(keys(var.postgresql_allowed_ips), "runner") && contains(keys(var.postgresql_allowed_ips), "app") && alltrue([
      for name, ip in var.postgresql_allowed_ips :
      can(cidrnetmask("${ip}/32")) && !startswith(ip, "0.") && lower(name) != "allowazureservices"
    ])
    error_message = "Provide individual IPv4 addresses for approved runner and application egress."
  }
}
*/
