terraform {
  # backend "azurerm" {
  #   use_azuread_auth = true
  #   container_name   = "tfstate"
  # }

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

## Get the Tenant ID dynamically
data "azurerm_client_config" "current" {}

resource "azurerm_resource_group" "qa" {
  name     = "campus-loan-${var.environment}-rg"
  location = var.container_apps_location
}

/*
resource "azurerm_postgresql_flexible_server_firewall_rule" "allowed" {
  for_each         = var.postgresql_allowed_ips
  name             = each.key
  server_id        = azurerm_postgresql_flexible_server.loan.id
  start_ip_address = each.value
  end_ip_address   = each.value
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "loan" {
  server_name         = azurerm_postgresql_flexible_server.loan.name
  resource_group_name = azurerm_resource_group.qa.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  object_id           = var.postgresql_entra_admin_object_id
  principal_name      = var.postgresql_entra_admin_name
  principal_type      = var.postgresql_entra_admin_type

  # lifecycle {
  #   prevent_destroy = true
  # }
}

*/
resource "azurerm_postgresql_flexible_server" "loan" {
  name                = "campus-loan-${var.environment}-psql"
  resource_group_name = azurerm_resource_group.qa.name
  location            = var.postgresql_location
  version             = "17"

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = true
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  administrator_login    = var.postgresql_admin_login
  administrator_password = var.postgresql_admin_password

  sku_name     = "B_Standard_B1ms"
  storage_mb   = 32768
  storage_tier = "P4"

  public_network_access_enabled = true

  ## Keep the responsability of available zone to Azure.
  # lifecycle {
  #   prevent_destroy = true
  #   ignore_changes  = [zone]
  # }
}

resource "azurerm_postgresql_flexible_server_database" "loan" {
  name      = "loan-data"
  server_id = azurerm_postgresql_flexible_server.loan.id
  charset   = "UTF8"

  # prevent the possibility of accidental data loss (use only for PROD enviroment)
  # lifecycle {
  #   prevent_destroy = true
  # }
}

resource "azurerm_container_app_environment" "qa" {
  name                = "campus-loan-${var.environment}-env"
  location            = azurerm_resource_group.qa.location
  resource_group_name = azurerm_resource_group.qa.name
}

resource "azurerm_container_app" "loan" {
  name                         = "campus-loan-${var.environment}"
  resource_group_name          = azurerm_resource_group.qa.name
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
      image  = "ghcr.io/pedrocrlx/campus-loan-service:${var.image_tag}"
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
        value = "require"
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }

  ingress {
    external_enabled = true
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

resource "azurerm_user_assigned_identity" "loan" {
  name                = "campus-loan-${var.environment}-identity"
  location            = azurerm_resource_group.qa.location
  resource_group_name = azurerm_resource_group.qa.name
}

output "url" {
  value = "https://${azurerm_container_app.loan.ingress[0].fqdn}"
}

output "runtime_object_id" {
  value = azurerm_user_assigned_identity.loan.principal_id
}

output "postgresql_host" {
  value = azurerm_postgresql_flexible_server.loan.fqdn
}
