terraform {
  backend "azurerm" {
    use_azuread_auth = true
    container_name   = "tfstate"
  }

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

locals {
  app_name = "campus-loan-${var.environment}"
}

data "azurerm_resource_group" "qa" {
  name = "${local.app_name}-rg"

  lifecycle {
    postcondition {
      condition     = self.location == var.container_apps_location
      error_message = "The Container Apps region must match the existing resource group."
    }
  }
}

data "azurerm_client_config" "current" {}

resource "azurerm_postgresql_flexible_server_firewall_rule" "allowed" {
  name             = "AllowAzureServices"
  server_id        = azurerm_postgresql_flexible_server.loan.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

resource "azurerm_user_assigned_identity" "database" {
  for_each            = toset(["bootstrap", "migration"])
  name                = "${local.app_name}-${each.key}"
  resource_group_name = data.azurerm_resource_group.qa.name
  location            = data.azurerm_resource_group.qa.location
}

resource "azurerm_federated_identity_credential" "database" {
  for_each                  = azurerm_user_assigned_identity.database
  user_assigned_identity_id = each.value.id
  name                      = "github-${var.environment}"
  issuer                    = "https://token.actions.githubusercontent.com"
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = "${var.github_repository_subject}:environment:${var.environment}"
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "loan" {
  server_name         = azurerm_postgresql_flexible_server.loan.name
  resource_group_name = data.azurerm_resource_group.qa.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  object_id           = azurerm_user_assigned_identity.database["bootstrap"].principal_id
  principal_name      = azurerm_user_assigned_identity.database["bootstrap"].name
  principal_type      = "ServicePrincipal"
}

resource "azurerm_postgresql_flexible_server" "loan" {
  name                = "${local.app_name}-psql"
  resource_group_name = data.azurerm_resource_group.qa.name
  location            = var.postgresql_location
  version             = "17"

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  sku_name     = "B_Standard_B1ms"
  storage_mb   = 32768
  storage_tier = "P4"

  public_network_access_enabled = true

  lifecycle {
    # Preserve the availability zone assigned by Azure.
    ignore_changes = [zone]
  }
}

resource "azurerm_postgresql_flexible_server_database" "loan" {
  name      = "loan-data"
  server_id = azurerm_postgresql_flexible_server.loan.id
  charset   = "UTF8"

  # lifecycle {
  #   prevent_destroy = true
  # }
}

resource "azurerm_container_app_environment" "qa" {
  name                = "${local.app_name}-env"
  location            = var.container_apps_location
  resource_group_name = data.azurerm_resource_group.qa.name
}

resource "azurerm_container_app" "loan" {
  name                         = local.app_name
  resource_group_name          = data.azurerm_resource_group.qa.name
  container_app_environment_id = azurerm_container_app_environment.qa.id
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.loan.id]
  }

  template {
    min_replicas = 0

    container {
      name   = "web"
      image  = var.image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.loan.client_id
      }

      env {
        name  = "PGUSER"
        value = azurerm_user_assigned_identity.loan.name
      }

      env {
        name  = "PGHOST"
        value = azurerm_postgresql_flexible_server.loan.fqdn
      }

      env {
        name  = "PGDATABASE"
        value = azurerm_postgresql_flexible_server_database.loan.name
      }

      env {
        name  = "PGPORT"
        value = "5432"
      }

      env {
        name  = "PGSSLMODE"
        value = "verify-full"
      }

      env {
        name  = "PGSSLROOTCERT"
        value = "/etc/ssl/certs/ca-certificates.crt"
      }

      startup_probe {
        transport               = "HTTP"
        port                    = 8000
        path                    = "/device-model/availability"
        timeout                 = 5
        interval_seconds        = 10
        failure_count_threshold = 12
      }

      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/health"
      }
    }
  }

  ingress {
    external_enabled = var.environment == "qa"
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

resource "azurerm_user_assigned_identity" "loan" {
  name                = "${local.app_name}-identity"
  location            = data.azurerm_resource_group.qa.location
  resource_group_name = data.azurerm_resource_group.qa.name
}

output "app_id" {
  value = azurerm_container_app.loan.id
}

output "runtime_object_id" {
  value = azurerm_user_assigned_identity.loan.principal_id
}

output "postgresql_host" {
  value = azurerm_postgresql_flexible_server.loan.fqdn
}

output "database_identities" {
  value = {
    for role, identity in azurerm_user_assigned_identity.database : role => {
      client_id = identity.client_id
      object_id = identity.principal_id
      name      = identity.name
    }
  }
}
