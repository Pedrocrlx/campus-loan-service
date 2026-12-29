variable "container_apps_location" {
  description = "Azure region for the QA resource group and Container Apps environment."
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

# variable "postgresql_entra_admin_type" {
#   description = "Principal type of the existing PostgreSQL Entra administrator."
#   type        = string
#   default     = "User"
#   validation {
#     condition     = contains(["User", "Group", "ServicePrincipal"], var.postgresql_entra_admin_type)
#     error_message = "Expected User, Group or ServicePrincipal."
#   }
# }
# 
# variable "postgresql_allowed_ips" {
#   description = "Named fixed IPv4 addresses for approved runner and application egress."
#   type        = map(string)
#   validation {
#     condition = contains(keys(var.postgresql_allowed_ips), "runner") && contains(keys(var.postgresql_allowed_ips), "app") && alltrue([
#       for name, ip in var.postgresql_allowed_ips :
#       can(cidrnetmask("${ip}/32")) && !startswith(ip, "0.") && lower(name) != "allowazureservices"
#     ])
#     error_message = "Provide individual IPv4 addresses for approved runner and application egress."
#   }
# }
# */
